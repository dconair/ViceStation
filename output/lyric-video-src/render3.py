import numpy as np, cv2, subprocess, sys, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy.interpolate import PchipInterpolator
from camlib import project, cam_at, V, N, FPS
OUT_W,OUT_H=1080,1920; S=OUT_W/720.0
FONT='fonts/Anton-Regular.ttf'; FS=200
font=ImageFont.truetype(FONT,FS)
hb=font.getbbox('H'); CAP=hb[3]-hb[1]
PAD=70; HC=1.25   # camera height above road
OFF=40.0; DROP=45.08-OFF
LANE={'L':-3.7,'M':0.0,'R':3.2}
import os
SIDE_X1=float(os.environ.get('SX1',6.0)); SIDE_H1=float(os.environ.get('SH1',1.1)); SIDE_T1=float(os.environ.get('ST1',5.42)); SIDE_V1=float(os.environ.get('SV1',8.0))
SIDE_X2=float(os.environ.get('SX2',10.0)); SIDE_H2=float(os.environ.get('SH2',1.6)); SIDE_T2=float(os.environ.get('ST2',6.0)); SIDE_V2=float(os.environ.get('SV2',14.0))

def word_tex(w):
    bb=font.getbbox(w); tw=bb[2]-bb[0]
    Wt=tw+2*PAD; Ht=FS+2*PAD
    A=Image.new('L',(Wt,Ht),0); ImageDraw.Draw(A).text((PAD-bb[0],PAD),w,font=font,fill=255)
    a=np.asarray(A).astype(np.float32)/255
    sh=np.asarray(A.filter(ImageFilter.GaussianBlur(14))).astype(np.float32)/255
    gl=np.asarray(A.filter(ImageFilter.GaussianBlur(34))).astype(np.float32)/255
    tex=np.dstack([a,np.clip(sh*1.6,0,1),np.clip(gl*1.8,0,1)])
    # reflection texture: flipped, vertically smeared, fading with distance from baseline
    base=PAD+hb[3]; top=PAD+hb[1]
    r=a[top:base+4][::-1].copy()
    r=cv2.GaussianBlur(r,(0,0),sigmaX=3,sigmaY=10)
    fade=np.linspace(1,0,r.shape[0])[:,None]**1.5
    r=r*fade
    rt=np.zeros((r.shape[0]+2*PAD,Wt),np.float32); rt[PAD:PAD+r.shape[0]]=r
    return tex,tw,top,base,rt

class Obj: pass
objs=[]
def car(rows, tmin=-99, lane=None, X=None, z=None, h=1.5, wmax=3.0, lift=0.12, facing='back', pulses=(), refl=True, glass=False):
    """A lyric 'vehicle': rows of (word, sung_time). Back face <= wmax metres wide (like the back of a car/truck)."""
    if isinstance(rows[0],tuple): rows=[rows]
    X=LANE[lane] if lane else X
    Xf=X if callable(X) else (lambda t,X=X: X)
    u=np.array([1.0,0,0]) if facing=='back' else np.array([0,0,-1.0])
    space=0.30*FS
    rt=[[word_tex(w) for w,_ in r] for r in rows]
    widths=[sum(t[1] for t in r)+space*(len(r)-1) for r in rt]
    if facing=='back': h=min(h, wmax/(max(widths)/CAP))
    k=h/CAP
    nrows=len(rows)
    for ri,(r,texs,tot) in enumerate(zip(rows,rt,widths)):
        yoff=(nrows-1-ri)*h*1.18
        x=-tot/2
        for (w,ts),(tex,tw,top,base,rtex) in zip(r,texs):
            o=Obj(); o.tmin=tmin; o.text=w; o.ts=ts; o.tex=tex; o.rtex=rtex; o.pulses=pulses; o.z=z; o.glass=glass
            o.off=u*((x+tw/2)*k)+np.array([0,yoff,0]); o.Xf=Xf; o.u=u; o.k=k; o.facing=facing; o.lx=(x+tw/2)*k; o.yoff=yoff
            o.bottomY=-HC+lift
            o.top=top; o.base=base; o.texW=tex.shape[1]; o.texH=tex.shape[0]; o.refl=refl and ri==nrows-1
            o.reflY=-(yoff)  # reflection mirrors about road
            objs.append(o); x+=tw+space
def lin(t_pass, vr, z_at_pass=0.0):
    return lambda t: z_at_pass+vr*(t_pass-t)
def keys(pairs):
    f=PchipInterpolator([a for a,b in pairs],[b for a,b in pairs],extrapolate=True)
    return lambda t: float(f(t))

# ---------------- choreography (video seconds; song = video + 40.0) ----------------
# build-up: slower traffic we overtake, alternating lanes
car([[('THE',-0.36)],[('TROUBLE',-0.1)]], lane='R', z=lin(1.35,11.0), h=1.1, wmax=3.2)
car([[('A',0.50),('WHOLE',0.66)],[('LOT',0.88),('OF',1.18)]], lane='L', z=lin(2.45,11.0), h=1.2)
car([('STRUGGLES',1.36)], lane='R', z=lin(2.85,11.5), h=1.3, wmax=3.4)
car([[('AND',2.02)],[('STRIFE',2.66)]], lane='L', z=lin(3.9,12.0), h=1.2, wmax=3.2)
# my lane, accelerating towards me -> crashes through the windshield right into the whip / drop
def lc(t0,t1,x0,x1):
    def f(t):
        w=min(1.0,max(0.0,(t-t0)/(t1-t0))); w=w*w*(3-2*w); return x0+(x1-x0)*w
    return f
car([[("SOMEBODY'S",4.14)],[('GONNA',4.84)]], X=lc(4.6,5.4,0.0,LANE['L']), h=1.3, wmax=4.3, lift=0.95,
    z=keys([(2.6,55),(3.4,34),(4.14,15),(4.6,8.8),(4.84,6.6),(5.3,2.5),(6.0,-6)]))
# side window: overtaken vehicles on the right, lyrics painted on their side
def centred(X,t_c,vr):
    """z(t) for a vehicle at lateral X whose centre crosses the frame centre at t_c"""
    from scipy.optimize import brentq
    px,py,r,yw=cam_at(t_c)
    def f(z0):
        uv,zc=project(np.array([[X,0,z0+V*t_c]]),t_c,1.0); return uv[0,0]-360.0
    z0=brentq(f,-5,40)
    return lin(t_c,vr,z0)
# these two overtake ME (faster than me) so the words read in the right order while they pass the side window
car([('TAKE',4.98),('ME',5.52)], X=SIDE_X1, facing='side', h=SIDE_H1, z=centred(SIDE_X1,SIDE_T1,-SIDE_V1))
car([('TAKE',5.80),('ME',6.08)], X=SIDE_X2, facing='side', h=SIDE_H2, z=centred(SIDE_X2,SIDE_T2,-SIDE_V2))
# back to the front: HOME in my lane, close, comes through the glass
car([('HOME',6.36)], tmin=6.2, X=lc(6.75,7.5,0.0,LANE['R']), h=1.9, wmax=3.6, z=keys([(6.0,16),(6.6,11.5),(7.0,8.2),(7.5,3.8),(8.0,-2)]))
car([('BABY',7.34)], lane='L', z=lin(8.65,11.5), h=1.6)
car([[('TAKE',7.73),('ME',8.08)],[('WHERE',8.24)]], lane='R', z=lin(9.55,11.5), h=1.2)
car([[('EVERYBODY',8.40)],[('BELONGS',8.70)]], lane='M', h=1.3, wmax=3.4, z=lin(10.95,8.5))

def wstate(o,t):
    dt=t-o.ts
    lit=0.0 if dt<0 else min(1.0,dt/0.06)
    pop=1.0+0.30*math.exp(-dt/0.09) if dt>=0 else 1.0
    glow=math.exp(-dt/0.30) if dt>=0 else 0.0
    for p in o.pulses:
        if t>=p: glow=max(glow,math.exp(-(t-p)/0.22)); pop=max(pop,1.0+0.15*math.exp(-(t-p)/0.08))
    return 0.28+0.72*lit, pop, glow

def corners(o,t,pop,refl=False):
    zc=o.z(t)
    k=o.k*pop
    # anchor: baseline centre on the road; pop scales around the baseline centre (stays on the road)
    X=o.Xf(t)
    if o.facing=='back':
        dx=(o.Xf(t+0.02)-o.Xf(t-0.02))/0.04; hd=math.atan2(dx,9.0)
        u=np.array([math.cos(hd),0,-math.sin(hd)])
    else: u=o.u
    base=np.array([X,o.bottomY,zc+V*t])+u*o.lx+np.array([0,o.yoff,0])
    up=np.array([0,1.0,0])
    cx=o.texW/2
    cs=[]
    if not refl:
        for px,py in [(0,0),(o.texW,0),(o.texW,o.texH),(0,o.texH)]:
            cs.append(base+u*((px-cx)*k)+up*((o.base-py)*k))
    else:
        H=o.rtex.shape[0]
        for px,py in [(0,0),(o.texW,0),(o.texW,H),(0,H)]:
            cs.append(base-np.array([0,2*(o.yoff+o.bottomY+HC),0])+u*((px-cx)*k)-up*((py-PAD)*k))
    return np.array(cs)

def warp_into(layer_list, tex, uv, weights):
    x0,y0=np.floor(uv.min(0)).astype(int)-2; x1,y1=np.ceil(uv.max(0)).astype(int)+2
    X0,Y0=max(x0,0),max(y0,0); X1,Y1=min(x1,OUT_W),min(y1,OUT_H)
    if X1<=X0 or Y1<=Y0 or (X1-X0)*(Y1-Y0)>OUT_W*OUT_H*1.0: return
    h,w=tex.shape[:2]
    src=np.float32([[0,0],[w,0],[w,h],[0,h]])
    Hm=cv2.getPerspectiveTransform(src,(uv-[X0,Y0]).astype(np.float32))
    wv=cv2.warpPerspective(tex,Hm,(X1-X0,Y1-Y0),flags=cv2.INTER_LINEAR,borderValue=0)
    if wv.ndim==2: wv=wv[...,None]
    for (L,mode),(c,wt) in zip(layer_list,weights):
        if wt<=0: continue
        reg=L[Y0:Y1,X0:X1]; v=wv[...,c]*wt
        if mode=='over': reg[:]=1-(1-reg)*(1-v)
        elif mode=='max': np.maximum(reg,v,out=reg)
        else: reg+=v

def render_text(t, L):
    A,Sh,Gl,R,G=L  # far-text, shadow, glow, reflection, glass(near, unoccluded) text
    for o in objs:
        if t<o.ts-3.5 or t<o.tmin: continue
        zc=o.z(t)
        if zc>75: continue
        if o.z(t)<-8: continue
        alpha,pop,glow=wstate(o,t)
        Q=corners(o,t,pop)
        uv,zq=project(Q,t,scale=S)
        zmin=zq.min()
        if zmin<0.25: continue
        dist=math.hypot(o.Xf(t),zc)
        fog=math.exp(-dist/52.0)
        fade_in=min(1.0,max(0.0,(48-zc)/18.0))*min(1.0,fog*1.6)
        # objects coming through the glass: fade at the very end
        near=min(1.0,max(0.0,(zmin-0.25)/0.6)) if o.glass else min(1.0,max(0.0,(zmin-0.8)/2.0))
        a=alpha*fade_in*near
        if a<0.01: continue
        # through the windshield (~0.9 m ahead): stop being occluded by the car interior
        inside=0.0
        if o.glass: inside=min(1.0,max(0.0,(2.2-zmin)/1.4))
        sh=a*(0.25+0.75*fog)
        if inside>0:
            warp_into([(A,'over'),(Sh,'max'),(Gl,'add'),(G,'over')],o.tex,uv,[(0,a*(1-inside)),(1,sh),(2,glow*a),(0,a*inside)])
        else:
            warp_into([(A,'over'),(Sh,'max'),(Gl,'add')],o.tex,uv,[(0,a),(1,sh),(2,glow*a)])
        if o.refl and o.u[0]!=0 or o.refl:
            Qr=corners(o,t,pop,refl=True); uvr,zr=project(Qr,t,scale=S)
            if zr.min()>0.5: warp_into([(R,'add')],o.rtex,uvr,[(0,a*(0.35+0.5*glow))])

def frames():
    p=subprocess.Popen(['ffmpeg','-v','error','-i','work/in.mov','-vf',f'scale={OUT_W}:{OUT_H}:flags=lanczos','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
    while True:
        b=p.stdout.read(OUT_W*OUT_H*3)
        if len(b)<OUT_W*OUT_H*3: break
        yield np.frombuffer(b,np.uint8).reshape(OUT_H,OUT_W,3)

SHUT=0.6/FPS
def max_motion(t):
    m=0
    for o in objs:
        if t<o.ts-3.5 or o.z(t)>75: continue
        a=corners(o,t-SHUT/2,1.0); b=corners(o,t+SHUT/2,1.0)
        ua,za=project(a,t-SHUT/2,S); ub,zb=project(b,t+SHUT/2,S)
        if min(za.min(),zb.min())<0.25: continue
        d=np.abs(ua-ub).max()
        if d<3000: m=max(m,d)
    return m
OCC=np.load('work/occ.npy',mmap_mode='r')
def yaw_rate(t):
    return abs(cam_at(t+0.02)[3]-cam_at(t-0.02)[3])/0.04
def compose(img,t,fi=0):
    bg=img.astype(np.float32)/255
    nsub=int(np.clip(math.ceil(max_motion(t)/5.0),1,28))
    Ls=[np.zeros((OUT_H,OUT_W),np.float32) for _ in range(5)]
    for s in range(nsub):
        ts=t if nsub==1 else t+(s/(nsub-1)-0.5)*SHUT
        Lt=[np.zeros((OUT_H,OUT_W),np.float32) for _ in range(5)]
        render_text(ts,Lt)
        for a,b in zip(Ls,Lt): a+=b
    A,Sh,Gl,R,G=[x/nsub for x in Ls]
    A=cv2.GaussianBlur(A,(0,0),0.8); G=cv2.GaussianBlur(G,(0,0),0.8)
    Lum=cv2.cvtColor(img,cv2.COLOR_RGB2GRAY).astype(np.float32)
    occ=cv2.resize(np.asarray(OCC[fi]),(OUT_W,OUT_H),interpolation=cv2.INTER_LINEAR).astype(np.float32)/255
    vis=1-occ
    wf=float(np.clip(1-(yaw_rate(t)-140)/160,0,1))
    A*=vis*wf; Sh=np.maximum(Sh*vis*wf, 0); Gl*=vis*wf; G*=vis*wf
    # reflections only on the road surface, below the horizon, not on the car interior
    R=cv2.GaussianBlur(R,(0,0),2.5)*vis*wf
    Sh=np.maximum(Sh, cv2.GaussianBlur(G,(0,0),12)*1.2)
    out=bg*(1-0.42*np.clip(Sh,0,1)[...,None])
    out=out+np.clip(R,0,1)[...,None]*0.38*np.array([1.0,0.98,0.95])
    out=out+Gl[...,None]*0.55*np.array([1.0,0.97,0.9])
    txt=np.array([1.0,0.985,0.96])
    A2=1-(1-A)*(1-np.clip(G,0,1))
    out=out*(1-A2[...,None])+txt*A2[...,None]
    if t>=DROP: out=out+0.30*math.exp(-(t-DROP)/0.09)
    return (np.clip(out,0,1)*255+0.5).astype(np.uint8)

if __name__=='__main__':
    if '--debug' in sys.argv:
        sel=[int(x) for x in sys.argv[sys.argv.index('--debug')+1].split(',')]
        tiles=[]
        for i,img in enumerate(frames()):
            if i in sel:
                tl=cv2.resize(compose(img,i/FPS,i),(270,480)); cv2.putText(tl,f"{i/FPS:.2f}",(5,20),0,0.6,(255,0,0),2); tiles.append(tl)
        rows=[np.hstack(tiles[j:j+8]+[np.zeros_like(tiles[0])]*(8-len(tiles[j:j+8]))) for j in range(0,len(tiles),8)]
        cv2.imwrite('frames/out_dbg.jpg',cv2.cvtColor(np.vstack(rows),cv2.COLOR_RGB2BGR))
    else:
        enc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{OUT_W}x{OUT_H}','-r','30','-i','-',
            '-ss',str(OFF),'-t','9.933','-i','work/song.mp3','-af','afade=t=in:d=0.03,afade=t=out:st=9.35:d=0.58',
            '-map','0:v','-map','1:a','-c:v','libx264','-preset','slow','-crf','17','-pix_fmt','yuv420p','-c:a','aac','-b:a','256k','-shortest','-movflags','+faststart',sys.argv[1]],stdin=subprocess.PIPE)
        for i,img in enumerate(frames()):
            enc.stdin.write(compose(img,i/FPS,i).tobytes())
            if i%30==0: print(i,flush=True)
        enc.stdin.close(); enc.wait()
