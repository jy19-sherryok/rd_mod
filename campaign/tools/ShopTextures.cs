// Rasterize the local source photographs to the two native reinforcement slots.
using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;
using System.Collections.Generic;

class ShopTextures {
    // Ignore narrow dark seams which connect a pocket or strap to the backdrop.
    static void Sweep(int[] d,int w,int h,int step) {
        int i=step==1 ? 0 : d.Length-1;
        for(;i>=0 && i<d.Length;i+=step) {
            if(d[i]==0) continue;
            bool row=i/w==(i-step)/w && i!=0;
            int j=i-step*w;
            if(row) d[i]=Math.Min(d[i],d[i-step]+3);
            if(j<0 || j>=d.Length) continue;
            d[i]=Math.Min(d[i],d[j]+3);
            if(row) d[i]=Math.Min(d[i],d[j-step]+4);
            if(i/w==(i+step)/w && i!=0) d[i]=Math.Min(d[i],d[j+step]+4);
        }
    }

    // Only key black connected to the outside. Dark uniforms and cockpit details
    // inside the figure must remain opaque on top of the left-hand scene.
    static Rectangle Silhouette(Bitmap src) {
        int w=src.Width, h=src.Height;
        var bits=src.LockBits(new Rectangle(0,0,w,h),ImageLockMode.ReadWrite,PixelFormat.Format32bppArgb);
        byte[] data=new byte[w*h*4];
        Marshal.Copy(bits.Scan0,data,0,data.Length);
        var queue=new Queue<int>();
        Action<int> visit = i => {
            int pos=i*4;
            int v=Math.Max(data[pos],Math.Max(data[pos+1],data[pos+2]));
            if(data[pos+3]!=255 || v>17) return;
            data[pos+3]=(byte)Math.Max(0,(v-8)*24);
            if(v<=9) queue.Enqueue(i);
        };
        for(int x=0;x<w;x++){ visit(x); visit((h-1)*w+x); }
        for(int y=0;y<h;y++){ visit(y*w); visit(y*w+w-1); }
        while(queue.Count!=0) {
            int i=queue.Dequeue();
            if(i>=w) visit(i-w);
            if(i<w*(h-1)) visit(i+w);
            if(i%w>0) visit(i-1);
            if(i%w<w-1) visit(i+1);
        }
        var d=new int[w*h];
        for(int i=0;i<d.Length;i++) d[i]=data[i*4+3]==255 ? 0 : 10000;
        Sweep(d,w,h,1); Sweep(d,w,h,-1);
        int radius=42;
        // Propagate the key only from large exterior regions, never from holes
        // inside the silhouette (e.g. the lenses of the night vision goggles).
        Action<int> exterior = i => {
            if(d[i]<=radius || d[i]==20000) return;
            d[i]=20000;
            queue.Enqueue(i);
        };
        for(int x=0;x<w;x++) exterior(x);
        for(int y=0;y<h;y++){ exterior(y*w); exterior(y*w+w-1); }
        while(queue.Count!=0) {
            int i=queue.Dequeue();
            if(i>=w) exterior(i-w);
            if(i<w*(h-1)) exterior(i+w);
            if(i%w>0) exterior(i-1);
            if(i%w<w-1) exterior(i+1);
        }
        for(int i=0;i<d.Length;i++) d[i]=d[i]==20000 ? 0 : 10000;
        Sweep(d,w,h,1); Sweep(d,w,h,-1);
        for(int i=0;i<d.Length;i++) {
            int a=i*4+3;
            data[a]=(byte)Math.Max(data[a],Math.Min(255,Math.Max(0,(d[i]-radius)*30)));
        }
        int left=w,top=h,right=0;
        for(int i=0;i<w*h;i++) if(data[4*i+3]>220) {
            left=Math.Min(left,i%w); right=Math.Max(right,i%w); top=Math.Min(top,i/w);
        }
        Marshal.Copy(data,0,bits.Scan0,data.Length);
        src.UnlockBits(bits);
        return Rectangle.FromLTRB(Math.Max(0,left-3),Math.Max(0,top-3),Math.Min(w,right+4),h);
    }

    static void Main(string[] args) {
        foreach (var line in File.ReadLines(args[0])) {
            var p = line.Split('\t');
            int width = int.Parse(p[2]), height = int.Parse(p[3]);
            double zoom = int.Parse(p[4])/100.0;
            using (var photo = Image.FromFile(p[0]))
            using (var dst = new Bitmap(width, height, PixelFormat.Format32bppArgb)) {
                double scale = Math.Max((double)width/photo.Width, (double)height/photo.Height)*zoom;
                int w = (int)Math.Ceiling(photo.Width*scale), h = (int)Math.Ceiling(photo.Height*scale);
                var bounds = new Rectangle(0,0,width,height);
                using (var g = Graphics.FromImage(dst))
                using (var attr = new ImageAttributes())
                using (var shade = new LinearGradientBrush(bounds, Color.FromArgb(0,9,20,28),
                                                           Color.FromArgb(42,9,20,28),90f)) {
                    g.Clear(Color.FromArgb(42,52,60));
                    g.InterpolationMode = InterpolationMode.HighQualityBicubic;
                    g.PixelOffsetMode = PixelOffsetMode.Half;
                    attr.SetWrapMode(WrapMode.TileFlipXY);
                    if (p.Length>5 && p[5]=="speaker") {
                        g.Clear(Color.Transparent);
                        using(var src=new Bitmap(photo)) {
                            Rectangle r=Silhouette(src);
                            scale=Math.Min(640.0/r.Height,702.0/r.Width);
                            w=(int)Math.Round(r.Width*scale); h=(int)Math.Round(r.Height*scale);
                            g.DrawImage(src,new Rectangle(width-w,height-h,w,h),r.X,r.Y,r.Width,r.Height,GraphicsUnit.Pixel,attr);
                        }
                    } else {
                        g.DrawImage(photo,new Rectangle((width-w)/2,(height-h)/2,w,h),0,0,
                                    photo.Width,photo.Height,GraphicsUnit.Pixel,attr);
                        if(p.Length==5) g.FillRectangle(shade,bounds);
                    }
                }
                var data = dst.LockBits(bounds,ImageLockMode.ReadOnly,PixelFormat.Format32bppArgb);
                byte[] bytes = new byte[width*height*4];
                Marshal.Copy(data.Scan0,bytes,0,bytes.Length);
                dst.UnlockBits(data);
                File.WriteAllBytes(p[1],bytes);
            }
        }
    }
}
