// Private fixture only. Never include ESAV inputs in source control or distribution.
using System;
using System.IO;
using System.Linq;
using System.Xml.Linq;
class RetailRegression {
    static void Assert(bool ok){if(!ok)throw new Exception("Reset regression failed");}
    static void Main(string[] args) {
        string root=Path.GetFullPath(args[0]);
        Assert(File.ReadAllText(Path.Combine(root,"fixture.txt"))=="isolated");
        var profile=Path.Combine(root,@"Steam\userdata\10\251060\remote\PROFILE.wargameprofile");
        var other=Path.Combine(root,@"Steam\userdata\20\251060\remote\PROFILE.wargameprofile");
        var game=Path.Combine(root,"Game");
        var saved=Path.Combine(root,"Saved");
        var data=File.ReadAllBytes(profile);
        var clean=RetailProfile.Reset(data);
        Assert(clean.SequenceEqual(File.ReadAllBytes(Path.Combine(root,"expected.esav"))));
        Assert(RetailProfile.Reset(clean).SequenceEqual(clean));
        RetailProfile.Reset(File.ReadAllBytes(other));
        var broken=(byte[])data.Clone();broken[300]^=1;
        try{RetailProfile.Reset(broken);throw new Exception("Damaged ESAV accepted");}catch(InvalidDataException){}
        string old=Controller.Hash(profile),unchanged=Controller.Hash(other);
        Console.WriteLine("PASS: exact match to in-game tested profile, second reset, corruption rejection");
        Func<string,Clean> run=name=>new Clean(game,Path.Combine(root,"Steam"),saved,Path.Combine(root,name),Console.WriteLine);
        string replay=Path.Combine(saved,"r.wargamerpl2"),save=Path.Combine(saved,"s.wargamesav2");
        string mods=Path.Combine(game,@"mods\custom\sample.txt");
        string slot=Path.Combine(game,@"RDMod-Profiles\10\profiles.xml");
        string pin=Path.Combine(game,@"RDMod-Profiles\20\profiles.xml");
        string dll=Path.Combine(game,"version.dll");
        string savedPin=Controller.Hash(pin);
        if(args.Length==2) {
            using(File.Open(save,FileMode.Open,FileAccess.Read,FileShare.Read)) {
                try{run("locked").Run("10");throw new Exception("Failed to stop");}
                catch(IOException e){Assert(e.Message.StartsWith("已撤销替换。"));}
            }
            Assert(File.Exists(mods) && File.Exists(dll) && File.Exists(replay) && File.Exists(save) && Controller.Hash(profile)==old);
            Console.WriteLine("PASS: locked save rolled back");
        }
        var job=run("ok");
        job.Run("10");
        Assert(Controller.Hash(other)==unchanged && Controller.Hash(pin)==savedPin);
        Assert(!File.Exists(replay) && !File.Exists(save) && File.Exists(Path.Combine(saved,"Option.ini")));
        Assert(!File.Exists(dll) && !File.Exists(mods) && File.Exists(Path.Combine(job.Quarantine,@"mods\custom\sample.txt")));
        Assert(File.ReadAllBytes(profile).SequenceEqual(clean));
        var slots=XElement.Load(slot);
        Assert((string)slots.Attribute("vanilla")==Controller.Hash(profile) && (string)slots.Attribute("active")=="vanilla");
        Assert(File.Exists(Path.Combine(job.Backup,"completed.txt")));
        foreach(var f in XElement.Load(Path.Combine(job.Backup,"files.xml")).Elements("file"))
            Assert(Controller.Hash(Path.Combine(job.Backup,(string)f.Attribute("backup")))==(string)f.Attribute("sha256"));
        Console.WriteLine("PASS: retail recovery, mod isolation, account selection, backup, saves and replay");
    }
}
