"""Local source/FBX/reimport inspections for Strait. No retail asset writes."""
from strait_mesh import *
from batch46_checks import audit,overview
from strait_sources import WS

def examine(k,step):
    f=OUT/k
    a=np.load(f/('prepared.npz' if step=='check' else 'saved.npz'))
    v=a['v']
    i=np.unique(a['parts' if step=='check' else 'g'],return_inverse=True)[1].ravel()
    if step=='check':
        tex=np.asarray(Image.open(ART/(k+'_paint.png')))
        uv=((a['t'].mean(1)*[1,-1]+[0,1])*(len(tex)-1)).clip(0,len(tex)-1).astype(int)
        c=tex[uv[:,1],uv[:,0]]
    else:c=None
    audit(v,i,k,f/step,w=336,h=195,shade=c)
    print('INSPECT',k,step,len(v),np.ptp(v,(0,1)).round(3),flush=True)

if __name__=='__main__':
    op,*keys=sys.argv[1:]
    if op=='import':
        import strait_import as imp
        imp.mod=imp.source.parent/'strait_work53'
        imp.run(keys)
    elif op=='stage':
        import batch46_import as bridge
        bridge.KEYS=keys
        bridge.stage('fa53c0de')
    else:
        for k in keys:examine(k,op)
        overview(keys,op)
