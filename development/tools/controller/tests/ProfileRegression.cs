using System;
using System.IO;
using System.Linq;
using System.Xml.Linq;

internal static class ProfileRegression {
    static byte[] Profile(byte mark) {
        return new byte[]{69,83,65,86,0,0,0,1,0,0,0,14,mark,0};
    }
    static void Check(bool ok) {
        if(!ok)throw new Exception("profile regression");
    }
    static void MustFail(Action action) {
        try {action();}
        catch(InvalidDataException) {return;}
        catch(IOException) {return;}
        throw new Exception("unexpected profile write");
    }
    static void CheckUpdate(string dir) {
        string root=Path.Combine(dir,"account"),live=Path.Combine(dir,"active.esav");
        string path=Path.Combine(root,"profiles.xml");
        Directory.CreateDirectory(dir);
        Controller.CheckUpdateProfile(live,root,"vanilla",false);
        Check(!Directory.Exists(root));
        File.WriteAllBytes(live,Profile(7));
        string hash=Controller.Hash(live);
        Controller.CheckUpdateProfile(live,root,"vanilla",false);
        Check(!Directory.Exists(root));
        Controller.CheckUpdateProfile(live,root,"vanilla",true);
        Check(!File.Exists(path) && Controller.Hash(live)==hash &&
              Controller.Hash(Path.Combine(root,"history","profiles",hash))==hash);
        Controller.SwitchProfile(live,root,"mod","vanilla",()=>"vanilla");
        Check(!File.Exists(live));
        File.WriteAllBytes(live,Profile(8));
        string ledger=Controller.Hash(path);
        Controller.CheckUpdateProfile(live,root,"vanilla",true);
        Check(Controller.Hash(path)==ledger && File.ReadAllBytes(live).SequenceEqual(Profile(8)));
        MustFail(()=>Controller.CheckUpdateProfile(live,root,"mod",false));
        File.WriteAllBytes(live,Profile(7));
        MustFail(()=>Controller.CheckUpdateProfile(live,root,"vanilla",true));
        Check(Controller.Hash(path)==ledger && Controller.Hash(live)==hash);
        File.WriteAllBytes(live,Profile(8));
        Controller.SwitchProfile(live,root,"vanilla","mod",()=>"mod");
        MustFail(()=>Controller.SwitchProfile(live,root,"mod","vanilla",
            delegate{throw new IOException("locked");},()=>true));
        Controller.CheckUpdateProfile(live,root,"mod",false);
        Check(Controller.Hash(live)==hash && XElement.Load(path).Attribute("pending")==null);
        Controller.SwitchProfile(live,root,"mod","vanilla",()=>"vanilla",()=>true);
        Check(File.ReadAllBytes(live).SequenceEqual(Profile(8)));
        var slots=XElement.Load(path);
        slots.SetAttributeValue("pending","mod");
        slots.Save(path);
        MustFail(()=>Controller.CheckUpdateProfile(live,root,"vanilla",true));
        Check(XElement.Load(path).Attribute("pending")!=null);
        slots.SetAttributeValue("pending",null);
        slots.Save(path);
        File.Delete(live);
        MustFail(()=>Controller.CheckUpdateProfile(live,root,"vanilla",false));
        File.WriteAllBytes(live,Profile(8));
        File.WriteAllBytes(Path.Combine(root,"objects",hash),Profile(9));
        MustFail(()=>Controller.CheckUpdateProfile(live,root,"vanilla",true));
        Check(File.ReadAllBytes(live).SequenceEqual(Profile(8)));
        string redacted=Controller.Redact(@"C:\Users\Fixture\UserData\123456\251060\ D:\Game\RDMod-Profiles\234567\");
        Check(!redacted.Contains("Fixture") && !redacted.Contains("123456") && !redacted.Contains("234567"));
    }
    static void Main() {
        string dir=Path.Combine(Path.GetTempPath(),"rd-profiles-"+Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(dir);
        try {
            CheckUpdate(Path.Combine(dir,"update"));
            string root=Path.Combine(dir,"store"),live=Path.Combine(dir,"PROFILE.wargameprofile");
            string path=Path.Combine(root,"profiles.xml");
            Action<string,string> change=(a,b)=>Controller.SwitchProfile(live,root,a,b,()=>b);
            File.WriteAllBytes(live,Profile(1));
            change("mod","mod");
            File.WriteAllBytes(live,Profile(2));
            change("mod","vanilla");
            Check(!File.Exists(live));
            change("vanilla","mod");
            Check(File.ReadAllBytes(live).SequenceEqual(Profile(2)));
            change("mod","vanilla");
            File.WriteAllBytes(live,Profile(3));
            change("vanilla","mod");
            Check(File.ReadAllBytes(live).SequenceEqual(Profile(2)));
            File.WriteAllBytes(live,Profile(4));
            MustFail(()=>Controller.SwitchProfile(live,root,"mod","vanilla",delegate{throw new IOException();}));
            Check(File.ReadAllBytes(live).SequenceEqual(Profile(4)));
            change("vanilla","vanilla"); // retry, game data already switched
            Check(File.ReadAllBytes(live).SequenceEqual(Profile(3)));
            var slots=XElement.Load(path);
            slots.SetAttributeValue("active","mod");
            slots.SetAttributeValue("pending","vanilla");
            slots.Save(path); // interruption after the atomic live replacement
            change("vanilla","mod");
            Check(File.ReadAllBytes(live).SequenceEqual(Profile(4)));
            MustFail(()=>Controller.SwitchProfile(live,root,"mod","vanilla",delegate {
                File.WriteAllBytes(live,Profile(5));return "vanilla";
            }));
            MustFail(()=>change("vanilla","mod"));
            Check(File.ReadAllBytes(live).SequenceEqual(Profile(5)));
            Check(Directory.GetFiles(Path.Combine(root,"objects")).Length==5);
            File.WriteAllBytes(live,Profile(4));
            change("mod","mod");
            File.WriteAllBytes(live,Profile(3)); // cloud replaced the current branch
            MustFail(()=>change("mod","vanilla"));
            File.WriteAllBytes(live,Profile(4).Take(13).ToArray());
            MustFail(()=>change("mod","vanilla"));
            File.WriteAllBytes(live,Profile(4));
            string hash=(string)XElement.Load(path).Attribute("vanilla");
            File.WriteAllBytes(Path.Combine(root,"objects",hash),Profile(6));
            MustFail(()=>change("mod","vanilla"));
            Check(File.ReadAllBytes(live).SequenceEqual(Profile(4)));
            Check(Directory.GetFiles(dir).Length==1);
            var legacy=Path.Combine(dir,"legacy");
            Controller.SwitchProfile(live,legacy,"vanilla","mod",()=>"mod");
            Controller.SwitchProfile(live,legacy,"mod","vanilla",()=>"vanilla");
            Check(!File.Exists(live));
            Controller.SwitchProfile(live,legacy,"vanilla","mod",()=>"mod");
            Check(File.ReadAllBytes(live).SequenceEqual(Profile(4)));
            var games=Path.Combine(dir,"games");
            Directory.CreateDirectory(games);
            File.WriteAllText(Path.Combine(games,"金门.wargamesav2"),"save");
            File.WriteAllText(Path.Combine(games,"Option.ini"),"settings");
            string replay=Path.Combine(games,"round.wargamerpl2"),history=Path.Combine(dir,"history");
            File.WriteAllText(replay,"original");
            Controller.ArchiveGames(games,history,"vanilla","vanilla");
            File.WriteAllText(replay,"new recording");
            Controller.ArchiveGames(games,history,"mod","test");
            Check(Directory.GetFiles(history,"*.xml").Length==2);
            Check(Directory.GetFiles(Path.Combine(history,"objects")).Length==3);
            Check(File.ReadAllText(replay)=="new recording");
            Console.WriteLine("Profile isolation, interruption and conflict tests passed.");
        } finally {Directory.Delete(dir,true);}
    }
}
