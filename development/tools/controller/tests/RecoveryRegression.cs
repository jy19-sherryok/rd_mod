using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Xml.Linq;

// Synthetic data only: exercise the actual switch, reverse-patch, cleanup and
// reinstall path with no previous package or backup directory.
internal static class RecoveryRegression {
    static void Check(bool condition,string message) {if(!condition)throw new Exception(message);}
    static XElement FileEntry(string rel,string payload) {
        return new XElement("file",new XAttribute("path",rel),new XAttribute("sha256",Controller.Hash(payload)),
            new XAttribute("kind","copy"),new XAttribute("payload",Path.GetFileName(payload)),new XAttribute("payloadHash",Controller.Hash(payload)));
    }
    static void Patch(string path,string result) {
        byte[] bytes=Encoding.UTF8.GetBytes(result);
        using(var writer=new BinaryWriter(File.Create(path))) {
            writer.Write(Encoding.ASCII.GetBytes("RDSPLT1\0"));writer.Write((long)bytes.Length);writer.Write((uint)1);
            writer.Write((long)0);writer.Write((uint)bytes.Length);writer.Write(bytes);
        }
    }
    static void Reject(Action action,string message) {
        bool rejected=false;try {action();}catch(InvalidDataException){rejected=true;}
        Check(rejected,message);
    }
    static int Main() {
        try {Run();Console.WriteLine("PASS: lost-state upgrade, reverse originals, full known-resource cleanup, independent restore, unknown-file preservation, tampered recovery rejection");return 0;}
        catch(Exception e) {Console.WriteLine(e);return 1;}
    }
    static void Run() {
        string root=AppDomain.CurrentDomain.BaseDirectory,game=Path.Combine(root,"g");
        Directory.CreateDirectory(Path.Combine(game,"Data"));Directory.CreateDirectory(Path.Combine(game,"mods","test"));
        string exe=Path.Combine(game,"WarGame3.exe"),live=Path.Combine(game,"Data","test.dat");
        File.WriteAllText(exe,"synthetic executable");
        string vanilla=Path.Combine(root,"vanilla"),old=Path.Combine(root,"old"),next=Path.Combine(root,"next");
        File.WriteAllText(vanilla,"vanilla");File.WriteAllText(old,"oldmod!");File.WriteAllText(next,"newmod!");
        string original=Controller.Hash(vanilla),oldHash=Controller.Hash(old),nextHash=Controller.Hash(next);
        string forward=Path.Combine(root,"forward.delta"),reverse=Path.Combine(root,"reverse.delta");
        Patch(forward,"newmod!");Patch(reverse,"vanilla");
        string loader=Path.Combine(root,"loader.bin"),oldLoader=Path.Combine(root,"oldloader.bin"),archive=Path.Combine(root,"archive.bin"),oldArchive=Path.Combine(root,"oldarchive.bin"),order=Path.Combine(root,"order.bin");
        File.WriteAllText(loader,"new loader");File.WriteAllText(oldLoader,"old loader");File.WriteAllText(archive,"new archive");
        File.WriteAllText(oldArchive,"old archive");File.WriteAllText(order,"test\n");
        string archiveRel="mods/test/archive.dat",obsoleteRel="mods/test/obsolete.dll";
        var bundle=new XElement("modelBundle",new XAttribute("schema","1"),new XAttribute("executable",Controller.Hash(exe)),
            FileEntry("version.dll",loader),FileEntry("mods/load_order.txt",order),FileEntry(archiveRel,archive));
        bundle.Save(Path.Combine(root,"bundle.xml"));
        var recovery=new XElement("recovery",new XAttribute("schema","1"),new XAttribute("build","synthetic"),new XAttribute("executable",Controller.Hash(exe)));
        foreach(string hash in new[]{oldHash,nextHash})recovery.Add(new XElement("original",new XAttribute("path","Data/test.dat"),
            new XAttribute("original",original),new XAttribute("modified",hash),new XAttribute("payload","reverse.delta"),new XAttribute("payloadHash",Controller.Hash(reverse))));
        foreach(XElement e in bundle.Elements())recovery.Add(new XElement("file",new XAttribute("path",(string)e.Attribute("path")),new XAttribute("sha256",(string)e.Attribute("sha256"))));
        recovery.Add(new XElement("file",new XAttribute("path","version.dll"),new XAttribute("sha256",Controller.Hash(oldLoader))),
            new XElement("file",new XAttribute("path",archiveRel),new XAttribute("sha256",Controller.Hash(oldArchive))),
            new XElement("file",new XAttribute("path",obsoleteRel),new XAttribute("sha256",Controller.Hash(oldArchive))));
        string recoveryPath=Path.Combine(root,"recovery.xml");recovery.Save(recoveryPath);
        string changes=Path.Combine(root,"changes.csv");File.WriteAllText(changes,"synthetic changes");
        var manifest=new XElement("release",new XAttribute("schema","1"),new XAttribute("version","recovery-test"),new XAttribute("build","synthetic"),
            new XAttribute("changes",Controller.Hash(changes)),new XAttribute("recovery",Controller.Hash(recoveryPath)),
            new XElement("file",new XAttribute("path","Data/test.dat"),new XAttribute("original",original),new XAttribute("modified",nextHash),
                new XAttribute("patch","forward.delta"),new XAttribute("sha256",Controller.Hash(forward))));
        string manifestPath=Path.Combine(root,"manifest.xml");manifest.Save(manifestPath);
        File.Copy(old,live);File.Copy(oldLoader,Path.Combine(game,"version.dll"));
        string system=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows),Environment.Is64BitOperatingSystem?"SysWOW64":"System32","version.dll");
        File.Copy(system,Path.Combine(game,"version_real.dll"));File.Copy(order,Path.Combine(game,"mods","load_order.txt"));
        string liveArchive=Path.Combine(game,archiveRel),obsolete=Path.Combine(game,obsoleteRel),unrelated=Path.Combine(game,"mods","personal.txt");
        File.Copy(oldArchive,liveArchive);File.Copy(oldArchive,obsolete);File.WriteAllText(unrelated,"keep this");
        string state=Path.Combine(root,"s");
        Check(new Controller(game,state).Status()=="previous","Old root identities must be recognised without historical state");
        Check(new Controller(game,state).UpdateCheck()=="mod" && !Directory.Exists(state),"Read-only preflight must accept a known old release without creating state");
        string unknownResidual=Path.Combine(game,"mods","test","unregistered.dll");
        File.WriteAllText(unknownResidual,"unregistered leftover");
        Reject(()=>new Controller(game,state).UpdateCheck(),"Unregistered residual passed update preflight");
        Reject(()=>new Controller(game,state).Switch(true),"Unlisted managed-folder remnants must block cleanup and injection");
        Check(Controller.Hash(live)==oldHash && File.Exists(obsolete) && File.ReadAllText(unknownResidual)=="unregistered leftover","Unknown remnants must not trigger any game mutation");
        File.Delete(unknownResidual);
        File.WriteAllText(live,"unknown root data");
        Reject(()=>new Controller(game,state).UpdateCheck(),"Unknown data passed update preflight");
        Reject(()=>new Controller(game,state).Switch(true),"Unknown root archives must block cleanup");
        Check(File.ReadAllText(live)=="unknown root data" && File.Exists(obsolete),"Unknown root data must remain untouched");
        File.Copy(old,live,true);
        File.WriteAllText(liveArchive,"unknown archive");
        Reject(()=>new Controller(game,state).UpdateCheck(),"Unknown resource passed update preflight");
        Reject(()=>new Controller(game,state).Switch(true),"Unknown resources must block before any game mutation");
        Check(Controller.Hash(live)==oldHash && Controller.Hash(Path.Combine(game,"version.dll"))==Controller.Hash(oldLoader) && File.ReadAllText(liveArchive)=="unknown archive","Rejected cleanup must preserve active installation");
        File.Copy(oldArchive,liveArchive,true);
        File.AppendAllText(reverse,"tamper");
        Reject(()=>new Controller(game,state).Switch(true),"Bad reverse delta must block before game mutation");
        Check(Controller.Hash(live)==oldHash && File.Exists(obsolete),"Invalid reverse patch must leave originals and resources untouched");
        // A payload that passes its own checksum still cannot publish an
        // incorrect original: the reconstructed retail hash is mandatory.
        Patch(reverse,"wrong!!");
        foreach(XElement e in recovery.Elements("original"))e.SetAttributeValue("payloadHash",Controller.Hash(reverse));
        recovery.Save(recoveryPath);manifest.SetAttributeValue("recovery",Controller.Hash(recoveryPath));manifest.Save(manifestPath);
        Reject(()=>new Controller(game,state).Switch(true),"Wrong reconstructed original must be rejected");
        Check(Controller.Hash(live)==oldHash && File.Exists(obsolete),"Rejected reconstruction must preserve the active install");
        Patch(reverse,"vanilla");
        foreach(XElement e in recovery.Elements("original"))e.SetAttributeValue("payloadHash",Controller.Hash(reverse));
        recovery.Save(recoveryPath);manifest.SetAttributeValue("recovery",Controller.Hash(recoveryPath));manifest.Save(manifestPath);
        Check(new Controller(game,state).Switch(true)=="mod","Fresh controller must recover and upgrade");
        Check(Controller.Hash(live)==nextHash && Controller.Hash(liveArchive)==Controller.Hash(archive) && !File.Exists(obsolete) && File.Exists(unrelated),"Upgrade must replace current resources, remove obsolete known files and preserve unrelated files");
        string history=File.ReadAllText(Path.Combine(new Controller(game,state).State,"history.xmls"));
        Check(history.IndexOf("commit",StringComparison.Ordinal)<history.IndexOf("cleanup-complete",StringComparison.Ordinal) &&
              history.IndexOf("cleanup-complete",StringComparison.Ordinal)<history.LastIndexOf("begin-mod",StringComparison.Ordinal),"Vanilla restoration and full cleanup must finish before new installation begins");
        // Lose the new state too: the same package must independently restore.
        Check(new Controller(game,Path.Combine(root,"fresh")).Status()=="previous","Missing backups must expose update/recovery instead of misleading installed status");
        Check(new Controller(game,Path.Combine(root,"fresh")).Switch(false)=="vanilla","Restore must work without any old state");
        Check(Controller.Hash(live)==original && !File.Exists(liveArchive) && !File.Exists(Path.Combine(game,"version.dll")) && !File.Exists(Path.Combine(game,"version_real.dll")) && File.Exists(unrelated),"Restore must remove all catalogued resources and loaders");
        var clean=new Controller(game,Path.Combine(root,"clean"));
        Check(clean.UpdateCheck()=="vanilla" && !Directory.Exists(clean.State),"Vanilla preflight wrote state");
        Check(clean.UpdateRestore()=="vanilla" && clean.UpdateCheck()=="vanilla","Vanilla update failed");
        string cached=Path.Combine(clean.State,"objects",original),journal=Path.Combine(clean.State,"pending.xml");
        Check(Controller.Hash(cached)==original && !File.Exists(Path.Combine(clean.State,"model-loader.xml")) &&
            !File.Exists(Path.Combine(clean.State,"history.xmls")),"Vanilla update must back up without switching");
        File.WriteAllText(journal,"interrupted");
        Reject(()=>clean.UpdateCheck(),"Pending transaction passed preflight");
        Reject(()=>clean.UpdateRestore(),"Update tried to finish another transaction");
        Check(File.ReadAllText(journal)=="interrupted","Interrupted journal changed");
        File.Delete(journal);
        File.WriteAllText(cached,"corrupt");
        Reject(()=>clean.UpdateCheck(),"Corrupt backup passed preflight");
        Check(Controller.Hash(live)==original,"Corrupt backup changed retail files");
        File.Copy(vanilla,cached,true);
        File.Copy(oldArchive,liveArchive);
        Check(clean.UpdateCheck()=="mod" && clean.UpdateRestore()=="vanilla" && !File.Exists(liveArchive),
            "Known remnants need cleanup even when retail archives are already restored");
        File.Copy(old,live,true);
        File.Copy(oldLoader,Path.Combine(game,"version.dll"));
        File.Copy(system,Path.Combine(game,"version_real.dll"));
        File.Copy(oldArchive,liveArchive);
        using(var held=new FileStream(liveArchive,FileMode.Open,FileAccess.Read,FileShare.Read)) {
            bool failed=false;
            try {clean.UpdateRestore();} catch(IOException error) {failed=error.Message.Contains("未开始恢复");}
            Check(failed && Controller.Hash(live)==oldHash && File.Exists(Path.Combine(game,"version.dll")) &&
                  File.Exists(Path.Combine(game,"version_real.dll")) && Controller.Hash(liveArchive)==Controller.Hash(oldArchive),
                  "Resource locked for shared reads must stop before switching game or profiles");
        }
        // A separate synthetic game with its mods root linked to an empty
        // directory would otherwise pass a managed-subdirectory-only scan.
        string linked=Path.Combine(root,"linked"),empty=Path.Combine(root,"empty");
        Directory.CreateDirectory(Path.Combine(linked,"Data"));
        Directory.CreateDirectory(empty);
        File.Copy(exe,Path.Combine(linked,"WarGame3.exe"));
        File.Copy(vanilla,Path.Combine(linked,"Data","test.dat"));
        var start=new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,"cmd.exe"),
            @"/d /c mklink /J linked\mods empty") {WorkingDirectory=root,UseShellExecute=false,CreateNoWindow=true};
        using(var child=Process.Start(start)) {
            child.WaitForExit();
            Check(child.ExitCode==0,"Failed to create synthetic junction");
        }
        try {Reject(()=>new Controller(linked,state).UpdateCheck(),"Linked mods root passed update preflight");}
        finally {Directory.Delete(Path.Combine(linked,"mods"));}
        using(var held=new FileStream(live,FileMode.Open,FileAccess.Read,FileShare.Read)) {
            bool failed=false;
            try {clean.UpdateRestore();} catch(IOException error) {failed=error.Message.Contains("已回滚");}
            Check(failed && !clean.Pending && Controller.Hash(live)==oldHash &&
                  Controller.Hash(Path.Combine(game,"version.dll"))==Controller.Hash(oldLoader) &&
                  File.Exists(Path.Combine(game,"version_real.dll")) && File.Exists(liveArchive),
                  "Locked archive must roll back game and loader files");
        }
        Check(clean.UpdateCheck()=="mod" && clean.UpdateRestore()=="vanilla" &&
              clean.UpdateCheck()=="vanilla" && !File.Exists(liveArchive),"Retry after unlock failed");
        // Old controller already restored retail data but left model resources.
        File.Copy(oldArchive,liveArchive);File.Copy(oldArchive,obsolete);
        Check(new Controller(game,Path.Combine(root,"restored")).Switch(true)=="mod" && !File.Exists(obsolete),"Old vanilla restore with leftover resources must also upgrade without copying state");
        File.AppendAllText(recoveryPath,"tamper");
        Reject(()=>new Controller(game,Path.Combine(root,"tampered")),"Catalog identity must be bound to the release manifest");
    }
}
