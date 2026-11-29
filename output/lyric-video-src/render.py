import numpy as np, cv2, subprocess, sys, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from camlib import project, cam_at, V, N, FPS
OUT_W,OUT_H=1080,1920; S=OUT_W/720.0
FONT='fonts/Anton-Regular.ttf'; FS=200
font=ImageFont.truetype(FONT,FS)
CAP=font.getbbox('H')[3]-font.getbbox('H')[1]
PAD=70
DEBUG='--debug' in sys.argv
OFF=40.0  # song offset
DROP=45.08-OFF

def word_tex(w):
    bb=font.getbbox(w); tw=bb[2]-bb[0]; th=bb[3]-bb[1]
    Wt=tw+2*PAD; Ht=FS+2*PAD
    A=Image.new('L',(Wt,Ht),0); d=ImageDraw.Draw(A)
    d.text((PAD-bb[0],PAD),w,font=font,fill=255)
    a=np.asarray(A).astype(np.float32)/255
    sh=np.asarray(A.filter(ImageFilter.GaussianBlur(14))).astype(np.float32)/255
    gl=np.asarray(A.filter(ImageFilter.GaussianBlur(34))).astype(np.float32)/255
    tex=np.dstack([a,np.clip(sh*1.6,0,1),np.clip(gl*1.8,0,1)])
    # cap top in texture = PAD+ (getbbox('H')[1]); baseline
    hb=font.getbbox('H'); top=PAD+hb[1]; base=PAD+hb[3]
    return tex,tw,top,base,PAD-bb[0]+bb[0]
# ---------- scene description ----------
class Word: pass
words=[]
def line(text_times, X, Y, t_pass, h, yaw_deg=0.0, pulses=(), side=False, Zw=None):
    """place a line of words. Plane basis: u (reading dir), up (0,1,0). centre at (X,Y,Zw)."""
    if Zw is None: Zw=V*t_pass
    a=math.radians(yaw_deg)
    if side: u=np.array([0,0,-1.0])  # sign parallel to road, readable from the left (road)
    else: u=np.array([math.cos(a),0,-math.sin(a)])
    k=h/CAP
    texs=[word_tex(w) for w,_ in text_times]
    space=0.28*FS
    total=sum(t[1] for t in texs)+space*(len(texs)-1)
    x=-total/2
    for (w,ts),(tex,tw,top,base,ox) in zip(text_times,texs):
        o=Word(); o.text=w; o.ts=ts; o.tex=tex; o.pulses=pulses
        cx=x+tw/2
        o.center=np.array([X,Y,Zw])+u*(cx*k)
        o.u=u; o.k=k; o.tw=tw; o.top=top; o.base=base
        o.texW=tex.shape[1]; o.texH=tex.shape[0]
        # texture pixel -> plane coords, centre of word box = tex centre horizontally, cap-middle vertically
        o.cy_tex=(top+base)/2
        words.append(o); x+=tw+space
# lyrics (times in video seconds = song - 40.0)
line([('A',0.50),('WHOLE',0.66),('LOT',0.88),('OF',1.18)], X=-2.4, Y=1.0, t_pass=1.95, h=0.9, yaw_deg=18)
line([('STRUGGLES',1.36)], X=2.6, Y=0.7, t_pass=2.55, h=1.15, yaw_deg=-18)
line([('AND',2.02),('STRIFE',2.66)], X=-2.2, Y=0.9, t_pass=3.75, h=1.25, yaw_deg=16)
line([("SOMEBODY'S",4.14),('GONNA',4.84)], X=0.6, Y=2.0, t_pass=5.75, h=1.3, yaw_deg=0)
line([('TAKE',4.98),('ME',5.52)], X=26.0, Y=1.6, t_pass=None, h=4.6, side=True, pulses=(5.80,6.08), Zw=V*5.80+26.0/math.tan(math.radians(77)))
line([('HOME',6.36)], X=0.0, Y=1.7, t_pass=7.45, h=2.3, yaw_deg=0)
line([('BABY',7.34)], X=-2.5, Y=0.8, t_pass=8.15, h=1.2, yaw_deg=16)
line([('TAKE',7.73),('ME',8.08),('WHERE',8.24)], X=1.7, Y=1.0, t_pass=9.05, h=1.05, yaw_deg=-16)
line([('EVERYBODY',8.40),('BELONGS',8.70)], X=-0.2, Y=1.6, t_pass=10.8, h=1.3, yaw_deg=0)

def word_state(o,t):
    dt=t-o.ts
    if dt<0: lit=0.0
    else: lit=min(1.0,dt/0.07)
    pop=1.0+0.35*math.exp(-max(dt,0)/0.09) if dt>=0 else 1.0
    if dt<0: pop=1.0
    glow=math.exp(-max(dt,0)/0.28) if dt>=0 else 0.0
    for p in o.pulses:
        if t>=p: glow=max(glow,math.exp(-(t-p)/0.22)); pop=max(pop,1.0+0.18*math.exp(-(t-p)/0.08))
    alpha=0.22+0.78*lit
    return alpha,pop,glow

def quad(o,t,pop):
    # plane coordinates of texture corners
    k=o.k*pop
    up=np.array([0,1.0,0])
    cxp=o.texW/2; cyp=o.cy_tex
    cs=[]
    for (px,py) in [(0,0),(o.texW,0),(o.texW,o.texH),(0,o.texH)]:
        P=o.center+o.u*((px-cxp)*k)+up*((cyp-py)*k)
        cs.append(P)
    return np.array(cs)

def render_text(t):
    """returns premultiplied layers: A (text), Sh (shadow), Gl (glow) at OUT res"""
    A=np.zeros((OUT_H,OUT_W),np.float32); Sh=A.copy(); Gl=A.copy()
    for o in words:
        if t < o.ts-3.0: continue
        alpha,pop,glow=word_state(o,t)
        Q=quad(o,t,pop)
        uv,zc=project(Q,t,scale=S)
        zmin=zc.min()
        if zmin<0.6: continue
        zmean=zc.mean()
        dist=np.linalg.norm(o.center-np.array([0,0,V*t]))
        fog=math.exp(-dist/48.0)
        near=min(1.0,max(0.0,(zmin-1.2)/3.0))
        a=alpha*min(1.0,fog*1.25)*near
        if a<0.01: continue
        x0,y0=np.floor(uv.min(0)).astype(int)-2; x1,y1=np.ceil(uv.max(0)).astype(int)+2
        X0,Y0=max(x0,0),max(y0,0); X1,Y1=min(x1,OUT_W),min(y1,OUT_H)
        if X1<=X0 or Y1<=Y0: continue
        src=np.float32([[0,0],[o.texW,0],[o.texW,o.texH],[0,o.texH]])
        Hm=cv2.getPerspectiveTransform(src,(uv-[X0,Y0]).astype(np.float32))
        w=cv2.warpPerspective(o.tex,Hm,(X1-X0,Y1-Y0),flags=cv2.INTER_LINEAR,borderValue=0)
        A[Y0:Y1,X0:X1]=1-(1-A[Y0:Y1,X0:X1])*(1-w[...,0]*a)
        Sh[Y0:Y1,X0:X1]=np.maximum(Sh[Y0:Y1,X0:X1],w[...,1]*a*(0.25+0.75*fog))
        Gl[Y0:Y1,X0:X1]+=w[...,2]*glow*a
    return A,Sh,Gl

def frames():
    p=subprocess.Popen(['ffmpeg','-v','error','-i','work/in.mov','-vf',f'scale={OUT_W}:{OUT_H}:flags=lanczos','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
    while True:
        b=p.stdout.read(OUT_W*OUT_H*3)
        if len(b)<OUT_W*OUT_H*3: break
        yield np.frombuffer(b,np.uint8).reshape(OUT_H,OUT_W,3)

SUB=5; SHUT=0.75/FPS
def compose(img,t):
    bg=img.astype(np.float32)/255
    A=np.zeros((OUT_H,OUT_W),np.float32); Sh=A.copy(); Gl=A.copy()
    for s in range(SUB):
        ts=t+(s/(SUB-1)-0.5)*SHUT
        a,sh,g=render_text(ts); A+=a; Sh+=sh; Gl+=g
    A/=SUB; Sh/=SUB; Gl/=SUB
    A=cv2.GaussianBlur(A,(0,0),0.9)
    # occlusion: dark car interior in front of the text
    L=cv2.cvtColor(img,cv2.COLOR_RGB2GRAY).astype(np.float32)
    occ=np.clip((95-L)/35,0,1)
    occ=cv2.GaussianBlur(occ,(0,0),2.0)
    vis=1-occ
    A*=vis; Sh*=vis; Gl*=vis
    out=bg*(1-0.42*Sh[...,None])
    out=out+Gl[...,None]*0.55*np.array([1.0,0.97,0.9])
    txt=np.array([1.0,0.985,0.96])
    out=out*(1-A[...,None])+txt*A[...,None]
    # drop flash
    if t>=DROP: out=out+0.35*math.exp(-(t-DROP)/0.09)
    # subtle grade: slight contrast + cool tone
    out=np.clip(out,0,1)
    return (out*255+0.5).astype(np.uint8)

if __name__=='__main__':
    only=None
    if DEBUG:
        sel=[int(x) for x in sys.argv[sys.argv.index('--debug')+1].split(',')]
        tiles=[]
        for i,img in enumerate(frames()):
            if i in sel:
                tiles.append(cv2.resize(compose(img,i/FPS),(270,480)))
                cv2.putText(tiles[-1],f"{i/FPS:.2f}",(5,20),0,0.6,(255,0,0),2)
        rows=[np.hstack(tiles[j:j+8]+[np.zeros_like(tiles[0])]*(8-len(tiles[j:j+8]))) for j in range(0,len(tiles),8)]
        cv2.imwrite('frames/out_dbg.jpg',cv2.cvtColor(np.vstack(rows),cv2.COLOR_RGB2BGR))
    else:
        enc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{OUT_W}x{OUT_H}','-r','30','-i','-',
            '-ss',str(OFF),'-t','9.933','-i','work/song.mp3',
            '-af','afade=t=in:d=0.03,afade=t=out:st=9.35:d=0.58',
            '-map','0:v','-map','1:a','-c:v','libx264','-preset','slow','-crf','17','-pix_fmt','yuv420p','-c:a','aac','-b:a','256k','-shortest','-movflags','+faststart',sys.argv[1]],stdin=subprocess.PIPE)
        for i,img in enumerate(frames()):
            enc.stdin.write(compose(img,i/FPS).tobytes())
            if i%30==0: print(i,flush=True)
        enc.stdin.close(); enc.wait()
