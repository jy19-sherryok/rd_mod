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
    internal static readonly string Home = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"RDModController");
    internal static readonly string DefaultState = Path.Combine(Home,"installs");
    internal static string SwitchCurrent(string game, string store, bool enable) {
        // A release may have been rebuilt since the window was opened.
        return new Controller(game,store).Switch(enable);
    }
    internal static string Detect() {
        var candidates = new List<string>();
        string saved = Path.Combine(Home,"game.txt");
        if (File.Exists(saved)) candidates.Add(File.ReadAllText(saved).Trim());
        candidates.Add(Environment.GetEnvironmentVariable("WGRD_GAME_DIR"));
        string steam = null;
        try {
            using (var key=Registry.CurrentUser.OpenSubKey(@"Software\Valve\Steam",false))
                if (key!=null) steam=key.GetValue("SteamPath") as string;
        } catch (System.Security.SecurityException) {} catch (UnauthorizedAccessException) {}
        if (!String.IsNullOrEmpty(steam)) {
            var roots = new List<string> { steam };
            string libraries = Path.Combine(steam,"steamapps","libraryfolders.vdf");
            if (File.Exists(libraries)) foreach (Match m in Regex.Matches(File.ReadAllText(libraries),"\"path\"\\s+\"([^\"]+)\""))
                roots.Add(m.Groups[1].Value.Replace(@"\\",@"\"));
            candidates.AddRange(roots.Select(r=>Path.Combine(r,"steamapps","common","Wargame Red Dragon")));
        }
        candidates.Add(@"D:\SteamLibrary\steamapps\common\Wargame Red Dragon");
        return candidates.FirstOrDefault(p=>!String.IsNullOrWhiteSpace(p) && File.Exists(Path.Combine(p,"WarGame3.exe")));
    }
    [STAThread]
    static int Main(string[] args) {
        bool cli = args.Contains("--status") || args.Contains("--enable") || args.Contains("--restore");
        try {
            string game=null, store=DefaultState, action=null;
            for (int i=0;i<args.Length;i++) {
                if (args[i]=="--game" && i+1<args.Length) game=args[++i];
                else if (args[i]=="--state" && i+1<args.Length) store=Path.GetFullPath(args[++i]);
                else if (action==null && new[]{"--status","--enable","--restore"}.Contains(args[i])) action=args[i];
                else throw new ArgumentException("参数无效：" + args[i]);
            }
            game=game??Detect();
            if (cli) {
                if (game==null) throw new IOException("未找到游戏，请使用 --game 指定目录。");
                var engine=new Controller(game,store);
                string result=action=="--status"?engine.Status():engine.Switch(action=="--enable");
                Console.WriteLine(result); return 0;
            }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new PanelWindow(game,store)); return 0;
        } catch (Exception e) {
            if (cli) Console.Error.WriteLine(e.Message);
            else MessageBox.Show(e.Message,"红龙 Mod 控制器",MessageBoxButtons.OK,MessageBoxIcon.Error);
            return 1;
        }
    }
}

internal sealed class PanelWindow : Form {
    readonly string store;
    string game;
    readonly TextBox path = new TextBox { Dock=DockStyle.Fill, ReadOnly=true };
    readonly Label status = new Label { AutoSize=true, Margin=new Padding(0,16,0,12) };
    readonly Button toggle = new Button { AutoSize=true, MinimumSize=new Size(175,42) };
    readonly Button restore = new Button { Text="恢复原版", AutoSize=true, Visible=false };
    readonly Button browse = new Button { Text="选择目录…", AutoSize=true };
    readonly Button details = new Button { Text="修改清单", AutoSize=true };
    readonly Button log = new Button { Text="切换记录", AutoSize=true };
    Controller engine;
    string mode;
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
        actions.Controls.AddRange(new Control[]{toggle,restore,details,log}); layout.Controls.Add(actions,0,3);
        layout.SetColumnSpan(actions,2); Controls.Add(layout);
        details.Click+=(s,e)=>Open(Path.Combine(Controller.Release,"changes.csv"));
        log.Click+=(s,e)=>Open(engine.State);
        browse.Click+=(s,e)=> {
            using (var dlg=new FolderBrowserDialog {Description="选择包含 WarGame3.exe 的目录",SelectedPath=game??"",ShowNewFolderButton=false}) {
                if (dlg.ShowDialog()!=DialogResult.OK) return;
                game=dlg.SelectedPath; RefreshState();
                if(engine!=null) { Directory.CreateDirectory(App.Home); File.WriteAllText(Path.Combine(App.Home,"game.txt"),game); }
            }
        };
        toggle.Click+=(s,e)=>SwitchTo(mode=="vanilla" || mode=="previous");
        restore.Click+=(s,e)=>SwitchTo(false);
        Shown+=(s,e)=>RefreshState();
    }
    void SwitchTo(bool enable) {
        try {
            Enabled=false; UseWaitCursor=true; App.SwitchCurrent(game,store,enable);
        } catch (Exception error) { MessageBox.Show(error.Message,Text,MessageBoxButtons.OK,MessageBoxIcon.Error); }
        finally { Enabled=true; UseWaitCursor=false; RefreshState(); }
    }
    void Open(string item) {
        try { Process.Start(new ProcessStartInfo(item){UseShellExecute=true}); }
        catch (Exception e) { MessageBox.Show(e.Message,Text); }
    }
    void RefreshState() {
        path.Text=game??""; toggle.Enabled=false; log.Enabled=false; restore.Visible=false; engine=null;
        if(game==null) { status.Text="请选择游戏安装目录。"; toggle.Text="启用 Mod"; return; }
        try {
            engine=new Controller(game,store); mode=engine.Status();
            status.Text="当前状态　" + Controller.Label(mode) + "       发布版本　" + engine.Version;
            toggle.Text=mode=="vanilla"?"启用 Mod":mode=="mod"?"恢复原版":mode=="previous"?"更新 Mod":mode=="unknown"?"无法切换":"修复并恢复原版";
            restore.Visible=mode=="previous";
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
    readonly string id, manifest, changesHash, build;
    Dictionary<string,HashSet<string>> historical;
    readonly List<Target> targets = new List<Target>();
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
    internal Controller(string game, string stateBase) {
        Game = Path.GetFullPath(game).TrimEnd('\\', '/');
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
    }
    string[] Scan() { return targets.Select(t => File.Exists(t.File) ? Hash(t.File) : "missing").ToArray(); }
    bool Known(Target target, string hash) {
        if (hash==target.Vanilla || hash==target.Mod) return true;
        if (historical==null) {
            historical=new Dictionary<string,HashSet<string>>(StringComparer.OrdinalIgnoreCase);
            string releases=Path.Combine(State,"releases");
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
        return historical.ContainsKey(target.Relative) && historical[target.Relative].Contains(hash);
    }
    string Mode(string[] hashes) {
        if (targets.Where((t,i) => !Known(t,hashes[i])).Any()) return "unknown";
        if (targets.Where((t,i) => hashes[i] != t.Vanilla).Count() == 0) return "vanilla";
        if (targets.Where((t,i) => hashes[i] != t.Mod).Count() == 0) return "mod";
        if (targets.Where((t,i) => hashes[i] == t.Vanilla).Count() == 0) return "previous";
        return "mixed";
    }
    internal string Status() { return Pending ? "pending" : Mode(Scan()); }
    internal static string Label(string mode) {
        switch (mode) {
            case "vanilla": return "原版"; case "mod": return "Mod 已启用";
            case "previous": return "旧版 Mod 已启用";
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
    static void ApplyPatch(string source, string patch, string target) {
        using (var input = File.OpenRead(patch))
        using (var reader = new BinaryReader(input)) {
            if (Encoding.ASCII.GetString(reader.ReadBytes(8)) != "RDSPLT1\0") {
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
        if (current == t.Vanilla) SaveCopy(t.File, Cache(t.Vanilla), t.Vanilla);
        else Verify(Cache(t.Vanilla), t.Vanilla);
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
    void Log(string txn, string action, string file, string before, string after) {
        var line = new XElement("event",new XAttribute("utc",DateTime.UtcNow.ToString("o")),
            new XAttribute("transaction",txn),new XAttribute("action",action),new XAttribute("installation",Game),
            new XAttribute("manifest",id),new XAttribute("path",file),new XAttribute("before",before),new XAttribute("after",after));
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
    internal string Switch(bool enable) {
        EnsureClosed();
        if (Hash(manifest) != id) throw new InvalidDataException("发布包已在读取后更新，请重新执行切换。");
        Directory.CreateDirectory(State);
        using (var gate=new FileStream(Path.Combine(State,"controller.lock"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None)) {
            if (Pending) Recover();
            string[] current=Scan(); string state=Mode(current);
            if (state=="unknown") {
                var mismatches=targets.Where((t,i)=> current[i]!=t.Vanilla && current[i]!=t.Mod);
                throw new InvalidDataException("未知游戏文件，已停止切换：" + String.Join(", ",mismatches.Select(t=>t.Relative)));
            }
            string wanted=enable?"mod":"vanilla";
            if (state==wanted) return wanted;
            string record=Path.Combine(State,"releases",id);
            SaveCopy(manifest,Path.Combine(record,"manifest.xml"),id);
            SaveCopy(Path.Combine(Release,"changes.csv"),Path.Combine(record,"changes.csv"),changesHash);
            for (int i=0; i<targets.Count; i++) EnsureTarget(targets[i],current[i],enable);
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
            return wanted;
        }
    }
}
