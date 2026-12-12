using System;
using System.IO;
using System.Reflection;
using System.Text;
using System.Xml.Linq;

// Tiny synthetic installs only. Does not use Switch(), start the game, or
// operate on a real install; safe to run while a player is testing the game.
internal static class BundleRegression {
    static void Check(bool value,string message) {if(!value)throw new Exception(message);}
    static void Call(Controller engine,string name,params object[] args) {
        try {typeof(Controller).GetMethod(name,BindingFlags.NonPublic|BindingFlags.Instance).Invoke(engine,args);}
        catch(TargetInvocationException e) {throw e.InnerException;}
    }
    static void Reject(Action action,string message) {
        bool denied=false;try {action();}catch(InvalidDataException){denied=true;}
        Check(denied,message);
    }
    static void CopyPatch(string path,bool invalid) {
        using(var f=new BinaryWriter(File.Create(path))) {
            f.Write(Encoding.ASCII.GetBytes("RDCOPY2\0"));f.Write((long)7);f.Write((uint)3);
            f.Write((byte)0);f.Write(invalid?(long)999:(long)3);f.Write((uint)3);
            f.Write((byte)1);f.Write((uint)1);f.Write((byte)'!');
            f.Write((byte)0);f.Write((long)0);f.Write((uint)3);
        }
    }
    static XElement Entry(string rel,string hash,string kind,string payload) {
        return new XElement("file",new XAttribute("path",rel),new XAttribute("sha256",hash),
            new XAttribute("kind",kind),new XAttribute("payload",Path.GetFileName(payload)),
            new XAttribute("payloadHash",Controller.Hash(payload)));
    }
    static int Main() {
        try {Run();Console.WriteLine("PASS: fresh bundle, shifted-copy patch, local system DLL, loader disable/enable, registered upgrade, unknown live file, tampered payload, invalid copy range, corrupt cache");return 0;}
        catch(Exception e) {Console.WriteLine(e.GetType().Name+": "+e.Message+"\n"+e.StackTrace);return 1;}
    }
    static void Run() {
        string root=AppDomain.CurrentDomain.BaseDirectory,game=Path.Combine(root,"g"),store=Path.Combine(root,"s");
        Directory.CreateDirectory(Path.Combine(game,"Data"));
        string exe=Path.Combine(game,"WarGame3.exe"),baseFile=Path.Combine(game,"Data","test.dat");
        File.WriteAllText(exe,"not executable");File.WriteAllText(baseFile,"ABCDEF");
        string original=Controller.Hash(baseFile),changes=Path.Combine(root,"changes.csv");
        File.WriteAllText(changes,"unit_id,field,index,language,before,after\r\n");
        string expected=Path.Combine(root,"expected");File.WriteAllText(expected,"DEF!ABC");
        string after=Controller.Hash(expected);
        new XElement("release",new XAttribute("schema","1"),new XAttribute("version","bundle-test"),
            new XAttribute("build","synthetic"),new XAttribute("changes",Controller.Hash(changes)),
            new XElement("file",new XAttribute("path","Data/test.dat"),new XAttribute("original",original),
                new XAttribute("modified",after),new XAttribute("patch","unused.delta"),new XAttribute("sha256",new string('0',64))))
            .Save(Path.Combine(root,"manifest.xml"));
        string loader=Path.Combine(root,"loader.bin"),order=Path.Combine(root,"order.bin"),patch=Path.Combine(root,"move.delta");
        File.WriteAllText(loader,"synthetic loader");File.WriteAllText(order,"test\n");CopyPatch(patch,false);
        var delta=Entry("mods/test/archive.dat",after,"delta",patch);
        delta.Add(new XAttribute("base","Data/test.dat"),new XAttribute("original",original));
        var spec=new XElement("modelBundle",new XAttribute("schema","1"),new XAttribute("executable",Controller.Hash(exe)),
            Entry("version.dll",Controller.Hash(loader),"copy",loader),
            Entry("mods/load_order.txt",Controller.Hash(order),"copy",order),delta);
        spec.SetAttributeValue("runtimeFeature","synthetic-runtime");
        spec.SetAttributeValue("runtimeVersion","0.22.3-test");
        string specFile=Path.Combine(root,"bundle.xml");spec.Save(specFile);
        var engine=new Controller(game,store);Call(engine,"PrepareBundle");
        string archive=Path.Combine(game,"mods","test","archive.dat");
        var profile=XElement.Load(Path.Combine(engine.State,"model-loader.xml"));
        Check((string)profile.Attribute("runtimeVersion")=="0.22.3-test" && (string)profile.Attribute("runtimeFeature")=="synthetic-runtime","Portable install must retain verified runtime version metadata");
        Check(Controller.Hash(archive)==after && Controller.Hash(baseFile)==original,"Fresh install must reconstruct bundle and leave retail data intact");
        Check(!File.Exists(Path.Combine(game,"version.dll")),"Preparation must leave proxy disabled");
        Call(engine,"SyncModelLoader",true);
        string real=Path.Combine(game,"version_real.dll"),system=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows),Environment.Is64BitOperatingSystem?"SysWOW64":"System32","version.dll");
        Check(Controller.Hash(real)==Controller.Hash(system),"Forwarded DLL must be the player's local x86 system DLL");
        Check(Controller.Hash(Path.Combine(game,"version.dll"))==Controller.Hash(loader),"Enable must restore exact proxy");
        Call(engine,"SyncModelLoader",false);
        Check(!File.Exists(real) && !File.Exists(Path.Combine(game,"version.dll")),"Restore must remove both proxy DLLs");
        File.WriteAllText(order,"test-next\n");spec.Element("file").Remove();
        spec.Add(Entry("version.dll",Controller.Hash(loader),"copy",loader));
        foreach(var e in spec.Elements("file")) if((string)e.Attribute("path")=="mods/load_order.txt") {
            e.SetAttributeValue("sha256",Controller.Hash(order));e.SetAttributeValue("payloadHash",Controller.Hash(order));
        }
        spec.Save(specFile);Call(engine,"PrepareBundle");Call(engine,"SyncModelLoader",true);
        Check(File.ReadAllText(Path.Combine(game,"mods","load_order.txt"))=="test-next\n","Verified registered resources must upgrade");
        File.WriteAllText(archive,"unknown");
        Reject(()=>Call(engine,"PrepareBundle"),"Unknown live resources must block overwrite");
        Check(File.ReadAllText(archive)=="unknown" && File.Exists(real),"Rejected preparation must leave live state untouched");
        File.Copy(expected,archive,true);File.AppendAllText(order,"tamper");
        Reject(()=>Call(engine,"PrepareBundle"),"Cached output must not bypass package integrity");
        File.WriteAllText(order,"test-next\n");
        File.Delete(Path.Combine(engine.State,"objects",after));CopyPatch(patch,true);
        delta.SetAttributeValue("payloadHash",Controller.Hash(patch));spec.Save(specFile);
        Reject(()=>Call(engine,"PrepareBundle"),"Out-of-range copies must fail before live changes");
        Check(Controller.Hash(archive)==after && File.Exists(real),"Bad copy patch must not change live resources or loader");
        CopyPatch(patch,false);delta.SetAttributeValue("payloadHash",Controller.Hash(patch));spec.Save(specFile);
        File.WriteAllText(Path.Combine(engine.State,"objects",after),"bad cache");
        Reject(()=>Call(engine,"PrepareBundle"),"Corrupt cached reconstruction must remain rejected");
    }
}
