import cv2, numpy as np
from scipy.ndimage import binary_fill_holes
F=np.load('work/gray.npy'); N,H,W=F.shape
PADR=300
ref=158
crop=F[ref,700:1060,440:720].astype(np.float32)
# housing: dark ring
d=(cv2.GaussianBlur(crop,(0,0),1.5)<95).astype(np.uint8)
n,lab,st,_=cv2.connectedComponentsWithStats(d,8)
l=1+np.argmax(st[1:,4]); ring=(lab==l)
ringp=np.pad(ring,((0,0),(0,2)),constant_values=False); ringp[:,-2:]=ring[:,-1:].repeat(2,1) if True else 0
# close against right border: treat border column between topmost and bottommost ring pixels as part of the ring
ys=np.where(ring[:,-1])[0]
if len(ys): ringp[ys.min():ys.max()+1,-2:]=True
full=binary_fill_holes(ringp)[:,:-2]
full=cv2.morphologyEx(full.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((9,9),np.uint8))
print('mirror px',full.sum(), 'ring', ring.sum())
cv2.imwrite('frames/mirror_tmpl.png',np.hstack([crop.astype(np.uint8),full*255]))
# template for matching: gradient magnitude of the crop near the ring
def grad(im):
    im=cv2.GaussianBlur(im.astype(np.float32),(0,0),2)
    gx=cv2.Sobel(im,cv2.CV_32F,1,0); gy=cv2.Sobel(im,cv2.CV_32F,0,1); return np.hypot(gx,gy)
tm=grad(crop)*cv2.dilate(ring.astype(np.uint8),np.ones((15,15),np.uint8))
# only the left part (always on-screen when mirror visible)
tw=150; tmL=tm[:,:tw]; fullL=full
np.save('work/mirror_mask.npy',full.astype(np.float32))
res={}
for i in range(146,201):
    g=grad(F[i]); g=np.pad(g,((0,0),(0,PADR)))
    r=cv2.matchTemplate(g[500:1200],tmL,cv2.TM_CCOEFF_NORMED)
    _,mx,_,loc=cv2.minMaxLoc(r)
    x=loc[0]; y=loc[1]+500
    res[i]=(x,y,mx)
    print(i,x,y,round(mx,2))
np.save('work/mirror_pos.npy',np.array([[i,*res[i]] for i in res]))
