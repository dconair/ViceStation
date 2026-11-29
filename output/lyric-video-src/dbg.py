import numpy as np, cv2
from camlib import *
F=np.load('work/gray.npy')
tiles=[]
for i in range(0,N,10):
    t=i/FPS; im=cv2.cvtColor(F[i],cv2.COLOR_GRAY2BGR)
    for X in (-7,7,-40,40):
        for k in range(0,40):
            Zw=k*8.0
            P=np.array([[X,-1.3,Zw],[X,0.5,Zw]])
            uv,zc=project(P,t)
            if zc.min()>1: cv2.line(im,tuple(map(int,uv[0])),tuple(map(int,uv[1])),(0,0,255) if abs(X)<10 else (255,0,0),2)
    px,py,r,yw=cam_at(t); cv2.drawMarker(im,(int(px),int(py)),(0,255,0),cv2.MARKER_CROSS,40,2)
    cv2.putText(im,f"{t:.2f} yaw{yw:.0f}",(10,40),0,1.2,(0,255,0),2)
    tiles.append(cv2.resize(im[200:1100],(180,225)))
rows=[np.hstack(tiles[j:j+10]) for j in range(0,30,10)]
cv2.imwrite('frames/dbg.jpg',np.vstack(rows))
