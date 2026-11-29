import cv2, numpy as np, json
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import median_filter
F=np.load('work/gray.npy'); N,H,W=F.shape
cl=cv2.createCLAHE(3.0,(8,8))
def est(a,b,y0,y1):
    m=np.zeros((H,W),np.uint8); m[int(H*y0):int(H*y1)]=255
    a2=cl.apply(a); b2=cl.apply(b)
    pts=cv2.goodFeaturesToTrack(a2,300,0.005,8,mask=m)
    if pts is None or len(pts)<10: return np.zeros(2),0.0
    q,st,_=cv2.calcOpticalFlowPyrLK(a2,b2,pts,None,winSize=(41,41),maxLevel=4)
    g=st.ravel()==1
    p0=pts.reshape(-1,2)[g]; p1=q.reshape(-1,2)[g]
    M,inl=cv2.estimateAffinePartial2D(p0,p1,method=cv2.RANSAC,ransacReprojThreshold=2.0)
    d=np.median(p1-p0,0)
    rot=np.degrees(np.arctan2(M[1,0],M[0,0])) if M is not None else 0
    return d,rot
dx=np.zeros(N); dy=np.zeros(N); dr=np.zeros(N)
for i in range(1,N):
    d,_=est(F[i-1],F[i],0.33,0.58); dd,r=est(F[i-1],F[i],0.62,1.0)
    dx[i]=0.7*d[0]+0.3*dd[0]; dy[i]=0.7*d[1]+0.3*dd[1]; dr[i]=r
dr=np.clip(median_filter(dr,3),-1,1)
cx=np.cumsum(dx); cy=np.cumsum(dy); cr=np.cumsum(dr)
key={140:(410,635),205:(470,650),290:(420,660)}
PA=(0,146); PC=(201,N)
ppx=np.zeros(N); ppy=np.zeros(N); roll=np.zeros(N)
# segment A anchored at 140
for i in range(PA[0],PA[1]):
    ppx[i]=410+cx[i]-cx[140]; ppy[i]=635+cy[i]-cy[140]; roll[i]=cr[i]-cr[140]
# segment C: anchored at 205 and 290 with linear drift correction
for i in range(PC[0],PC[1]):
    ex=(470+cx[i]-cx[205]); ey=(650+cy[i]-cy[205])
    # drift at 290
    drx=(420+cx[290]-cx[290])-(470+cx[290]-cx[205]); dry=660-(650+cy[290]-cy[205])
    w=np.clip((i-205)/(290-205),0,None)
    ppx[i]=ex+drx*w; ppy[i]=ey+dry*w; roll[i]=cr[i]-cr[205]
# pan: interpolate
for i in range(PA[1],PC[0]):
    w=(i-PA[1]+1)/(PC[0]-PA[1]+1); w=w*w*(3-2*w)
    ppx[i]=ppx[PA[1]-1]*(1-w)+ppx[PC[0]]*w; ppy[i]=ppy[PA[1]-1]*(1-w)+ppy[PC[0]]*w
    roll[i]=roll[PA[1]-1]*(1-w)+roll[PC[0]]*w
yk=[(4.83,0),(4.9,3),(5.0,30),(5.1,52),(5.2,64),(5.3,70),(5.5,74),(5.8,79),(6.0,77),(6.2,72),(6.3,66),(6.4,52),(6.5,32),(6.6,10),(6.7,0)]
yi=PchipInterpolator([a for a,b in yk],[b for a,b in yk])
def yaw(t): return float(yi(t)) if 4.83<t<6.7 else 0.0
out={'ppx':ppx.tolist(),'ppy':ppy.tolist(),'roll':roll.tolist(),'yawkeys':yk}
json.dump(out,open('work/cam.json','w'))
for i in range(0,N,10): print(i, round(ppx[i]), round(ppy[i]), round(roll[i],2))
