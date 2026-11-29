import numpy as np, cv2, sys
from camlib import *
F=np.load('work/gray.npy',mmap_mode='r')
XS=[(-4.5,(255,0,0)),(-0.7,(0,0,255)),(3.1,(0,255,255))]
sel=[int(x) for x in sys.argv[1].split(',')]
tiles=[]
for i in sel:
    t=i/FPS; im=cv2.cvtColor(np.array(F[i]),cv2.COLOR_GRAY2BGR)
    for X,c in XS:
        Z=np.linspace(V*t+2,V*t+150,300)
        P=np.stack([np.full_like(Z,X),np.full_like(Z,-1.25),Z],1)
        uv,zc=project(P,t); pts=uv[zc>0.3].astype(np.int32)
        cv2.polylines(im,[pts],False,c,1,cv2.LINE_AA)
    cv2.putText(im,str(i),(5,500),0,0.8,(0,255,0),2)
    tiles.append(cv2.resize(im[580:860,60:720],(495,210)))
rows=[np.hstack(tiles[j:j+4]) for j in range(0,len(tiles),4)]
cv2.imwrite('frames/lanes2.jpg',np.vstack(rows))
