using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Windows.Forms;
using System.Xml.Linq;
using Microsoft.Win32;

internal static class App {
    // Keep state beside the package, outside release/. AppData can be redirected
    // when launched by an automation sandbox, unlike a desktop double-click.
    internal static readonly string Home = Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"..","controller-data"));
    internal static readonly string DefaultState = Path.Combine(Home,"installs");
    internal static IEnumerable<string> LegacyHomes() {
        var roots=new List<string>();
        roots.Add(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"RDModController"));
        string profile=Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        if(!String.IsNullOrEmpty(profile)) roots.Add(Path.Combine(profile,"AppData","Local","RDModController"));
        return roots.Distinct(StringComparer.OrdinalIgnoreCase);
    }
    internal static string SwitchCurrent(string game, string store, bool enable) {
        // A release may have been rebuilt since the window was opened.
        return new Controller(game,store).Switch(enable);
    }
    internal static string SteamHome() {
        string steam = null;
        try {
            using (var key=Registry.CurrentUser.OpenSubKey(@"Software\Valve\Steam",false))
                if (key!=null) steam=key.GetValue("SteamPath") as string;
        } catch (System.Security.SecurityException) {} catch (UnauthorizedAccessException) {}
        return steam;
    }
    internal static IEnumerable<string> SteamGames(string steam) {
        if(String.IsNullOrEmpty(steam))yield break;
        var roots = new List<string> { steam };
        string libraries = Path.Combine(steam,"steamapps","libraryfolders.vdf");
        if (File.Exists(libraries)) foreach (Match m in Regex.Matches(File.ReadAllText(libraries),"\"path\"\\s+\"([^\"]+)\""))
            roots.Add(m.Groups[1].Value.Replace(@"\\",@"\"));
        foreach(string root in roots)yield return Path.Combine(root,"steamapps","common","Wargame Red Dragon");
    }
    internal static string Detect() {
        var candidates = new List<string>();
        string saved = Path.Combine(Home,"game.txt");
        if (File.Exists(saved)) candidates.Add(File.ReadAllText(saved).Trim());
        foreach(string oldHome in LegacyHomes()) {
            string oldSaved=Path.Combine(oldHome,"game.txt");
            if(File.Exists(oldSaved)) candidates.Add(File.ReadAllText(oldSaved).Trim());
        }
        candidates.Add(Environment.GetEnvironmentVariable("WGRD_GAME_DIR"));
        candidates.AddRange(SteamGames(SteamHome()));
        candidates.Add(@"D:\SteamLibrary\steamapps\common\Wargame Red Dragon");
        return candidates.FirstOrDefault(p=>!String.IsNullOrWhiteSpace(p) && File.Exists(Path.Combine(p,"WarGame3.exe")));
    }
    // Shared across extracted copies and versions in this Windows session.
    internal const string InstanceName=@"Local\RDModController.Main.v1";
    internal const string UpdatingName=@"Local\RDModController.Update.v1";
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr window);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr window);
    [DllImport("user32.dll")] static extern bool ShowWindowAsync(IntPtr window,int command);
    static bool ActivateExisting() {
        using(var self=Process.GetCurrentProcess()) {
            foreach(var other in Process.GetProcessesByName(self.ProcessName)) using(other) {
                try {
                    if(other.Id==self.Id || other.SessionId!=self.SessionId)continue;
                    var hwnd=other.MainWindowHandle;
                    if(hwnd==IntPtr.Zero || other.MainWindowTitle!="红龙 Mod 控制器")continue;
                    if(IsIconic(hwnd))ShowWindowAsync(hwnd,9);
                    SetForegroundWindow(hwnd);
                    return true;
                } catch(InvalidOperationException) {} catch(Win32Exception) {}
            }
        }
        return false;
    }
    static bool UpdateRestore(string action) {
        int pid;
        if((action!="--restore" && action!="--update-restore") ||
           !int.TryParse(Environment.GetEnvironmentVariable("RD_UPDATE_PID"),out pid))return false;
        using(var parent=Process.GetProcessById(pid))
        using(var current=Process.GetCurrentProcess())
            return parent.Id!=current.Id && parent.SessionId==current.SessionId &&
                String.Equals(parent.MainModule.FileName,current.MainModule.FileName,StringComparison.OrdinalIgnoreCase);
    }
    static readonly string[] Actions={"--status","--runtime-status","--enable","--restore","--prepare","--diagnose",
        "--update-check","--update-restore"};
    // WinExe children launched without a console can have an arbitrary OEM
    // code page. Write the updater protocol directly to the redirected pipes.
    static void UpdateLine(Stream stream,string text) {
        byte[] bytes=Encoding.UTF8.GetBytes(text+Environment.NewLine);
        stream.Write(bytes,0,bytes.Length);
        stream.Flush();
    }
    [STAThread]
    static int Main(string[] args) {
        bool cli=args.Any(a=>Actions.Contains(a));
        bool updating=args.Any(a=>a=="--update-check" || a=="--update-restore");
        System.Threading.Mutex instance=null;
        try {
            string game=null, store=DefaultState, action=null;
            for (int i=0;i<args.Length;i++) {
                if (args[i]=="--game" && i+1<args.Length) game=args[++i];
                else if (args[i]=="--state" && i+1<args.Length) store=Path.GetFullPath(args[++i]);
                else if (action==null && Actions.Contains(args[i])) action=args[i];
                else throw new ArgumentException("参数无效：" + args[i]);
            }
            if(action==null || action=="--enable" || action=="--prepare" || action=="--restore" || action=="--update-restore") {
                bool created, idle;
                instance=new System.Threading.Mutex(false,InstanceName,out created);
                using(var update=new System.Threading.Mutex(false,UpdatingName,out idle)) {
                    // Recognize already-open older windows that predate the mutex.
                    if(!cli && (ActivateExisting() || !created || !idle))return 0;
                    if(cli && (!created || !idle) && (idle || !UpdateRestore(action)))
                        throw new IOException("控制器正在运行或更新，请稍后再试。");
                }
            }
            game=game??Detect();
            if (cli) {
                if (game==null) throw new IOException("未找到游戏，请使用 --game 指定目录。");
                var engine=new Controller(game,store);
                if(updating) {
                    string mode=action=="--update-check"?engine.UpdateCheck():engine.UpdateRestore();
                    UpdateLine(Console.OpenStandardOutput(),mode);
                    return 0;
                }
                string result=action=="--diagnose"?engine.Diagnose():action=="--prepare"?engine.Prepare():action=="--runtime-status"?engine.RuntimeStatus():action=="--status"?engine.Status():engine.Switch(action=="--enable");
                Console.WriteLine(result); return 0;
            }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new PanelWindow(game,store)); return 0;
        } catch (Exception e) {
            if (updating) UpdateLine(Console.OpenStandardError(),Controller.Redact(e.Message));
            else if (cli) Console.Error.WriteLine(e.Message);
            else MessageBox.Show(e.Message,"红龙 Mod 控制器",MessageBoxButtons.OK,MessageBoxIcon.Error);
            return 1;
        } finally {
            if(instance!=null)instance.Dispose();
        }
    }
}

// Counters and clock are cumulative across HTTP ranges and ZIP volumes.
internal sealed class DownloadStats {
    readonly Queue<Tuple<long,long>> samples=new Queue<Tuple<long,long>>();
    internal long Total,Done;
    long elapsed;
    internal double Rate;
    internal int Percent {
        get {return Done==Total?100:Math.Min(99,(int)(100.0*Done/Total));}
    }
    internal static string Size(double bytes) {
        string[] units={"B","KiB","MiB","GiB","TiB"};
        int i=0;
        while(bytes>=1024 && i<units.Length-1){bytes/=1024;i++;}
        return bytes.ToString(i==0?"0":"0.##",System.Globalization.CultureInfo.InvariantCulture)+" "+units[i];
    }
    internal string Remaining {
        get {
            if(Done==Total)return "00:00";
            if(Rate<=0)return "估算中";
            long seconds=(long)Math.Ceiling((Total-Done)/Rate);
            return (seconds>=3600?(seconds/3600).ToString()+":":"")+
                (seconds/60%60).ToString("00")+":"+(seconds%60).ToString("00");
        }
    }
    internal bool Read(string line) {
        var fields=line.Split(' ');
        long done,total,ms;
        if(fields.Length!=4 || fields[0]!="RD_BYTES" || !long.TryParse(fields[1],out done) ||
           !long.TryParse(fields[2],out total) || !long.TryParse(fields[3],out ms) ||
           done<Done || total<done || ms<elapsed || (samples.Count!=0 && total!=Total))return false;
        Total=total;Done=done;elapsed=ms;
        // Smooth bursty reads over the last few seconds of active network time.
        while(samples.Count>1 && ms-samples.Peek().Item1>4000)samples.Dequeue();
        if(samples.Count>0) {
            var first=samples.Peek();
            if(ms>first.Item1)Rate=1000.0*(done-first.Item2)/(ms-first.Item1);
        }
        samples.Enqueue(Tuple.Create(ms,done));
        return true;
    }
}

internal sealed class PanelWindow : Form {
    readonly ProgressBar progress=new ProgressBar{Dock=DockStyle.Fill,Height=16,Maximum=1000,Style=ProgressBarStyle.Continuous};
    readonly Label amount=new Label{AutoSize=true,Margin=new Padding(0,0,12,0)};
    readonly Label speed=new Label{AutoSize=true,Margin=new Padding(0)};
    readonly Label eta=new Label{AutoSize=true,Margin=new Padding(12,0,0,0)};
    readonly TableLayoutPanel transfer=new TableLayoutPanel{AutoSize=true,Dock=DockStyle.Fill,
        ColumnCount=3,RowCount=2,Visible=false,Margin=new Padding(0,6,0,10)};
    readonly System.Windows.Forms.Timer idle=new System.Windows.Forms.Timer{Interval=3000};
    DownloadStats download;
    void UpdateLine(string line) {
        idle.Stop();
        if(!download.Read(line)) {
            status.Text=line;
            if(download.Done<download.Total) {
                if(line.StartsWith("正在下载",StringComparison.Ordinal)) {
                    speed.Text="当前网速  连接中";
                    idle.Start();
                } else speed.Text="当前网速  —";
            }
            return;
        }
        transfer.Visible=true;
        progress.Value=download.Percent==100?1000:Math.Min(999,(int)(1000.0*download.Done/download.Total));
        amount.Text=download.Percent+"%    "+DownloadStats.Size(download.Done)+" / "+DownloadStats.Size(download.Total);
        bool finished=download.Done==download.Total;
        speed.Text=finished?"下载完成":"当前网速  "+(download.Rate>0?DownloadStats.Size(download.Rate)+"/s":"—");
        eta.Text="预计剩余  "+download.Remaining;
        if(!finished && download.Done>0)idle.Start();
    }

    readonly string store;
    string game;
    readonly TextBox path = new TextBox { Dock=DockStyle.Fill, ReadOnly=true };
    readonly Label status = new Label { AutoSize=true, Margin=new Padding(0,16,0,12) };
    readonly Button toggle = new Button { AutoSize=true, MinimumSize=new Size(175,42) };
    readonly Button browse = new Button { Text="选择目录…", AutoSize=true };
    readonly Button details = new Button { Text="修改清单", AutoSize=true };
    readonly Button log = new Button { Text="切换记录", AutoSize=true };
    readonly Button repair = new Button { Text="修复原版备份", AutoSize=true };
    readonly Button diagnostics = new Button { Text="启动诊断", AutoSize=true };
    readonly Button update = new Button { Text="查找更新", AutoSize=true };
    readonly TextBox statePath = new TextBox { Dock=DockStyle.Fill, ReadOnly=true };
    readonly Label backupStatus = new Label { AutoSize=true, Margin=new Padding(0,6,0,8) };
    Controller engine;
    string mode;
    bool switching;
    internal PanelWindow(string root,string state) {
        game=root; store=state; Text="红龙 Mod 控制器"; Font=new Font("Microsoft YaHei UI",10);
        StartPosition=FormStartPosition.CenterScreen; AutoSize=true; AutoSizeMode=AutoSizeMode.GrowAndShrink;
        MaximizeBox=false; FormBorderStyle=FormBorderStyle.FixedDialog;
        var layout=new TableLayoutPanel { AutoSize=true,Dock=DockStyle.Fill,Padding=new Padding(18),ColumnCount=2 };
        layout.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,460)); layout.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        var title=new Label { Text="游戏安装目录", AutoSize=true, Margin=new Padding(0,0,0,6) };
        layout.Controls.Add(title,0,0); layout.Controls.Add(path,0,1); layout.Controls.Add(browse,1,1);
        layout.Controls.Add(status,0,2); layout.SetColumnSpan(status,2);
        var actions=new FlowLayoutPanel {AutoSize=true,Dock=DockStyle.Fill,WrapContents=false};
        actions.Controls.AddRange(new Control[]{toggle,repair,details,log,diagnostics}); layout.Controls.Add(actions,0,3);
        layout.SetColumnSpan(actions,2); Controls.Add(layout);
        var backupTitle=new Label {Text="备份与状态目录（双击和后台共用）",AutoSize=true,Margin=new Padding(0,14,0,6)};
        layout.Controls.Add(backupTitle,0,4); layout.SetColumnSpan(backupTitle,2);
        layout.Controls.Add(statePath,0,5); layout.SetColumnSpan(statePath,2);
        layout.Controls.Add(backupStatus,0,6); layout.SetColumnSpan(backupStatus,2);
        transfer.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,42));
        transfer.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,33));
        transfer.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,25));
        transfer.Controls.Add(amount,0,0);transfer.Controls.Add(speed,1,0);transfer.Controls.Add(eta,2,0);
        progress.Margin=new Padding(0,7,0,0);
        transfer.Controls.Add(progress,0,1);transfer.SetColumnSpan(progress,3);
        layout.Controls.Add(transfer,0,7);layout.SetColumnSpan(transfer,2);
        layout.Controls.Add(update,1,8);
        idle.Tick+=(s,e)=>{idle.Stop();speed.Text="当前网速  0 B/s";eta.Text="预计剩余  等待数据";};
        Disposed+=(s,e)=>idle.Dispose();
        update.Click+=(s,e)=>CheckUpdate();
        details.Click+=(s,e)=>Open(Path.Combine(Controller.Release,"changes.csv"));
        log.Click+=(s,e)=>Open(engine.State);
        repair.Click+=(s,e)=> {
            try { Enabled=false; UseWaitCursor=true; new Controller(game,store).Prepare(); }
            catch(Exception error) { MessageBox.Show(error.Message,Text,MessageBoxButtons.OK,MessageBoxIcon.Error); }
            finally { Enabled=true; UseWaitCursor=false; RefreshState(); }
        };
        diagnostics.Click+=(s,e)=> {
            try {
                Directory.CreateDirectory(App.Home);
                string report=Path.Combine(App.Home,"startup-diagnostics.xml");
                File.WriteAllText(report,new Controller(game,store).Diagnose(),Encoding.UTF8);
                Open(report);
            } catch(Exception error) { MessageBox.Show(error.Message,Text); }
        };
        browse.Click+=(s,e)=> {
            using (var dlg=new FolderBrowserDialog {Description="选择包含 WarGame3.exe 的目录",SelectedPath=game??"",ShowNewFolderButton=false}) {
                if (dlg.ShowDialog()!=DialogResult.OK) return;
                game=dlg.SelectedPath; RefreshState();
                if(engine!=null) { Directory.CreateDirectory(App.Home); File.WriteAllText(Path.Combine(App.Home,"game.txt"),game); }
            }
        };
        toggle.Click+=(s,e)=>SwitchTo(mode=="vanilla");
        Shown+=(s,e)=>RefreshState();
        FormClosing+=(s,e)=> {if(switching)e.Cancel=true;};
    }
    void CheckUpdate() {
        if(switching || engine==null)return;
        switching=true;
        toggle.Enabled=browse.Enabled=repair.Enabled=details.Enabled=diagnostics.Enabled=log.Enabled=update.Enabled=false;
        download=new DownloadStats();
        status.Text="正在查询 GitHub 上的最新整合包…";
        var worker=new BackgroundWorker();
        worker.DoWork+=(s,e)=> {
            string root=Path.GetFullPath(Path.Combine(Controller.Release,".."));
            var info=new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,@"WindowsPowerShell\v1.0\powershell.exe"),
                "-NoProfile -NonInteractive -STA -ExecutionPolicy Bypass -File \""+Path.Combine(root,"Update-RD.ps1")+"\"") {
                WorkingDirectory=root,UseShellExecute=false,RedirectStandardOutput=true,
                RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8,
                StandardErrorEncoding=Encoding.UTF8,CreateNoWindow=true
            };
            info.EnvironmentVariables["RD_UPDATE_PID"]=Process.GetCurrentProcess().Id.ToString();
            info.EnvironmentVariables["RD_UPDATE_GAME"]=game;
            info.EnvironmentVariables["RD_UPDATE_STATE"]=Path.GetFullPath(store);
            using(var proc=Process.Start(info)) {
                var errors=new StringBuilder();
                proc.ErrorDataReceived+=(sender,args)=> {if(args.Data!=null)errors.AppendLine(args.Data);};
                proc.BeginErrorReadLine();
                string line;
                while((line=proc.StandardOutput.ReadLine())!=null) {
                    if(line=="RD_READY") {e.Result=true;return;}
                    string message=line;
                    BeginInvoke((Action)(()=>UpdateLine(message)));
                }
                proc.WaitForExit();
                if(proc.ExitCode!=0) {
                    string detail=Controller.Redact(errors.ToString().Trim());
                    throw new IOException(detail.Length!=0 ? detail :
                        "更新脚本提前退出（退出码 "+proc.ExitCode+"），未返回错误详情。请检查 controller-data 下的更新记录。");
                }
            }
        };
        worker.RunWorkerCompleted+=(s,e)=> {
            switching=false;worker.Dispose();
            idle.Stop();transfer.Visible=false;
            browse.Enabled=details.Enabled=true;
            if(e.Error==null && e.Result is bool) {Close();return;}
            Enabled=true;UseWaitCursor=false;RefreshState();
            if(e.Error!=null)MessageBox.Show(e.Error.Message,Text);
        };
        worker.RunWorkerAsync();
    }
    void SwitchTo(bool enable) {
        if(switching)return;
        switching=true;Enabled=false;UseWaitCursor=true;
        status.Text=enable?"正在校验并安装 Mod；首次安装资源需要一些时间，请等待完成。":"正在恢复原版，请等待完成。";
        var worker=new BackgroundWorker();
        worker.DoWork+=(s,e)=>App.SwitchCurrent(game,store,enable);
        worker.RunWorkerCompleted+=(s,e)=> {
            switching=false;Enabled=true;UseWaitCursor=false;RefreshState();
            if(e.Error!=null)MessageBox.Show(e.Error.Message,Text,MessageBoxButtons.OK,MessageBoxIcon.Error);
            worker.Dispose();
        };
        worker.RunWorkerAsync();
    }
    void Open(string item) {
        try { Process.Start(new ProcessStartInfo(item){UseShellExecute=true}); }
        catch (Exception e) { MessageBox.Show(e.Message,Text); }
    }
    void RefreshState() {
        path.Text=game??""; toggle.Enabled=false; log.Enabled=false; repair.Enabled=false; diagnostics.Enabled=false; update.Enabled=false; engine=null;
        if(game==null) { status.Text="请选择游戏安装目录。"; toggle.Text="启用 Mod"; return; }
        try {
            engine=new Controller(game,store); mode=engine.Status();
            update.Enabled=mode!="unknown" && File.Exists(Path.Combine(Controller.Release,"..","Update-RD.ps1"));
            statePath.Text=engine.State; backupStatus.Text=engine.BackupStatus();
            repair.Enabled=mode!="unknown"; diagnostics.Enabled=true;
            status.Text="当前状态　" + Controller.Label(mode) + "       发布版本　" + engine.Version;
            if(!String.IsNullOrEmpty(engine.RuntimeVersion))status.Text+="\r\n运行扩展　"+engine.RuntimeVersion;
            toggle.Text=mode=="vanilla"?"启用 Mod":mode=="mod"?"恢复原版":mode=="previous"?"自动卸载旧版":mode=="unknown"?"无法切换":"修复并恢复原版";
            if(mode=="previous")status.Text+="\r\n卸载后将返回原版。请再点击“启用 Mod”安装本版。";
            toggle.Enabled=mode!="unknown"; log.Enabled=Directory.Exists(engine.State);
        } catch(Exception e) { engine=null; status.Text=e.Message; }
    }
}

internal sealed class Target {
    public string Relative, File, Vanilla, Mod, Patch, PatchHash;
}

internal sealed class Controller {
    internal static readonly string Release = AppDomain.CurrentDomain.BaseDirectory;
    internal readonly string Game, State, Version;
    internal string RuntimeVersion { get; private set; }
    readonly string id, manifest, changesHash, build;
    Dictionary<string,HashSet<string>> historical;
    readonly List<Target> targets = new List<Target>();
    readonly string originalRoot;
    readonly XElement recovery;
    string Journal { get { return Path.Combine(State, "pending.xml"); } }
    internal bool Pending { get { return File.Exists(Journal); } }

    [DllImport("msdelta.dll", CharSet=CharSet.Unicode, ExactSpelling=true, SetLastError=true)]
    static extern bool ApplyDeltaW(long flags, string source, string patch, string output);

    internal static string Hash(string path) {
        using (var input = File.OpenRead(path))
        using (var sha = SHA256.Create()) return Hex(sha.ComputeHash(input));
    }
    static string Hex(byte[] bytes) { return BitConverter.ToString(bytes).Replace("-", "").ToLowerInvariant(); }
    static string Attr(XElement el, string key) {
        var val = (string)el.Attribute(key);
        if (String.IsNullOrWhiteSpace(val)) throw new InvalidDataException("清单缺少 " + key);
        return val;
    }
    static string Digest(XElement el, string key) {
        string value = Attr(el, key);
        if (!Regex.IsMatch(value, "^[0-9a-f]{64}$")) throw new InvalidDataException("无效的 SHA-256");
        return value;
    }
    static string Child(string root, string rel) {
        if (Path.IsPathRooted(rel) || rel.Contains(":") || rel.Split('/', '\\').Any(p => p == ".." || p == "." || p == ""))
            throw new InvalidDataException("无效的相对路径 " + rel);
        return Path.Combine(root, rel.Replace('/', '\\'));
    }
    internal Controller(string game, string stateBase, string originalRoot=null) {
        Game = Path.GetFullPath(game).TrimEnd('\\', '/');
        this.originalRoot=originalRoot;
        if (!System.IO.File.Exists(Path.Combine(Game, "WarGame3.exe")))
            throw new DirectoryNotFoundException("请选择包含 WarGame3.exe 的游戏目录。");
        using (var sha = SHA256.Create())
            State = Path.Combine(stateBase, Hex(sha.ComputeHash(Encoding.UTF8.GetBytes(Game.ToUpperInvariant()))).Substring(0, 24));
        manifest = Path.Combine(Release, "manifest.xml");
        id = Hash(manifest);
        XElement doc = XElement.Load(manifest);
        if (doc.Name != "release" || Attr(doc, "schema") != "1") throw new InvalidDataException("不支持的发布清单。");
        Version = Attr(doc, "version");
        build = Attr(doc, "build");
        changesHash = Digest(doc, "changes");
        foreach (XElement item in doc.Elements("file")) {
            string rel = Attr(item, "path");
            var t = new Target {Relative=rel, File=Child(Game, rel), Vanilla=Digest(item,"original"),
                Mod=Digest(item,"modified"), Patch=Child(Release,Attr(item,"patch")), PatchHash=Digest(item,"sha256")};
            if (!rel.StartsWith("Data/", StringComparison.OrdinalIgnoreCase) || t.Mod == t.Vanilla ||
                targets.Any(x => x.File.Equals(t.File, StringComparison.OrdinalIgnoreCase)))
                throw new InvalidDataException("无效或重复的目标 " + rel);
            targets.Add(t);
        }
        if (targets.Count == 0) throw new InvalidDataException("清单未包含文件。");
        if (doc.Attribute("recovery")!=null) {
            string path=Path.Combine(Release,"recovery.xml"); Verify(path,Digest(doc,"recovery"));
            recovery=XElement.Load(path);
            if(recovery.Name!="recovery" || Attr(recovery,"schema")!="1" || Attr(recovery,"build")!=build)
                throw new InvalidDataException("不支持的旧包恢复清单。");
            foreach(XElement e in recovery.Elements("original")) {
                string rel=Attr(e,"path"); Child(Game,rel); Digest(e,"modified"); Digest(e,"original");
                if(!targets.Any(t=>t.Relative==rel && t.Vanilla==Digest(e,"original")))
                    throw new InvalidDataException("恢复清单包含未知原版目标。");
                Child(Release,Attr(e,"payload")); Digest(e,"payloadHash");
            }
            foreach(XElement e in recovery.Elements("file")) {
                string rel=Attr(e,"path"); Child(Game,rel); Digest(e,"sha256");
                if(rel!="version.dll" && !rel.StartsWith("mods/",StringComparison.OrdinalIgnoreCase))
                    throw new InvalidDataException("恢复清单包含无效资源目标。");
            }
        }
    }
    string[] Scan() { return targets.Select(t => File.Exists(t.File) ? Hash(t.File) : "missing").ToArray(); }
    IEnumerable<string> StateDirectories() {
        return new[]{State}.Concat(App.LegacyHomes().Select(h=>Path.Combine(h,"installs",Path.GetFileName(State)))).Distinct(StringComparer.OrdinalIgnoreCase);
    }
    bool Known(Target target, string hash) {
        if (hash==target.Vanilla || hash==target.Mod) return true;
        if(recovery!=null && recovery.Elements("original").Any(e=>Attr(e,"path")==target.Relative && Digest(e,"modified")==hash)) return true;
        if (historical==null) {
            historical=new Dictionary<string,HashSet<string>>(StringComparer.OrdinalIgnoreCase);
            foreach(string oldState in StateDirectories()) {
              string releases=Path.Combine(oldState,"releases");
              if (Directory.Exists(releases)) foreach (string dir in Directory.GetDirectories(releases)) {
                string key=Path.GetFileName(dir), file=Path.Combine(dir,"manifest.xml");
                try {
                    if (!Regex.IsMatch(key,"^[0-9a-f]{64}$") || !File.Exists(file) || Hash(file)!=key) continue;
                    XElement doc=XElement.Load(file);
                    if (doc.Name!="release" || Attr(doc,"schema")!="1" || Attr(doc,"build")!=build ||
                        Hash(Path.Combine(dir,"changes.csv"))!=Digest(doc,"changes")) continue;
                    foreach (XElement item in doc.Elements("file")) {
                        string path=Attr(item,"path"), vanilla=Digest(item,"original"), mod=Digest(item,"modified");
                        Target t=targets.FirstOrDefault(x=>x.Relative.Equals(path,StringComparison.OrdinalIgnoreCase) && x.Vanilla==vanilla);
                        if(t==null) continue;
                        if(!historical.ContainsKey(t.Relative)) historical[t.Relative]=new HashSet<string>();
                        historical[t.Relative].Add(mod);
                    }
                } catch(IOException) {} catch(System.Xml.XmlException) {} catch(UnauthorizedAccessException) {}
              }
            }
        }
        return historical.ContainsKey(target.Relative) && historical[target.Relative].Contains(hash);
    }
    string Mode(string[] hashes) {
        if (targets.Where((t,i) => !Known(t,hashes[i])).Any()) return "unknown";
        if (targets.Where((t,i) => hashes[i] != t.Vanilla).Count() == 0) return "vanilla";
        if (targets.Where((t,i) => hashes[i] != t.Mod).Count() == 0) return "mod";
        if (targets.Where((t,i) => hashes[i] == t.Vanilla).Count() == 0) return "previous";
        return "mixed";
    }
    internal string Status() {
        RuntimeVersion=null;
        if(Pending)return "pending";
        string mode=Mode(Scan());
        if(recovery!=null && (mode=="mixed" || mode=="previous"))return "previous";
        // Older controllers could restore the three retail archives while leaving
        // the loader or disabled assets behind. Check these before offering Enable.
        if(mode=="vanilla" && recovery!=null && (File.Exists(Path.Combine(Game,"version_real.dll")) ||
            recovery.Elements("file").Any(e=>File.Exists(Child(Game,Attr(e,"path"))))))return "previous";
        string runtimeProfile=Path.Combine(State,"model-loader.xml");
        if(mode!="vanilla" && mode!="unknown" && File.Exists(runtimeProfile) && File.Exists(Path.Combine(Game,"version.dll"))) {
            XElement runtime;
            using(var input=new StreamReader(runtimeProfile,Encoding.UTF8,true))runtime=XElement.Load(input);
            var version=runtime.Attribute("runtimeVersion");
            if(version!=null && (string)runtime.Attribute("enabled")=="true") {
                if(runtime.Name!="modelLoader" || (string)runtime.Attribute("schema")!="1" ||
                   !Path.GetFullPath(Attr(runtime,"game")).TrimEnd('\\','/').Equals(Game,StringComparison.OrdinalIgnoreCase))
                    throw new InvalidDataException("运行扩展登记与游戏目录不匹配。");
                foreach(XElement item in runtime.Elements("check").Concat(runtime.Elements("file")))
                    Verify(Child(Game,Attr(item,"path")),Digest(item,"sha256"));
                RuntimeVersion=version.Value;
            }
        }
        if(mode=="mod" && recovery!=null) {
            string bundle=Path.Combine(Release,"bundle.xml");
            if(!File.Exists(Path.Combine(State,"model-loader.xml")) ||
                targets.Any(t=>!File.Exists(Cache(t.Vanilla)) || Hash(Cache(t.Vanilla))!=t.Vanilla) ||
                XElement.Load(bundle).Elements("file").Any(e=>!File.Exists(Child(Game,Attr(e,"path"))) || Hash(Child(Game,Attr(e,"path")))!=Digest(e,"sha256")))
                return "previous";
        }
        return mode;
    }
    internal string RuntimeStatus() {
        string mode=Status();
        return mode+" runtime="+(String.IsNullOrEmpty(RuntimeVersion)?"none":RuntimeVersion);
    }
    internal static string Label(string mode) {
        switch (mode) {
            case "vanilla": return "原版"; case "mod": return "Mod 已启用";
            case "previous": return "检测到旧版 Mod 或残留文件";
            case "pending": return "上次切换中断"; case "mixed": return "部分文件已切换";
            default: return "文件版本不匹配";
        }
    }
    static void Verify(string path, string expected) {
        string actual = File.Exists(path) ? Hash(path) : "missing";
        if (actual != expected) throw new InvalidDataException("文件校验失败：" + path +
            "\r\n预期 SHA-256：" + expected + "\r\n实际 SHA-256：" + actual);
    }
    static void DurableCopy(string from, string to) {
        using (var src = File.OpenRead(from))
        using (var dst = new FileStream(to, FileMode.CreateNew, FileAccess.Write, FileShare.None)) {
            src.CopyTo(dst); dst.Flush(true);
        }
    }
    // Publish only fully written, verified copies into the persistent store.
    static void SaveCopy(string src, string dst, string hash) {
        if (!File.Exists(dst)) {
            Directory.CreateDirectory(Path.GetDirectoryName(dst));
            string tmp = dst + "." + Guid.NewGuid().ToString("N");
            try { DurableCopy(src,tmp); Verify(tmp,hash); File.Move(tmp,dst); }
            finally { if (File.Exists(tmp)) File.Delete(tmp); }
        }
        Verify(dst,hash);
    }
    string Cache(string hash) { return Path.Combine(State, "objects", hash); }
    IEnumerable<string> OriginalCandidates(Target t) {
        if(!String.IsNullOrEmpty(originalRoot)) yield return Child(Path.GetFullPath(originalRoot),t.Relative);
        yield return Child(Path.GetFullPath(Path.Combine(Release,"..","development","build","source-game")),t.Relative);
        foreach(string oldState in StateDirectories()) yield return Path.Combine(oldState,"objects",t.Vanilla);
    }
    void EnsureOriginal(Target t, string current) {
        string cached=Cache(t.Vanilla);
        if(File.Exists(cached)) { Verify(cached,t.Vanilla); return; }
        if(current==t.Vanilla) { SaveCopy(t.File,cached,t.Vanilla); return; }
        foreach(string source in OriginalCandidates(t).Distinct(StringComparer.OrdinalIgnoreCase)) {
            try {
                if(!File.Exists(source) || Hash(source)!=t.Vanilla) continue;
            } catch(UnauthorizedAccessException) { continue; }
              catch(IOException) { continue; }
            SaveCopy(source,cached,t.Vanilla);
            Log(Guid.NewGuid().ToString("N"),"import-original",t.Relative,"missing",t.Vanilla,source);
            return;
        }
        XElement reverse=recovery==null?null:recovery.Elements("original").FirstOrDefault(e=>Attr(e,"path")==t.Relative && Digest(e,"modified")==current);
        if(reverse!=null) {
            string patch=Child(Release,Attr(reverse,"payload")); Verify(patch,Digest(reverse,"payloadHash"));
            Directory.CreateDirectory(Path.GetDirectoryName(cached));
            string tmp=cached+"."+Guid.NewGuid().ToString("N");
            try {
                Verify(t.File,current); ApplyPatch(t.File,patch,tmp); Verify(tmp,t.Vanilla);
                SaveCopy(tmp,cached,t.Vanilla);
            } finally {if(File.Exists(tmp))File.Delete(tmp);}
            Log(Guid.NewGuid().ToString("N"),"reconstruct-original",t.Relative,current,t.Vanilla);
            return;
        }
        throw new InvalidDataException("缺少经验证的原版备份："+t.Relative+"\r\n所需 SHA-256："+t.Vanilla+
            "\r\n备份目录："+State+"\r\n已检查开发原版源与旧版备份；不会用当前 Mod 文件冒充原版。");
    }
    internal string BackupStatus() {
        int missing=0, corrupt=0;
        foreach(Target t in targets) {
            string file=Cache(t.Vanilla);
            if(!File.Exists(file)) missing++;
            else if(Hash(file)!=t.Vanilla) corrupt++;
        }
        return corrupt>0?"原版备份损坏："+corrupt+" 项（已阻止使用）":missing>0?"待修复原版备份："+missing+" 项；切换前会尝试从已验证来源恢复。":"原版备份已就绪："+targets.Count+" 项，SHA-256 已核对。";
    }
    internal static string Redact(string message) {
        string profile=Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        if(!String.IsNullOrWhiteSpace(profile))
            message=Regex.Replace(message,Regex.Escape(profile)+@"(?=[\\/]|$)","%USERPROFILE%",RegexOptions.IgnoreCase);
        message=Regex.Replace(message,@"(?i)([\\/]Users[\\/])[^\\/\r\n]+","$1[user]");
        return Regex.Replace(message,@"(?i)((?:userdata|RDMod-Profiles)[\\/])\d+","$1[account]");
    }
    internal string Diagnose() {
        var report=new XElement("controllerDiagnostics",new XAttribute("utc",DateTime.UtcNow.ToString("o")),
            new XElement("version",Version),
            new XElement("executable",System.Reflection.Assembly.GetExecutingAssembly().Location),
            new XElement("executableSha256",Hash(System.Reflection.Assembly.GetExecutingAssembly().Location)),
            new XElement("workingDirectory",Environment.CurrentDirectory),
            new XElement("localApplicationData",Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData)),
            new XElement("environmentLocalAppData",Environment.GetEnvironmentVariable("LOCALAPPDATA")??""),
            new XElement("defaultState",App.DefaultState),new XElement("effectiveState",State),new XElement("game",Game),
            new XElement("manifest",manifest),new XElement("status",Status()),new XElement("backups",BackupStatus()));
        foreach(var item in report.Elements())item.Value=Redact(item.Value);
        return report.ToString();
    }
    internal string Prepare() {
        if(Hash(manifest)!=id) throw new InvalidDataException("发布清单已经更新，请重试。");
        Directory.CreateDirectory(State);
        using(var gate=new FileStream(Path.Combine(State,"controller.lock"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None)) {
            string[] current=Scan();
            if(Mode(current)=="unknown") throw new InvalidDataException("存在未知游戏文件，未修复备份，也未修改游戏。");
            for(int i=0;i<targets.Count;i++) EnsureTarget(targets[i],current[i],false);
            string record=Path.Combine(State,"releases",id);
            SaveCopy(manifest,Path.Combine(record,"manifest.xml"),id);
            SaveCopy(Path.Combine(Release,"changes.csv"),Path.Combine(record,"changes.csv"),changesHash);
        }
        return BackupStatus();
    }
    internal static void ApplyPatch(string source, string patch, string target) {
        using (var input = File.OpenRead(patch))
        using (var reader = new BinaryReader(input)) {
            string magic=Encoding.ASCII.GetString(reader.ReadBytes(8));
            if(magic=="RDCOPY2\0") {
                long copyLength=reader.ReadInt64();uint copyCount=reader.ReadUInt32();
                if(copyLength<0)throw new InvalidDataException("复制补丁长度无效");
                byte[] buffer=new byte[1024*1024];
                using(var original=File.OpenRead(source))
                using(var output=new FileStream(target,FileMode.CreateNew,FileAccess.Write,FileShare.None)) {
                    for(uint i=0;i<copyCount;i++) {
                        byte kind=reader.ReadByte();long offset=kind==0?reader.ReadInt64():0;uint size=reader.ReadUInt32();
                        if(kind>1 || size>copyLength-output.Position || (kind==0 && (offset<0 || offset>original.Length || size>original.Length-offset)))
                            throw new InvalidDataException("复制补丁区间无效");
                        if(kind==0)original.Position=offset;
                        uint remaining=size;
                        while(remaining>0) {
                            int requested=(int)Math.Min((uint)buffer.Length,remaining);
                            int got=(kind==0?original:input).Read(buffer,0,requested);
                            if(got==0)throw new EndOfStreamException();
                            output.Write(buffer,0,got);remaining-=(uint)got;
                        }
                    }
                    if(output.Position!=copyLength || input.Position!=input.Length)throw new InvalidDataException("复制补丁长度或尾部无效");
                    output.Flush(true);
                }
                return;
            }
            if (magic != "RDSPLT1\0") {
                if (!ApplyDeltaW(0,source,patch,target)) throw new Win32Exception(Marshal.GetLastWin32Error());
                return;
            }
            long length = reader.ReadInt64();
            uint count = reader.ReadUInt32();
            if (length < 0) throw new InvalidDataException("补丁长度无效");
            DurableCopy(source,target);
            using (var output = new FileStream(target,FileMode.Open,FileAccess.Write,FileShare.None)) {
                output.SetLength(length);
                long previousEnd = 0;
                for (uint i=0;i<count;i++) {
                    long offset = reader.ReadInt64();
                    uint size = reader.ReadUInt32();
                    if (offset < previousEnd || offset > length || size > length-offset || size > Int32.MaxValue)
                        throw new InvalidDataException("补丁区间无效");
                    byte[] bytes = reader.ReadBytes((int)size);
                    if (bytes.Length != size) throw new EndOfStreamException();
                    output.Position=offset; output.Write(bytes,0,bytes.Length);
                    previousEnd=offset+size;
                }
                if (input.Position != input.Length) throw new InvalidDataException("补丁尾部数据无效");
                output.Flush(true);
            }
        }
    }
    void EnsureTarget(Target t, string current, bool enable) {
        EnsureOriginal(t,current);
        if (current == t.Mod) SaveCopy(t.File, Cache(t.Mod), t.Mod);
        else if (current != t.Vanilla && Known(t,current)) SaveCopy(t.File,Cache(current),current);
        if (!enable) return;
        string mod = Cache(t.Mod);
        if (!File.Exists(mod)) {
            Verify(t.Patch, t.PatchHash);
            string tmp = mod + "." + Guid.NewGuid().ToString("N");
            try {
                ApplyPatch(Cache(t.Vanilla), t.Patch, tmp);
                Verify(tmp,t.Mod); File.Move(tmp,mod);
            } finally { if (File.Exists(tmp)) File.Delete(tmp); }
        }
        Verify(mod,t.Mod);
    }
    void Log(string txn, string action, string file, string before, string after, string source=null) {
        var line = new XElement("event",new XAttribute("utc",DateTime.UtcNow.ToString("o")),
            new XAttribute("transaction",txn),new XAttribute("action",action),new XAttribute("installation",Game),
            new XAttribute("manifest",id),new XAttribute("path",file),new XAttribute("before",before),new XAttribute("after",after));
        if(source!=null) line.Add(new XAttribute("source",source));
        byte[] bytes = Encoding.UTF8.GetBytes(line.ToString(SaveOptions.DisableFormatting) + "\r\n");
        using (var stream = new FileStream(Path.Combine(State,"history.xmls"),FileMode.Append,FileAccess.Write,FileShare.Read)) {
            stream.Write(bytes,0,bytes.Length); stream.Flush(true);
        }
    }
    static void EnsureClosed() {
        if (Process.GetProcessesByName("WarGame3").Length != 0) throw new IOException("请先退出正在运行的《红龙》，然后重新切换。");
    }
    string Temp(Target t, string txn) { return t.File + ".rdmod-" + txn + ".tmp"; }
    void Replace(Target t, string before, string after, string txn, string action) {
        if (before == after) return;
        string tmp = Temp(t,txn);
        DurableCopy(Cache(after),tmp);
        try {
            Verify(tmp,after); Verify(t.File,before);
            Log(txn,action + "-intent",t.Relative,before,after);
            File.Replace(tmp,t.File,null);
            Verify(t.File,after);
            Log(txn,action,t.Relative,before,after);
        } finally { if (File.Exists(tmp)) File.Delete(tmp); }
    }
    void Recover() {
        XElement p = XElement.Load(Journal);
        if (Attr(p,"manifest") != id) throw new IOException("请使用中断时的发布包恢复。清单识别码：" + Attr(p,"manifest"));
        string txn = Attr(p,"transaction");
        Guid.ParseExact(txn,"N");
        var prior = p.Elements("file").ToArray();
        if (prior.Length != targets.Count) throw new InvalidDataException("事务记录不完整。");
        string[] now = Scan();
        for (int i=0; i<targets.Count; i++) {
            Target t = targets[i]; string previous = Attr(prior[i],"before");
            if (Attr(prior[i],"path") != t.Relative || !Known(t,previous) ||
                !Known(t,now[i])) throw new IOException("恢复时发现未知文件：" + t.File);
            Verify(Cache(previous),previous);
        }
        for (int i=targets.Count-1; i>=0; i--) {
            Target t=targets[i]; string tmp=Temp(t,txn);
            if (File.Exists(tmp)) File.Delete(tmp);
            Replace(t,now[i],Attr(prior[i],"before"),txn,"rollback");
        }
        Log(txn,"rolled-back","","","");
        File.Delete(Journal);
    }
    sealed class BundleFile {
        internal string Relative, Hash, Before;
        internal bool Loader;
    }
    // Recover only exact identities shipped in our compatibility catalog. All
    // live resources and reverse patches are checked before parking the hook.
    void ValidateManagedResources() {
        string mods=Path.Combine(Game,"mods");
        if(File.Exists(mods) || (Directory.Exists(mods) && (File.GetAttributes(mods)&FileAttributes.ReparsePoint)!=0))
            throw new InvalidDataException("Mod 根目录为文件或链接，未清理或注入。");
        var known=new HashSet<string>(recovery.Elements("file").Select(e=>Attr(e,"path")),StringComparer.OrdinalIgnoreCase);
        var roots=known.Where(p=>p.StartsWith("mods/",StringComparison.OrdinalIgnoreCase) && p.Split('/').Length>2)
            .Select(p=>String.Join("/",p.Split('/').Take(2))).Distinct(StringComparer.OrdinalIgnoreCase);
        foreach(string relative in roots) {
            string directory=Child(Game,relative);
            if(!Directory.Exists(directory))continue;
            var pending=new Stack<string>();pending.Push(directory);
            while(pending.Count>0) {
                string current=pending.Pop();
                if((File.GetAttributes(current)&FileAttributes.ReparsePoint)!=0)
                    throw new InvalidDataException("Mod 目录包含链接，未清理或注入："+current);
                foreach(string entry in Directory.GetFileSystemEntries(current)) {
                    FileAttributes attributes=File.GetAttributes(entry);
                    if((attributes&FileAttributes.ReparsePoint)!=0)
                        throw new InvalidDataException("Mod 目录包含链接，未清理或注入："+entry);
                    if((attributes&FileAttributes.Directory)!=0) {pending.Push(entry);continue;}
                    string rel=entry.Substring(Game.Length+1).Replace('\\','/');
                    if(!known.Contains(rel))throw new InvalidDataException("Mod 目录存在未登记残留，未清理或注入："+rel);
                }
            }
        }
    }
    Dictionary<string,string> InspectResources() {
        Verify(Path.Combine(Game,"WarGame3.exe"),Digest(recovery,"executable"));
        ValidateManagedResources();
        var liveFiles=new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase);
        foreach(var group in recovery.Elements("file").GroupBy(e=>Attr(e,"path"),StringComparer.OrdinalIgnoreCase)) {
            string rel=group.Key, live=Child(Game,rel);
            if(Directory.Exists(live) || (File.Exists(live) && (File.GetAttributes(live)&FileAttributes.ReparsePoint)!=0))
                throw new InvalidDataException("资源文件路径指向目录或链接："+rel);
            if(!File.Exists(live))continue;
            string hash=Hash(live);
            if(!group.Any(e=>Digest(e,"sha256")==hash))throw new InvalidDataException("目标已有未登记文件，未清理或覆盖："+rel);
            liveFiles.Add(rel,hash);
        }
        string real=Path.Combine(Game,"version_real.dll");
        if(Directory.Exists(real))throw new InvalidDataException("version_real.dll 路径指向目录。");
        if(File.Exists(real)) {
            if((File.GetAttributes(real)&FileAttributes.ReparsePoint)!=0)
                throw new InvalidDataException("version_real.dll 路径指向链接。");
            Verify(real,Hash(SystemVersion()));
        }
        return liveFiles;
    }
    static string SystemVersion() {
        return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows),
            Environment.Is64BitOperatingSystem?"SysWOW64":"System32","version.dll");
    }
    void PrepareRecovery() {
        foreach(XElement e in XElement.Load(Path.Combine(Release,"bundle.xml")).Elements("file"))
            Verify(Child(Release,Attr(e,"payload")),Digest(e,"payloadHash"));
        string[] current=Scan();
        if(Mode(current)=="unknown")throw new InvalidDataException("存在未知游戏数据，未清理或覆盖。");
        var liveFiles=InspectResources();
        string system=SystemVersion(), systemHash=Hash(system);
        // Rebuild originals into the private cache; never back up a modified
        // archive under an original identity, even when old state was deleted.
        for(int i=0;i<targets.Count;i++)EnsureTarget(targets[i],current[i],false);
        foreach(var file in liveFiles)SaveCopy(Child(Game,file.Key),Cache(file.Value),file.Value);
        SaveCopy(system,Cache(systemHash),systemHash);
        string loaderHash;
        if(!liveFiles.TryGetValue("version.dll",out loaderHash)) {
            XElement loader=XElement.Load(Path.Combine(Release,"bundle.xml")).Elements("file").Single(e=>Attr(e,"path")=="version.dll");
            string payload=Child(Release,Attr(loader,"payload")); Verify(payload,Digest(loader,"payloadHash"));
            loaderHash=Digest(loader,"sha256"); SaveCopy(payload,Cache(loaderHash),loaderHash);
        }
        var profile=new XElement("modelLoader",new XAttribute("schema","1"),new XAttribute("game",Game),new XAttribute("enabled","true"));
        foreach(var file in liveFiles.Where(f=>f.Key!="version.dll"))
            profile.Add(new XElement("check",new XAttribute("path",file.Key),new XAttribute("sha256",file.Value)));
        profile.Add(new XElement("file",new XAttribute("path","version.dll"),new XAttribute("sha256",loaderHash)),
            new XElement("file",new XAttribute("path","version_real.dll"),new XAttribute("sha256",systemHash)));
        string path=Path.Combine(State,"model-loader.xml"),tmp=path+"."+Guid.NewGuid().ToString("N");
        try {profile.Save(tmp);if(File.Exists(path))File.Replace(tmp,path,null);else File.Move(tmp,path);}
        finally {if(File.Exists(tmp))File.Delete(tmp);}
    }
    void CleanRecoveredResources() {
        EnsureClosed();
        string txn=Guid.NewGuid().ToString("N");
        foreach(var group in recovery.Elements("file").Where(e=>Attr(e,"path")!="version.dll").GroupBy(e=>Attr(e,"path"),StringComparer.OrdinalIgnoreCase)) {
            string rel=group.Key,live=Child(Game,rel);
            if(!File.Exists(live))continue;
            string hash=Hash(live);
            if(!group.Any(e=>Digest(e,"sha256")==hash))throw new InvalidDataException("清理前资源发生变化，已停止："+rel);
            SaveCopy(live,Cache(hash),hash); File.Delete(live);
            Log(txn,"remove-known-resource",rel,hash,"missing");
        }
        if(Mode(Scan())!="vanilla" || File.Exists(Path.Combine(Game,"version.dll")) ||
           File.Exists(Path.Combine(Game,"version_real.dll")) ||
           recovery.Elements("file").Any(e=>File.Exists(Child(Game,Attr(e,"path")))))
            throw new InvalidDataException("原版恢复或旧资源清理未完成，未注入新版。");
        Log(txn,"cleanup-complete","","known-mod-resources","vanilla");
    }
    // Optional portable runtime/model bundle. Every input is verified and
    // reconstructed in the private object cache before any game file changes.
    void PrepareBundle() {
        string spec=Path.Combine(Release,"bundle.xml");
        if(!File.Exists(spec)) return;
        XElement bundle=XElement.Load(spec);
        if(bundle.Name!="modelBundle" || Attr(bundle,"schema")!="1") throw new InvalidDataException("不支持的资源包清单。");
        Verify(Path.Combine(Game,"WarGame3.exe"),Digest(bundle,"executable"));
        string profile=Path.Combine(State,"model-loader.xml");
        var known=new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase);
        if(File.Exists(profile)) {
            XElement previous;
            using(var input=new StreamReader(profile,Encoding.UTF8,true)) previous=XElement.Load(input);
            if(previous.Name!="modelLoader" || !Path.GetFullPath(Attr(previous,"game")).TrimEnd('\\','/').Equals(Game,StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("已有资源配置属于其他游戏目录。");
            foreach(XElement e in previous.Elements()) known[Attr(e,"path")]=Digest(e,"sha256");
        }
        var files=new List<BundleFile>();
        foreach(XElement item in bundle.Elements("file")) {
            string rel=Attr(item,"path"), hash=Digest(item,"sha256"), kind=Attr(item,"kind");
            bool loader=rel=="version.dll";
            if((!loader && !rel.StartsWith("mods/",StringComparison.OrdinalIgnoreCase)) ||
                files.Any(f=>f.Relative.Equals(rel,StringComparison.OrdinalIgnoreCase)))
                throw new InvalidDataException("资源目标无效或重复："+rel);
            string live=Child(Game,rel), payload=Child(Release,Attr(item,"payload"));
            Verify(payload,Digest(item,"payloadHash"));
            if(!File.Exists(Cache(hash))) {
                if(kind=="copy") SaveCopy(payload,Cache(hash),hash);
                else if(kind=="delta") {
                    string baseRel=Attr(item,"base"), baseHash=Digest(item,"original");
                    if(!baseRel.StartsWith("Data/",StringComparison.OrdinalIgnoreCase) &&
                       baseRel!="Maps/WarGame/PC/CampDyn_ClimbNarodnaia_v11.dat" &&
                       baseRel!="Maps/WarGame/PC/_3x2_Haenam_v11.dat") throw new InvalidDataException("补丁源必须是原版数据。");
                    if(!File.Exists(Cache(baseHash))) {
                        string original=Child(Game,baseRel); Verify(original,baseHash); SaveCopy(original,Cache(baseHash),baseHash);
                    }
                    Verify(Cache(baseHash),baseHash);
                    string tmp=Cache(hash)+"."+Guid.NewGuid().ToString("N");
                    try {ApplyPatch(Cache(baseHash),payload,tmp); Verify(tmp,hash); File.Move(tmp,Cache(hash));}
                    finally {if(File.Exists(tmp)) File.Delete(tmp);}
                } else throw new InvalidDataException("未知资源类型："+kind);
            }
            Verify(Cache(hash),hash);
            string current=File.Exists(live)?Hash(live):"missing", registered;
            if(current!="missing" && current!=hash && (!known.TryGetValue(rel,out registered) || current!=registered))
                throw new InvalidDataException("目标已有未登记文件，未覆盖："+rel);
            if(current!="missing") SaveCopy(live,Cache(current),current);
            files.Add(new BundleFile{Relative=rel,Hash=hash,Before=current,Loader=loader});
        }
        if(files.Count==0 || files.Count(f=>f.Loader)!=1 || !files.Any(f=>f.Relative=="mods/load_order.txt"))
            throw new InvalidDataException("资源包缺少加载器或加载顺序。");
        // Never redistribute a Windows system DLL. Use the player's own x86
        // version library, which the x86 game loader forwards to.
        string system=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows),
            Environment.Is64BitOperatingSystem?"SysWOW64":"System32","version.dll");
        string systemHash=Hash(system); SaveCopy(system,Cache(systemHash),systemHash);
        string real=Path.Combine(Game,"version_real.dll"), oldReal=File.Exists(real)?Hash(real):"missing", knownReal;
        if(oldReal!="missing" && oldReal!=systemHash && (!known.TryGetValue("version_real.dll",out knownReal) || oldReal!=knownReal))
            throw new InvalidDataException("已有未知 version_real.dll，未覆盖。");
        var next=new XElement("modelLoader",new XAttribute("schema","1"),new XAttribute("game",Game),new XAttribute("enabled","true"));
        foreach(string attribute in new[]{"runtimeFeature","runtimeVersion"})
            if(bundle.Attribute(attribute)!=null)next.SetAttributeValue(attribute,(string)bundle.Attribute(attribute));
        foreach(BundleFile f in files.Where(f=>!f.Loader))
            next.Add(new XElement("check",new XAttribute("path",f.Relative),new XAttribute("sha256",f.Hash)));
        next.Add(new XElement("file",new XAttribute("path","version.dll"),new XAttribute("sha256",files.Single(f=>f.Loader).Hash)));
        next.Add(new XElement("file",new XAttribute("path","version_real.dll"),new XAttribute("sha256",systemHash)));
        string profileTmp=Path.Combine(State,"bundle-profile-"+Guid.NewGuid().ToString("N")+".xml");next.Save(profileTmp);
        var replaced=new List<BundleFile>();
        // Keep the hook disabled while updating resource archives. Existing
        // loader/profile identities are validated by this call before writes.
        SyncModelLoader(false);
        try {
            foreach(BundleFile f in files.Where(f=>!f.Loader)) {
                string live=Child(Game,f.Relative), current=File.Exists(live)?Hash(live):"missing";
                if(current!=f.Before) throw new IOException("资源被同时修改："+f.Relative);
                if(current==f.Hash)continue;
                Directory.CreateDirectory(Path.GetDirectoryName(live));string tmp=live+".rdmod-"+Guid.NewGuid().ToString("N")+".tmp";
                try {
                    DurableCopy(Cache(f.Hash),tmp); Verify(tmp,f.Hash);
                    if(File.Exists(live))File.Replace(tmp,live,null);else File.Move(tmp,live);
                    replaced.Add(f);
                } finally {if(File.Exists(tmp))File.Delete(tmp);}
            }
            foreach(BundleFile f in files.Where(f=>!f.Loader))Verify(Child(Game,f.Relative),f.Hash);
            if(File.Exists(profile))File.Replace(profileTmp,profile,null);else File.Move(profileTmp,profile);
        } catch {
            foreach(BundleFile f in replaced.AsEnumerable().Reverse()) {
                string live=Child(Game,f.Relative);
                if(f.Before=="missing")File.Delete(live);
                else {string tmp=live+".rollback-"+Guid.NewGuid().ToString("N");DurableCopy(Cache(f.Before),tmp);File.Replace(tmp,live,null);}
            }
            throw;
        } finally {if(File.Exists(profileTmp))File.Delete(profileTmp);}
    }
    // Optional, local model-loader profile. The two DLLs were absent before
    // installation; restored games must not keep loading an overriding NDF.
    void SyncModelLoader(bool enable) {
        string profile=Path.Combine(State,"model-loader.xml");
        if(!File.Exists(profile)) return;
        // TextReader decodes the already UTF-8 local file before XML parsing;
        // accept historical Python profiles declaring the unsupported "utf8"
        // alias as well as canonical "utf-8", without changing their hashes.
        XElement doc;
        using(var input=new StreamReader(profile,Encoding.UTF8,true)) doc=XElement.Load(input);
        if(doc.Name!="modelLoader" || Attr(doc,"schema")!="1" ||
            !Path.GetFullPath(Attr(doc,"game")).TrimEnd('\\','/').Equals(Game,StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("模型加载器配置与游戏目录不匹配。");
        bool active=enable && Attr(doc,"enabled")=="true";
        var files=doc.Elements("file").ToArray();
        if(files.Length!=2 || files.Select(e=>Attr(e,"path")).Distinct(StringComparer.OrdinalIgnoreCase).Count()!=2 ||
            files.Any(e=>Attr(e,"path")!="version.dll" && Attr(e,"path")!="version_real.dll"))
            throw new InvalidDataException("模型加载器配置只能管理两个已登记的 DLL。");
        // Validate all inputs before any game file changes.
        foreach(XElement item in files) {
            string hash=Digest(item,"sha256"), live=Child(Game,Attr(item,"path"));
            if(File.Exists(live)) {
                Verify(live,hash);
                // Development can register a newer loader before its first
                // controller toggle. Back up only that exact registered DLL.
                if(!File.Exists(Cache(hash))) SaveCopy(live,Cache(hash),hash);
            }
            Verify(Cache(hash),hash);
        }
        if(active) foreach(XElement item in doc.Elements("check"))
            Verify(Child(Game,Attr(item,"path")),Digest(item,"sha256"));
        string txn=Guid.NewGuid().ToString("N");
        foreach(XElement item in files) {
            string rel=Attr(item,"path"), hash=Digest(item,"sha256"), live=Child(Game,rel);
            if(active && !File.Exists(live)) {
                string tmp=live+".rdmod-"+txn+".tmp";
                try {
                    DurableCopy(Cache(hash),tmp); Verify(tmp,hash);
                    Log(txn,"model-loader-enable-intent",rel,"missing",hash);
                    File.Move(tmp,live);
                    Log(txn,"model-loader-enabled",rel,"missing",hash);
                } finally { if(File.Exists(tmp)) File.Delete(tmp); }
            } else if(!active && File.Exists(live)) {
                string parked=Path.Combine(State,"loader-disabled",txn,rel);
                Directory.CreateDirectory(Path.GetDirectoryName(parked));
                Log(txn,"model-loader-disable-intent",rel,hash,"missing",parked);
                File.Move(live,parked);
                Log(txn,"model-loader-disabled",rel,hash,"missing",parked);
            }
        }
    }
    // Profiles live outside both the release and the loader's removable mods tree.
    // Keep the complete ESAV, including settings and unknown fields, opaque.
    static void NoProfileLinks(string path) {
        for(string p=Path.GetFullPath(path); p!=null; p=Path.GetDirectoryName(p))
            if((File.Exists(p) || Directory.Exists(p)) && (File.GetAttributes(p)&FileAttributes.ReparsePoint)!=0)
                throw new IOException("档案路径包含链接，已停止切换。");
    }
    static string ProfileHash(string path) {
        NoProfileLinks(path);
        using(var f=File.OpenRead(path)) {
            byte[] h=new byte[12];
            if(f.Read(h,0,h.Length)!=h.Length || Encoding.ASCII.GetString(h,0,4)!="ESAV" ||
               f.Length<=h.Length || f.Length!=((uint)h[8]<<24 | (uint)h[9]<<16 | (uint)h[10]<<8 | h[11]))
                throw new InvalidDataException("游戏档案格式或长度异常，已停止切换。");
            return Hash(path);
        }
    }
    static void WriteSlots(string path,XElement slots) {
        string tmp=path+"."+Guid.NewGuid().ToString("N");
        try {
            using(var f=new FileStream(tmp,FileMode.CreateNew,FileAccess.Write)) {slots.Save(f);f.Flush(true);}
            if(File.Exists(path))File.Replace(tmp,path,null);else File.Move(tmp,path);
        } finally {if(File.Exists(tmp))File.Delete(tmp);}
    }
    // An empty slot tells the game to generate its own ESAV on first launch.
    static readonly string EmptySlot=new string('0',64);
    static string Observed(string path) {
        NoProfileLinks(path);
        if(Directory.Exists(path))throw new IOException("档案路径是目录。");
        return File.Exists(path)?ProfileHash(path):EmptySlot;
    }
    // Never take the legacy "both slots are Mod" migration path during an
    // update. A game save may have legitimately changed the active slot, but
    // a missing live file or a cloud swap with the other slot is ambiguous.
    static string InspectSlots(string live,string root,string current) {
        string path=Path.Combine(root,"profiles.xml"), objects=Path.Combine(root,"objects");
        NoProfileLinks(path); NoProfileLinks(objects);
        string observed=Observed(live);
        if(Directory.Exists(path) || File.Exists(objects) || File.Exists(root))
            throw new IOException("档案记录路径异常，已停止更新。");
        if(!File.Exists(path)) {
            if(Directory.Exists(objects) && Directory.EnumerateFileSystemEntries(objects).Any())
                throw new InvalidDataException("已有档案备份但缺少 profiles.xml，请先核对档案记录。");
            return observed;
        }
        XElement slots=XElement.Load(path);
        if(slots.Attribute("pending")!=null)
            throw new InvalidDataException("上次档案切换尚未完成，请先用原控制器完成切换。");
        if(slots.Name!="profiles" || Attr(slots,"active")!=current)
            throw new InvalidDataException("档案槽位与当前游戏状态冲突，请先核对两套档案。");
        string active=Digest(slots,current), other=Digest(slots,current=="mod"?"vanilla":"mod");
        foreach(string hash in new[]{active,other})
            if(hash!=EmptySlot && ProfileHash(Path.Combine(objects,hash))!=hash)
                throw new InvalidDataException("档案备份校验失败，已停止更新。");
        if((active==other && active!=EmptySlot) ||
           (observed!=active && (observed==EmptySlot || observed==other)))
            throw new InvalidDataException("档案与上次切换记录冲突，请检查 Steam 云同步后重试。");
        return observed;
    }
    internal static void CheckUpdateProfile(string live,string root,string current,bool backup) {
        string gate=Path.Combine(root,"profile.lock");
        NoProfileLinks(gate);
        if(Directory.Exists(gate))throw new IOException("档案锁路径异常。");
        using(var locked=File.Exists(gate)?new FileStream(gate,FileMode.Open,FileAccess.Read,FileShare.None):null) {
            string observed=InspectSlots(live,root,current);
            if(backup && observed!=EmptySlot) {
                // Keep this copy independent of the switch ledger. In
                // particular, do not create profiles.xml on the first update.
                string target=Path.Combine(root,"history","profiles",observed);
                NoProfileLinks(target);
                SaveCopy(live,target,observed);
                if(Observed(live)!=observed)throw new IOException("档案在更新备份时发生变化。");
            }
        }
    }
    internal static string SwitchProfile(string live,string root,string current,string wanted,Func<string> changeGame,
                                         Func<bool> gameRolledBack=null) {
        string path=Path.Combine(root,"profiles.xml"), objects=Path.Combine(root,"objects");
        string gate=Path.Combine(root,"profile.lock");
        NoProfileLinks(path); NoProfileLinks(objects); NoProfileLinks(gate);
        Directory.CreateDirectory(root);
        using(var locked=new FileStream(gate,FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None)) {
            string observed=gameRolledBack!=null ? InspectSlots(live,root,current) : Observed(live);
            string snapshot=Path.Combine(objects,observed);
            NoProfileLinks(snapshot);
            if(observed!=EmptySlot)SaveCopy(live,snapshot,observed);
            // Even a legacy uninstall can leave Mod cards in the live profile.
            XElement slots=File.Exists(path)?XElement.Load(path):new XElement("profiles",
                new XAttribute("active","mod"),new XAttribute("vanilla",EmptySlot),new XAttribute("mod",observed));
            string active=Attr(slots,"active"), pending=(string)slots.Attribute("pending");
            if(slots.Name!="profiles" || (active!="mod" && active!="vanilla") ||
               (pending!=null && pending!="mod" && pending!="vanilla"))
                throw new InvalidDataException("档案记录异常，已保留当前档案并停止切换。");
            foreach(string mode in new[]{"mod","vanilla"}) {
                string hash=Digest(slots,mode), file=Path.Combine(objects,hash);
                if(hash!=EmptySlot) {NoProfileLinks(file); Verify(file,hash);}
            }
            // A crash can leave either version of the game installed. Use the
            // recorded file identities to finish the request without swapping slots.
            if(pending!=null) {
                if(observed==Digest(slots,pending))active=pending;
                else if(observed!=Digest(slots,active))
                    throw new IOException("上次切换中断后档案又发生了变化。已备份，请检查 "+root);
            } else if(observed!=Digest(slots,active)) {
                if(active!=current || observed==EmptySlot || observed==Digest(slots,active=="mod"?"vanilla":"mod"))
                    throw new IOException("档案与上次切换记录冲突。已单独备份，请检查 Steam 云同步和 "+root);
                slots.SetAttributeValue(active,observed);
            }
            if(Digest(slots,"vanilla")==Digest(slots,"mod") && observed!=EmptySlot) {
                // Old controllers could initialize both pointers from a single Mod file.
                active="mod";
                slots.SetAttributeValue("vanilla",EmptySlot);
            }
            string next=Digest(slots,wanted);
            string tmp=live+".rdmod-"+Guid.NewGuid().ToString("N")+".tmp";
            try {
                if(next!=observed && next!=EmptySlot) {
                    Directory.CreateDirectory(Path.GetDirectoryName(live));
                    DurableCopy(Path.Combine(objects,next),tmp);
                    if(ProfileHash(tmp)!=next)throw new InvalidDataException("待恢复的档案校验失败。");
                }
                if(Observed(live)!=observed)throw new IOException("档案在备份时发生变化。");
                slots.SetAttributeValue("active",active);
                slots.SetAttributeValue("pending",wanted);
                WriteSlots(path,slots);
                string result;
                try {result=changeGame();}
                catch {
                    // If the game rolled back and neither the active file nor
                    // the ledger's active identity changed, this transaction
                    // never reached a profile swap. Permit a safe retry.
                    if(gameRolledBack!=null && gameRolledBack() && Observed(live)==observed &&
                       Digest(slots,current)==observed) {
                        slots.SetAttributeValue("pending",null);
                        WriteSlots(path,slots);
                    }
                    throw;
                }
                if(result!=wanted)throw new IOException("未能切换到目标版本。");
                EnsureClosed();
                if(Observed(live)!=observed)throw new IOException("档案在切换时发生变化。");
                if(next!=observed) {
                    if(next==EmptySlot) {
                        Verify(snapshot,observed);
                        File.Move(live,tmp);
                        try { Verify(tmp,observed); }
                        catch { File.Move(tmp,live); throw; }
                    } else if(observed==EmptySlot)File.Move(tmp,live);
                    else File.Replace(tmp,live,null);
                }
                if(Observed(live)!=next)throw new IOException("切换后档案复核失败。");
                slots.SetAttributeValue("active",wanted);
                slots.SetAttributeValue("pending",null);
                WriteSlots(path,slots);
                return result;
            } finally {if(File.Exists(tmp) && (next!=EmptySlot || Hash(tmp)==observed))File.Delete(tmp);}
        }
    }
    [DllImport("shell32.dll")]
    static extern int SHGetKnownFolderPath(ref Guid id,uint flags,IntPtr token,out IntPtr path);
    internal static string SavedGames() {
        Guid id=new Guid("4C5C32FF-BB9D-43B0-B5B4-2D72E54EAAA4");
        IntPtr path;
        Marshal.ThrowExceptionForHR(SHGetKnownFolderPath(ref id,0x4000,IntPtr.Zero,out path));
        try {return Path.Combine(Marshal.PtrToStringUni(path),"EugenSystems","WarGame3");}
        finally {Marshal.FreeCoTaskMem(path);}
    }
    // These files have no reliable version marker. Preserve names and contents without
    // guessing ownership, editing the game directory or pruning previous snapshots.
    internal static void ArchiveGames(string source,string root,string mode,string version) {
        NoProfileLinks(source);
        if(!Directory.Exists(source))return;
        var rows=new XElement("history",new XAttribute("mode",mode),new XAttribute("version",version));
        foreach(string file in Directory.GetFiles(source).OrderBy(f=>f,StringComparer.OrdinalIgnoreCase)) {
            if(!Regex.IsMatch(file,@"\.(wargamesav|wargamerpl)\d*$",RegexOptions.IgnoreCase))continue;
            NoProfileLinks(file);
            string hash=Hash(file),target=Path.Combine(root,"objects",hash);
            NoProfileLinks(target);
            SaveCopy(file,target,hash);
            rows.Add(new XElement("file",new XAttribute("name",Path.GetFileName(file)),
                new XAttribute("sha256",hash),new XAttribute("utc",File.GetLastWriteTimeUtc(file))));
        }
        if(!rows.HasElements)return;
        string manifest=Path.Combine(root,DateTime.UtcNow.ToString("yyyyMMdd-HHmmss-fffffff")+"-"+mode+".xml");
        NoProfileLinks(manifest);
        WriteSlots(manifest,rows);
    }
    string WithSteam(Func<string> changeGame,Func<string,string,string> withProfile) {
        string store=Path.Combine(Game,"RDMod-Profiles"),steam=App.SteamHome();
        if(!App.SteamGames(steam).Any(g=>String.Equals(Path.GetFullPath(g),Game,StringComparison.OrdinalIgnoreCase)
                && File.Exists(Path.Combine(g,"..","..","appmanifest_251060.acf")))) {
            if(Directory.Exists(store))throw new IOException("未能确认 Steam 库，已保留两套档案并停止切换。");
            return changeGame();
        }
        string data=Path.Combine(steam,"userdata");
        Func<string,string> profile=id=>Path.Combine(data,id,"251060","remote","PROFILE.wargameprofile");
        string user=null;
        using(var key=Registry.CurrentUser.OpenSubKey(@"Software\Valve\Steam\ActiveProcess",false)) {
            if(key!=null && key.GetValue("ActiveUser") is int) {
                uint id=unchecked((uint)(int)key.GetValue("ActiveUser"));
                if(id!=0)user=id.ToString(System.Globalization.CultureInfo.InvariantCulture);
            }
        }
        if(user==null && Directory.Exists(data)) {
            var users=Directory.GetDirectories(data).Select(p=>Path.GetFileName(p))
                .Where(id=>Regex.IsMatch(id,@"^[1-9][0-9]*$") &&
                    (File.Exists(profile(id)) || File.Exists(Path.Combine(store,id,"profiles.xml")))).ToArray();
            if(users.Length>1)throw new IOException("存在多份游戏档案，请先在 Steam 选定使用的账号。");
            user=users.SingleOrDefault();
        }
        if(user==null) {
            if(Directory.Exists(store) && (user==null || Directory.Exists(Path.Combine(store,user))))
                throw new IOException("未找到当前 Steam 游戏档案，已保留备份并停止切换。");
            return changeGame(); // first run before the game has created its profile
        }
        return withProfile(profile(user),Path.Combine(store,user));
    }
    void BackupGames(string folder,string current) {
        string installed=Path.Combine(State,"model-loader.xml");
        string runtime=current=="vanilla"?"vanilla":"legacy";
        if(current=="mod" && File.Exists(installed)) {
            using(var reader=new StreamReader(installed,Encoding.UTF8,true))
                runtime=(string)XElement.Load(reader).Attribute("runtimeVersion")??runtime;
        }
        ArchiveGames(SavedGames(),Path.Combine(folder,"history"),current,runtime);
        EnsureClosed();
    }
    string SwitchSteam(bool enable,Func<string> changeGame) {
        return WithSteam(changeGame,delegate(string live,string folder) {
            string current=Mode(Scan())=="vanilla"?"vanilla":"mod";
            BackupGames(folder,current);
            return SwitchProfile(live,folder,current,enable?"mod":"vanilla",changeGame);
        });
    }
    // The normal Switch command is allowed to finish an interrupted switch.
    // An unattended upgrade must leave such a transaction for its owner.
    void CheckUpdateJournal() {
        EnsureClosed();
        if(Pending || Directory.Exists(Journal))
            throw new InvalidDataException("上次游戏切换尚未完成，请先用原控制器修复并恢复原版。");
        if(recovery==null)throw new InvalidDataException("缺少整合包恢复清单，无法安全更新。");
        Verify(manifest,id);
        Verify(Path.Combine(Release,"changes.csv"),changesHash);
    }
    internal string UpdateCheck() {
        string gate=Path.Combine(State,"controller.lock");
        using(var locked=File.Exists(gate)?new FileStream(gate,FileMode.Open,FileAccess.Read,FileShare.None):null)
            return UpdateCore(false);
    }
    internal string UpdateRestore() {
        CheckUpdateJournal();
        Directory.CreateDirectory(State);
        using(var gate=new FileStream(Path.Combine(State,"controller.lock"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None))
            return UpdateCore(true);
    }
    string UpdateCore(bool restore) {
        CheckUpdateJournal();
        string[] before=Scan();
        string mode=Mode(before);
        if(mode=="unknown")throw new InvalidDataException("存在未知游戏数据，未清理或覆盖。");
        if(mode=="mixed")throw new InvalidDataException("游戏数据只完成了部分切换，请先用原控制器修复。");
        var files=InspectResources();
        string real=Path.Combine(Game,"version_real.dll");
        if(File.Exists(real))files.Add("version_real.dll",Hash(SystemVersion()));
        foreach(var t in targets)
            if(File.Exists(Cache(t.Vanilla)))Verify(Cache(t.Vanilla),t.Vanilla);
        string current=mode=="vanilla"?"vanilla":"mod";
        bool clean=current=="vanilla" && files.Count==0;
        if(restore)foreach(string name in files.Keys) {
            // A shared read handle permits hashing but may still prevent
            // removal. Detect it before parking loaders or switching slots.
            string file=Child(Game,name);
            if((File.GetAttributes(file)&FileAttributes.ReadOnly)!=0)
                throw new InvalidDataException("待卸载资源为只读，未开始恢复："+name);
            try {using(File.Open(file,FileMode.Open,FileAccess.Read,FileShare.None)) {}}
            catch(IOException error) {throw new IOException("待卸载资源被占用或无法读取，未开始恢复："+name+"。"+error.Message,error);}
        }
        Func<string> run=delegate {
            if(!restore)return clean?"vanilla":"mod";
            CheckUpdateJournal();
            if(!before.SequenceEqual(Scan()))throw new IOException("游戏数据在更新检查期间发生变化。");
            if(clean) {
                for(int i=0;i<targets.Count;i++)EnsureOriginal(targets[i],before[i]);
                return "vanilla";
            }
            PrepareRecovery();
            try {SwitchCore(false);}
            catch(Exception error) {
                // SwitchCore rolls back the archives. Also restore exactly
                // the loader DLLs parked before a failed file replacement.
                if(Pending || !before.SequenceEqual(Scan()))
                    throw new IOException("游戏恢复中断，回滚未完成。"+error.Message,error);
                foreach(string name in new[]{"version_real.dll","version.dll"}) {
                    string hash;
                    if(files.TryGetValue(name,out hash))SaveCopy(Cache(hash),Child(Game,name),hash);
                }
                throw new IOException("游戏恢复失败，已回滚。"+error.Message,error);
            }
            return "vanilla";
        };
        string result=WithSteam(run,delegate(string live,string folder) {
            CheckUpdateProfile(live,folder,current,restore && current=="vanilla");
            if(!restore)return run();
            BackupGames(folder,current);
            if(current=="vanilla")return run();
            return SwitchProfile(live,folder,current,"vanilla",run,()=>!Pending && before.SequenceEqual(Scan()));
        });
        // Once the DLLs are parked, leftover resources cannot load. Commit
        // the corresponding profile first so a late cleanup failure is
        // retryable and cannot leave a misleading pending profile record.
        if(restore && !clean) {
            try {CleanRecoveredResources();}
            catch(Exception error) {
                throw new IOException("已切换原版，旧资源清理未完成。请关闭占用程序后重试。"+error.Message,error);
            }
        }
        return result;
    }
    internal string Switch(bool enable) {
        EnsureClosed();
        if (Hash(manifest) != id) throw new InvalidDataException("发布包已在读取后更新，请重新执行切换。");
        Directory.CreateDirectory(State);
        using (var gate=new FileStream(Path.Combine(State,"controller.lock"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None)) {
            if (Pending) Recover();
            // Bundle cleanup may briefly install retail data during an upgrade.
            // Only the outer, user-requested switch owns the profile transaction.
            return SwitchSteam(enable,delegate {
                if(recovery!=null) {
                    PrepareRecovery();
                    SwitchCore(false);
                    CleanRecoveredResources();
                    if(!enable)return "vanilla";
                }
                return SwitchCore(enable);
            });
        }
    }
    string SwitchCore(bool enable) {
            string[] current=Scan(); string state=Mode(current);
            if (state=="unknown") {
                var mismatches=targets.Where((t,i)=> current[i]!=t.Vanilla && current[i]!=t.Mod);
                throw new InvalidDataException("未知游戏文件，已停止切换：" + String.Join(", ",mismatches.Select(t=>t.Relative)));
            }
            string wanted=enable?"mod":"vanilla";
            if (state==wanted) { if(enable)PrepareBundle(); SyncModelLoader(enable); return wanted; }
            string record=Path.Combine(State,"releases",id);
            SaveCopy(manifest,Path.Combine(record,"manifest.xml"),id);
            SaveCopy(Path.Combine(Release,"changes.csv"),Path.Combine(record,"changes.csv"),changesHash);
            for (int i=0; i<targets.Count; i++) EnsureTarget(targets[i],current[i],enable);
            if(enable)PrepareBundle();
            SyncModelLoader(false);
            string txn=Guid.NewGuid().ToString("N");
            var p=new XElement("switch",new XAttribute("transaction",txn),new XAttribute("manifest",id),
                targets.Select((t,i)=>new XElement("file",new XAttribute("path",t.Relative),new XAttribute("before",current[i]))));
            string journalTmp=Path.Combine(State,txn+".xml");
            using (var fs=new FileStream(journalTmp,FileMode.CreateNew,FileAccess.Write)) { p.Save(fs); fs.Flush(true); }
            File.Move(journalTmp,Journal);
            try {
                EnsureClosed();
                Log(txn,"begin-"+wanted,"",state,wanted);
                for (int i=0; i<targets.Count; i++) {
                    Target t=targets[i]; Replace(t,current[i],enable?t.Mod:t.Vanilla,txn,"replace");
                }
                if (Mode(Scan())!=wanted) throw new IOException("切换后校验失败。");
                Log(txn,"commit","","",wanted); File.Delete(Journal);
            } catch { Recover(); throw; }
            SyncModelLoader(enable);
            return wanted;
    }
}
