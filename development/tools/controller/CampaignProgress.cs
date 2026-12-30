// Optional RD0563 check. Read the live Steam profile only. No file output.
using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using System.Windows.Forms;
using Microsoft.Win32;

static class CampaignProgress {
    const string Field = "SucceededStrategicCampaign";
    const string Profile = "PROFILE.wargameprofile";
    // Raw NDF bytes, not the Windows GUID byte order.
    const string Pack = "52-D5-EF-B9-8B-94-49-1B-9E-65-98-09-73-DB-1B-04";

    static void Require(bool ok) {
        if (!ok) throw new InvalidDataException();
    }

    static byte[] Unpack(byte[] file) {
        Require(file.Length >= 60 && Encoding.ASCII.GetString(file, 0, 4) == "ESAV");
        Require(System.Net.IPAddress.NetworkToHostOrder(BitConverter.ToInt32(file,8)) == file.Length);
        int start = Encoding.ASCII.GetString(file, 0, Math.Min(file.Length, 4096))
            .IndexOf("EUG0\0\0\0\0CNDF", StringComparison.Ordinal);
        Require(start >= 4 && start + 46 < file.Length &&
                BitConverter.ToInt32(file, start-4) == file.Length-start);
        int n = BitConverter.ToInt32(file, start+40);
        Require(n > 0 && n <= 32*1024*1024 && BitConverter.ToInt64(file, start+32) == n+40);
        byte[] raw = new byte[n+40];
        Buffer.BlockCopy(file, start, raw, 0, 40);
        using (var stream = new MemoryStream(file, start+46, file.Length-start-46))
        using (var zip = new DeflateStream(stream, CompressionMode.Decompress)) {
            for (int pos = 40; pos < raw.Length;) {
                int count = zip.Read(raw, pos, raw.Length-pos);
                Require(count > 0);
                pos += count;
            }
            Require(zip.ReadByte() == -1);
        }
        return raw;
    }

    // Skip unrelated typed NDF values without interpreting strings, decks or account data.
    static void Skip(BinaryReader r, int depth) {
        Require(depth < 32);
        int kind = r.ReadInt32(), n;
        switch (kind) {
            case 0: case 1: n=1; break;
            case 24: case 25: n=2; break;
            case 2: case 3: case 5: case 7: case 13: case 28: n=4; break;
            case 4: case 6: case 29: case 31: case 33: n=8; break;
            case 11: case 14: n=12; break;
            case 12: case 26: n=16; break;
            case 8: n=r.ReadInt32(); break;
            case 9:
                uint marker=r.ReadUInt32();
                Require(marker==0xaaaaaaaa || marker==0xbbbbbbbb);
                n=marker==0xaaaaaaaa ? 4 : 8;
                break;
            case 17: case 18: case 34:
                int count=kind==34 ? 1 : r.ReadInt32();
                Require(count>=0);
                for (int i=0; i<count; ++i) {
                    Skip(r, depth+1);
                    if (kind!=17) Skip(r, depth+1);
                }
                return;
            default: throw new InvalidDataException();
        }
        Require(n>=0 && n<=r.BaseStream.Length-r.BaseStream.Position);
        r.BaseStream.Position+=n;
    }

    static string Name(BinaryReader r) {
        int n=r.ReadInt32();
        Require(n>=0 && n<=1024);
        return Encoding.ASCII.GetString(r.ReadBytes(n));
    }

    internal static bool Check(byte[] file) {
        byte[] raw=Unpack(file);
        var sections=new Dictionary<string,MemoryStream>();
        using (var r=new BinaryReader(new MemoryStream(raw))) {
            r.BaseStream.Position=BitConverter.ToInt64(raw,16);
            Require(Encoding.ASCII.GetString(r.ReadBytes(4))=="TOC0");
            int count=r.ReadInt32();
            Require(count>0 && count<=64);
            for (int i=0;i<count;++i) {
                string tag=Encoding.ASCII.GetString(r.ReadBytes(8)).TrimEnd('\0');
                int at=checked((int)r.ReadInt64()), size=checked((int)r.ReadInt64());
                Require(at>=40 && size>=0 && size<=raw.Length-at);
                sections.Add(tag,new MemoryStream(raw,at,size,false));
            }
        }
        Require(Name(new BinaryReader(sections["CLAS"]))=="TPlayerProfileRTTIWargame");
        var prop=new BinaryReader(sections["PROP"]);
        int field=-1, total=0;
        while (prop.BaseStream.Position<prop.BaseStream.Length) {
            string name=Name(prop);
            if (prop.ReadInt32()==0 && name==Field) {
                Require(field<0);
                field=total;
            }
            ++total;
        }
        Require(field>=0);
        var obj=new BinaryReader(sections["OBJE"]);
        Require(obj.ReadInt32()==0);
        bool ok=false, found=false;
        var seen=new HashSet<uint>();
        for (uint key=obj.ReadUInt32(); key!=0xabababab; key=obj.ReadUInt32()) {
            Require(key<total && seen.Add(key));
            if (key!=field) {
                Skip(obj,0);
                continue;
            }
            Require(obj.ReadInt32()==18);
            int packs=obj.ReadInt32();
            Require(packs>=0);
            for (int i=0;i<packs;++i) {
                Require(obj.ReadInt32()==26);
                bool match=BitConverter.ToString(obj.ReadBytes(16))==Pack;
                Require(obj.ReadInt32()==17 && !(match && found));
                found |= match;
                int entries=obj.ReadInt32();
                Require(entries>=0);
                for (int j=0;j<entries;++j) {
                    Require(obj.ReadInt32()==1);
                    byte flag=obj.ReadByte();
                    if (match && j==0) ok=flag!=0;
                }
            }
        }
        return ok;
    }

    static string Locate() {
        string steam=Registry.GetValue(@"HKEY_CURRENT_USER\Software\Valve\Steam","SteamPath",null) as string;
        if (String.IsNullOrEmpty(steam)) steam=Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86),"Steam");
        string data=Path.Combine(steam,"userdata");
        if (!Directory.Exists(data)) return null;
        var files=Directory.GetDirectories(data).Select(d=>Path.Combine(d,"251060","remote",Profile))
            .Where(File.Exists).Take(2).ToArray();
        return files.Length==1 ? files[0] : null;
    }

    [STAThread]
    static void Main(string[] args) {
        const string title="RD0563  |  未竟之事 · 前置进度检查";
        string result;
        try {
            string path=args.Length==1 ? args[0] : null;
            if (args.Length==0) {
                try { path=Locate(); }
                catch (System.Security.SecurityException) { }
                catch (UnauthorizedAccessException) { }
            }
            if (String.IsNullOrEmpty(path)) {
                using (var dialog=new OpenFileDialog {
                    Title="请选择当前 Mod 档案  Steam\\userdata\\账号\\251060\\remote\\"+Profile,
                    Filter=Profile+"|"+Profile
                }) {
                    if (dialog.ShowDialog()!=DialogResult.OK) return;
                    path=dialog.FileName;
                }
            }
            Require(String.Equals(Path.GetFileName(path),Profile,StringComparison.OrdinalIgnoreCase));
            Require(new FileInfo(path).Length<=32*1024*1024);
            result=Check(File.ReadAllBytes(path))
                ? "PASS　档案有《攀登纳罗达峰》成功记录。\n此项前置条件已满足。若仍为灰色，请核对使用的档案和版本。"
                : "LOCKED　档案缺少《攀登纳罗达峰》成功记录。\n这会使 RD0563 的《未竟之事》变灰。";
        } catch (Exception) {
            result="UNKNOWN　无法确认档案状态。请退出游戏，把当前的 "+Profile+" 拖到检查器上重试。";
        }
        MessageBox.Show(result+"\n\n请在 Mod 启用时检查。只需反馈首行结果，无需发送档案。",title);
    }
}
