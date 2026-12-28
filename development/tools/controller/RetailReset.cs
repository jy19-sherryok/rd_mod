using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;
using System.Xml.Linq;

internal sealed class Clean {
    internal readonly string Game,Data,Saves,Backup,Quarantine,Store;
    readonly Action<string> progress;
    readonly Stack<Action> undo=new Stack<Action>();
    readonly Dictionary<string,string> hashes=new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase);
    readonly XElement inventory=new XElement("files");
    readonly string resources;
    internal Clean(string game,string steam,string saves,string backup,Action<string> report) {
        Game=Path.GetFullPath(game);
        Data=Path.Combine(steam,"userdata");
        Saves=saves;
        Store=Path.Combine(Game,"RDMod-Profiles");
        Backup=backup;
        resources=AppDomain.CurrentDomain.BaseDirectory;
        Quarantine=Path.Combine(Path.GetDirectoryName(Game),"RD-Quarantine-"+Path.GetFileName(backup));
        progress=report;
    }
    static void Require(bool ok,string why) {if(!ok)throw new IOException(why);}
    static void Safe(string path) {
        for(string p=Path.GetFullPath(path);p!=null;p=Path.GetDirectoryName(p)) {
            try {
                Require((File.GetAttributes(p)&FileAttributes.ReparsePoint)==0,"路径包含链接，已停止："+p);
            } catch(FileNotFoundException) {} catch(DirectoryNotFoundException) {}
        }
    }
    static string DirOf(string file) {
        string dir=Path.GetDirectoryName(file);Safe(dir);Directory.CreateDirectory(dir);return dir;
    }
    static IEnumerable<string> Walk(string folder) {
        Safe(folder);
        if(!Directory.Exists(folder))yield break;
        foreach(string p in Directory.EnumerateFileSystemEntries(folder)) {
            Safe(p);
            if(Directory.Exists(p)) {foreach(string f in Walk(p))yield return f;}
            else yield return p;
        }
    }
    internal IEnumerable<string> Accounts() {
        Safe(Data);Safe(Store);
        var roots=new[]{Data,Store}.Where(Directory.Exists);
        return roots.SelectMany(r=>Directory.GetDirectories(r)).Select(Path.GetFileName)
            .Where(n=>Regex.IsMatch(n,@"^[1-9][0-9]{0,11}$") &&
                (Directory.Exists(Remote(n)) || Directory.Exists(Path.Combine(Store,n))))
            .Distinct().OrderBy(n=>n).ToArray();
    }
    string Remote(string id) {return Path.Combine(Data,id,"251060","remote");}
    static bool Play(string file) {
        return Regex.IsMatch(file,@"\.(wargamerpl|wargamesav)\d*$",RegexOptions.IgnoreCase);
    }
    static void Idle() {
        if(Process.GetProcessesByName("WarGame3").Length!=0 || Process.GetProcessesByName("RDController").Length!=0)
            throw new IOException("请先退出游戏及所有版本的 Mod 控制器。");
    }
    void Save(string file,string relative) {
        Safe(file);
        string dest=Path.Combine(Backup,relative);
        DirOf(dest);
        using(var src=File.OpenRead(file))
        using(var dst=new FileStream(dest,FileMode.CreateNew,FileAccess.Write)) {
            src.CopyTo(dst);dst.Flush(true);
        }
        var hash=Controller.Hash(file);
        Require(Controller.Hash(dest)==hash,"备份校验失败："+relative);
        hashes.Add(file,hash);
        inventory.Add(new XElement("file",new XAttribute("from",file),new XAttribute("backup",relative),
            new XAttribute("sha256",hash),new XAttribute("utc",File.GetLastWriteTimeUtc(file))));
        if(hashes.Count%25==0)progress("正在备份并校验，已完成 "+hashes.Count+" 个文件");
    }
    void Unchanged(string file) {
        Safe(file);
        Require(File.Exists(file) && Controller.Hash(file)==hashes[file],"文件有变化，请等待同步完成后重试。");
    }
    void Isolate(string source,string to) {
        Safe(source);Safe(to);DirOf(to);
        if(Directory.Exists(source)) {
            Directory.Move(source,to);undo.Push(()=>Directory.Move(to,source));
        } else {
            File.Move(source,to);undo.Push(()=>File.Move(to,source));
        }
    }
    // Replace only after the entire backup and the candidate are verified.
    void Replace(string file,string prepared,string prior) {
        Safe(file);Safe(prepared);Safe(prior);DirOf(file);DirOf(prior);
        string expected=Controller.Hash(prepared);
        if(hashes.ContainsKey(file)) {
            Unchanged(file);
            File.Replace(prepared,file,prior);
            undo.Push(()=>File.Replace(prior,file,null));
            Require(Controller.Hash(prior)==hashes[file],"替换时源文件发生变化。");
        } else {
            File.Move(prepared,file);
            undo.Push(()=>File.Move(file,prepared));
        }
        Require(Controller.Hash(file)==expected,"替换后校验未通过。");
    }
    static string Read(XElement n,string k) {return n.Attribute(k).Value;}
    internal void Run(string user) {
        Idle();
        Require(Accounts().Contains(user),"请选择要重置的本地 Steam 档案。");
        string stamp=Path.GetFileName(Backup);
        var remote=Remote(user);
        var profile=Path.Combine(remote,"PROFILE.wargameprofile");
        var slot=Path.Combine(Store,user,"profiles.xml");
        var lost=Path.Combine(Path.GetDirectoryName(Saves),"RD-Saved-"+stamp);
        Safe(Backup);Safe(Quarantine);Safe(lost);Safe(profile);Safe(slot);
        Require(!Directory.Exists(Backup) && !Directory.Exists(Quarantine) && !Directory.Exists(lost),"备份目录已存在。");
        Directory.CreateDirectory(Backup);
        var history=new List<string>();
        var locals=new List<string>();
        progress("正在备份所有本机红龙档案、历史快照、存档和录像…");
        foreach(var id in Accounts()) {
            string path=Remote(id);
            foreach(string f in Walk(path)) {
                if(Play(f) || f.EndsWith(".wargameprofile",StringComparison.OrdinalIgnoreCase)) {
                    Save(f,Path.Combine("Steam",id,f.Substring(path.Length+1)));
                    if(user==id && Play(f))locals.Add(f);
                }
            }
        }
        foreach(var f in Walk(Store))Save(f,Path.Combine("Slots",f.Substring(Store.Length+1)));
        foreach(var f in Walk(Saves)) {
            if(Play(f) || f.EndsWith(".wargameprofile",StringComparison.OrdinalIgnoreCase)) {
                Save(f,Path.Combine("Saved",f.Substring(Saves.Length+1)));
                if(Play(f))history.Add(f);
            }
        }
        inventory.Add(new XAttribute("selected",user),new XAttribute("quarantine",Quarantine),
                      new XAttribute("shared",lost));
        inventory.Save(Path.Combine(Backup,"files.xml"));
        string source=profile;
        if(!File.Exists(profile) && File.Exists(slot)) {
            var slots=XElement.Load(slot);
            foreach(var key in new[]{"vanilla","mod"}) {
                string hash=(string)slots.Attribute(key);
                if(hash==null || !Regex.IsMatch(hash,"^[0-9a-f]{64}$") || hash==new string('0',64))continue;
                string candidate=Path.Combine(Store,user,"objects",hash);
                if(hashes.ContainsKey(candidate) && hashes[candidate]==hash){source=candidate;break;}
            }
        }
        Require(hashes.ContainsKey(source),"此账号没有可供保留登录设置的档案。未修改游戏。");
        Unchanged(source);
        Require(new FileInfo(source).Length<=64*1024*1024,"档案大小异常。");
        var clean=RetailProfile.Reset(File.ReadAllBytes(source));
        Require(RetailProfile.Reset(clean).SequenceEqual(clean),"档案复核失败。");
        string stage=Path.Combine(Data,user,"RD-Reset-"+stamp);
        Safe(stage);Require(!Directory.Exists(stage),"临时目录已存在。");
        Directory.CreateDirectory(stage);
        string prepared=Path.Combine(stage,"ready");
        File.WriteAllBytes(prepared,clean);
        string cleanHash=Controller.Hash(prepared);
        Require(File.ReadAllBytes(prepared).SequenceEqual(clean),"暂存档案写入失败。");
        progress("正在检查游戏版本、还原补丁与原版数据…");
        string catalog=Path.Combine(resources,"retail.xml");
        Require(Controller.Hash(catalog)==Catalog.Hash,"工具清单损坏，请重新解压。");
        var manifest=XElement.Load(catalog);
        string exe=Path.Combine(Game,"WarGame3.exe");
        Safe(exe);
        Require(Controller.Hash(exe)==Read(manifest,"executable"),"不支持此游戏版本，未修改游戏。");
        var originals=new Dictionary<string,string>();
        var preparedFiles=new Dictionary<string,string>();
        foreach(var group in manifest.Elements("original").GroupBy(x=>Read(x,"path"))) {
            string live=Path.Combine(Game,group.Key);
            Safe(live);
            string hash=Controller.Hash(live),retail=Read(group.First(),"original");
            originals[live]=retail;
            if(hash==retail)continue;
            XElement delta=group.FirstOrDefault(x=>Read(x,"modified")==hash);
            Require(delta!=null,"无法识别 "+group.Key+"。已备份，请先用 Steam 验证游戏文件完整性再重试。");
            string patch=Path.Combine(resources,Read(delta,"payload"));
            Require(Controller.Hash(patch)==Read(delta,"payloadHash"),"工具还原补丁校验失败。");
            string temp=Path.Combine(Quarantine,"stage",Path.GetFileName(live));
            DirOf(temp);Controller.ApplyPatch(live,patch,temp);
            Require(Controller.Hash(temp)==retail,"原版数据复核失败。");
            preparedFiles.Add(live,temp);hashes.Add(live,hash);
        }
        foreach(var check in manifest.Elements("base")) {
            var path=Path.Combine(Game,Read(check,"path"));
            if(originals.ContainsKey(path))continue;
            Safe(path);
            Require(File.Exists(path) && Controller.Hash(path)==Read(check,"sha256"),
                    "原版基础文件缺失或已更改，请先使用 Steam 验证游戏文件完整性。"+Read(check,"path"));
        }
        string obj=Path.Combine(Store,user,"objects",cleanHash);
        Safe(obj);
        if(File.Exists(obj))Require(Controller.Hash(obj)==cleanHash,"已存在的快照损坏。");
        string slotsNew=Path.Combine(Quarantine,"stage","slots.xml");DirOf(slotsNew);
        new XElement("profiles",new XAttribute("active","vanilla"),new XAttribute("vanilla",cleanHash),
                     new XAttribute("mod",new string('0',64))).Save(slotsNew);
        // Only the selected account loses its active slots. History stays available.
        Idle();Unchanged(source);
        string marker=Path.Combine(Backup,"in-progress.txt");
        File.WriteAllLines(marker,new[]{Game,Quarantine,lost,stage,profile});
        progress("备份校验通过。正在隔离加载器、Mod、存档与录像…");
        try {
            foreach(string name in new[]{"version.dll","version_real.dll","mods"}) {
                string file=Path.Combine(Game,name);
                Safe(file);
                if(File.Exists(file)||Directory.Exists(file))Isolate(file,Path.Combine(Quarantine,name));
            }
            foreach(var pair in preparedFiles)
                Replace(pair.Key,pair.Value,Path.Combine(Quarantine,"originals",Path.GetFileName(pair.Key)));
            foreach(var f in history) {Unchanged(f);Isolate(f,Path.Combine(lost,f.Substring(Saves.Length+1)));}
            foreach(var f in locals) {Unchanged(f);Isolate(f,Path.Combine(stage,"saved",f.Substring(remote.Length+1)));}
            Idle();
            if(!File.Exists(obj)) {
                DirOf(obj);File.Copy(prepared,obj);
                undo.Push(()=>File.Move(obj,Path.Combine(Quarantine,"cancelled-profile")));
            }
            Require(Controller.Hash(obj)==cleanHash,"档案快照不完整。");
            Replace(slot,slotsNew,Path.Combine(Quarantine,"prior-slots.xml"));
            Replace(profile,prepared,Path.Combine(stage,"prior"));
            foreach(var pair in originals)Require(Controller.Hash(pair.Key)==pair.Value,"原版数据校验失败。");
            Require(!Directory.Exists(Path.Combine(Game,"mods")) && !File.Exists(Path.Combine(Game,"version.dll"))
                && !Walk(Saves).Any(Play) && !Walk(remote).Any(Play)
                && Controller.Hash(profile)==cleanHash,"发现残留文件或同步冲突。");
            Idle();
            File.Move(marker,Path.Combine(Backup,"completed.txt"));
        } catch(Exception failure) {
            bool ok=true;
            while(undo.Count>0)try{undo.Pop()();}catch{ok=false;}
            throw new IOException((ok?"已撤销替换。":"回滚未完成，请勿启动游戏，查看备份目录。")+failure.Message);
        }
    }
}

internal sealed class ResetWindow : Form {
    readonly string game,steam;
    readonly ComboBox account=new ComboBox{DropDownStyle=ComboBoxStyle.DropDownList,Width=220};
    readonly Button run=new Button{Text="备份并重置…",AutoSize=true};
    readonly Label status=new Label{AutoSize=true,MaximumSize=new Size(570,0)};
    bool busy;
    ResetWindow(string app,string install) {
        game=install;steam=app;
        Text="红龙 · 强制恢复原版";Font=new Font("Microsoft YaHei UI",10);
        AutoSize=true;AutoSizeMode=AutoSizeMode.GrowAndShrink;
        StartPosition=FormStartPosition.CenterScreen;FormBorderStyle=FormBorderStyle.FixedDialog;MaximizeBox=false;
        var panel=new FlowLayoutPanel{FlowDirection=FlowDirection.TopDown,WrapContents=false,AutoSize=true,Padding=new Padding(20)};
        Controls.Add(panel);
        Action<string> label=t=>panel.Controls.Add(new Label{Text=t,AutoSize=true,MaximumSize=new Size(570,0),Margin=new Padding(3,6,3,6)});
        label("恢复 Steam 原版游戏文件，隔离整个 mods 目录和加载器");
        label(game);
        label("选择要重置的本地 Steam 账号编号。其他账号的档案只备份。");
        panel.Controls.Add(account);
        label("将清空所选账号的卡组、本地统计和战役进度，保留登录设置与选项。\r\n本 Windows 用户共享的存档和录像会全部移出游戏，其他账号也会受影响。");
        label("请退出游戏和控制器，等待云同步结束。备份可能含登录信息，请勿外传。");
        label("备份目录　"+Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"RD-Clean"));
        panel.Controls.Add(run);panel.Controls.Add(status);
        string[] ids=NewJob().Accounts().ToArray();
        account.Items.AddRange(ids);
        if(ids.Length==1)account.SelectedIndex=0;
        run.Enabled=ids.Length!=0;
        if(!run.Enabled)status.Text="未找到红龙档案。请检查 Steam 安装目录。";
        FormClosing+=(s,e)=>{if(busy)e.Cancel=true;};
        run.Click+=(s,e)=>BeginReset();
    }
    Clean NewJob() {
        var path=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"RD-Clean",
            DateTime.Now.ToString("yyyyMMdd-HHmmss")+"-"+Guid.NewGuid().ToString("N").Substring(0,6));
        return new Clean(game,steam,Controller.SavedGames(),path,t=>BeginInvoke((Action)(()=>status.Text=t)));
    }
    async void BeginReset() {
        if(busy || account.SelectedItem==null){status.Text="请先选择一个账号。";return;}
        string id=(string)account.SelectedItem;
        var job=NewJob();
        if(MessageBox.Show("确认重置账号 "+id+"，移出全部共享存档、录像和所有 Mod？\r\n"+
            "游戏不会自动载入旧卡组。请先确认没有其他玩家正在使用此安装。\r\n\r\n备份位置\r\n"+job.Backup,
            Text,MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)!=DialogResult.Yes)return;
        busy=true;account.Enabled=run.Enabled=false;
        try {
            await System.Threading.Tasks.Task.Run(()=>job.Run(id));
            status.Text="已恢复原版。请从 Steam 启动游戏。";
            MessageBox.Show(status.Text+"\r\n如提示云冲突，请保留清理后的本地档案。\r\n\r\n玩家备份\r\n"+
                job.Backup+"\r\n\r\nMod 隔离目录\r\n"+job.Quarantine,Text);
        } catch(Exception e) {
            status.Text="未完成。请查看提示后再启动游戏。";
            MessageBox.Show(e.Message+"\r\n备份位置\r\n"+job.Backup,Text,MessageBoxButtons.OK,MessageBoxIcon.Error);
            account.Enabled=run.Enabled=true;
        } finally {busy=false;}
    }
    [STAThread] static int Main() {
        try {
            bool idle,free;
            using(var gate=new Mutex(false,App.InstanceName,out idle))
            using(var updates=new Mutex(false,App.UpdatingName,out free)) {
                if(!idle || !free)throw new IOException("请先关闭控制器或等待更新完成。");
                Application.EnableVisualStyles();
                string steam=App.SteamHome();
                var games=App.SteamGames(steam).Select(Path.GetFullPath).Where(g=>File.Exists(Path.Combine(g,"WarGame3.exe"))
                    && File.Exists(Path.Combine(g,"..","..","appmanifest_251060.acf"))).Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
                if(games.Length!=1)throw new IOException("无法唯一确定已注册的 Steam 红龙目录。未修改游戏。");
                if(AppDomain.CurrentDomain.BaseDirectory.StartsWith(games[0]+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))
                    throw new IOException("请在游戏目录之外解压运行此工具。");
                Application.Run(new ResetWindow(steam,games[0]));
                return 0;
            }
        } catch(Exception e) {MessageBox.Show(e.Message,"强制恢复原版");return 1;}
    }
}
