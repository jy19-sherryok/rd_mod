using System;

internal static class DownloadRegression {
    static void Check(bool ok) {if(!ok)throw new Exception("download regression");}
    static void Main() {
        var d=new DownloadStats();
        Check(!d.Read("正在校验文件…") && !d.Read("RD_BYTES -1 100 0"));
        Check(d.Read("RD_BYTES 0 4294967296 0") && d.Percent==0 && d.Remaining=="估算中");
        Check(d.Read("RD_BYTES 1048576 4294967296 1000") && d.Remaining=="1:08:15");
        Check(DownloadStats.Size(d.Rate)=="1 MiB" && DownloadStats.Size(d.Total)=="4 GiB");
        Check(!d.Read("RD_BYTES 0 4294967296 2000") && !d.Read("RD_BYTES 1048577 2 2000"));
        Check(d.Read("RD_BYTES 2147483648 4294967296 2000") && d.Percent==50);
        Check(d.Read("RD_BYTES 4294967295 4294967296 3000") && d.Percent==99);
        Check(d.Read("RD_BYTES 4294967296 4294967296 4000") && d.Remaining=="00:00" && d.Percent==100);
        d=new DownloadStats();
        Check(d.Read("RD_BYTES 0 0 0") && d.Percent==100);
        Console.WriteLine("PASS: progress, speed, ETA, large and empty downloads, invalid messages");
    }
}
