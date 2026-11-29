import cv2, numpy as np
from scipy.ndimage import median_filter, binary_fill_holes, label
H,W=1280,720
def boundary(m, y0, y1, drop):
    m=cv2.GaussianBlur(m.astype(np.float32),(0,0),2)
    ys=np.zeros(W)
    for x in range(W):
        col=m[:,x]; ref=np.median(col[y0-40:y0])
        idx=np.where(col[y0:y1]<ref-drop)[0]
        ys[x]=y0+idx[0] if len(idx) else y1
    ys=median_filter(ys,31,mode='nearest')
    ys=cv2.GaussianBlur(ys.reshape(1,-1).astype(np.float32),(0,0),6).ravel()
    return ys
out={}
for n,(y0,y1,drop) in {'A':(745,860,14),'C':(800,900,14)}.items():
    m=cv2.imread(f'work/med_{n}.png',0)
    ys=boundary(m,y0,y1,drop)
    yy=np.arange(H)[:,None]
    mask=(yy>=ys[None,:]-0.5).astype(np.float32)
    # dark blobs touching the top border (rear-view mirror etc.)
    dark=(m<70).astype(np.uint8)
    lab,nl=label(dark)
    top=set(np.unique(lab[0]))-{0}
    for l in top:
        comp=lab==l
        if comp.sum()>300: mask=np.maximum(mask,binary_fill_holes(comp).astype(np.float32))
    mask=cv2.GaussianBlur(mask,(0,0),0.8)
    np.save(f'work/tmask_{n}.npy',mask)
    vis=cv2.cvtColor(m,cv2.COLOR_GRAY2BGR).astype(np.float32)
    vis[...,2]=np.clip(vis[...,2]+mask*120,0,255)
    for x in range(W): vis[int(ys[x]),x]=(0,255,0)
    cv2.imwrite(f'frames/tm_{n}.png',vis[650:1000].astype(np.uint8))
    cv2.imwrite(f'frames/tmfull_{n}.png',cv2.resize(vis.astype(np.uint8),(360,640)))
