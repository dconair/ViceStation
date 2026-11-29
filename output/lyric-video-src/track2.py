import cv2, numpy as np, json
F=np.load('work/gray.npy'); N,H,W=F.shape
mask=np.zeros((H,W),np.uint8); mask[int(H*0.62):,:]=255
res=[]
for i in range(1,N):
    a,b=F[i-1],F[i]
    pts=cv2.goodFeaturesToTrack(a,400,0.01,10,mask=mask)
    M=None;n=0
    if pts is not None and len(pts)>8:
        q,st,err=cv2.calcOpticalFlowPyrLK(a,b,pts,None,winSize=(31,31),maxLevel=4)
        q2,st2,_=cv2.calcOpticalFlowPyrLK(b,a,q,None,winSize=(31,31),maxLevel=4)
        g=(st.ravel()==1)&(st2.ravel()==1)&(np.linalg.norm((q2-pts).reshape(-1,2),axis=1)<1.0)
        if g.sum()>8:
            M,inl=cv2.estimateAffinePartial2D(pts[g],q[g],method=cv2.RANSAC,ransacReprojThreshold=1.5)
            n=int(inl.sum()) if inl is not None else 0
    if M is None or n<8: M=None
    res.append({'i':i,'M':None if M is None else M.tolist(),'inl':n})
    if M is not None: print(i,f"{i/30:.2f}",n,np.round(M[:,2],1),round(float(np.degrees(np.arctan2(M[1,0],M[0,0]))),2))
    else: print(i,f"{i/30:.2f}",'FAIL')
json.dump(res,open('work/track2.json','w'))
