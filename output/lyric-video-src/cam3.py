import numpy as np, json, sys
from scipy.ndimage import median_filter, gaussian_filter1d
T=np.load('work/taillight.npy'); N=len(T)
C=json.load(open('work/cam.json'))
offx=float(sys.argv[1]) if len(sys.argv)>1 else 19; offy=float(sys.argv[2]) if len(sys.argv)>2 else 4
ppx=np.array(C['ppx'],float); ppy=np.array(C['ppy'],float)
def seg(a,b):
    idx=np.arange(a,b); x=T[a:b,1].copy(); y=T[a:b,2].copy(); ok=~np.isnan(x)
    x=np.interp(idx,idx[ok],x[ok]); y=np.interp(idx,idx[ok],y[ok])
    x=gaussian_filter1d(median_filter(x,3,mode='nearest'),0.8,mode='nearest'); y=gaussian_filter1d(median_filter(y,3,mode='nearest'),0.8,mode='nearest')
    ppx[a:b]=x-offx; ppy[a:b]=y-offy
seg(0,147); seg(203,N)
for i in range(147,203):
    w=(i-146)/(203-146); w=w*w*(3-2*w)
    ppx[i]=ppx[146]*(1-w)+ppx[203]*w; ppy[i]=ppy[146]*(1-w)+ppy[203]*w
C['ppx']=ppx.tolist(); C['ppy']=ppy.tolist(); C['roll']=[0.0]*N
json.dump(C,open('work/cam3.json','w'))
