using System;
using System.IO;
using System.Xml.Linq;
internal static class RuntimeLayerRegression {
    static void Check(bool value,string message){if(!value)throw new Exception(message);}
    static int Main(){
        try{Run();Console.WriteLine("PASS: runtime version detection, tampered feature refusal, disabled loader");return 0;}
        catch(Exception e){Console.WriteLine(e);return 1;}
    }
    static void Run(){
        string root=AppDomain.CurrentDomain.BaseDirectory,game=Path.Combine(root,"g"),store=Path.Combine(root,"s");
        Directory.CreateDirectory(Path.Combine(game,"Data"));
        File.WriteAllText(Path.Combine(game,"WarGame3.exe"),"synthetic executable");
        string data=Path.Combine(game,"Data/a.dat"),changes=Path.Combine(root,"changes.csv"),original=Path.Combine(root,"original");
        File.WriteAllText(data,"modified");File.WriteAllText(original,"original");File.WriteAllText(changes,"test");
        new XElement("release",new XAttribute("schema","1"),new XAttribute("version","test"),new XAttribute("build","test"),
            new XAttribute("changes",Controller.Hash(changes)),new XElement("file",new XAttribute("path","Data/a.dat"),
                new XAttribute("original",Controller.Hash(original)),new XAttribute("modified",Controller.Hash(data)),
                new XAttribute("patch","unused"),new XAttribute("sha256",new string('0',64))))
            .Save(Path.Combine(root,"manifest.xml"));
        var engine=new Controller(game,store);Directory.CreateDirectory(engine.State);
        string feature=Path.Combine(game,"feature.json"),loader=Path.Combine(game,"version.dll");
        File.WriteAllText(feature,"registered taxonomy");File.WriteAllText(loader,"synthetic loader");
        var profile=new XElement("modelLoader",new XAttribute("schema","1"),new XAttribute("game",game),new XAttribute("enabled","true"),
            new XAttribute("runtimeVersion","0.19.0-weapon-targets-dev"),
            new XElement("check",new XAttribute("path","feature.json"),new XAttribute("sha256",Controller.Hash(feature))),
            new XElement("file",new XAttribute("path","version.dll"),new XAttribute("sha256",Controller.Hash(loader))));
        string p=Path.Combine(engine.State,"model-loader.xml");profile.Save(p);
        Check(engine.RuntimeStatus()=="mod runtime=0.19.0-weapon-targets-dev","Must detect checked extension version");
        File.AppendAllText(feature,"tamper");bool rejected=false;
        try{engine.RuntimeStatus();}catch(InvalidDataException){rejected=true;}
        Check(rejected,"Tampered extension must not be reported active");
        File.Delete(loader);Check(engine.RuntimeStatus()=="mod runtime=none","Parked loader must not count as active runtime");
    }
}
