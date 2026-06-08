"""
ALIEN INVASION — Final Edition
Panda3D auto-shader pipeline, dynamic point lights, engine trails,
radar, kill feed, target lock, weather, night-vision HUD,
boss phases, wingman AI, environmental destruction.
"""

from direct.showbase.ShowBase import ShowBase
from direct.task import Task
from direct.gui.OnscreenText import OnscreenText
from direct.particles.ParticleEffect import ParticleEffect
from panda3d.core import (
    Vec3, Vec4, Point3, LColor,
    GeomVertexFormat, GeomVertexData, GeomVertexWriter,
    Geom, GeomTriangles, GeomNode,
    AmbientLight, DirectionalLight, PointLight, Spotlight,
    TextNode, NodePath, TransparencyAttrib,
    Fog, AntialiasAttrib, RenderModeAttrib,
    LineSegs, CardMaker,
)
import random, math, sys, colorsys

TAU = math.pi * 2

# ─────────────────────────────────────────────────────────────────────────────
# GEOMETRY HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def geom(verts, tris, colors):
    fmt = GeomVertexFormat.getV3c4()
    vd  = GeomVertexData("m", fmt, Geom.UHStatic)
    vd.setNumRows(len(verts))
    vw = GeomVertexWriter(vd, "vertex")
    cw = GeomVertexWriter(vd, "color")
    for v, c in zip(verts, colors):
        vw.addData3(*v); cw.addData4(*c)
    p = GeomTriangles(Geom.UHStatic)
    for tri in tris: p.addVertices(*tri)
    p.closePrimitive()
    g = Geom(vd); g.addPrimitive(p)
    n = GeomNode("m"); n.addGeom(g)
    return n

def _tube(cx, cy, cz, r0, r1, z0, z1, S, c0, c1=None):
    c1 = c1 or c0; v=[]; c=[]; t=[]
    for i in range(S):
        a0=TAU*i/S; a1=TAU*(i+1)/S; b=len(v)
        v+=[(cx+r0*math.cos(a0),cy+r0*math.sin(a0),cz+z0),
            (cx+r0*math.cos(a1),cy+r0*math.sin(a1),cz+z0),
            (cx+r1*math.cos(a1),cy+r1*math.sin(a1),cz+z1),
            (cx+r1*math.cos(a0),cy+r1*math.sin(a0),cz+z1)]
        c+=[c0,c0,c1,c1]; t+=[(b,b+1,b+2),(b,b+2,b+3)]
    return v, c, t

def _disk(cx, cy, cz, r, S, col):
    v=[(cx,cy,cz)]; c=[col]
    for i in range(S+1):
        a=TAU*i/S
        v.append((cx+r*math.cos(a),cy+r*math.sin(a),cz)); c.append(col)
    return v, c, [(0,i+1,i+2) for i in range(S)]

def _merge(*gs):
    v=[]; c=[]; t=[]
    for gv,gc,gt in gs:
        b=len(v); v+=gv; c+=gc
        t+=[(a+b,x+b,y+b) for a,x,y in gt]
    return v, c, t

# ─────────────────────────────────────────────────────────────────────────────
# MODELS
# ─────────────────────────────────────────────────────────────────────────────

def build_player():
    v=[]; c=[]; t=[]
    H =(0.78,0.83,0.93,1); HD=(0.40,0.44,0.54,1)
    CK=(0.10,0.55,1.00,1); EG=(0.20,0.78,1.00,1)
    EM=(0.12,0.12,0.18,1); AC=(0.92,0.18,0.08,1)
    ST=(0.95,0.88,0.20,1)

    def q(p0,p1,p2,p3,col):
        b=len(v); v.extend([p0,p1,p2,p3]); c.extend([col]*4)
        t.extend([(b,b+1,b+2),(b,b+2,b+3)])
    def tri(p0,p1,p2,col):
        b=len(v); v.extend([p0,p1,p2]); c.extend([col]*3)
        t.append((b,b+1,b+2))

    segs=[( 0.60,0.000,0.000),( 0.50,0.055,0.038),
          ( 0.30,0.090,0.058),( 0.00,0.105,0.068),
          (-0.15,0.098,0.060),(-0.40,0.075,0.048),(-0.60,0.050,0.032)]
    N=8
    for si in range(len(segs)-1):
        z0,rx0,ry0=segs[si]; z1,rx1,ry1=segs[si+1]
        col=H if si%2==0 else HD
        for i in range(N):
            a0=TAU*i/N; a1=TAU*(i+1)/N
            q((rx0*math.cos(a0),ry0*math.sin(a0),z0),
              (rx0*math.cos(a1),ry0*math.sin(a1),z0),
              (rx1*math.cos(a1),ry1*math.sin(a1),z1),
              (rx1*math.cos(a0),ry1*math.sin(a0),z1), col)

    ck=[(0.46,0.00),(0.32,0.055),(0.12,0.065),(-0.08,0.040),(-0.20,0.00)]
    for si in range(len(ck)-1):
        z0,r0=ck[si]; z1,r1=ck[si+1]
        for i in range(7):
            a0=TAU*i/7; a1=TAU*(i+1)/7
            q((r0*math.cos(a0),r0*math.sin(a0),z0),
              (r0*math.cos(a1),r0*math.sin(a1),z0),
              (r1*math.cos(a1),r1*math.sin(a1),z1),
              (r1*math.cos(a0),r1*math.sin(a0),z1), CK)

    for s in [-1,1]:
        q((s*0.10, 0.02, 0.28),(s*0.10,-0.02, 0.28),
          (s*0.70,-0.02, 0.00),(s*0.70, 0.02, 0.00), H)
        q((s*0.10,-0.02, 0.28),(s*0.70,-0.02, 0.00),
          (s*0.65,-0.02,-0.22),(s*0.10,-0.02,-0.28), HD)
        q((s*0.10, 0.02, 0.28),(s*0.70, 0.02, 0.00),
          (s*0.65,-0.02,-0.22),(s*0.10,-0.02,-0.28), H)
        tri((s*0.10,0.025,0.28),(s*0.70,0.010,0.00),(s*0.70,-0.010,0.00),AC)
        q((s*0.12,0.02,0.20),(s*0.50,0.01,0.04),
          (s*0.50,-0.01,0.04),(s*0.12,-0.02,0.20), ST)
        px=s*0.42; pz=-0.22; pr=0.040
        for i in range(8):
            a0=TAU*i/8; a1=TAU*(i+1)/8
            q((px+pr*math.cos(a0),pr*math.sin(a0),pz+0.14),
              (px+pr*math.cos(a1),pr*math.sin(a1),pz+0.14),
              (px+pr*0.82*math.cos(a1),pr*0.82*math.sin(a1),pz-0.14),
              (px+pr*0.82*math.cos(a0),pr*0.82*math.sin(a0),pz-0.14),EM)
            tri((px,0,pz-0.15),
                (px+pr*0.82*math.cos(a0),pr*0.82*math.sin(a0),pz-0.145),
                (px+pr*0.82*math.cos(a1),pr*0.82*math.sin(a1),pz-0.145),EG)

    for s in [-1,1]:
        q((s*0.052, 0.02,-0.14),(s*0.052,-0.02,-0.14),
          (s*0.052,-0.02,-0.58),(s*0.052, 0.02,-0.58), HD)
        tri((s*0.052,0.00,-0.60),(s*0.120,0.00,-0.25),(s*0.052,0.00,-0.14),HD)

    for ex,er in [(0.0,0.052),(-0.072,0.032),(0.072,0.032)]:
        for i in range(10):
            a0=TAU*i/10; a1=TAU*(i+1)/10
            q((ex+er*math.cos(a0),er*math.sin(a0),-0.52),
              (ex+er*math.cos(a1),er*math.sin(a1),-0.52),
              (ex+er*0.82*math.cos(a1),er*0.82*math.sin(a1),-0.70),
              (ex+er*0.82*math.cos(a0),er*0.82*math.sin(a0),-0.70),EM)
            tri((ex,0,-0.72),
                (ex+er*0.82*math.cos(a0),er*0.82*math.sin(a0),-0.70),
                (ex+er*0.82*math.cos(a1),er*0.82*math.sin(a1),-0.70),EG)
    return geom(v,t,c)


def build_wingman():
    """Friendly AI wingman — same as player but with yellow accent."""
    v=[]; c=[]; t=[]
    H=(0.70,0.75,0.85,1); HD=(0.35,0.38,0.48,1)
    CK=(0.10,0.75,0.40,1); EG=(0.20,1.00,0.55,1)
    EM=(0.12,0.12,0.18,1); AC=(0.95,0.75,0.05,1)

    def q(p0,p1,p2,p3,col):
        b=len(v); v.extend([p0,p1,p2,p3]); c.extend([col]*4)
        t.extend([(b,b+1,b+2),(b,b+2,b+3)])
    def tri(p0,p1,p2,col):
        b=len(v); v.extend([p0,p1,p2]); c.extend([col]*3)
        t.append((b,b+1,b+2))

    segs=[( 0.55,0.000,0.000),( 0.46,0.050,0.034),
          ( 0.28,0.082,0.052),( 0.00,0.095,0.062),
          (-0.14,0.088,0.055),(-0.36,0.068,0.044),(-0.55,0.046,0.028)]
    for si in range(len(segs)-1):
        z0,rx0,ry0=segs[si]; z1,rx1,ry1=segs[si+1]
        col=H if si%2==0 else HD
        for i in range(8):
            a0=TAU*i/8; a1=TAU*(i+1)/8
            q((rx0*math.cos(a0),ry0*math.sin(a0),z0),
              (rx0*math.cos(a1),ry0*math.sin(a1),z0),
              (rx1*math.cos(a1),ry1*math.sin(a1),z1),
              (rx1*math.cos(a0),ry1*math.sin(a0),z1),col)

    for s in [-1,1]:
        q((s*0.09,0.02,0.25),(s*0.09,-0.02,0.25),
          (s*0.65,-0.02,0.00),(s*0.65,0.02,0.00),H)
        q((s*0.09,-0.02,0.25),(s*0.65,-0.02,0.00),
          (s*0.60,-0.02,-0.20),(s*0.09,-0.02,-0.25),HD)
        tri((s*0.09,0.022,0.25),(s*0.65,0.009,0.00),(s*0.65,-0.009,0.00),AC)
        for i in range(8):
            a0=TAU*i/8; a1=TAU*(i+1)/8
            px=s*0.38; pz=-0.20; pr=0.036
            q((px+pr*math.cos(a0),pr*math.sin(a0),pz+0.12),
              (px+pr*math.cos(a1),pr*math.sin(a1),pz+0.12),
              (px+pr*0.80*math.cos(a1),pr*0.80*math.sin(a1),pz-0.12),
              (px+pr*0.80*math.cos(a0),pr*0.80*math.sin(a0),pz-0.12),EM)
            tri((px,0,pz-0.13),
                (px+pr*0.80*math.cos(a0),pr*0.80*math.sin(a0),pz-0.128),
                (px+pr*0.80*math.cos(a1),pr*0.80*math.sin(a1),pz-0.128),EG)

    for ex,er in [(0.0,0.048),(-0.065,0.028),(0.065,0.028)]:
        for i in range(10):
            a0=TAU*i/10; a1=TAU*(i+1)/10
            q((ex+er*math.cos(a0),er*math.sin(a0),-0.48),
              (ex+er*math.cos(a1),er*math.sin(a1),-0.48),
              (ex+er*0.80*math.cos(a1),er*0.80*math.sin(a1),-0.64),
              (ex+er*0.80*math.cos(a0),er*0.80*math.sin(a0),-0.64),EM)
            tri((ex,0,-0.66),
                (ex+er*0.80*math.cos(a0),er*0.80*math.sin(a0),-0.64),
                (ex+er*0.80*math.cos(a1),er*0.80*math.sin(a1),-0.64),EG)
    return geom(v,t,c)


def build_saucer(boss=False):
    sc=1.8 if boss else 1.0
    all_v=[]; all_c=[]; all_t=[]
    def add(gv,gc,gt):
        b=len(all_v); all_v.extend(gv); all_c.extend(gc)
        all_t.extend((a+b,x+b,y+b) for a,x,y in gt)

    if boss:
        T=(0.85,0.15,0.05,1); M=(0.65,0.10,0.04,1)
        B=(0.45,0.06,0.02,1); DM=(1.00,0.45,0.08,1)
        DG=(1.00,0.75,0.15,1); LT=(1.00,0.25,0.05,1)
        EG=(1.00,0.55,0.08,1)
    else:
        T=(0.18,0.62,0.28,1); M=(0.12,0.45,0.20,1)
        B=(0.08,0.28,0.12,1); DM=(0.35,0.90,0.45,1)
        DG=(0.55,1.00,0.60,1); LT=(1.00,0.90,0.10,1)
        EG=(0.40,1.00,0.55,1)

    S=24; R=0.55*sc
    for r0,r1,z0,z1,col in [
        (R*0.45,R*1.80,-0.04,0.04,M),(R*0.40,R*1.80,0.04,0.18,T),
        (R*0.38,R*1.62,0.18,0.28,T),(R*0.42,R*1.80,-0.04,-0.14,B),
        (R*0.38,R*1.62,-0.14,-0.25,B)]:
        gv,gc,gt=_tube(0,0,0,r0,r1,z0,z1,S,col); add(gv,gc,gt)
    gv,gc,gt=_tube(0,0,0,R*1.72,R*1.82,-0.12,0.24,S,(0.20,0.62,0.30,1) if not boss else (0.70,0.12,0.04,1))
    add(gv,gc,gt)
    for i in range(0,S,3):
        a=(TAU*i/S+TAU*(i+1)/S)/2
        rx=R*1.85*math.cos(a); ry=R*1.85*math.sin(a)
        gv,gc,gt=_disk(rx,ry,0.08,R*0.10,8,LT); add(gv,gc,gt)

    dome=[(R*0.46,0.00),(R*0.40,0.25),(R*0.30,0.46),
          (R*0.18,0.63),(R*0.07,0.75),(0,0.82)]
    dh=0.65*sc
    for si in range(len(dome)-1):
        r0,f0=dome[si]; z0=0.28+f0*dh
        r1,f1=dome[si+1]; z1=0.28+f1*dh
        col=DG if si>=3 else DM
        gv,gc,gt=_tube(0,0,0,r0,r1,z0,z1,S,col); add(gv,gc,gt)
    gv,gc,gt=_disk(0,0,0.28+dh+0.015,0.05*sc,10,DG); add(gv,gc,gt)

    npos=[(0,0),(R*0.55,0),(-R*0.55,0),(0,R*0.55),(0,-R*0.55),
          (R*0.38,R*0.38),(-R*0.38,R*0.38),(R*0.38,-R*0.38),(-R*0.38,-R*0.38)]
    for nx,ny in npos:
        gv,gc,gt=_disk(nx,ny,-0.27*sc,0.08*sc,8,EG); add(gv,gc,gt)
    return geom(all_v,all_t,all_c)


def build_bullet(enemy=False, powered=False):
    col=(0.3,1.0,0.2,1) if not enemy else (1.0,0.22,0.04,1)
    if powered: col=(0.1,0.75,1.0,1)
    glow=(1,1,0.6,1) if not enemy else (1.0,0.55,0.15,1)
    r=0.045; h=0.38; S=6
    v=[]; c=[]; t=[]
    gv,gc,gt=_tube(0,0,0,0,r,-h*0.28,h*0.28,S,col)
    b=len(v); v+=gv; c+=gc; t+=[(a+b,x+b,y+b) for a,x,y in gt]
    gv,gc,gt=_tube(0,0,0,0,r*0.42,h*0.28,h,S,col,glow)
    b=len(v); v+=gv; c+=gc; t+=[(a+b,x+b,y+b) for a,x,y in gt]
    return geom(v,t,c)


def build_missile():
    """Heat-seeking missile — elongated with fins."""
    v=[]; c=[]; t=[]
    EM=(0.25,0.25,0.30,1); EG=(1.0,0.55,0.10,1); FIN=(0.40,0.40,0.48,1)
    gv,gc,gt=_tube(0,0,0,0,0.06,-0.06,0.30,8,EM)
    b=len(v); v+=gv; c+=gc; t+=[(a+b,x+b,y+b) for a,x,y in gt]
    gv,gc,gt=_tube(0,0,0,0,0.04,0.30,0.42,8,EM,(1.0,0.80,0.20,1))
    b=len(v); v+=gv; c+=gc; t+=[(a+b,x+b,y+b) for a,x,y in gt]
    # Small fins
    for ang in [0, math.pi/2, math.pi, 3*math.pi/2]:
        fx=0.08*math.cos(ang); fz=0.08*math.sin(ang)
        bv=len(v)
        v+=[(fx,fz,-0.06),(fx*1.8,fz*1.8,-0.06),(fx*1.8,fz*1.8,-0.20),(fx,fz,-0.20)]
        c+=[FIN]*4; t+=[(bv,bv+1,bv+2),(bv,bv+2,bv+3)]
    return geom(v,t,c)


def build_powerup(kind):
    cols={"rapid":(0.2,0.8,1.0,1),"shield":(0.3,1.0,0.4,1),
          "bomb":(1.0,0.6,0.1,1),"score":(1.0,0.9,0.1,1),
          "missile":(1.0,0.4,0.8,1)}
    col=cols.get(kind,(1,1,1,1))
    v=[]; c=[]; t=[]
    gv,gc,gt=_tube(0,0,0,0.18,0.20,-0.18,0.18,12,col)
    b=len(v); v+=gv; c+=gc; t+=[(a+b,x+b,y+b) for a,x,y in gt]
    gv2,gc2,gt2=_disk(0,0,0.19,0.18,12,col)
    b=len(v); v+=gv2; c+=gc2; t+=[(a+b,x+b,y+b) for a,x,y in gt2]
    gv3,gc3,gt3=_disk(0,0,-0.19,0.18,12,col)
    b=len(v); v+=gv3; c+=gc3; t+=[(a+b,x+b,y+b) for a,x,y in gt3]
    return geom(v,t,c)


def build_debris(r=0.5,seed=0):
    rng=random.Random(seed); phi=(1+math.sqrt(5))/2
    bv=[(-1,phi,0),(1,phi,0),(-1,-phi,0),(1,-phi,0),
        (0,-1,phi),(0,1,phi),(0,-1,-phi),(0,1,-phi),
        (phi,0,-1),(phi,0,1),(-phi,0,-1),(-phi,0,1)]
    verts=[]
    for vv in bv:
        n=math.sqrt(sum(x*x for x in vv)); rr=r*rng.uniform(0.6,1.4)
        verts.append(tuple(x/n*rr for x in vv))
    tris=[(0,11,5),(0,5,1),(0,1,7),(0,7,10),(0,10,11),
          (1,5,9),(5,11,4),(11,10,2),(10,7,6),(7,1,8),
          (3,9,4),(3,4,2),(3,2,6),(3,6,8),(3,8,9),
          (4,9,5),(2,4,11),(6,2,10),(8,6,7),(9,8,1)]
    g=rng.uniform(0.42,0.68)
    return geom(verts,tris,[(g,g*0.86,g*0.76,1)]*len(verts))


def build_particle(col,s=None):
    s=s or random.uniform(0.05,0.22); a=random.uniform(0,TAU)
    v=[(0,0,0),(s*math.cos(a),s*math.sin(a),0),
       (s*math.cos(a+1.1),s*math.sin(a+1.1),s*0.55)]
    return geom(v,[(0,1,2)],[col]*3)


def build_rain_drop():
    v=[(0,0,0),(0.008,0,0),(0.004,0,-0.35)]
    return geom(v,[(0,1,2)],[(0.55,0.65,0.90,0.55)]*3)


# ─────────────────────────────────────────────────────────────────────────────
# ENVIRONMENT
# ─────────────────────────────────────────────────────────────────────────────

def build_environment():
    v=[]; c=[]; t=[]

    def q(p0,p1,p2,p3,col):
        b=len(v); v.extend([p0,p1,p2,p3]); c.extend([col]*4)
        t.extend([(b,b+1,b+2),(b,b+2,b+3)])
    def tri(p0,p1,p2,col):
        b=len(v); v.extend([p0,p1,p2]); c.extend([col]*3)
        t.append((b,b+1,b+2))

    # Sky gradient
    sky=[(-5,(0.95,0.45,0.15,1)),(2,(0.75,0.28,0.12,1)),
         (8,(0.50,0.14,0.28,1)),(16,(0.28,0.08,0.38,1)),
         (28,(0.14,0.04,0.26,1)),(50,(0.06,0.02,0.14,1))]
    for si in range(len(sky)-1):
        z0,c0=sky[si]; z1,c1=sky[si+1]
        b=len(v); v.extend([(-180,100,z0),(180,100,z0),(180,100,z1),(-180,100,z1)])
        c.extend([c0,c0,c1,c1]); t.extend([(b,b+1,b+2),(b,b+2,b+3)])

    # Ground
    q((-180,100,-9),(180,100,-9),(180,-12,-9),(-180,-12,-9),(0.28,0.20,0.14,1))
    rng=random.Random(13)
    for _ in range(22):
        sx=rng.uniform(-120,120); sy=rng.uniform(-5,80); sr=rng.uniform(3,10)
        for i in range(8):
            a0=TAU*i/8; a1=TAU*(i+1)/8
            tri((sx,sy,-8.85),(sx+sr*math.cos(a0),sy,-8.85+sr*math.sin(a0)*0.28),
                (sx+sr*math.cos(a1),sy,-8.85+sr*math.sin(a1)*0.28),(0.14,0.10,0.07,1))

    # Road
    q((-5,100,-8.79),(5,100,-8.79),(5,-12,-8.79),(-5,-12,-8.79),(0.30,0.28,0.26,1))
    for my in range(-8,100,12):
        q((-0.3,my+5,-8.74),(0.3,my+5,-8.74),(0.3,my+8,-8.74),(-0.3,my+8,-8.74),(0.80,0.75,0.18,1))

    # Buildings with damage
    bld=[(-88,85,14,40,0),(-72,85,10,28,1),(-56,85,16,55,2),
         (-40,85,11,32,0),(-26,85, 8,44,3),(-14,85, 6,22,1),
         (-4, 85, 5,18,0),(  6,85, 8,36,2),(16, 85,14,60,0),
         ( 32,85,10,28,2),(44, 85,13,50,1),(58, 85,16,38,3),
         ( 74,85,10,25,0),(86, 85,12,20,1)]
    bld_base=[(0.38,0.34,0.30,1),(0.30,0.27,0.24,1),
              (0.35,0.30,0.26,1),(0.25,0.22,0.20,1)]
    rng2=random.Random(7)
    for bx,by,bw,bh,ci in bld:
        col=bld_base[ci]; dk=(col[0]*0.55,col[1]*0.55,col[2]*0.55,1)
        bz=-9
        q((bx,by,bz),(bx+bw,by,bz),(bx+bw,by,bz+bh),(bx,by,bz+bh),col)
        q((bx+bw,by,bz),(bx+bw,by+3.5,bz),(bx+bw,by+3.5,bz+bh),(bx+bw,by,bz+bh),dk)
        # Jagged damaged top
        for j in range(5):
            jx=bx+j*(bw/5); jh=bh*rng2.uniform(0.65,1.0); jw=bw/5
            q((jx,by-0.1,bz+jh),(jx+jw,by-0.1,bz+jh),
              (jx+jw,by-0.1,bz+bh),(jx,by-0.1,bz+bh),(0.03,0.02,0.01,1))
        # Fire windows
        for wr in range(max(1,int(bh/8))):
            for wc in range(max(1,int(bw/5))):
                wx=bx+1.0+wc*(bw-1.5)/max(1,int(bw/5))
                wz=bz+2.0+wr*7
                if rng2.random()<0.40:
                    wc2=(1.00,0.55,0.08,0.95)
                elif rng2.random()<0.3:
                    wc2=(0.90,0.38,0.06,0.80)
                else:
                    wc2=(0.20,0.16,0.12,0.60)
                q((wx,by-0.12,wz),(wx+1.2,by-0.12,wz),
                  (wx+1.2,by-0.12,wz+2.0),(wx,by-0.12,wz+2.0),wc2)

    # Smoke
    for smx,smy,smz in [(-62,82,8),(-22,83,12),(14,84,18),(52,82,10),(-38,83,6),(28,83,14)]:
        for seg in range(14):
            tf=seg/14; sw=1.0+tf*3.5; sz=smz+seg*3.2
            alpha=0.22-tf*0.17
            col=(0.10+tf*0.04,0.08+tf*0.04,0.06+tf*0.03,alpha)
            for i in range(7):
                a0=TAU*i/7; a1=TAU*(i+1)/7
                tri((smx,smy,sz),(smx+sw*math.cos(a0),smy,sz+sw*math.sin(a0)*0.4),
                    (smx+sw*math.cos(a1),smy,sz+sw*math.sin(a1)*0.4),col)

    # Horizon explosions
    for fx,fy,fz,fr in [(-65,88,2,3.5),(35,87,0,4.0),(-10,89,3,2.8),(70,86,1,3.2),(-38,90,4,2.5)]:
        for i in range(12):
            a0=TAU*i/12; a1=TAU*(i+1)/12
            tri((fx,fy,fz),(fx+fr*math.cos(a0),fy,fz+fr*math.sin(a0)),
                (fx+fr*math.cos(a1),fy,fz+fr*math.sin(a1)),(1.00,0.65,0.10,0.80))
        for i in range(12):
            a0=TAU*i/12; a1=TAU*(i+1)/12
            q((fx+fr*math.cos(a0),fy,fz+fr*math.sin(a0)),
              (fx+fr*math.cos(a1),fy,fz+fr*math.sin(a1)),
              (fx+fr*1.7*math.cos(a1),fy,fz+fr*1.7*math.sin(a1)),
              (fx+fr*1.7*math.cos(a0),fy,fz+fr*1.7*math.sin(a0)),
              (0.90,0.45,0.08,0.35))

    # Alien tractor beams
    for bx,bz,blen in [(-45,15,22),(20,20,26),(55,12,18),(-15,25,20)]:
        for i in range(8):
            a=TAU*i/8
            q((bx+0.25*math.cos(a),100,bz+0.25*math.sin(a)),
              (bx+0.25*math.cos(a+TAU/8),100,bz+0.25*math.sin(a+TAU/8)),
              (bx+1.4*math.cos(a+TAU/8),100,bz-blen+1.4*math.sin(a+TAU/8)),
              (bx+1.4*math.cos(a),100,bz-blen+1.4*math.sin(a)),
              (0.25,1.00,0.35,0.10))

    # Moon
    mx,my,mz,mr=-72,95,36,5.5
    for i in range(16):
        a0=TAU*i/16; a1=TAU*(i+1)/16
        tri((mx,my,mz),(mx+mr*math.cos(a0),my,mz+mr*math.sin(a0)),
            (mx+mr*math.cos(a1),my,mz+mr*math.sin(a1)),(0.80,0.78,0.70,0.88))
    for i in range(16):
        a0=TAU*i/16; a1=TAU*(i+1)/16
        q((mx+mr*math.cos(a0),my,mz+mr*math.sin(a0)),
          (mx+mr*math.cos(a1),my,mz+mr*math.sin(a1)),
          (mx+mr*2.2*math.cos(a1),my,mz+mr*2.2*math.sin(a1)),
          (mx+mr*2.2*math.cos(a0),my,mz+mr*2.2*math.sin(a0)),
          (0.65,0.62,0.50,0.07))

    # Stars
    rng3=random.Random(42)
    for _ in range(220):
        sx=rng3.uniform(-160,160); sy=95; sz=rng3.uniform(8,48)
        sr=rng3.uniform(0.12,0.40); alpha=rng3.uniform(0.28,0.82)
        for i in range(5):
            a0=TAU*i/5; a1=TAU*(i+1)/5
            tri((sx,sy,sz),(sx+sr*math.cos(a0),sy,sz+sr*math.sin(a0)),
                (sx+sr*math.cos(a1),sy,sz+sr*math.sin(a1)),(1,1,1,alpha))

    return geom(v,t,c)


# ─────────────────────────────────────────────────────────────────────────────
# RADAR WIDGET
# ─────────────────────────────────────────────────────────────────────────────

class Radar:
    """Minimap radar in bottom-right corner."""
    def __init__(self, base):
        self.base = base
        self.cx = 1.12; self.cy = -0.78
        self.r  = 0.18
        self._dots = []
        # Radar frame
        ls = LineSegs(); ls.setColor(0.20,0.80,0.30,0.85); ls.setThickness(2)
        for i in range(48):
            a0=TAU*i/48; a1=TAU*(i+1)/48
            ls.moveTo(self.cx+self.r*math.cos(a0),0,self.cy+self.r*math.sin(a0))
            ls.drawTo(self.cx+self.r*math.cos(a1),0,self.cy+self.r*math.sin(a1))
        # Cross hairs
        ls.moveTo(self.cx-self.r,0,self.cy); ls.drawTo(self.cx+self.r,0,self.cy)
        ls.moveTo(self.cx,0,self.cy-self.r); ls.drawTo(self.cx,0,self.cy+self.r)
        self.frame = base.aspect2d.attachNewNode(ls.create())
        # Background
        cm = CardMaker("radar_bg")
        cm.setFrame(self.cx-self.r-0.005, self.cx+self.r+0.005,
                    self.cy-self.r-0.005, self.cy+self.r+0.005)
        self.bg = base.aspect2d.attachNewNode(cm.generate())
        self.bg.setColor(0,0.05,0,0.55)
        self.bg.setTransparency(TransparencyAttrib.MAlpha)
        self.bg.setBin("background",0)
        # Label
        self.lbl = OnscreenText(text="RADAR",pos=(self.cx,self.cy+self.r+0.03),
            scale=0.032,fg=(0.20,0.80,0.30,0.80),shadow=(0,0,0,0.7),
            align=TextNode.ACenter,parent=base.aspect2d)

    def update(self, enemies, px, pz, world_range=16):
        for d in self._dots:
            d.removeNode()
        self._dots.clear()
        # Player blip (white center)
        ls=LineSegs(); ls.setColor(1,1,1,1); ls.setThickness(4)
        ls.moveTo(self.cx-0.008,0,self.cy); ls.drawTo(self.cx+0.008,0,self.cy)
        ls.moveTo(self.cx,0,self.cy-0.008); ls.drawTo(self.cx,0,self.cy+0.008)
        nd=self.base.aspect2d.attachNewNode(ls.create()); self._dots.append(nd)
        # Enemy blips
        for en in enemies:
            ep=en["np"].getPos()
            rx=(ep.x-px)/world_range*self.r
            ry=(ep.y   )/world_range*self.r
            if rx*rx+ry*ry>self.r*self.r: continue
            col=(1.0,0.30,0.10,1) if en.get("boss") else (0.20,1.00,0.30,1)
            ls2=LineSegs(); ls2.setColor(*col); ls2.setThickness(5)
            ls2.moveTo(self.cx+rx-0.006,0,self.cy+ry)
            ls2.drawTo(self.cx+rx+0.006,0,self.cy+ry)
            nd2=self.base.aspect2d.attachNewNode(ls2.create())
            self._dots.append(nd2)

    def destroy(self):
        for d in self._dots: d.removeNode()
        self.frame.removeNode(); self.bg.removeNode(); self.lbl.destroy()


# ─────────────────────────────────────────────────────────────────────────────
# ENGINE TRAIL
# ─────────────────────────────────────────────────────────────────────────────

class EngineTrail:
    """Cyan glow trail behind engine nozzles."""
    def __init__(self, render, color=(0.20,0.78,1.00,1)):
        self.render=render; self.color=color
        self.points=[]; self.max_pts=18; self.nodes=[]

    def update(self, pos, dt):
        self.points.append((pos.x, pos.y, pos.z))
        if len(self.points)>self.max_pts:
            self.points.pop(0)
        for nd in self.nodes: nd.removeNode()
        self.nodes.clear()
        if len(self.points)<2: return
        ls=LineSegs(); ls.setThickness(2.5)
        for i,p in enumerate(self.points):
            alpha=self.color[3]*(i/len(self.points))*0.7
            ls.setColor(self.color[0],self.color[1],self.color[2],alpha)
            if i==0: ls.moveTo(*p)
            else: ls.drawTo(*p)
        nd=self.render.attachNewNode(ls.create())
        nd.setTransparency(TransparencyAttrib.MAlpha)
        self.nodes.append(nd)

    def clear(self):
        for nd in self.nodes: nd.removeNode()
        self.nodes.clear(); self.points.clear()


# ─────────────────────────────────────────────────────────────────────────────
# KILL FEED
# ─────────────────────────────────────────────────────────────────────────────

class KillFeed:
    def __init__(self):
        self.entries=[]; self.max=5

    def add(self, text, col=(1,0.85,0.20,1)):
        lbl=OnscreenText(text=text,pos=(1.30,-0.30-len(self.entries)*0.08),
            scale=0.042,fg=col,shadow=(0,0,0,0.85),align=TextNode.ARight)
        self.entries.append({"lbl":lbl,"life":3.5,"col":col})
        if len(self.entries)>self.max:
            old=self.entries.pop(0)
            old["lbl"].destroy()
        # Reposition
        for i,e in enumerate(self.entries):
            e["lbl"].setPos(1.30,-0.30-i*0.08)

    def update(self,dt):
        for e in self.entries[:]:
            e["life"]-=dt
            alpha=min(1.0,e["life"])
            e["lbl"].setFg((e["col"][0],e["col"][1],e["col"][2],max(0,alpha)))
            if e["life"]<=0:
                e["lbl"].destroy(); self.entries.remove(e)

    def clear(self):
        for e in self.entries: e["lbl"].destroy()
        self.entries.clear()


# ─────────────────────────────────────────────────────────────────────────────
# MAIN GAME
# ─────────────────────────────────────────────────────────────────────────────

class AlienInvasion(ShowBase):

    POWERUP_TYPES=["rapid","shield","bomb","score","missile"]

    def __init__(self):
        ShowBase.__init__(self)
        self.setBackgroundColor(0.18,0.08,0.22,1)
        self.disableMouse()
        # Anti-aliasing
        self.render.setAntialias(AntialiasAttrib.MMultisample,4)

        # State
        self.state="menu"; self.score=0; self.best=0
        self.lives=3; self.wave=1; self.shoot_cd=0
        self.invincible=0; self.shake_amt=0; self.wave_timer=0
        self.combo=0; self.combo_timer=0; self.max_combo=0
        self.streak=0; self.multiplier=1
        self.shield_hp=0; self.rapid_timer=0; self.missile_count=0
        self.boss_wave=False; self.boss_phase=1
        self.rain_active=False; self.rain_timer=0
        self.target_lock=None; self.lock_timer=0

        # Lists
        self.bullets=[]; self.en_bullets=[]; self.missiles=[]
        self.enemies=[]; self.debris_list=[]; self.particles=[]
        self.powerups=[]; self.rain_drops=[]; self.trails=[]
        self.wingmen=[]

        self.px=0.0; self.pz=0.0
        self.keys={"left":False,"right":False,"up":False,"down":False,
                   "shoot":False,"missile":False}

        self._init_lights()
        self._init_env()
        self._init_hud()
        self._show_menu()

        binds=[("arrow_left","left",True),("arrow_left-up","left",False),
               ("arrow_right","right",True),("arrow_right-up","right",False),
               ("arrow_up","up",True),("arrow_up-up","up",False),
               ("arrow_down","down",True),("arrow_down-up","down",False),
               ("a","left",True),("a-up","left",False),
               ("d","right",True),("d-up","right",False),
               ("w","up",True),("w-up","up",False),
               ("s","down",True),("s-up","down",False)]
        for k,n,val in binds: self.accept(k,self._key,[n,val])
        self.accept("space",    self._key,["shoot",True])
        self.accept("space-up", self._key,["shoot",False])
        self.accept("f",        self._key,["missile",True])
        self.accept("f-up",     self._key,["missile",False])
        self.accept("escape",   self._esc)
        self.accept("enter",    self._enter)
        self.taskMgr.add(self._update,"upd")

    def _key(self,n,v): self.keys[n]=v
    def _esc(self):
        if self.state=="playing": sys.exit()
    def _enter(self):
        if self.state in ("menu","dead"): self._start()

    # ── Lighting ─────────────────────────────────────────────────────────────

    def _init_lights(self):
        a=AmbientLight("a"); a.setColor(Vec4(0.55,0.50,0.60,1))
        self.render.setLight(self.render.attachNewNode(a))
        d=DirectionalLight("sun"); d.setColor(Vec4(1.20,0.90,0.55,1))
        dn=self.render.attachNewNode(d); dn.setHpr(22,-46,0)
        self.render.setLight(dn)
        d2=DirectionalLight("fill"); d2.setColor(Vec4(0.40,0.50,0.80,1))
        d2n=self.render.attachNewNode(d2); d2n.setHpr(185,-18,0)
        self.render.setLight(d2n)
        # Auto-shader for specular highlights
        self.render.setShaderAuto()

    def _init_env(self):
        self.env=self.render.attachNewNode(build_environment())
        self.env.setTwoSided(True)
        # Atmospheric fog
        fog=Fog("atmo")
        fog.setColor(0.28,0.12,0.18)
        fog.setExpDensity(0.0015)
        self.render.setFog(fog)

    # ── HUD ──────────────────────────────────────────────────────────────────

    def _init_hud(self):
        def L(txt,pos,fg,sc=0.055,align=TextNode.ALeft):
            return OnscreenText(text=txt,pos=pos,scale=sc,fg=fg,
                shadow=(0,0,0,0.90),align=align)
        self.h_score = L("0",      (-1.32, 0.94),(1.00,0.88,0.20,1),sc=0.075)
        self.h_lives = L("♥♥♥",   (-1.32, 0.82),(1.00,0.22,0.22,1))
        self.h_wave  = L("WAVE 1", (-1.32, 0.72),(0.28,0.78,1.00,1))
        self.h_best  = L("BEST:0", ( 1.32, 0.94),(0.65,0.65,0.70,0.80),
                         sc=0.044,align=TextNode.ARight)
        self.h_mult  = L("",       ( 1.32, 0.82),(1.00,0.55,0.08,1),
                         sc=0.058,align=TextNode.ARight)
        self.h_combo = OnscreenText(text="",pos=(0,0.68),scale=0.092,
            fg=(1.0,0.85,0.10,1),shadow=(0,0,0,0.92),align=TextNode.ACenter)
        self.h_msg   = OnscreenText(text="",pos=(0,0.28),scale=0.105,
            fg=(1.0,0.18,0.04,1),shadow=(0,0,0,0.96),align=TextNode.ACenter)
        self.h_shield= L("",(-1.32,0.62),(0.18,0.78,1.00,1))
        self.h_rapid = L("",(-1.32,0.52),(0.18,1.00,0.38,1))
        self.h_missile=L("",(-1.32,0.42),(1.00,0.40,0.80,1))
        self.h_lock  = OnscreenText(text="⊕ LOCKED",pos=(0,-0.60),scale=0.058,
            fg=(1.0,0.25,0.05,1),shadow=(0,0,0,0.9),align=TextNode.ACenter)
        self.h_streak= L("",( 1.32, 0.72),(0.80,0.30,1.00,0.90),
                         sc=0.042,align=TextNode.ARight)
        self.h_rain  = OnscreenText(text="⛈ STORM",pos=(0,-0.88),scale=0.048,
            fg=(0.50,0.65,0.95,0.85),shadow=(0,0,0,0.8),align=TextNode.ACenter)
        self.h_wingman=L("",(-1.32,0.32),(0.20,1.00,0.55,0.90))
        for h in [self.h_score,self.h_lives,self.h_wave,self.h_best,
                  self.h_mult,self.h_combo,self.h_msg,self.h_shield,
                  self.h_rapid,self.h_missile,self.h_lock,self.h_streak,
                  self.h_rain,self.h_wingman]:
            h.hide()
        self.kill_feed=KillFeed()
        self.radar=None

    def _upd_hud(self):
        self.h_score.setText(f"{self.score:,}")
        self.h_wave.setText(f"WAVE {self.wave}"+(" ★BOSS" if self.boss_wave else ""))
        self.h_best.setText(f"BEST:{self.best:,}")
        hearts="♥"*self.lives+"♡"*max(0,3-self.lives)
        self.h_lives.setText(hearts)
        if self.multiplier>1:
            self.h_mult.setText(f"x{self.multiplier} SCORE"); self.h_mult.show()
        else: self.h_mult.hide()
        if self.combo>=3:
            self.h_combo.setText(f"⚡ COMBO x{self.combo}!"); self.h_combo.show()
        else: self.h_combo.hide()
        self.h_shield.setText(f"🛡 SHIELD {self.shield_hp}") if self.shield_hp>0 else None
        self.h_shield.show() if self.shield_hp>0 else self.h_shield.hide()
        self.h_rapid.setText(f"⚡ RAPID {self.rapid_timer:.1f}s") if self.rapid_timer>0 else None
        self.h_rapid.show() if self.rapid_timer>0 else self.h_rapid.hide()
        self.h_missile.setText(f"🚀 MISSILES: {self.missile_count}") if self.missile_count>0 else None
        self.h_missile.show() if self.missile_count>0 else self.h_missile.hide()
        if self.streak>=3:
            self.h_streak.setText(f"STREAK {self.streak}🔥"); self.h_streak.show()
        else: self.h_streak.hide()
        # Rain indicator
        self.h_rain.show() if self.rain_active else self.h_rain.hide()
        # Wingman status
        alive_wm=len(self.wingmen)
        if alive_wm>0:
            self.h_wingman.setText(f"WINGMAN: {'ONLINE' if alive_wm>0 else 'KIA'}")
            self.h_wingman.show()
        else: self.h_wingman.hide()
        # Target lock
        if self.target_lock and self.target_lock in self.enemies:
            self.h_lock.show()
        else: self.h_lock.hide()

    # ── Menu ─────────────────────────────────────────────────────────────────

    def _show_menu(self):
        self.state="menu"
        self.menu=OnscreenText(
            text="ALIEN INVASION\n\n"
                 "Defend the city from the alien fleet!\n\n"
                 "WASD / Arrows  ─  Move\n"
                 "SPACE  ─  Fire cannons\n"
                 "F  ─  Fire heat-seeking missile\n\n"
                 "Collect power-ups  •  Build combos\n"
                 "Your wingman fights beside you!\n"
                 "Boss every 5 waves  •  Storm events!\n\n"
                 "ENTER to Launch   ESC to Quit",
            pos=(0,0.35),scale=0.062,
            fg=(0.92,0.50,0.08,1),shadow=(0,0,0,0.98),
            align=TextNode.ACenter)

    def _hide_menu(self):
        if hasattr(self,"menu") and self.menu:
            self.menu.destroy(); self.menu=None
        if hasattr(self,"dead") and self.dead:
            self.dead.destroy(); self.dead=None

    # ── Start / clear ─────────────────────────────────────────────────────────

    def _start(self):
        self._hide_menu()
        self._clear()
        self.score=0; self.lives=3; self.wave=1
        self.combo=0; self.combo_timer=0; self.max_combo=0
        self.streak=0; self.multiplier=1
        self.shield_hp=0; self.rapid_timer=0
        self.missile_count=3; self.wave_timer=0
        self.boss_wave=False; self.boss_phase=1
        self.rain_active=False; self.rain_timer=0
        self.target_lock=None
        self.state="playing"
        self._spawn_player()
        self._spawn_wingman()
        self._spawn_wave()
        for h in [self.h_score,self.h_lives,self.h_wave,self.h_best]:
            h.show()
        self.h_combo.hide(); self.h_msg.hide(); self.h_lock.hide()
        self._upd_hud()
        # Radar
        if self.radar: self.radar.destroy()
        self.radar=Radar(self)
        self.camera.setPos(0,-16,2.5)
        self.camera.lookAt(0,12,0)

    def _clear(self):
        lists=[self.bullets,self.en_bullets,self.missiles,self.enemies,
               self.debris_list,self.particles,self.powerups,self.rain_drops]
        for lst in lists:
            for o in lst:
                if isinstance(o,dict) and "np" in o:
                    o["np"].removeNode()
                    if "pln" in o:
                        try: self.render.clearLight(o["pln"]); o["pln"].removeNode()
                        except: pass
                elif isinstance(o,NodePath): o.removeNode()
            lst.clear()
        for wm in self.wingmen:
            if "np" in wm: wm["np"].removeNode()
            if "trail" in wm: wm["trail"].clear()
        self.wingmen.clear()
        for tr in self.trails: tr.clear()
        self.trails.clear()
        if hasattr(self,"player_np") and self.player_np:
            try: self.render.clearLight(self.eng_light)
            except: pass
            self.player_np.removeNode()
        if self.radar: self.radar.destroy(); self.radar=None
        self.kill_feed.clear()

    def _spawn_player(self):
        self.px=0.0; self.pz=0.0; self.invincible=0
        self.player_np=self.render.attachNewNode(build_player())
        self.player_np.setPos(0,0,0); self.player_np.setTwoSided(True)
        # Engine glow light
        pl=PointLight("eng"); pl.setColor(Vec4(0.12,0.50,1.0,1))
        pl.setAttenuation((1,0,0.12))
        self.eng_light=self.player_np.attachNewNode(pl)
        self.eng_light.setPos(0,0,-0.75)
        self.render.setLight(self.eng_light)
        # Engine trail
        self.player_trail=EngineTrail(self.render)
        self.trails.append(self.player_trail)

    def _spawn_wingman(self):
        np=self.render.attachNewNode(build_wingman())
        np.setPos(-3.5,2,0); np.setTwoSided(True)
        pl=PointLight("wmeng"); pl.setColor(Vec4(0.10,0.80,0.40,1))
        pl.setAttenuation((1,0,0.15))
        pln=np.attachNewNode(pl); pln.setPos(0,0,-0.65)
        self.render.setLight(pln)
        trail=EngineTrail(self.render,color=(0.18,1.0,0.50,0.8))
        self.trails.append(trail)
        self.wingmen.append({"np":np,"pln":pln,"trail":trail,
            "ox":-3.5,"oz":0.0,"shoot_cd":0.22,"hp":5})

    # ── Wave spawning ─────────────────────────────────────────────────────────

    def _spawn_wave(self):
        self.boss_wave=(self.wave%5==0); self.boss_phase=1
        self.multiplier=1+self.streak//3
        # Chance of rain storm every 3 waves
        if self.wave%3==0 and not self.rain_active:
            self.rain_active=True; self.rain_timer=20.0
            self.kill_feed.add("⛈ STORM WARNING!","(0.50,0.65,0.95,1)")
        if self.boss_wave:
            self._add_enemy(0,42,3,boss=True)
        else:
            formation=self.wave%4; count=3+self.wave*2
            if formation==0:
                for i in range(count):
                    row=i//2; side=1 if i%2==0 else -1
                    self._add_enemy(side*(row+1)*2.8,28+row*5,random.uniform(-3,2))
            elif formation==1:
                cols=min(4,max(2,count//2))
                for i in range(count):
                    self._add_enemy((i%cols-cols//2)*4.0,26+(i//cols)*6,random.uniform(-2,2))
            elif formation==2:
                for i in range(count):
                    side=1 if i%2==0 else -1
                    self._add_enemy(side*random.uniform(4,11),24+i*3.5,random.uniform(-3,2))
            else:
                for i in range(count):
                    self._add_enemy(random.uniform(-11,11),random.uniform(22,52),
                                    random.uniform(-4,2))
        for _ in range(2+self.wave):
            r=random.uniform(0.25,0.65)
            np=self.render.attachNewNode(build_debris(r,seed=random.randint(0,9999)))
            np.setPos(random.uniform(-13,13),random.uniform(18,48),random.uniform(-7,0))
            np.setTwoSided(True)
            self.debris_list.append({"np":np,"spd":random.uniform(3,5+self.wave*0.3),
                "r":r,"spin":(random.uniform(-1,1),random.uniform(-1,1),
                               random.uniform(-1,1)),"hp":1+self.wave//3})

    def _add_enemy(self,x,y,z,boss=False):
        np=self.render.attachNewNode(build_saucer(boss=boss))
        np.setPos(x,y,z); np.setTwoSided(True)
        gcol=Vec4(1.0,0.35,0.05,1) if boss else Vec4(0.18,0.88,0.28,1)
        pl=PointLight("gl"); pl.setColor(gcol); pl.setAttenuation((1,0,0.12 if boss else 0.18))
        pln=np.attachNewNode(pl); pln.setPos(0,0,-0.5 if not boss else -0.9)
        self.render.setLight(pln)
        self.enemies.append({"np":np,"pln":pln,"hp":(8+self.wave*3) if boss else (2+self.wave),
            "spd":2.2 if boss else (3.0+self.wave*0.28),
            "shoot_cd":0.7 if boss else random.uniform(1.4,3.0),
            "strafe":random.uniform(0,TAU),"bob":random.uniform(0,TAU),"boss":boss})

    # ── Firing ────────────────────────────────────────────────────────────────

    def _fire(self):
        fast=self.rapid_timer>0
        offsets=[-0.17,0.0,0.17] if fast else [-0.17,0.17]
        for ox in offsets:
            np=self.render.attachNewNode(build_bullet(powered=fast))
            np.setPos(self.px+ox,0,self.pz-0.32); np.setTwoSided(True)
            self.bullets.append({"np":np,"spd":44})
            # Muzzle flash point light (brief)
            fl=self.render.attachNewNode(build_particle((1.0,0.82,0.28,1),s=0.10))
            fl.setPos(self.px+ox,0,self.pz-0.32)
            self.particles.append({"np":fl,"life":0.035,"vx":0,"vy":0,"vz":0})

    def _fire_enemy(self,pos,boss=False):
        angles=[-0.22,0,0.22] if boss else [0]
        for ang in angles:
            np=self.render.attachNewNode(build_bullet(enemy=True))
            np.setPos(pos.x,pos.y,pos.z-0.5); np.setTwoSided(True)
            self.en_bullets.append({"np":np,"spd":10+self.wave*0.4,"ang":ang})

    def _fire_missile(self):
        if self.missile_count<=0: return
        if not self.target_lock or self.target_lock not in self.enemies: return
        self.missile_count-=1
        np=self.render.attachNewNode(build_missile())
        np.setPos(self.px,0,self.pz); np.setTwoSided(True)
        # Missile light
        pl=PointLight("ms"); pl.setColor(Vec4(1.0,0.6,0.1,1))
        pl.setAttenuation((1,0,0.25))
        pln=np.attachNewNode(pl)
        self.render.setLight(pln)
        trail=EngineTrail(self.render,color=(1.0,0.55,0.10,0.9))
        self.trails.append(trail)
        self.missiles.append({"np":np,"pln":pln,"trail":trail,
            "target":self.target_lock,"spd":18,"life":4.0})
        self.kill_feed.add(f"🚀 Missile away!")

    def _fire_wingman(self,wm,dt):
        wm["shoot_cd"]-=dt
        if wm["shoot_cd"]<=0 and self.enemies:
            wm["shoot_cd"]=random.uniform(0.35,0.65)
            pos=wm["np"].getPos()
            np=self.render.attachNewNode(build_bullet(powered=False))
            np.setPos(pos.x,pos.y,pos.z-0.3); np.setTwoSided(True)
            self.bullets.append({"np":np,"spd":40})

    # ── Power-ups ─────────────────────────────────────────────────────────────

    def _drop_powerup(self,pos):
        if random.random()>0.30: return
        kind=random.choice(self.POWERUP_TYPES)
        np=self.render.attachNewNode(build_powerup(kind))
        np.setPos(pos.x,pos.y,pos.z); np.setTwoSided(True)
        pl=PointLight("pugl")
        cols={"rapid":(0.2,0.8,1.0,1),"shield":(0.3,1.0,0.4,1),
              "bomb":(1.0,0.6,0.1,1),"score":(1.0,0.9,0.1,1),"missile":(1.0,0.4,0.8,1)}
        pl.setColor(Vec4(*cols.get(kind,(1,1,1,1))))
        pl.setAttenuation((1,0,0.35))
        pln=np.attachNewNode(pl); self.render.setLight(pln)
        self.powerups.append({"np":np,"pln":pln,"kind":kind,
            "vy":-2.2,"spin":0,"life":9.0})

    def _apply_powerup(self,kind):
        msgs={"rapid":"⚡ RAPID FIRE!","shield":"🛡 SHIELD UP!",
              "bomb":"💥 SCREEN BOMB!","score":"★ SCORE x+1!",
              "missile":"🚀 +3 MISSILES!"}
        self.h_msg.setText(msgs.get(kind,"POWER UP!")); self.h_msg.show()
        taskMgr.doMethodLater(1.8,lambda t:(self.h_msg.hide() or Task.done),"hmpw")
        if kind=="rapid":    self.rapid_timer=6.0
        elif kind=="shield": self.shield_hp=min(self.shield_hp+3,5)
        elif kind=="score":  self.multiplier=min(self.multiplier+1,4)
        elif kind=="missile":self.missile_count+=3
        elif kind=="bomb":
            for en in self.enemies[:]:
                self._explode(en["np"].getPos(),20,big=True)
                self.kill_feed.add(f"💥 BOMB: Saucer destroyed!",
                                   (1.0,0.55,0.08,1) if not en["boss"] else (1.0,0.20,0.02,1))
                try: self.render.clearLight(en["pln"]); en["pln"].removeNode()
                except: pass
                en["np"].removeNode(); self.enemies.remove(en)
                self.score+=(200+self.combo*25)*self.wave*self.multiplier
                if self.score>self.best: self.best=self.score

    # ── Explosions ────────────────────────────────────────────────────────────

    def _explode(self,pos,n=14,big=False):
        self.shake_amt=max(self.shake_amt,1.1 if big else 0.45)
        # Point light flash
        fl=PointLight("exfl")
        fl.setColor(Vec4(1.0,0.55,0.10,1) if not big else Vec4(1.0,0.35,0.05,1))
        fl.setAttenuation((1,0,0.05))
        fln=self.render.attachNewNode(fl); fln.setPos(pos)
        self.render.setLight(fln)
        taskMgr.doMethodLater(0.15,lambda t:(self.render.clearLight(fln) or
            fln.removeNode() or Task.done),"exfl")
        cols=[(1.0,0.55,0.08,1),(1.0,0.85,0.18,1),
              (1.0,0.25,0.04,1),(0.95,0.90,0.85,1),(0.60,0.30,0.08,1)]
        for _ in range(n):
            col=random.choice(cols)
            p=self.render.attachNewNode(build_particle(col))
            p.setPos(pos.x+random.uniform(-0.5,0.5),
                     pos.y+random.uniform(-0.3,0.3),
                     pos.z+random.uniform(-0.5,0.5))
            p.setTwoSided(True)
            sc=random.uniform(1.2,3.2) if big else random.uniform(0.4,1.4)
            p.setScale(sc); p.setTransparency(TransparencyAttrib.MAlpha)
            self.particles.append({
                "np":p,"life":random.uniform(0.45,1.1) if big else random.uniform(0.18,0.55),
                "vx":random.uniform(-5,5),"vy":random.uniform(-0.8,0.8),
                "vz":random.uniform(-5,5)})

    def _dist(self,ax,az,bx,bz):
        return math.sqrt((ax-bx)**2+(az-bz)**2)

    # ── Rain ─────────────────────────────────────────────────────────────────

    def _spawn_rain(self):
        for _ in range(8):
            np=self.render.attachNewNode(build_rain_drop())
            x=self.px+random.uniform(-12,12)
            y=random.uniform(0,18)
            z=random.uniform(4,12)
            np.setPos(x,y,z); np.setTwoSided(True)
            np.setTransparency(TransparencyAttrib.MAlpha)
            self.rain_drops.append({"np":np,"spd":random.uniform(18,28)})

    # ── Target lock ───────────────────────────────────────────────────────────

    def _update_lock(self):
        if not self.enemies:
            self.target_lock=None; return
        # Lock onto nearest enemy in front
        best=None; best_d=999
        for en in self.enemies:
            ep=en["np"].getPos()
            if ep.y<0: continue
            d=self._dist(ep.x,ep.z,self.px,self.pz)
            if d<best_d: best_d=d; best=en
        self.target_lock=best

    # ── Main update loop ──────────────────────────────────────────────────────

    def _update(self,task):
        dt=min(globalClock.getDt(),0.05)
        if self.state!="playing": return Task.cont
        self._upd_player(dt)
        self._upd_wingmen(dt)
        self._upd_bullets(dt)
        self._upd_missiles(dt)
        self._upd_en_bullets(dt)
        self._upd_enemies(dt)
        self._upd_debris(dt)
        self._upd_powerups(dt)
        self._upd_particles(dt)
        self._upd_rain(dt)
        self._upd_camera(dt)
        self._upd_timers(dt)
        self._upd_wave(dt)
        self._update_lock()
        if self.radar: self.radar.update(self.enemies,self.px,self.pz)
        self.kill_feed.update(dt)
        self._upd_hud()
        return Task.cont

    def _upd_player(self,dt):
        if self.invincible>0:
            self.invincible-=dt
            self.player_np.show() if int(self.invincible*14)%2==0 else self.player_np.hide()
            if self.shield_hp>0: self.player_np.show()
        else: self.player_np.show()
        spd=9.5
        if self.keys["left"]:  self.px-=spd*dt
        if self.keys["right"]: self.px+=spd*dt
        if self.keys["up"]:    self.pz+=spd*dt
        if self.keys["down"]:  self.pz-=spd*dt
        self.px=max(-11,min(11,self.px))
        self.pz=max(-7, min(4.5,self.pz))
        self.player_np.setPos(self.px,0,self.pz)
        tr=-24 if self.keys["right"] else (24 if self.keys["left"] else 0)
        tp= 14 if self.keys["up"]    else (-14 if self.keys["down"] else 0)
        self.player_np.setR(self.player_np.getR()+(tr-self.player_np.getR())*9*dt)
        self.player_np.setP(self.player_np.getP()+(tp-self.player_np.getP())*9*dt)
        if self.shield_hp>0: self.player_np.setColor(0.45,0.75,1.0,1)
        else: self.player_np.clearColor()
        # Engine trail
        self.player_trail.update(
            Point3(self.px,0,self.pz-0.72),dt)
        # Shooting
        rate=0.09 if self.rapid_timer>0 else 0.14
        self.shoot_cd-=dt
        if self.keys["shoot"] and self.shoot_cd<=0:
            self._fire(); self.shoot_cd=rate
        if self.keys["missile"] and self.shoot_cd<=0:
            self._fire_missile(); self.shoot_cd=0.5

    def _upd_wingmen(self,dt):
        for wm in self.wingmen[:]:
            pos=wm["np"].getPos()
            # Follow player in loose formation
            tx=self.px+wm["ox"]; tz=self.pz+wm["oz"]
            wm["np"].setX(pos.x+(tx-pos.x)*3.5*dt)
            wm["np"].setZ(pos.z+(tz-pos.z)*3.5*dt)
            wm["np"].setY(pos.y+(0-pos.y)*2*dt)
            # Mirror player roll slightly
            wm["np"].setR(self.player_np.getR()*0.7)
            wm["trail"].update(
                Point3(wm["np"].getX(),wm["np"].getY(),wm["np"].getZ()-0.65),dt)
            self._fire_wingman(wm,dt)

    def _upd_bullets(self,dt):
        for b in self.bullets[:]:
            b["np"].setY(b["np"].getY()+b["spd"]*dt)
            pos=b["np"].getPos()
            if pos.y>72: b["np"].removeNode(); self.bullets.remove(b); continue
            hit=False
            for en in self.enemies[:]:
                ep=en["np"].getPos()
                rad=1.7 if en["boss"] else 1.3
                if self._dist(pos.x,pos.z,ep.x,ep.z)<rad and abs(pos.y-ep.y)<rad:
                    en["hp"]-=1; en["np"].setColor(1,0.35,0.35,1)
                    if en["hp"]<=0:
                        self._explode(ep,26 if en["boss"] else 15,big=en["boss"])
                        self._drop_powerup(ep)
                        kf_col=(1.0,0.20,0.02,1) if en["boss"] else (1.0,0.75,0.10,1)
                        self.kill_feed.add(
                            "★ BOSS DESTROYED! +" + f"{500*self.wave*self.multiplier:,}" if en["boss"]
                            else f"Saucer +{(100+self.combo*30)*self.wave*self.multiplier:,}",
                            kf_col)
                        try: self.render.clearLight(en["pln"]); en["pln"].removeNode()
                        except: pass
                        en["np"].removeNode(); self.enemies.remove(en)
                        base=(500 if en["boss"] else 100)+self.combo*30
                        pts=base*self.wave*self.multiplier
                        self.score+=pts; self.combo+=1; self.combo_timer=2.8
                        if self.combo>self.max_combo: self.max_combo=self.combo
                        if self.score>self.best: self.best=self.score
                    hit=True; break
            if hit: b["np"].removeNode(); self.bullets.remove(b); continue
            for db in self.debris_list[:]:
                dp=db["np"].getPos()
                if self._dist(pos.x,pos.z,dp.x,dp.z)<db["r"]+0.32 and abs(pos.y-dp.y)<db["r"]+0.38:
                    db["hp"]-=1
                    if db["hp"]<=0:
                        self._explode(dp,9)
                        db["np"].removeNode(); self.debris_list.remove(db)
                        pts=25*self.wave*self.multiplier
                        self.score+=pts; self.combo+=1; self.combo_timer=2.0
                        if self.score>self.best: self.best=self.score
                    hit=True; break
            if hit: b["np"].removeNode(); self.bullets.remove(b)

    def _upd_missiles(self,dt):
        for ms in self.missiles[:]:
            ms["life"]-=dt
            if ms["life"]<=0:
                self._explode(ms["np"].getPos(),12)
                ms["np"].removeNode()
                try: self.render.clearLight(ms["pln"]); ms["pln"].removeNode()
                except: pass
                ms["trail"].clear()
                self.missiles.remove(ms); continue
            # Home in on target
            if ms["target"] in self.enemies:
                tp=ms["target"]["np"].getPos()
                mp=ms["np"].getPos()
                dx=tp.x-mp.x; dy=tp.y-mp.y; dz=tp.z-mp.z
                dist=math.sqrt(dx*dx+dy*dy+dz*dz)+0.001
                ms["np"].setX(mp.x+dx/dist*ms["spd"]*dt)
                ms["np"].setY(mp.y+dy/dist*ms["spd"]*dt)
                ms["np"].setZ(mp.z+dz/dist*ms["spd"]*dt)
                # Orient missile toward target
                ms["np"].lookAt(tp.x,tp.y,tp.z)
                ms["trail"].update(ms["np"].getPos(),dt)
                # Hit check
                if dist<1.6:
                    en=ms["target"]
                    en["hp"]-=5
                    if en["hp"]<=0:
                        self._explode(en["np"].getPos(),24,big=True)
                        self._drop_powerup(en["np"].getPos())
                        self.kill_feed.add(
                            f"🚀 MISSILE HIT! +{(200+self.combo*40)*self.wave*self.multiplier:,}",
                            (1.0,0.40,0.80,1))
                        try: self.render.clearLight(en["pln"]); en["pln"].removeNode()
                        except: pass
                        en["np"].removeNode(); self.enemies.remove(en)
                        pts=(200+self.combo*40)*self.wave*self.multiplier
                        self.score+=pts; self.combo+=3; self.combo_timer=3.0
                        if self.combo>self.max_combo: self.max_combo=self.combo
                        if self.score>self.best: self.best=self.score
                    ms["np"].removeNode()
                    try: self.render.clearLight(ms["pln"]); ms["pln"].removeNode()
                    except: pass
                    ms["trail"].clear(); self.missiles.remove(ms)
            else:
                # No target, fly straight
                ms["np"].setY(ms["np"].getY()+ms["spd"]*dt)
                ms["trail"].update(ms["np"].getPos(),dt)

    def _upd_en_bullets(self,dt):
        for b in self.en_bullets[:]:
            b["np"].setY(b["np"].getY()-b["spd"]*dt)
            ang=b.get("ang",0)
            b["np"].setX(b["np"].getX()+math.sin(ang)*b["spd"]*0.38*dt)
            pos=b["np"].getPos()
            if pos.y<-10: b["np"].removeNode(); self.en_bullets.remove(b); continue
            if self.invincible<=0:
                if self._dist(pos.x,pos.z,self.px,self.pz)<0.80 and abs(pos.y)<1.4:
                    self._hit_player()
                    b["np"].removeNode(); self.en_bullets.remove(b)
                    continue
            # Can enemy bullets hit wingmen?
            for wm in self.wingmen[:]:
                wp=wm["np"].getPos()
                if self._dist(pos.x,pos.z,wp.x,wp.z)<0.75 and abs(pos.y-wp.y)<1.2:
                    wm["hp"]-=1
                    if wm["hp"]<=0:
                        self._explode(wp,14,big=True)
                        self.render.clearLight(wm["pln"]); wm["pln"].removeNode()
                        wm["np"].removeNode(); wm["trail"].clear()
                        self.wingmen.remove(wm)
                        self.kill_feed.add("💀 WINGMAN DOWN!","(1.0,0.20,0.20,1)")
                    b["np"].removeNode(); self.en_bullets.remove(b); break

    def _upd_enemies(self,dt):
        for en in self.enemies[:]:
            pos=en["np"].getPos()
            en["np"].clearColor()
            dx=self.px-pos.x; dz=self.pz-pos.z
            dist=math.sqrt(dx*dx+dz*dz)+0.001
            if pos.y>12:
                en["np"].setY(pos.y-en["spd"]*dt)
            else:
                en["strafe"]+=dt*(1.3 if en["boss"] else 0.95)
                sx=math.cos(en["strafe"])*en["spd"]*(0.85 if en["boss"] else 0.58)
                en["np"].setX(pos.x+sx*dt)
                en["np"].setZ(pos.z+(dz/dist)*en["spd"]*0.30*dt)
            en["bob"]+=dt*1.3
            en["np"].setZ(en["np"].getZ()+math.sin(en["bob"])*0.012)
            en["np"].setH(en["np"].getH()+dt*(32 if en["boss"] else 50))
            # Boss phase transitions
            if en["boss"]:
                max_hp=8+self.wave*3
                hp_frac=en["hp"]/max_hp
                if hp_frac<0.5 and self.boss_phase==1:
                    self.boss_phase=2; en["spd"]*=1.5
                    self.kill_feed.add("⚠ BOSS ENRAGED!","(1.0,0.10,0.02,1)")
                if hp_frac<0.25 and self.boss_phase==2:
                    self.boss_phase=3; en["spd"]*=1.3
                    self.kill_feed.add("☠ BOSS CRITICAL!","(1.0,0.05,0.01,1)")
            en["shoot_cd"]-=dt
            if en["shoot_cd"]<=0:
                self._fire_enemy(en["np"].getPos(),boss=en["boss"])
                base_cd=0.45 if en["boss"] else max(0.35,1.8-self.wave*0.06)
                if self.boss_phase>=2: base_cd*=0.65
                en["shoot_cd"]=base_cd
            if self.invincible<=0:
                rad=1.7 if en["boss"] else 1.2
                if self._dist(pos.x,pos.z,self.px,self.pz)<rad and abs(pos.y)<1.8:
                    self._hit_player()
            if pos.y<-14:
                try: self.render.clearLight(en["pln"]); en["pln"].removeNode()
                except: pass
                en["np"].removeNode(); self.enemies.remove(en)

    def _upd_debris(self,dt):
        for db in self.debris_list[:]:
            db["np"].setY(db["np"].getY()-db["spd"]*dt)
            s=db["spin"]
            db["np"].setHpr(db["np"].getH()+s[0]*72*dt,
                            db["np"].getP()+s[1]*52*dt,
                            db["np"].getR()+s[2]*62*dt)
            db["np"].clearColor(); pos=db["np"].getPos()
            if self.invincible<=0:
                if self._dist(pos.x,pos.z,self.px,self.pz)<db["r"]+0.52 and abs(pos.y)<db["r"]+0.65:
                    self._hit_player(); self._explode(pos,10)
                    db["np"].removeNode(); self.debris_list.remove(db); continue
            if pos.y<-16: db["np"].removeNode(); self.debris_list.remove(db)

    def _upd_powerups(self,dt):
        for pu in self.powerups[:]:
            pu["life"]-=dt; pu["spin"]+=dt*115
            pu["np"].setH(pu["spin"]); pu["np"].setY(pu["np"].getY()-dt*2.0)
            pos=pu["np"].getPos()
            if pu["life"]<2.0:
                pu["np"].show() if int(pu["life"]*9)%2==0 else pu["np"].hide()
            if pu["life"]<=0 or pos.y<-8:
                try: self.render.clearLight(pu["pln"]); pu["pln"].removeNode()
                except: pass
                pu["np"].removeNode(); self.powerups.remove(pu); continue
            if self._dist(pos.x,pos.z,self.px,self.pz)<0.75 and abs(pos.y)<1.1:
                self._apply_powerup(pu["kind"])
                try: self.render.clearLight(pu["pln"]); pu["pln"].removeNode()
                except: pass
                pu["np"].removeNode(); self.powerups.remove(pu)

    def _upd_particles(self,dt):
        for p in self.particles[:]:
            p["life"]-=dt
            if p["life"]<=0: p["np"].removeNode(); self.particles.remove(p); continue
            p["np"].setX(p["np"].getX()+p["vx"]*dt)
            p["np"].setY(p["np"].getY()+p["vy"]*dt)
            p["np"].setZ(p["np"].getZ()+p["vz"]*dt)
            p["np"].setH(p["np"].getH()+220*dt)
            p["np"].setAlphaScale(max(0,p["life"]/0.65))

    def _upd_rain(self,dt):
        if not self.rain_active: return
        self.rain_timer-=dt
        if self.rain_timer<=0:
            self.rain_active=False
            for rd in self.rain_drops:
                rd["np"].removeNode()
            self.rain_drops.clear(); return
        self._spawn_rain()
        for rd in self.rain_drops[:]:
            rd["np"].setZ(rd["np"].getZ()-rd["spd"]*dt)
            rd["np"].setY(rd["np"].getY()+1.5*dt)
            if rd["np"].getZ()<-9 or rd["np"].getY()>20:
                rd["np"].removeNode(); self.rain_drops.remove(rd)
        # Rain makes enemy bullets slightly faster (harder)
        pass

    def _upd_camera(self,dt):
        tx=self.px*0.26; tz=self.pz*0.14+2.5
        cx=self.camera.getX(); cz=self.camera.getZ()
        self.camera.setX(cx+(tx-cx)*5.5*dt)
        self.camera.setZ(cz+(tz-cz)*5.5*dt)
        if self.shake_amt>0:
            self.shake_amt=max(0,self.shake_amt-dt*3.8)
            self.camera.setX(self.camera.getX()+random.uniform(-self.shake_amt,self.shake_amt))
            self.camera.setZ(self.camera.getZ()+random.uniform(-self.shake_amt*0.5,self.shake_amt*0.5))

    def _upd_timers(self,dt):
        if self.combo>0:
            self.combo_timer-=dt
            if self.combo_timer<=0: self.combo=0
        if self.rapid_timer>0: self.rapid_timer=max(0,self.rapid_timer-dt)

    def _upd_wave(self,dt):
        if len(self.enemies)==0 and len(self.debris_list)==0:
            self.wave_timer+=dt
            if self.wave_timer>2.4:
                self.streak+=1; self.wave+=1; self.wave_timer=0
                # Bonus missiles every 5 waves
                if self.wave%5==0: self.missile_count+=2
                self._spawn_wave()
                msg=f"★ BOSS WAVE {self.wave}! ★" if self.boss_wave else f"WAVE {self.wave}"
                self.h_msg.setText(msg); self.h_msg.show()
                taskMgr.doMethodLater(2.2,lambda t:(self.h_msg.hide() or Task.done),"hm")

    def _hit_player(self):
        if self.shield_hp>0:
            self.shield_hp-=1; self.invincible=0.9
            self._explode(Point3(self.px,0,self.pz),6)
            self.kill_feed.add(f"🛡 Shield absorbed hit! ({self.shield_hp} left)",
                               (0.20,0.78,1.00,1))
            return
        self._explode(Point3(self.px,0,self.pz),14)
        self.lives-=1; self.invincible=2.6
        self.combo=0; self.streak=0; self.multiplier=1
        self.player_np.show()
        self.kill_feed.add(f"💥 HIT! Lives: {'♥'*self.lives}",(1.0,0.30,0.30,1))
        if self.lives<=0: self._game_over()

    def _game_over(self):
        self.state="dead"
        self.player_np.hide()
        try: self.render.clearLight(self.eng_light)
        except: pass
        for h in [self.h_score,self.h_lives,self.h_wave,self.h_best,
                  self.h_mult,self.h_combo,self.h_msg,self.h_shield,
                  self.h_rapid,self.h_missile,self.h_lock,self.h_streak,
                  self.h_rain,self.h_wingman]: h.hide()
        if self.radar: self.radar.destroy(); self.radar=None
        self.kill_feed.clear()
        grade = "S" if self.max_combo>=15 else "A" if self.max_combo>=8 else "B" if self.max_combo>=4 else "C"
        self.dead=OnscreenText(
            text=f"CITY DESTROYED!\n\n"
                 f"Score:      {self.score:,}\n"
                 f"Best:       {self.best:,}\n"
                 f"Wave:       {self.wave}\n"
                 f"Max Combo:  x{self.max_combo}\n"
                 f"Grade:      {grade}\n\n"
                 f"ENTER to Retry   ESC to Quit",
            pos=(0,0.28),scale=0.076,
            fg=(0.92,0.22,0.04,1),shadow=(0,0,0,0.98),
            align=TextNode.ACenter)


app=AlienInvasion()
app.run()
