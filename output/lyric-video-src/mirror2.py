import cv2, numpy as np
from scipy.ndimage import median_filter
F=np.load('work/gray.npy'); N,H,W=F.shape
occ=np.load('work/occ.npy')
P=np.load('work/mirror_pos.npy')
poly=np.array([(70,80),(100,73),(280,68),(600,60),(600,340),(280,302),(240,293),(180,276),(120,251),(82,226),(60,196),(50,150),(50,110),(57,90)],np.float32)
idx=P[:,0].astype(int); xs=median_filter(P[:,1],3); ys=median_filter(P[:,2],3); sc=P[:,3]
tiles=[]
for k,i in enumerate(idx):
    if not (157<=i<=186) or sc[k]<0.3: continue
    m=np.zeros((H,W),np.uint8)
    pts=(poly+[xs[k],ys[k]]).astype(np.int32)
    cv2.fillPoly(m,[pts],255,lineType=cv2.LINE_AA)
    m=cv2.GaussianBlur(m,(0,0),1.2)
    occ[i]=np.maximum(occ[i],m)
    if i in (158,165,175,185,192):
        im=cv2.cvtColor(F[i],cv2.COLOR_GRAY2BGR).astype(np.float32); o=occ[i].astype(np.float32)/255
        im[...,2]=im[...,2]*(1-o)+o*255; tiles.append(im[500:1100,360:720].astype(np.uint8))
np.save('work/occ.npy',occ)
cv2.imwrite('frames/occside.jpg',np.hstack(tiles))
