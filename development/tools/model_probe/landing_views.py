from PIL import Image, ImageDraw
import numpy as np
from pathlib import Path
import sys

R = Path(__file__).resolve().parents[2]/"build"/"landing26"

def show(tri,name,w=330,shade=None,large=False):
    from numba import njit
    @njit
    def raster(t, colors, frame, depth):
        h,w=depth.shape
        for n in range(len(t)):
            a,b,c=t[n]
            u=b-a
            v=c-a
            det=u[0]*v[1]-v[0]*u[1]
            if det>=-1e-6:continue
            for y in range(max(0,int(min(a[1],b[1],c[1]))),min(h,1+int(max(a[1],b[1],c[1])))):
                for x in range(max(0,int(min(a[0],b[0],c[0]))),min(w,1+int(max(a[0],b[0],c[0])))):
                    i=((x-a[0])*v[1]-(y-a[1])*v[0])/det
                    j=((y-a[1])*u[0]-(x-a[0])*u[1])/det
                    if i>=0 and j>=0 and i+j<=1:
                        z=a[2]+i*u[2]+j*v[2]
                        if z>depth[y,x]:
                            depth[y,x]=z
                            frame[y,x]=colors[n]
    h=round(w*.58)
    frames=[(0,0),(180,0),(90,0),(-90,0),(-90,90),(-90,-90)]
    frames+=[(a,b) for b in ([25,-16,7,60] if large else [25,-16]) for a in [35,145,215,325]]
    out=Image.new("RGB",(w*2,h*(len(frames)//2)),(25,34,42))
    tri=tri.astype(float)
    tri-=.5*(tri.min((0,1))+tri.max((0,1)))
    scale=min(w*.9/np.ptp(tri[:,:,0]),h*.85/max(np.ptp(tri[:,:,1]),np.ptp(tri[:,:,2])))
    for n,(az,el) in enumerate(frames):
        a,b=np.deg2rad([az,el])
        v=np.array([np.cos(a)*np.cos(b),np.sin(a)*np.cos(b),np.sin(b)])
        right=np.array([-np.sin(a),np.cos(a),0])
        down=np.cross(right,v)
        t=tri@np.stack([right,down,v]).T
        normal=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        normal/=np.maximum(1e-10,np.linalg.norm(normal,axis=1))[:,None]
        colors=np.clip((.53+.47*(normal@[.4,.6,-.65]))[:,None]*(np.array([203,218,226]) if shade is None else shade),0,255)
        frame=np.full((h,w,3),[23,31,40],dtype='uint8')
        raster(t*(scale if n<6 else min(w*.94/np.ptp(t[:,:,0]),h*.88/np.ptp(t[:,:,1])))+[w/2,h/2,0],colors,frame,np.full((h,w),-1.e6))
        img=Image.fromarray(frame)
        ImageDraw.Draw(img).text((6,4),str((az,el)),fill='white')
        out.paste(img,(w*(n%2),h*(n//2)))
    out.save(R/(name+'.png'))
if __name__=="__main__":
    for key in sys.argv[1:]:
        a=np.load(R/(key+".npz"))
        v=a['v']
        if key.endswith('/raw'):
            v=np.stack([-v[:,:,1],v[:,:,0],v[:,:,2]],axis=-1)
        show(v,key.replace('/','-'),235)
