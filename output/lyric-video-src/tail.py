import cv2, numpy as np, subprocess, json
W,H=720,1280
p=subprocess.Popen(['ffmpeg','-v','error','-i','work/in.mov','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
OCC=np.load('work/occ.npy',mmap_mode='r')
C=json.load(open('work/cam.json'))
res=[]; i=0; prev=None
while True:
    b=p.stdout.read(W*H*3)
    if len(b)<W*H*3: break
    im=np.frombuffer(b,np.uint8).reshape(H,W,3).astype(np.int32)
    R,G,B=im[...,0],im[...,1],im[...,2]
    red=np.clip((R-np.maximum(G,B)-35),0,None).astype(np.float32)
    red[np.asarray(OCC[i])>40]=0
    red[:400]=0; red[900:]=0
    red=cv2.GaussianBlur(red,(0,0),4)
    # pick the strongest blob near previous position
    if prev is not None:
        yy,xx=np.mgrid[0:H,0:W]; w=np.exp(-((xx-prev[0])**2+(yy-prev[1])**2)/(2*90**2))
        sc=red*w
    else: sc=red
    _,mx,_,loc=cv2.minMaxLoc(sc)
    if mx>3:
        x0,y0=loc; r=35
        sub=red[max(0,y0-r):y0+r,max(0,x0-60):x0+60]
        ys,xs=np.mgrid[max(0,y0-r):min(H,y0+r),max(0,x0-60):min(W,x0+60)]
        wsum=sub.sum(); cx=(xs*sub).sum()/wsum; cy=(ys*sub).sum()/wsum
        res.append([i,cx,cy,float(mx)]); prev=(cx,cy)
    else: res.append([i,np.nan,np.nan,float(mx)])
    i+=1
res=np.array(res); np.save('work/taillight.npy',res)
for r in res[::5]: print(int(r[0]),np.round(r[1:],1))
