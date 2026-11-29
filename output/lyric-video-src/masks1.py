import cv2, numpy as np, json
F=np.load('work/gray.npy'); N,H,W=F.shape
tr=json.load(open('work/track2.json'))
def A3(M): return np.vstack([np.array(M),[0,0,1]])
step={x['i']:(A3(x['M']) if x['M'] is not None else np.eye(3)) for x in tr}
SEG={'A':(0,146,100),'C':(200,298,250)}
res={}
for name,(a,b,ref) in SEG.items():
    T={ref:np.eye(3)}
    for i in range(ref+1,b): T[i]=step[i]@T[i-1]
    for i in range(ref-1,a-1,-1): T[i]=np.linalg.inv(step[i+1])@T[i+1]
    # median of stabilised frames
    def stab(i,TT): return cv2.warpAffine(F[i],np.linalg.inv(TT[i])[:2],(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    med=np.median(np.stack([stab(i,T) for i in range(a,b,2)]),0).astype(np.uint8)
    # ECC refine each frame against the median on the lower (interior) region
    roi=np.zeros((H,W),np.uint8); roi[int(H*0.55):]=255
    T2={}
    for i in range(a,b):
        warp=T[i][:2].astype(np.float32)
        try:
            # ECC finds warp mapping template->input: input(x)=template(W x)?; use inverse convention
            Wm=T[i][:2].astype(np.float32)
            cc,Wm=cv2.findTransformECC(med,F[i],Wm,cv2.MOTION_EUCLIDEAN,(cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT,60,1e-5),roi,5)
            T2[i]=A3(Wm); ok=cc
        except cv2.error as e:
            T2[i]=T[i]; ok=-1
        if i%10==0: print(name,i,round(float(ok),3),np.round(T2[i][:2,2],1),np.round(T[i][:2,2],1))
    med2=np.median(np.stack([stab(i,T2) for i in range(a,b,2)]),0).astype(np.uint8)
    cv2.imwrite(f'work/med_{name}.png',med2)
    res[name]={'T':{i:T2[i].tolist() for i in T2},'ref':ref}
json.dump(res,open('work/interior_T.json','w'))
