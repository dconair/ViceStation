import cv2, numpy as np, json
from scipy.ndimage import binary_fill_holes
from camlib import cam_at
F=np.load('work/gray.npy'); N,H,W=F.shape
IT=json.load(open('work/interior_T.json'))
C=json.load(open('work/cam.json')); ppx=np.array(C['ppx']); ppy=np.array(C['ppy'])
tm={n:np.load(f'work/tmask_{n}.npy') for n in 'AC'}
seg={}
for n in 'AC':
    for k,v in IT[n]['T'].items(): seg[int(k)]=(n,np.array(v))
occ=np.zeros((N,H,W),np.uint8)
def wiper_alpha(i,interior):
    # background = temporal median of neighbours aligned on the scene (camera translation)
    nb=[j for j in range(i-6,i+7) if 0<=j<N and j!=i and (j in seg)==(i in seg)]
    stack=[]
    for j in nb:
        M=np.float32([[1,0,ppx[i]-ppx[j]],[0,1,ppy[i]-ppy[j]]])
        stack.append(cv2.warpAffine(F[j],M,(W,H),borderMode=cv2.BORDER_REPLICATE))
    bg=np.median(np.stack(stack),0).astype(np.float32)
    L=F[i].astype(np.float32)
    a=np.clip((bg-L-12)/40,0,1)*(1-interior)
    # keep only large connected structures (wiper blades/arms), drop raindrops
    b=(a>0.25).astype(np.uint8)
    n,lab,st,_=cv2.connectedComponentsWithStats(b,8)
    keep=np.zeros_like(b)
    for l in range(1,n):
        x,y,w,h,area=st[l]
        if area>900 and max(w,h)>90: keep[lab==l]=1
    keep=cv2.dilate(keep,np.ones((9,9),np.uint8))
    return a*keep
for i in range(N):
    yw=abs(cam_at(i/30)[3])
    if i in seg and yw<1.0:
        n,T=seg[i]
        interior=cv2.warpAffine(tm[n],T[:2],(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
        # dark interior parts outside the template that are attached to it (e.g. wheel edge during fast moves)
        m=np.maximum(interior,wiper_alpha(i,interior))
    else:
        # whip / side view: threshold on the dark car body (pillar, door, mirror housing), fill enclosed parts (mirror glass)
        w=min(1.0,yw/30.0); thr=95-45*w; soft=30-14*w
        L=cv2.GaussianBlur(F[i],(0,0),1.0).astype(np.float32)
        d=np.clip((thr-L)/soft,0,1)
        hard=d>0.5
        n_,lab,st,_=cv2.connectedComponentsWithStats(hard.astype(np.uint8),8)
        big=np.zeros_like(hard)
        for l in range(1,n_):
            x,y,ww,hh,area=st[l]
            if area>2500: big|=lab==l
        filled=binary_fill_holes(big)
        m=np.maximum(d*cv2.dilate(big.astype(np.uint8),np.ones((7,7),np.uint8)),filled.astype(np.float32))
        if w<1.0 and i in seg:  # early part of a whip: still use template too
            n,T=seg[i]; m=np.maximum(m,cv2.warpAffine(tm[n],T[:2],(W,H),borderMode=cv2.BORDER_REPLICATE)*(1-w))
    m=cv2.GaussianBlur(m.astype(np.float32),(0,0),0.7)
    occ[i]=(np.clip(m,0,1)*255).astype(np.uint8)
    if i%30==0: print(i,flush=True)
np.save('work/occ.npy',occ)
# preview
sel=[0,35,60,100,140,148,152,160,170,180,190,196,205,230,262,290]
tiles=[]
for i in sel:
    im=cv2.cvtColor(F[i],cv2.COLOR_GRAY2BGR).astype(np.float32)
    o=occ[i].astype(np.float32)/255
    im[...,2]=np.clip(im[...,2]*(1-o)+o*255,0,255); im[...,1]*=(1-0.5*o)
    t=cv2.resize(im.astype(np.uint8),(180,320)); cv2.putText(t,str(i),(3,15),0,0.5,(0,255,0),1); tiles.append(t)
cv2.imwrite('frames/occ.jpg',np.vstack([np.hstack(tiles[:8]),np.hstack(tiles[8:])]))
