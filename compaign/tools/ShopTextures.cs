// Rasterize the local source photographs to the two native reinforcement slots.
using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;

class ShopTextures {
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
                    g.DrawImage(photo,new Rectangle((width-w)/2,(height-h)/2,w,h),0,0,
                                photo.Width,photo.Height,GraphicsUnit.Pixel,attr);
                    g.FillRectangle(shade,bounds);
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
