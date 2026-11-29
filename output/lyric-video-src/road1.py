# 1) frame-to-frame motion of the far scene (excluding car interior + wipers via occ matte)
import cv2, numpy as np, json
F=np.load('work/gray.npy'); N,H,W=F.shape
OCC=np.load('work/occ.npy',mmap_mode='r')
C=json.load(open('work/cam.json')); ppy0=np.array(C['ppy'])
cl=cv2.createCLAHE(3.0,(8,8))
mot=np.zeros((N,3))  # dx,dy,dtheta(rad) from i-1 to i
inl=np.zeros(N)
for i in range(1,N):
    a=cl.apply(F[i-1]); b=cl.apply(F[i])
    m=np.zeros((H,W),np.uint8)
    y1=int(min(H*0.62,ppy0[i]+180)); m[int(H*0.28):y1]=255
    bad=cv2.dilate((np.asarray(OCC[i-1])>20).astype(np.uint8),np.ones((25,25),np.uint8))
    m[bad>0]=0
    pts=cv2.goodFeaturesToTrack(a,400,0.004,8,mask=m)
    if pts is None or len(pts)<12: continue
    q,st,_=cv2.calcOpticalFlowPyrLK(a,b,pts,None,winSize=(31,31),maxLevel=4)
    q2,st2,_=cv2.calcOpticalFlowPyrLK(b,a,q,None,winSize=(31,31),maxLevel=4)
    g=(st.ravel()==1)&(st2.ravel()==1)&(np.linalg.norm((q2-pts).reshape(-1,2),axis=1)<0.8)
    if g.sum()<10: continue
    M,ii=cv2.estimateAffinePartial2D(pts[g],q[g],method=cv2.RANSAC,ransacReprojThreshold=1.5)
    if M is None: continue
    mot[i]=[M[0,2],M[1,2],np.arctan2(M[1,0],M[0,0])]; inl[i]=ii.sum()
np.save('work/scene_motion.npy',np.c_[mot,inl])
for i in range(0,N,6): print(i,np.round(mot[i,:2],1),round(np.degrees(mot[i,2]),2),int(inl[i]))
