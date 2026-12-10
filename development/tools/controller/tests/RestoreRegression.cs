using System;
using System.IO;
using System.Text;
using System.Xml.Linq;

// Uses tiny synthetic files only; never starts WarGame3.exe or touches the real install.
internal static class RestoreRegression {
    static void Check(bool value,string message) { if(!value) throw new Exception(message); }
    static int Main() {
        try {return Run();}
        catch(Exception error) {
            Console.WriteLine("FAIL TYPE: "+error.GetType().Name);
            Console.WriteLine(error.Message);
            Console.WriteLine(error.StackTrace);
            return 1;
        }
    }
    static int Run() {
        string root=AppDomain.CurrentDomain.BaseDirectory;
        string game=Path.Combine(root,"fixture-game"), store=Path.Combine(root,"fixture-state-"+Guid.NewGuid().ToString("N"));
        string target=Path.Combine(game,"Data","test.dat");
        Directory.CreateDirectory(Path.GetDirectoryName(target));
        File.WriteAllBytes(Path.Combine(game,"WarGame3.exe"),new byte[0]); // Existence marker only.
        string vanilla=Path.Combine(root,"vanilla.bin"), mod=Path.Combine(root,"mod.bin");
        File.WriteAllText(vanilla,"synthetic original"); File.WriteAllText(mod,"synthetic modified");
        string before=Controller.Hash(vanilla), after=Controller.Hash(mod);
        string changes=Path.Combine(root,"changes.csv");
        File.WriteAllText(changes,"unit_id,field,index,language,before,after\r\n");
        string manifest=Path.Combine(root,"manifest.xml");
        new XElement("release",new XAttribute("schema","1"),new XAttribute("version","restore-test"),
            new XAttribute("build","synthetic"),new XAttribute("changes",Controller.Hash(changes)),
            new XElement("file",new XAttribute("path","Data/test.dat"),new XAttribute("original",before),
                new XAttribute("modified",after),new XAttribute("patch","unused.delta"),
                new XAttribute("sha256",new string('0',64)))).Save(manifest);
        var opened=new Controller(game,store);
        string objects=Path.Combine(opened.State,"objects"); Directory.CreateDirectory(objects);
        File.Copy(vanilla,Path.Combine(objects,before),true); File.Copy(mod,Path.Combine(objects,after),true);
        File.Copy(mod,target,true);
        File.AppendAllText(manifest,"\n"); // Rebuild after the window/engine was opened.
        bool rejected=false;
        try { opened.Switch(false); } catch(InvalidDataException) { rejected=true; }
        Check(rejected && Controller.Hash(target)==after,"Stale engine must stop before writing");
        Check(App.SwitchCurrent(game,store,false)=="vanilla" && Controller.Hash(target)==before,
            "Button action must reload the current manifest and restore");
        File.Copy(mod,target,true); File.WriteAllText(Path.Combine(objects,before),"corrupted backup");
        rejected=false;
        try { App.SwitchCurrent(game,store,false); }
        catch(InvalidDataException error) { rejected=error.Message.Contains("SHA-256"); }
        Check(rejected && Controller.Hash(target)==after,"Corrupt original must remain blocked with hash details");
        File.Copy(vanilla,Path.Combine(objects,before),true); File.WriteAllText(target,"unknown live data");
        string unknown=Controller.Hash(target); rejected=false;
        try { App.SwitchCurrent(game,store,false); } catch(InvalidDataException) { rejected=true; }
        Check(rejected && Controller.Hash(target)==unknown,"Unknown live files must remain untouched");
        string oldManifest=Controller.Hash(manifest);
        string next=Path.Combine(root,"mod-next.bin"); File.WriteAllText(next,"synthetic next release");
        string nextHash=Controller.Hash(next);
        var nextDoc=XElement.Load(manifest); nextDoc.SetAttributeValue("version","upgrade-test");
        nextDoc.Element("file").SetAttributeValue("modified",nextHash); nextDoc.Save(manifest);
        File.Copy(next,Path.Combine(objects,nextHash),true); File.Copy(mod,target,true);
        var upgrade=new Controller(game,store);
        Check(upgrade.Status()=="previous","A verified older release should be recognised");
        Check(upgrade.Switch(true)=="mod" && Controller.Hash(target)==nextHash,"Upgrade from old release must work directly");
        Check(new Controller(game,store).Switch(false)=="vanilla" && Controller.Hash(target)==before,"Upgraded release must restore");
        File.AppendAllText(Path.Combine(opened.State,"releases",oldManifest,"manifest.xml"),"tamper");
        File.Copy(mod,target,true);
        Check(new Controller(game,store).Status()=="unknown","Tampered historical manifest must not authorise a live file");
        string originals=Path.Combine(root,"original-source");
        Directory.CreateDirectory(Path.Combine(originals,"Data"));
        File.Copy(vanilla,Path.Combine(originals,"Data","test.dat"),true);
        File.Copy(next,target,true);
        string repairedStore=Path.Combine(root,"repair-"+Guid.NewGuid().ToString("N").Substring(0,8));
        var repaired=new Controller(game,repairedStore,originals);
        repaired.Prepare();
        Check(Controller.Hash(target)==nextHash,"Backup repair must not modify game files");
        Check(Controller.Hash(Path.Combine(repaired.State,"objects",before))==before,"Missing backup must be restored from verified source");
        Check(repaired.Switch(false)=="vanilla" && Controller.Hash(target)==before,"Repaired backup must restore correctly");
        File.Copy(next,target,true);
        File.WriteAllText(Path.Combine(originals,"Data","test.dat"),"invalid original source");
        var badSource=new Controller(game,Path.Combine(root,"bad-"+Guid.NewGuid().ToString("N").Substring(0,8)),originals);
        rejected=false;
        try { badSource.Prepare(); } catch(InvalidDataException) { rejected=true; }
        Check(rejected && Controller.Hash(target)==nextHash,"An invalid original candidate must not be used");
        Check(App.Home==Path.GetFullPath(Path.Combine(root,"..","controller-data")),"Default state must be anchored outside the release, not in redirected AppData");
        File.Copy(next,target,true);
        var loaderDoc=new XElement("modelLoader",new XAttribute("schema","1"),new XAttribute("game",game),new XAttribute("enabled","true"));
        foreach(string dll in new[]{"version.dll","version_real.dll"}) {
            string live=Path.Combine(game,dll); File.WriteAllText(live,"synthetic "+dll);
            string hash=Controller.Hash(live);
            if(dll!="version.dll") File.Copy(live,Path.Combine(objects,hash),true);
            loaderDoc.Add(new XElement("file",new XAttribute("path",dll),new XAttribute("sha256",hash)));
        }
        File.WriteAllText(Path.Combine(opened.State,"model-loader.xml"),
            "<?xml version='1.0' encoding='utf8'?>\n"+loaderDoc.ToString(),new UTF8Encoding(false));
        Check(new Controller(game,store).Switch(false)=="vanilla" && !File.Exists(Path.Combine(game,"version.dll")) && !File.Exists(Path.Combine(game,"version_real.dll")),"Restore must park both model loader DLLs");
        Check(new Controller(game,store).Switch(true)=="mod" && File.Exists(Path.Combine(game,"version.dll")),"Enable must restore the verified model loader");
        File.WriteAllText(Path.Combine(game,"version.dll"),"unknown DLL");
        rejected=false;
        try { new Controller(game,store).Switch(false); } catch(InvalidDataException) { rejected=true; }
        Check(rejected && Controller.Hash(target)==nextHash,"Unknown model loader must stop before base archive changes");
        Console.WriteLine("PASS: stale manifest, fresh-action restore, corrupt backup, unknown live file, old release upgrade/restore, tampered history, missing backup repair, invalid recovery source, portable state");
        Console.WriteLine("PASS: model loader restore, enable, unknown DLL protection");
        return 0;
    }
}
