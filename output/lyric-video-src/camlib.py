import json, numpy as np
from scipy.interpolate import PchipInterpolator
import os
C=json.load(open(os.environ.get('CAMJSON','work/cam.json')))
N=len(C['ppx']); FPS=30.0
yk=C['yawkeys']; yi=PchipInterpolator([a for a,b in yk],[b for a,b in yk])
ppx=np.array(C['ppx']); ppy=np.array(C['ppy']); roll=np.array(C['roll'])*0.0
F720=940.0
V=20.0  # m/s
def cam_at(t):
    fi=np.clip(t*FPS,0,N-1); i0=int(np.floor(fi)); i1=min(i0+1,N-1); w=fi-i0
    px=ppx[i0]*(1-w)+ppx[i1]*w; py=ppy[i0]*(1-w)+ppy[i1]*w; r=roll[i0]*(1-w)+roll[i1]*w
    yw=float(yi(t)) if yk[0][0]<t<yk[-1][0] else 0.0
    return px,py,r,yw
def project(P,t,scale=1.0):
    """P: (n,3) world (X right, Y up rel. eye, Z forward world). returns (n,2) px, Zc"""
    px,py,r,yw=cam_at(t)
    X=P[:,0]; Y=P[:,1]; Z=P[:,2]-V*t
    a=np.radians(yw)
    Xc=X*np.cos(a)-Z*np.sin(a); Zc=X*np.sin(a)+Z*np.cos(a); Yc=Y
    f=F720*scale
    u=f*Xc/np.maximum(Zc,1e-3); v=-f*Yc/np.maximum(Zc,1e-3)
    rr=np.radians(r); cu=u*np.cos(rr)-v*np.sin(rr); cv=u*np.sin(rr)+v*np.cos(rr)
    return np.stack([px*scale+cu,py*scale+cv],1), Zc
