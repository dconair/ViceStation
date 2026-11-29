import numpy as np, cv2, sys
from camlib import *
F=np.load('work/gray.npy')
HC=float(sys.argv[1]); XS=[float(x) for x in sys.argv[2].split(',')]
tiles=[]
for i in [0,60,140,170,205,250,290]:
    t=i/FPS; im=cv2.cvtColor(F[i],cv2.COLOR_GRAY2BGR)
    for X in XS:
        Z=np.linspace(V*t+0.5,V*t+200,200)
        P=np.stack([np.full_like(Z,X),np.full_like(Z,-HC),Z],1)
        uv,zc=project(P,t)
        pts=uv[zc>0.3].astype(np.int32)
        cv2.polylines(im,[pts],False,(0,0,255),2)
    tiles.append(cv2.resize(im,(300,533)))
cv2.imwrite('frames/lanes.jpg',np.hstack(tiles))
