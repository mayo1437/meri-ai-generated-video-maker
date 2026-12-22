#!/usr/bin/env python3
"""GeetaTalks v2 — Shadow Puppetry (upstream lemo-opuscar style, reimplemented).

Faithful to styles/shadow-puppet/STYLE.md technique, written from scratch in
PIL/numpy (upstream demo is JS/WebGL2 + headless Chrome, unavailable here):
  image = tonemap(lampLight x hideTransmission x clothTexture)
Translucent dyed-hide pieces multiply a white transmission canvas; carved
holes stay white (brightest); overlaps darken. Jointed puppets (8-12 pieces,
thread rivets, rods at neck/hands, 2-bone IK arms), hand tremor, pendulum
loose parts, lamp-count brightness dial, 12fps swapped effect pieces
(flame/waves), lacquer stage frame, storyteller placard captions,
cut-letter shloka plaque. No upstream code executed or copied.

Usage:
  python3 render_v2.py                 # full silent render -> out/silent-v2.mp4
  python3 render_v2.py --stills        # style frames -> stills/
  python3 render_v2.py --preview       # 6s motion montage -> out/preview6.mp4
  python3 render_v2.py --qa            # motion stats on out/silent-v2.mp4
Reads timeline.json beside this file (placeholder timings; retime there).
"""
import argparse, json, math, os, subprocess, sys, time
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1080, 1920
TL = json.load(open(os.path.join(HERE, "timeline.json")))
FPS = int(TL.get("fps", 30)); TOTAL = float(TL["total_duration"])
TRANS = float(TL.get("transition", 0.55))

# dyes (transmitted colour; upstream example sets, own selection)
INK=(26,16,10); RAW=(226,189,128); GOLD=(201,138,38); OCHRE=(220,157,30)
VERM=(184,33,26); FLAME=(217,84,28); MALA=(35,110,58); JADE=(47,138,92)
INDIGO=(34,100,126); DEEP=(22,52,92); TEAL=(18,92,96); CREAM=(243,226,191)
HOLE=(255,252,240); ROD=(90,80,72); BROWN=(74,38,18)

def clamp(x,a=0.0,b=1.0): return a if x<a else b if x>b else x
def lerp(a,b,t): return a+(b-a)*t
def ease(t): t=clamp(t); return t*t*(3-2*t)
def easeio(t): t=clamp(t); return 0.5-0.5*math.cos(math.pi*t)
def hash1(n): x=math.sin(n*127.1)*43758.5453; return x-math.floor(x)
def noise1(t,seed=0.0):  # smooth value noise ~1Hz units
    i=math.floor(t); f=t-i; u=f*f*(3-2*f)
    return lerp(hash1(i+seed*57.0),hash1(i+1+seed*57.0),u)
def rot(p,deg):
    r=math.radians(deg); c,s=math.cos(r),math.sin(r)
    return (p[0]*c-p[1]*s, p[0]*s+p[1]*c)
def add(a,b): return (a[0]+b[0],a[1]+b[1])
def sub(a,b): return (a[0]-b[0],a[1]-b[1])
def mul(a,k): return (a[0]*k,a[1]*k)
def norm(a):
    l=math.hypot(*a) or 1.0; return (a[0]/l,a[1]/l)

# ---------- cloth / lamp fields (precomputed) ----------
def build_fields():
    yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
    weave=0.965+0.035*np.sin(xx*2.6)*np.sin(yy*2.6)
    rng=np.random.default_rng(7)
    speck=1.0-0.05*rng.random((H,W),dtype=np.float32)
    blotch=np.asarray(Image.fromarray((rng.random((48,27))*255).astype(np.uint8))
                      .resize((W,H),Image.BICUBIC),dtype=np.float32)/255.0
    cloth=weave*speck*(0.92+0.13*blotch)
    # warm vignette toward brown at frame edges
    d=np.sqrt(((xx-W/2)/(W*0.72))**2+((yy-H/2)/(H*0.62))**2)
    vig=np.clip(1.06-0.42*np.clip(d-0.55,0,1)**1.5,0.55,1.06)
    cloth=(cloth*vig).astype(np.float32)
    lobe=np.exp(-(((xx-540)/780.0)**2+((yy-920)/980.0)**2)).astype(np.float32)
    hot=np.exp(-(((xx-540)/210.0)**2+((yy-980)/260.0)**2)).astype(np.float32)
    return cloth, (0.72*lobe+0.55*hot).astype(np.float32)
CLOTH, LAMP = build_fields()
CLOTH3 = CLOTH[:,:,None]

_WHITE=Image.new("RGBA",(W,H),(255,255,255,255))
_base=np.clip(CLOTH*LAMP/1.30,0,1)
LIGHTMAP=Image.fromarray((_base[:,:,None]*np.array([1.0,0.82,0.56])*255).astype(np.uint8))
from PIL import ImageChops
def tonemap(overlay_rgba, lamp_level, t):
    """transmission = overlay composited over white (multiply model);
    lamp x cloth via C-speed multiply; exposure+tonemap via per-frame LUT."""
    trans=_WHITE.copy(); trans.alpha_composite(overlay_rgba)
    img=ImageChops.multiply(trans.convert("RGB"),LIGHTMAP)
    flick=1.0+0.055*(noise1(t*7.0,3.0)-0.5)*2+0.018*math.sin(t*2*math.pi*11.5)
    k=2.05*lamp_level*flick*1.30
    lut=[]
    for ch in range(3):
        for v in range(256):
            x=1.0-math.exp(-k*v/255.0)
            x=x*x*(3-2*x)*0.35+x*0.65
            lut.append(min(255,int(x*255*1.06)))
    return img.point(lut)

# ---------- camera + drawing context ----------
class Ctx:
    def __init__(self, cam=(540,960,1.0)):
        self.img=Image.new("RGBA",(W,H),(0,0,0,0)); self.d=ImageDraw.Draw(self.img)
        self.cx,self.cy,self.z=cam
    def P(self,x,y,layer=1.0):
        z=1.0+(self.z-1.0)*layer
        return ((x-self.cx)*z+W/2,(y-self.cy)*z+H/2)
    def S(self,v,layer=1.0): return v*(1.0+(self.z-1.0)*layer)
    def poly(self,pts,dye,alpha=238,outline=True,layer=1.0,ow=3):
        p=[self.P(x,y,layer) for x,y in pts]
        self.d.polygon(p,fill=dye+(alpha,))
        if outline: self.d.line(p+[p[0]],fill=INK+(235,),width=max(1,int(self.S(ow,layer))),joint="curve")
    def line(self,pts,dye,width=4,alpha=238,layer=1.0):
        p=[self.P(x,y,layer) for x,y in pts]
        self.d.line(p,fill=dye+(alpha,),width=max(1,int(self.S(width,layer))),joint="curve")
    def circ(self,c,r,dye,alpha=238,layer=1.0,outline=False):
        x,y=self.P(c[0],c[1],layer); r=self.S(r,layer)
        self.d.ellipse([x-r,y-r,x+r,y+r],fill=dye+(alpha,),
                       outline=(INK+(235,) if outline else None),width=3)
    def ell(self,c,rx,ry,dye,alpha=238,layer=1.0,outline=False):
        x,y=self.P(c[0],c[1],layer); rx,ry=self.S(rx,layer),self.S(ry,layer)
        self.d.ellipse([x-rx,y-ry,x+rx,y+ry],fill=dye+(alpha,),
                       outline=(INK+(235,) if outline else None),width=3)
    def limb(self,a,b,w1,w2,dye,alpha=238,layer=1.0):
        d=norm(sub(b,a)); n=(-d[1],d[0])
        pts=[add(a,mul(n,w1/2)),add(b,mul(n,w2/2)),sub(b,mul(n,w2/2)),sub(a,mul(n,w1/2))]
        self.poly(pts,dye,alpha,True,layer,3)
        self.circ(a,w1/2,dye,alpha,layer); self.circ(b,w2/2,dye,alpha,layer)
    def rivet(self,c,layer=1.0):
        self.circ(c,11,INK,240,layer); self.circ(c,5.5,CREAM,245,layer)
    def rod(self,c,dx=60,layer=1.0):
        x,y=self.P(c[0],c[1],layer)
        self.d.line([x,y,x+dx*self.S(1,layer),H+40],fill=ROD+(105,),width=max(2,int(self.S(5,layer))))
    def holes_row(self,a,b,n,r,layer=1.0,dye=HOLE):
        for i in range(n):
            t=(i+0.5)/n; self.circ((lerp(a[0],b[0],t),lerp(a[1],b[1],t)),r,dye,255,layer)
    def crescents(self,a,b,n,r,layer=1.0):
        for i in range(n):
            t=(i+0.5)/n; c=(lerp(a[0],b[0],t),lerp(a[1],b[1],t))
            x,y=self.P(c[0],c[1],layer); rr=self.S(r,layer)
            self.d.pieslice([x-rr,y-rr,x+rr,y+rr],15,165,fill=HOLE+(255,))

# ---------- jointed puppet rig ----------
def ik(s,target,l1=168,l2=168,bend=-1):
    d=sub(target,s); dist=min(math.hypot(*d),l1+l2-2)
    u=norm(d); a=(l1*l1-l2*l2+dist*dist)/(2*dist)
    h=math.sqrt(max(l1*l1-a*a,0)); n=(-u[1]*bend,u[0]*bend)
    return add(add(s,mul(u,a)),mul(n,h)), add(s,mul(u,dist))

class Puppet:
    """Profile puppet. Pose angles deg from vertical, + toward facing.
    root=hip. hand targets in stage coords (before facing mirror)."""
    def __init__(self,kind,facing=1):
        self.kind=kind; self.f=facing
        if kind=="krishna":
            self.skin=DEEP; self.torso=(15,50,82); self.sleeve=GOLD
            self.dhoti=(214,164,44); self.trim=VERM
        else:
            self.skin=(196,138,84); self.torso=VERM; self.sleeve=OCHRE
            self.dhoti=(222,196,150); self.trim=INDIGO
    def draw(self,c,root,torso=0,head=0,thigh_n=8,shin_n=-6,thigh_f=-10,shin_f=8,
             hand_n=None,hand_f=None,scale=1.0,t=0.0,tremor=1.0,uttariya=0.0,
             feather_sway=0.0,layer=1.0,alpha=240):
        f=self.f; s=scale
        # hand tremor: low-frequency, a few px (style §5)
        tx=(noise1(t*1.7,11)-0.5)*7*tremor; ty=(noise1(t*1.9,23)-0.5)*6*tremor
        root=(root[0]+tx,root[1]+ty)
        def V(ang,length):  # FK vector, mirrored by facing
            r=math.radians(ang); return (f*math.sin(r)*length*s,math.cos(r)*length*s)
        def U(ang,length):  # up-vector
            r=math.radians(ang); return (f*math.sin(r)*length*s,-math.cos(r)*length*s)
        hip=root; shoulder=add(hip,U(torso,255)); neck=add(shoulder,U(torso,42))
        head_c=add(neck,U(torso+head,78))
        knee_n=add(hip,V(thigh_n,205)); ank_n=add(knee_n,V(thigh_n+shin_n,205))
        knee_f=add(hip,V(thigh_f,205)); ank_f=add(knee_f,V(thigh_f+shin_f,205))
        J=dict(hip=hip,shoulder=shoulder,neck=neck,head=head_c,knee_n=knee_n,
               ank_n=ank_n,knee_f=knee_f,ank_f=ank_f)
        sh_f=add(shoulder,(-f*16*s,10*s)); sh_n=add(shoulder,(f*14*s,8*s))
        # rods first (behind pieces): neck + hands
        c.rod(neck,dx=-f*70,layer=layer)
        for ht in (hand_f,hand_n):
            if ht: c.rod(ht,dx=f*55,layer=layer)
        # far arm / far leg (darker overlap reads through multiply)
        if hand_f:
            el,hd=ik(sh_f,hand_f,168*s,168*s,bend=f)
            c.limb(sh_f,el,52*s,42*s,self.sleeve,alpha-25,layer)
            c.limb(el,hd,40*s,30*s,self.skin,alpha-25,layer)
            c.circ(hd,21*s,self.skin,alpha-25,layer,True); J['el_f']=el; J['hand_f']=hd
        c.limb(hip,knee_f,66*s,50*s,self.dhoti,alpha-30,layer)
        c.limb(knee_f,ank_f,46*s,34*s,self.skin,alpha-30,layer)
        self._foot(c,ank_f,s,alpha-30,layer)
        # uttariya ribbon flowing behind torso (pendulum phase)
        if uttariya>0:
            pts=[]; base=add(shoulder,(-f*30*s,26*s))
            for i in range(9):
                u=i/8; x=base[0]-f*u*300*s*uttariya
                y=base[1]+u*210*s+math.sin(u*5.2-t*3.4)*34*s*u*uttariya
                pts.append((x,y))
            rib=pts+[(x,y+44*s) for x,y in reversed(pts)]
            c.poly(rib,JADE if self.kind=="krishna" else GOLD,alpha-35,True,layer,3)
            c.circ(pts[-1],13*s,GOLD,alpha,layer,True)  # tassel knot
        # torso piece + collar + belt coin holes
        ax=norm(sub(shoulder,hip)); n=(-ax[1],ax[0])
        torso_pts=[add(hip,mul(n,58*s)),add(shoulder,mul(n,72*s)),
                   sub(shoulder,mul(n,72*s)),sub(hip,mul(n,58*s))]
        c.poly(torso_pts,self.torso,alpha,True,layer,3.5)
        c.crescents(add(hip,mul(n,40*s)),add(shoulder,mul(n,52*s)),5,13*s,layer)
        c.crescents(sub(hip,mul(n,40*s)),sub(shoulder,mul(n,52*s)),5,13*s,layer)
        belt=[add(hip,mul(n,64*s)),add(add(hip,U(torso,44)),mul(n,62*s)),
              sub(add(hip,U(torso,44)),mul(n,62*s)),sub(hip,mul(n,64*s))]
        c.poly(belt,self.trim,alpha,True,layer,3)
        c.holes_row(add(hip,mul(n,48*s)),sub(hip,mul(n,48*s)),5,8*s,layer)
        collar_c=add(shoulder,U(torso,16))
        c.ell(collar_c,86*s,40*s,GOLD if self.kind=="krishna" else OCHRE,alpha,layer,True)
        c.holes_row(add(collar_c,(-58*s,0)),add(collar_c,(58*s,0)),6,7*s,layer)
        # dhoti skirt piece (fuller lower body, style pitfall fix)
        hem_y=152*s; flare=104*s
        dh=[add(hip,( -flare,hem_y)),add(hip,(-56*s,-6*s)),add(hip,(56*s,-6*s)),
            add(hip,(flare,hem_y))]
        # rotate hem by torso lean a touch
        c.poly(dh,self.dhoti,alpha,True,layer,3.5)
        c.line([dh[0],dh[3]],self.trim,13*s,alpha,layer)
        c.crescents(add(hip,(-70*s,66*s)),add(hip,(70*s,66*s)),6,12*s,layer)
        # near leg
        c.limb(hip,knee_n,70*s,52*s,self.dhoti,alpha,layer)
        c.limb(knee_n,ank_n,48*s,35*s,self.skin,alpha,layer)
        self._foot(c,ank_n,s,alpha,layer)
        # head: open-cut profile, no cartoon face
        self._head(c,head_c,torso+head,s,t,feather_sway,layer,alpha)
        # near arm on top
        if hand_n:
            el,hd=ik(sh_n,hand_n,168*s,168*s,bend=f)
            c.limb(sh_n,el,56*s,44*s,self.sleeve,alpha,layer)
            c.limb(el,hd,42*s,31*s,self.skin,alpha,layer)
            c.circ(hd,22*s,self.skin,alpha,layer,True); J['el_n']=el; J['hand_n']=hd
            c.rivet(el,layer)
        for j in (sh_n,hip,knee_n):
            c.rivet(j,layer)
        J['mouth']=add(head_c,(f*52*s,16*s)); J['sh_n']=sh_n; J['sh_f']=sh_f
        return J
    def _foot(self,c,ank,s,alpha,layer):
        f=self.f
        pts=[add(ank,(-14*s,-8*s)),add(ank,(f*58*s,-2*s)),add(ank,(f*62*s,12*s)),
             add(ank,(-16*s,13*s))]
        c.poly(pts,self.skin,alpha,True,layer,3)
    def _head(self,c,hc,ang,s,t,sway,layer,alpha):
        f=self.f; r=64*s
        # hair mass behind + bun
        c.circ(add(hc,(-f*26*s,-16*s)),r*0.92,INK,alpha,layer)
        bun=add(hc,(-f*34*s,-62*s)); c.circ(bun,30*s,INK,alpha,layer,True)
        # face profile: circle + nose/chin wedge
        c.circ(hc,r,self.skin,alpha,layer,True)
        nose=[add(hc,(f*44*s,-26*s)),add(hc,(f*78*s,4*s)),add(hc,(f*52*s,20*s)),
              add(hc,(f*40*s,44*s)),add(hc,(f*18*s,58*s)),add(hc,(f*30*s,-6*s))]
        c.poly(nose,self.skin,alpha,False,layer)
        c.line([nose[0],nose[1],nose[2]],INK,3.5*s,alpha,layer)
        # open-cut eye (hole) + brow strip + ear coin hole
        c.ell(add(hc,(f*30*s,-8*s)),13*s,6*s,HOLE,255,layer)
        c.line([add(hc,(f*12*s,-26*s)),add(hc,(f*46*s,-22*s))],INK,6*s,alpha,layer)
        c.circ(add(hc,(-f*8*s,2*s)),9*s,HOLE,255,layer)
        c.circ(add(hc,(-f*8*s,20*s)),7*s,GOLD,alpha,layer,True)  # earring
        if self.kind=="krishna":
            # mor-pankh on a rivet: stem + feather eye, pendulum sway
            a=math.radians(-38+sway)  # from vertical, leaning back
            tip=add(bun,(f*math.sin(a)*215*s,-math.cos(a)*215*s))
            mid=add(bun,(f*math.sin(a)*105*s- f*16*s,-math.cos(a)*105*s))
            c.line([bun,mid,tip],MALA,10*s,alpha,layer)
            c.ell(tip,40*s,58*s,MALA,alpha,layer,True)
            c.ell(tip,26*s,40*s,JADE,alpha,layer)
            c.ell(tip,16*s,25*s,GOLD,alpha,layer)
            c.ell(tip,9*s,15*s,DEEP,alpha,layer)
            c.rivet(bun,layer)
        else:
            # crown band + topknot jewel
            c.line([add(hc,(-f*52*s,-34*s)),add(hc,(f*48*s,-44*s))],GOLD,15*s,alpha,layer)
            c.circ(add(hc,(f*6*s,-52*s)),11*s,VERM,alpha,layer,True)

# ---------- carved scenery pieces ----------
def wave_strip(c,y_top,depth,dye,phase,amp=34,layer=0.8,alpha=235,scallop=150):
    pts=[]; x=-scallop
    while x<W+scallop:
        pts.append((x,y_top+math.sin((x+phase)/scallop*math.pi)*amp)); x+=38
    c.poly(pts+[(W+scallop,y_top+depth),(-scallop,y_top+depth)],dye,alpha,True,layer,3)
    for r_i in range(2):
        yy=y_top+depth*(0.38+0.34*r_i)
        c.crescents((-40+ (phase%(scallop)),yy),(W+40,yy),9,17,layer)
def ground_strip(c,y=1640,dye=TEAL,layer=1.0):
    c.poly([(-60,y),(W+60,y),(W+60,H+60),(-60,H+60)],dye,238,True,layer,3)
    # meander band: stepped carved line
    pts=[]; x=-40
    while x<W+40:
        pts+= [(x,y+52),(x+44,y+52),(x+44,y+88),(x+88,y+88)]; x+=88
    c.line(pts,HOLE,7,255,layer)
    c.holes_row((30,y+150),(W-30,y+150),10,10,layer)
def rock(c,cx,top_y,w=620,h=520,dye=(38,58,74),layer=1.0):
    pts=[(cx-w*0.34,top_y),(cx+w*0.36,top_y+14),(cx+w*0.5,top_y+h*0.55),
         (cx+w*0.34,top_y+h),(cx-w*0.4,top_y+h),(cx-w*0.52,top_y+h*0.5)]
    c.poly(pts,dye,240,True,layer,4)
    for i in range(4):
        yy=top_y+70+i*105
        c.line([(cx-w*0.36,yy),(cx+w*0.3,yy+22)],HOLE,5,110,layer)  # strata cuts
def sun_disc(c,center,r,ang,dye=GOLD,layer=0.55,alpha=235):
    cx,cy=center
    for i in range(16):  # fat-based hooked flame tongues, alternating curl
        a=math.radians(ang+i*22.5); curl=0.26 if i%2 else -0.26
        b1=(cx+math.cos(a-0.21)*r,cy+math.sin(a-0.21)*r)
        b2=(cx+math.cos(a+0.21)*r,cy+math.sin(a+0.21)*r)
        tip=(cx+math.cos(a+curl)*r*1.31,cy+math.sin(a+curl)*r*1.31)
        bl=(cx+math.cos(a-0.17)*r*1.14,cy+math.sin(a-0.17)*r*1.14)
        br=(cx+math.cos(a+0.17)*r*1.14,cy+math.sin(a+0.17)*r*1.14)
        c.poly([b1,bl,tip,br,b2],FLAME if i%2 else OCHRE,alpha,True,layer,3)
    c.circ(center,r,dye,alpha,layer,True)
    c.circ(center,r*0.78,(238,196,96),alpha,layer)
    for i in range(14):  # bead ring holes
        a=math.radians(-ang+i*(360/14))
        c.circ((cx+math.cos(a)*r*0.88,cy+math.sin(a)*r*0.88),r*0.055,HOLE,255,layer)
def diya(c,center,s=1.0,flame=1.0,t=0.0,layer=1.05,step12=True):
    cx,cy=center
    tt=math.floor(t*12)/12 if step12 else t   # swapped effect piece @12fps
    lean=math.sin(tt*9.0)*14*flame+ (noise1(tt*6,5)-0.5)*26*flame
    fh=(104+math.sin(tt*13.0)*15*flame)*s
    # flame tongues red->orange->gold
    for k,(dy,wd) in enumerate([(FLAME,54),(OCHRE,38),((246,205,92),21)]):
        tip=(cx+lean*(1-k*0.25),cy-30*s-fh*(1-k*0.22))
        pts=[(cx-wd*s,cy-18*s),(cx-wd*0.92*s,cy-30*s-fh*0.34),(cx-wd*0.42*s,cy-30*s-fh*0.68),tip,
             (cx+wd*0.42*s,cy-30*s-fh*0.68),(cx+wd*0.92*s,cy-30*s-fh*0.34),(cx+wd*s,cy-18*s)]
        c.poly(pts,dy,242,True,layer,3)
    bowl=[(cx-132*s,cy-16*s),(cx+132*s,cy-16*s),(cx+104*s,cy+34*s),(cx+58*s,cy+66*s),(cx-58*s,cy+66*s),(cx-104*s,cy+34*s)]
    c.poly(bowl,(150,72,26),242,True,layer,4)
    c.line([bowl[0],bowl[1]],GOLD,10*s,242,layer)
    c.crescents((cx-105*s,cy+26*s),(cx+105*s,cy+26*s),6,13*s,layer)
    c.poly([(cx-70*s,cy+62*s),(cx+70*s,cy+62*s),(cx+52*s,cy+92*s),(cx-52*s,cy+92*s)],
           BROWN,242,True,layer,3)
def rain_wind(c,t,intensity=1.0,layer=1.12):
    n=int(46*intensity)
    for i in range(n):  # tapered slit rain pieces falling
        sp=900+hash1(i*3.1)*700; x0=hash1(i*7.7)*(W+500)-250
        y=((hash1(i*5.3)*H + t*sp) % (H+240))-120
        x=x0 - (y/H)*260
        c.line([(x,y),(x-26,y+74)],(214,226,232),5,150,layer)
    for i in range(int(9*intensity)):  # wind ribbons tearing past
        sp=1250+hash1(i*9.2)*650
        x=((hash1(i*4.4)*(W+900)+t*sp)%(W+900))-450
        y=240+hash1(i*6.1)*1150+math.sin(t*2.2+i)*26
        ln=190+hash1(i*2.9)*190
        c.poly([(x,y),(x+ln,y-14),(x+ln+44,y-4),(x+30,y+13)],HOLE,120,False,layer)
def motes(c,t,n=26,rise=46,layer=0.9,dye=(250,224,150)):
    for i in range(n):
        x=80+hash1(i*3.7)*(W-160)+math.sin(t*0.9+i*2.1)*22
        y=H-((hash1(i*8.3)*H+t*rise*(0.6+hash1(i)))%(H+80))+40
        c.circ((x,y),3.5+hash1(i*1.3)*5,dye,190,layer)
def bird(c,pos,s,flap,layer=0.7):
    x,y=pos; w=math.sin(flap)*30*s
    c.line([(x-52*s,y+w),(x-8*s,y-6*s),(x+16*s,y-2*s),(x+58*s,y+w*0.9)],INK,7*s,235,layer)
    c.ell((x+8*s,y),24*s,10*s,INK,235,layer)
def bansuri(c,mouth,ang_deg,s=1.0,layer=1.02):
    d=(math.cos(math.radians(ang_deg)),math.sin(math.radians(ang_deg)))
    a=sub(mouth,mul(d,46*s)); b=add(mouth,mul(d,330*s))
    c.line([a,b],(176,116,44),21*s,244,layer)
    c.line([a,b],INK,3,200,layer)
    for i in range(6):
        p=add(mouth,mul(d,(86+i*38)*s)); c.circ(p,6*s,INK,244,layer)
    c.line([add(b,(0,0)),add(b,(6*s,52*s))],VERM,7*s,244,layer)  # tassel
    c.circ(add(b,(6*s,58*s)),10*s,GOLD,244,layer,True)
    return add(mouth,mul(d,96*s)), add(mouth,mul(d,228*s))  # hand grips
def bow_piece(c,grip,ang_deg,s=1.0,tremble=0.0,t=0.0,layer=1.02):
    d=rot((0,-1),ang_deg); n=rot((1,0),ang_deg)
    top=add(grip,add(mul(d,430*s),mul(n,-92*s))); bot=add(grip,add(mul(d,-430*s),mul(n,-92*s)))
    pts=[]
    for i in range(17):
        u=i/16; p=add(lerp2(top,bot,u),mul(n,math.sin(u*math.pi)*92*s))
        pts.append(p)
    c.line(pts,BROWN,13*s,244,layer); c.line(pts,VERM,4,220,layer)
    c.line([top,bot],CREAM,3.5,235,layer)  # string
    return top,bot
def lerp2(a,b,t): return (lerp(a[0],b[0],t),lerp(a[1],b[1],t))

# ---------- timeline / shots ----------
def shot_spans():
    lines={l["id"]:l for l in TL["lines"]}; order=[l["id"] for l in TL["lines"]]
    spans={}
    for i,lid in enumerate(order):
        start=0.0 if i==0 else lines[lid]["start"]
        end=lines[order[i+1]]["start"] if i+1<len(order) else TOTAL
        spans[lid]=(start,end)
    out=[]; 
    for lid in order:
        sh=[s for s in TL["shots"] if s["line"]==lid]
        tot=sum(s["weight"] for s in sh); a,b=spans[lid]; cur=a
        for s in sh:
            d=(b-a)*s["weight"]/tot; out.append((s,cur,cur+d)); cur+=d
    return out
SHOTS=shot_spans()
ARJUN=Puppet("arjun",1); KRISHNA=Puppet("krishna",1)

def cloud(c,cx,cy,s,dye,layer=0.5,alpha=225):
    for dx,dy,r in [(-120,10,74),(-40,-26,96),(52,-18,88),(128,12,66),(0,26,92)]:
        c.ell((cx+dx*s,cy+dy*s),r*s,r*0.62*s,dye,alpha,layer)
    c.crescents((cx-130*s,cy+8*s),(cx+130*s,cy+8*s),6,15*s,layer)

def storm_scene(c,t,u,close=False):
    lamp=(0.46 if close else 0.42)*(0.86+0.28*noise1(t*5.5,8))  # guttering
    cloud(c,300-((t*36)%1400)+200,300,1.25,(44,62,84),0.45)
    cloud(c,760-((t*24)%1400)+200,470,1.0,(54,74,96),0.5)
    ph=math.floor(t*12)/12  # wave pieces swap/shake @12fps, slide continuous
    wave_strip(c,980,300,DEEP,-t*120,30,0.62,232,170)
    wave_strip(c,1160,340,INDIGO,t*185,38,0.78,236,150)
    rock(c,565,1382,660,540)
    trem=lerp(1.6,0.35,ease(u)) if close else lerp(1.8,1.15,ease(u))
    breath=math.sin(t*2*math.pi/3.6)*2.2
    hip=(512,1152+breath)
    grip=(762+math.sin(t*31)*7*trem,1006+math.cos(t*27)*6*trem)
    J=ARJUN.draw(c,hip,torso=15+breath*0.7,head=(lerp(18,5,ease(u)) if close else lerp(28,18,ease(u))),
        thigh_n=76,shin_n=-94,thigh_f=-52,shin_f=118,hand_n=grip,
        hand_f=(428,1252+math.sin(t*2.4)*7),scale=0.94,t=t,tremor=trem,
        uttariya=0.85 if close else 0.55)
    bow_piece(c,grip,7+math.sin(t*29)*2.6*trem,0.98)
    c.circ(grip,23,ARJUN.skin,244,1.03,True); c.rivet(grip,1.03)
    wave_strip(c,1430,560,(16,44,72),-t*265,44,1.14,240,190)  # fg parallax
    diya(c,(322,1364),0.82,flame=1.5,t=t,layer=1.06)
    rain_wind(c,t,1.45 if close else 1.0)
    return lamp,{}

def waves_scene(c,t,u):
    cloud(c,540-((t*30)%1300)+150,330,1.3,(48,68,90),0.45)
    wave_strip(c,520,520,DEEP,-t*150,52,0.6,234,210)
    wave_strip(c,860,560,INDIGO,t*230,62,0.82,238,180)
    wave_strip(c,1240,760,(16,44,72),-t*330,72,1.12,242,230)
    for i in range(30):  # foam coin-holes drifting on crests
        x=(hash1(i*3.3)*(W+300)+t*(140+hash1(i)*190))%(W+300)-150
        y=600+hash1(i*7.1)*1050+math.sin(t*3+i)*14
        c.circ((x,y),7+hash1(i*2)*13,HOLE,235,1.15)
    rain_wind(c,t,0.8)
    return 0.56,{}

def krishna_scene(c,t,u,play=False):
    lamp=lerp(0.62,1.28,ease(min(u*1.6,1))) if not play else 1.32
    sun_disc(c,(540,742),308,t*7 if not play else 40+t*6,layer=0.5)
    cloud(c,190,420,0.8,(236,190,110),0.55,210); cloud(c,900,380,0.72,(236,190,110),0.55,210)
    ground_strip(c,1585,MALA,0.95)
    wave_strip(c,1460,190,JADE,t*46,20,0.9,220,170)
    motes(c,t,34,58,0.92)
    sway=math.sin(t*2.1)*9+math.sin(t*3.7)*3.5  # mor-pankh pendulum
    if not play:
        walk=easeio(clamp(u/0.86)); x=lerp(-190,512,walk)
        ph=t*7.4; moving=1.0 if u<0.86 else max(0.0,1-(u-0.86)/0.1)
        bob=abs(math.sin(ph))*17*moving
        hip=(x,1118-bob+math.sin(t*1.75)*3)
        hn=(x+118+math.sin(ph)*86*moving,1118+118+math.cos(ph)*20*moving)
        hf=(x-104-math.sin(ph)*86*moving,1118+128-math.cos(ph)*20*moving)
        if u>0.86:  # settle, hands come together in blessing
            k=ease((u-0.86)/0.14); hn=lerp2(hn,(x+150,1010),k); hf=lerp2(hf,(x+96,1064),k)
        KRISHNA.draw(c,hip,torso=5+math.sin(ph)*2.4*moving,head=-5,
            thigh_n=27*math.sin(ph)*moving+4,shin_n=-20*max(0,math.sin(ph+0.7))*moving-4,
            thigh_f=27*math.sin(ph+math.pi)*moving-4,shin_f=-20*max(0,math.sin(ph+math.pi+0.7))*moving-4,
            hand_n=hn,hand_f=hf,scale=1.0,t=t,tremor=0.55,uttariya=0.9,
            feather_sway=sway+math.sin(ph)*7*moving)
        reveal1=clamp((u-0.34)/0.5); reveal2=0.0
    else:
        raise_k=easeio(clamp(u/0.42))
        hip=(512,1118+math.sin(t*1.75)*3.5)
        mouth=(566,764+math.sin(t*1.75)*3.5)
        ang=lerp(58,17,raise_k)+math.sin(t*1.75)*1.6*raise_k
        g_n,g_f=bansuri_grips(mouth,ang)
        hn=lerp2((662,1010),g_n,raise_k); hf=lerp2((608,1064),g_f,raise_k)
        KRISHNA.draw(c,hip,torso=3+math.sin(t*1.75)*2.6,head=-7+math.sin(t*1.75+0.6)*3,
            thigh_n=9,shin_n=-7,thigh_f=-13,shin_f=10,hand_n=hn,hand_f=hf,
            scale=1.0,t=t,tremor=0.4,uttariya=1.0,feather_sway=sway)
        bansuri(c,mouth,ang,1.0)
        c.circ(hn,23,KRISHNA.skin,246,1.04,True); c.circ(hf,22,KRISHNA.skin,246,1.04,True)
        reveal1=1.0; reveal2=clamp((u-0.30)/0.48)
    return lamp,{"shloka":(reveal1,reveal2)}

def bansuri_grips(mouth,ang):
    d=(math.cos(math.radians(ang)),math.sin(math.radians(ang)))
    return add(mouth,mul(d,96)),add(mouth,mul(d,228))

def path_scene(c,t,u):
    sun_disc(c,(302,448),118,t*6,layer=0.5)
    # hill piece with strata + lace trees
    c.poly([(-80,1920),(-80,1180),(300,760),(640,560),(1160,760),(1160,1920)],(44,102,60),238,True,0.8,4)
    for i in range(5):
        yy=880+i*190; c.line([(-40,yy+120),(1120,yy-160)],HOLE,5,150,0.8)
    path=[(470,1900),(430,1620),(560,1400),(500,1180),(640,980),(720,800),(790,650)]
    for wdt,dye in [(124,(196,158,102)),(96,RAW)]:
        c.line(path,dye,wdt,238,0.92)
    for i,(x,y) in enumerate([(180,980),(920,900),(250,700),(1010,640)]):
        sway=math.sin(t*1.6+i*1.7)*9
        c.line([(x,y+190),(x+sway*0.3,y)],BROWN,20,240,0.9)
        cloud(c,x+sway,y-70,0.62,JADE,0.9,232)
    # footprints press on one by one up the path
    total=11; shown=u*total
    for i in range(total):
        k=clamp(shown-i); 
        if k<=0: continue
        seg=i/(total-1)*(len(path)-1); j=min(int(seg),len(path)-2); fr=seg-j
        p=lerp2(path[j],path[j+1],fr); d=norm(sub(path[j+1],path[j])); n=(-d[1],d[0])
        p=add(p,mul(n,34 if i%2 else -34))
        pop=0.55+0.45*ease(min(k*2.2,1)); sc=lerp(1.35,0.8,i/(total-1))*pop
        c.ell(p,26*sc,40*sc,BROWN,235,1.0,True)
        for toe in range(3):
            c.circ(add(p,( (toe-1)*17*sc,-46*sc)),6.5*sc,BROWN,235,1.0)
        if 0<k<0.55:  # dust dab burst
            for m in range(9):
                a=hash1(i*10+m)*6.28; rr=(1-k*1.8)*66*hash1(m+i)
                c.circ((p[0]+math.cos(a)*rr,p[1]+math.sin(a)*rr*0.6),5+hash1(m)*6,RAW,200,1.05)
    diya(c,(806,642),0.75,flame=0.55,t=t,layer=1.02)
    motes(c,t,20,40,0.95)
    return 1.08,{}

def rope_scene(c,t,u):
    c.circ((540,880),430,(230,184,108),205,0.5)
    c.circ((540,880),430,HOLE,60,0.5)
    ground_strip(c,1620,TEAL,0.95)
    cloud(c,240,430,0.85,(120,170,150),0.55,200); cloud(c,860,380,0.75,(120,170,150),0.55,200)
    sag=120+math.sin(t*1.3)*10
    base=[(lerp(-40,W+40,i/40),760+math.sin(i/40*math.pi)*sag) for i in range(41)]
    c.line(base,(176,128,62),44,242,1.0)
    c.line([(x,y-8) for x,y in base],OCHRE,9,235,1.0)
    c.line([(x,y+9) for x,y in base],BROWN,6,220,1.0)
    for ki,kx in enumerate([285,540,795]):
        k=easeio(clamp((u-0.12-ki*0.24)/0.34))  # knots untie in turn
        cy=760+math.sin((kx+40)/(W+80)*math.pi)*sag+118
        cx=kx+math.sin(t*1.9+ki*2.1)*(10+34*k)   # ends swing freer once loose
        r=lerp(96,152,k); sweep=lerp(335,64,k); start=90+lerp(0,150,k)+math.sin(t*1.7+ki)*7
        pts=[]
        for i in range(41):
            a=math.radians(start+sweep*i/40)
            pts.append((cx+math.cos(a)*r,cy+math.sin(a)*r*0.92))
        c.line(pts,(176,128,62),38,244,1.03)
        c.line(pts,OCHRE,8,238,1.03)
        # loose end swinging on its rivet
        end=pts[-1]; swing=math.sin(t*2.3+ki*1.9)*(0.24+0.5*k)
        tip=add(end,(math.sin(swing)*190,math.cos(swing)*190))
        c.line([end,lerp2(end,tip,0.5),tip],(176,128,62),30,244,1.03)
        c.circ(tip,13,OCHRE,244,1.03,True); c.rivet((kx,cy-118),1.03)
    motes(c,t,24,38,0.95)
    return lerp(0.95,1.18,ease(u)),{}

def lamp_scene(c,t,u):
    # carved arch backdrop
    c.poly([(140,1560),(140,620),(540,300),(940,620),(940,1560)],TEAL,225,True,0.6,4)
    c.poly([(215,1560),(215,680),(540,405),(865,680),(865,1560)],(240,205,140),200,True,0.62,3)
    dance=lerp(1.55,0.28,ease(u))  # flame dances, then steadies
    diya(c,(540,1085),2.55,flame=dance,t=t,layer=1.02)
    if u>0.42:  # second lamp lights: colour returns (lamp dial)
        k=ease((u-0.42)/0.2)
        diya(c,(858,1335),1.05*k+0.01,flame=0.5,t=t+2,layer=1.04)
    for i in range(14):  # marigolds press on around the base
        k=clamp(u*1.25-i*0.055)
        if k<=0: continue
        x=205+hash1(i*4.1)*670; y=1420+hash1(i*6.7)*210; s=(0.5+0.5*ease(k))*(24+hash1(i)*18)
        for p in range(7):
            a=p/7*6.283; c.circ((x+math.cos(a)*s*0.62,y+math.sin(a)*s*0.62),s*0.55,
                                 FLAME if i%2 else OCHRE,240,1.05)
        c.circ((x,y),s*0.5,GOLD,244,1.05,True)
    motes(c,t,22,52,0.95)
    return lerp(0.58,1.38,ease(clamp((u-0.35)/0.5))),{}

def sunrise_scene(c,t,u,hold=False):
    sun_y=lerp(1010,712,easeio(u)) if not hold else 700+math.sin(t*0.8)*7
    sun_disc(c,(540,sun_y),262,20+t*5,layer=0.5)
    cloud(c,215,430,0.8,(242,198,128),0.55,215); cloud(c,875,380,0.7,(242,198,128),0.55,215)
    wave_strip(c,1120,330,INDIGO,t*64,24,0.7,234,180)
    wave_strip(c,1330,420,TEAL,-t*92,28,0.9,238,200)
    for i in range(42):  # water shimmer: carved holes drifting
        x=(hash1(i*3.9)*(W+240)+t*(52+hash1(i)*86))%(W+240)-120
        y=1150+hash1(i*6.3)*430+math.sin(t*2.6+i*1.8)*9
        c.ell((x,y),17+hash1(i*2)*24,5.5,HOLE,225,1.0)
    rock(c,565,1410,640,540,(92,70,56))
    stand=1.0 if hold else easeio(clamp(u/0.48))
    breath=math.sin(t*2*math.pi/4.2)*2.4
    hip=(512,lerp(1228,1062,stand)+breath)
    grip=(742,lerp(1082,1018,stand))
    ARJUN.draw(c,hip,torso=lerp(14,3,stand)+breath*0.5,head=lerp(16,-6,stand),
        thigh_n=lerp(76,10,stand),shin_n=lerp(-94,-8,stand),
        thigh_f=lerp(-52,-13,stand),shin_f=lerp(118,11,stand),
        hand_n=grip,hand_f=(430,lerp(1328,1218,stand)+math.sin(t*1.5)*6),
        scale=0.94,t=t,tremor=lerp(0.8,0.32,stand),uttariya=0.75)
    bow_piece(c,grip,4+math.sin(t*1.4)*0.8,0.98)
    c.circ(grip,23,ARJUN.skin,244,1.03,True); c.rivet(grip,1.03)
    diya(c,(330,1392),0.8,flame=0.32,t=t,layer=1.06)
    for i in range(4):  # birds cross, wings flap
        bx=((t*(66+i*17)+i*330)%(W+420))-210
        by=330+i*96+math.sin(t*1.8+i*2)*24
        bird(c,(bx,by),0.85+hash1(i)*0.5,t*9+i*2.4,0.72)
    motes(c,t,18,34,0.92)
    return (1.5+0.05*math.sin(t*1.1)) if hold else lerp(1.18,1.48,ease(u)),{}

SCENES={"storm":lambda c,t,u:storm_scene(c,t,u,False),
        "storm2":lambda c,t,u:storm_scene(c,t,u,True),
        "waves":waves_scene,"krishna1":lambda c,t,u:krishna_scene(c,t,u,False),
        "krishna2":lambda c,t,u:krishna_scene(c,t,u,True),
        "path":path_scene,"rope":rope_scene,"lamp":lamp_scene,
        "sunrise":lambda c,t,u:sunrise_scene(c,t,u,False),
        "sunrise2":lambda c,t,u:sunrise_scene(c,t,u,True)}
CAM={"storm":((540,990,1.0),(552,1010,1.15)),"storm2":((556,1040,1.30),(566,1060,1.47)),
     "waves":((430,980,1.22),(660,1020,1.30)),"krishna1":((540,960,1.02),(540,950,1.10)),
     "krishna2":((540,950,1.10),(540,930,1.20)),"path":((540,1170,1.10),(600,860,1.14)),
     "rope":((540,980,1.10),(540,970,1.24)),"lamp":((540,1010,1.04),(540,1000,1.17)),
     "sunrise":((556,1030,1.24),(540,980,1.03)),"sunrise2":((540,980,1.03),(540,972,1.06))}
def render_scene(shot,t,lt,dur):
    u=clamp(lt/dur); a,b=CAM[shot["scene"]]; k=easeio(u)
    cam=(lerp(a[0],b[0],k),lerp(a[1],b[1],k),lerp(a[2],b[2],k))
    c=Ctx(cam); lamp,extra=SCENES[shot["scene"]](c,t,u)
    return c.img,lamp,extra

# ---------- stage frame / placard / shloka plaque ----------
FONT_DIR="/usr/share/fonts/truetype/noto/"
def font(name,size):
    try: return ImageFont.truetype(FONT_DIR+name,size)
    except Exception: return ImageFont.load_default()
F_CAP=font("NotoSerif-SemiBold.ttf",38); F_DEV=font("NotoSerifDevanagari-SemiBold.ttf",57)
F_DEV_S=font("NotoSerifDevanagari-SemiBold.ttf",38)
SHLOKA=next((l.get("shloka_on_screen") for l in TL["lines"] if l.get("shloka_on_screen")),[])

def draw_frame(img):
    d=ImageDraw.Draw(img,"RGBA")
    lac=(38,20,14,255); gold=(201,138,38,255)
    d.rectangle([0,0,W,58],fill=lac); d.rectangle([0,H-40,W,H],fill=lac)
    d.rectangle([0,0,36,H],fill=lac); d.rectangle([W-36,0,W,H],fill=lac)
    d.rectangle([36,58,W-36,64],fill=gold); d.rectangle([36,H-46,W-36,H-40],fill=gold)
    d.rectangle([36,58,42,H-40],fill=gold); d.rectangle([W-42,58,W-36,H-40],fill=gold)
    for x in range(90,W-60,86):  # gold cloud curls on lintel
        d.arc([x,8,x+52,52],20,330,fill=gold,width=5)
        d.arc([x+16,18,x+40,44],200,520,fill=gold,width=4)
    return img

def wrap(text,fnt,maxw):
    words=text.split(); lines=[]; cur=""
    for wd in words:
        trial=(cur+" "+wd).strip()
        if ImageDraw.Draw(Image.new("RGB",(4,4))).textlength(trial,font=fnt)<=maxw or not cur:
            cur=trial
        else: lines.append(cur); cur=wd
    if cur: lines.append(cur)
    return lines[:3]

def draw_caption(img,t):
    lines=TL["lines"]
    for i,l in enumerate(lines):
        start=l["start"]; end=start+l["duration"]+TL.get("caption_hold",0.6)
        if i+1<len(lines): end=min(end,lines[i+1]["start"]-0.22)
        if start-0.02<=t<=end:
            txt=wrap(l["caption"],F_CAP,838)
            slide=int(18*(1-ease((t-start)/0.22))) if t>start else 18
            bh=58+len(txt)*50; y1=H-196+slide; y0=y1-bh
            d=ImageDraw.Draw(img,"RGBA")
            d.rounded_rectangle([72,y0,W-72,y1],18,fill=(34,19,13,242),outline=(201,138,38,255),width=3)
            d.rounded_rectangle([96,y0+22,150,y0+76],8,fill=(184,33,26,255))  # seal
            d.text((123,y0+49),"गी",font=F_DEV_S,fill=(243,226,191),anchor="mm")
            ty=y0+30
            for ln in txt:
                d.text(((W+54)/2,ty),ln,font=F_CAP,fill=(243,226,191),anchor="ma"); ty+=50
            break
    return img

def draw_shloka(img,reveal):
    if not SHLOKA or max(reveal)<=0: return img
    d=ImageDraw.Draw(img,"RGBA")
    x0,y0,x1,y1=86,108,W-86,352
    d.rounded_rectangle([x0,y0,x1,y1],22,fill=(30,17,11,238),outline=(201,138,38,255),width=3)
    d.text((W/2,y0+16),"श्रीमद्भगवद्गीता",font=F_DEV_S,fill=(220,178,96),anchor="ma")
    for i,line in enumerate(SHLOKA[:2]):
        r=clamp(reveal[i]); 
        if r<=0: continue
        ty=y0+86+i*78
        tw=d.textlength(line,font=F_DEV); tx=(W-tw)/2
        # cut letters glow: halo + cream core on plaque-sized layer, sweep reveal
        layer=Image.new("RGBA",(W,110),(0,0,0,0)); ld=ImageDraw.Draw(layer)
        ld.text((tx,14),line,font=F_DEV,fill=(255,205,110,255))
        glow=layer.filter(ImageFilter.GaussianBlur(6))
        comp=Image.alpha_composite(glow,layer)
        mask=Image.new("L",(W,110),0); md=ImageDraw.Draw(mask)
        edge=tx+tw*r; md.rectangle([0,0,edge,110],fill=255)
        img.paste(comp,(0,ty-14),ImageChops.multiply(comp.split()[3],mask))
        d=ImageDraw.Draw(img,"RGBA")
        if r<1:  # carved dabs at the cutting edge
            for m in range(7):
                yy=ty+6+m*10; xx=edge+math.sin(m*2.4)*9
                d.ellipse([xx-6,yy-6,xx+6,yy+6],fill=(246,205,92,255))
    return img

def frame_at(t):
    idx=next(i for i,(s,a,b) in enumerate(SHOTS) if a<=t<b or i==len(SHOTS)-1)
    shot,a,b=SHOTS[idx]; dur=b-a
    overlay,lamp,extra=render_scene(shot,t,t-a,dur)
    pillar_x=None
    if idx>0 and t-a<TRANS:  # lacquer pillar wipe + lamp dip
        pshot,pa,pb=SHOTS[idx-1]
        poverlay,plamp,_=render_scene(pshot,t,pb-pa,pb-pa)
        k=easeio((t-a)/TRANS); edge=int(lerp(-140,W+140,k)); pillar_x=edge
        arr=np.asarray(overlay).copy(); parr=np.asarray(poverlay)
        if edge>0: arr[:,:min(edge,W)]=parr[:,:min(edge,W)]
        overlay=Image.fromarray(arr); lamp=lerp(plamp,lamp,k)*(1-0.22*math.sin(k*math.pi))
    img=tonemap(overlay,lamp,t)
    if extra.get("shloka"): img=draw_shloka(img,extra["shloka"])
    img=draw_caption(img,t); img=draw_frame(img)
    if pillar_x is not None and -80<pillar_x<W+80:
        d=ImageDraw.Draw(img,"RGBA")
        d.rectangle([pillar_x-46,0,pillar_x+46,H],fill=(30,16,11,255))
        d.rectangle([pillar_x-52,0,pillar_x-46,H],fill=(201,138,38,255))
        d.rectangle([pillar_x+46,0,pillar_x+52,H],fill=(201,138,38,255))
    return img

# ---------- outputs ----------
def encode(frames_iter,out,fps,total_frames,label):
    os.makedirs(os.path.dirname(out),exist_ok=True)
    cmd=["ffmpeg","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}",
         "-r",str(fps),"-i","-","-an","-c:v","libx264","-pix_fmt","yuv420p",
         "-crf","18","-preset","medium","-movflags","+faststart",out]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=subprocess.DEVNULL)
    t0=time.time()
    for i,img in enumerate(frames_iter):
        proc.stdin.write(np.asarray(img).tobytes())
        if i%150==0: print(f"{label} {i}/{total_frames} {time.time()-t0:.0f}s",flush=True)
    proc.stdin.close(); proc.wait()
    print(f"{label} done {out} in {time.time()-t0:.0f}s rc={proc.returncode}")
    return time.time()-t0

def render_chunk(ab):
    a,b=ab; out=os.path.join(HERE,"out",f"part-{a}.mp4")
    encode((frame_at(i/FPS) for i in range(a,b)),out,FPS,b-a,f"chunk{a}")
    return out

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--stills",action="store_true"); ap.add_argument("--preview",action="store_true")
    ap.add_argument("--qa",action="store_true"); ap.add_argument("--only",default="")
    args=ap.parse_args()
    if args.stills:
        os.makedirs(os.path.join(HERE,"stills"),exist_ok=True)
        times=[]
        for s,a,b in SHOTS: times.append((s["id"],a+(b-a)*0.55))
        # Krishna mid-motion extras
        ks=[(s,a,b) for s,a,b in SHOTS if s["scene"].startswith("krishna")]
        times+=[("K-walk",ks[0][1]+1.1),("K-raise",ks[1][1]+1.2),("K-play",ks[1][1]+3.2)]
        sheet=[]
        for name,t in times:
            img=frame_at(min(t,TOTAL-0.05)); img.save(os.path.join(HERE,"stills",name+".jpg"),quality=88)
            sheet.append((name,img)); print(name,round(t,2))
        cols=4; rows=math.ceil(len(sheet)/cols); tw,th=360,640
        cs=Image.new("RGB",(cols*tw,rows*th),(20,14,10))
        for i,(n,im) in enumerate(sheet):
            cs.paste(im.resize((tw,th)),((i%cols)*tw,(i//cols)*th))
        cs.save(os.path.join(HERE,"stills","sheet.jpg"),quality=88); print("sheet saved")
        return
    if args.preview:
        segs=[(1.2,3.2),(15.8,17.8),(19.8,21.8)]  # storm, Krishna walk, bansuri raise
        def gen():
            for a,b in segs:
                for i in range(int((b-a)*FPS)): yield frame_at(a+i/FPS)
        encode(gen(),os.path.join(HERE,"out","preview6.mp4"),FPS,int(6*FPS),"preview")
        return
    if args.qa:
        qa(os.path.join(HERE,"out","silent-v2.mp4")); return
    n=int(TOTAL*FPS); out=os.path.join(HERE,"out","silent-v2.mp4")
    workers=3; bounds=[(round(i*n/workers),round((i+1)*n/workers)) for i in range(workers)]
    import multiprocessing as mp
    t0=time.time()
    with mp.Pool(workers) as pool:
        parts=pool.map(render_chunk,[(a,b) for a,b in bounds])
    lst=os.path.join(HERE,"out","parts.txt")
    open(lst,"w").write("".join(f"file '{p}'\n" for p in parts))
    subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i",lst,"-c","copy",
                    "-movflags","+faststart",out],check=True,stderr=subprocess.DEVNULL)
    print(f"render done {out} {n} frames @{FPS}fps in {time.time()-t0:.0f}s")

def qa(path):
    cmd=["ffmpeg","-v","error","-i",path,"-f","rawvideo","-pix_fmt","gray","-"]
    proc=subprocess.Popen(cmd,stdout=subprocess.PIPE)
    prev=None; per_sec={}; shot_stats={s["id"]:[] for s,_,_ in SHOTS}; idx=0
    while True:
        buf=proc.stdout.read(W*H)
        if len(buf)<W*H: break
        cur=np.frombuffer(buf,dtype=np.uint8).astype(np.int16)
        if prev is not None:
            d=np.abs(cur-prev); mad=float(d.mean()); pct=float((d>8).mean()*100)
            sec=int((idx-1)/FPS); per_sec.setdefault(sec,[]).append((mad,pct))
            t=(idx-1)/FPS
            for s,a,b in SHOTS:
                if a<=t<b: shot_stats[s["id"]].append((mad,pct)); break
        prev=cur; idx+=1
    proc.wait(); print(f"frames={idx} fps={FPS}")
    print("sec  MAD   %changed>8")
    worst=[]
    for sec in sorted(per_sec):
        v=per_sec[sec]; mad=np.mean([x[0] for x in v]); pct=np.mean([x[1] for x in v])
        worst.append((mad,sec)); print(f"{sec:3d}  {mad:5.2f}  {pct:6.2f}")
    print("per-shot (min/median MAD, median %changed):")
    for s,a,b in SHOTS:
        v=shot_stats[s["id"]]
        if v: print(f"{s['id']} {s['scene']:10s} {a:5.1f}-{b:5.1f}s min={min(x[0] for x in v):.2f} "
                    f"med={np.median([x[0] for x in v]):.2f} pct_med={np.median([x[1] for x in v]):.2f}")
    print("quietest seconds:",sorted(worst)[:5])

if __name__=="__main__": main()
