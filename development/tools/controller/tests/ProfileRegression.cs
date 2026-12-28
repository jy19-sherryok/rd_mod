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
    static void Main() {
        string dir=Path.Combine(Path.GetTempPath(),"rd-profiles-"+Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(dir);
        try {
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
