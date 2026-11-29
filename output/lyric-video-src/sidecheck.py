import os,sys,numpy as np
import render2 as R
from camlib import project, cam_at
for o in R.objs:
    if o.u[2]!=0:
        row=[]
        for t in np.arange(5.0,6.45,0.1):
            P=np.array([[o.X,o.bottomY+0.5,o.z(t)+R.V*t]])+o.off
            uv,zc=project(P,t,scale=1.0)
            row.append(f"{t:.1f}:{int(uv[0,0]) if zc[0]>0 else 'x'}")
        print(o.text,o.ts,' '.join(row))
