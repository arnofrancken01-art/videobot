"""3D-beelden voor format `globe` (Blender, `pip install bpy==4.2.0 resvg-py numpy`).
  python scripts/globe_scene.py episodes/g006.json <deel> <delen>        elk zoveelste beeld naar public/plate; deel 0 maakt ook info.json
  python scripts/globe_scene.py episodes/g006.json still 0,90,300        losse beelden om te bekijken
De torens zijn op schaal: hoogte = waarde / hoogste waarde. Kaart: data/countries-50m.json (Natural Earth via world-atlas, publiek domein).
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh, json, math, os, sys, numpy as np
from mathutils import Vector, Matrix
from mathutils.geometry import delaunay_2d_cdt
import globe, resvg_py
a = [x for x in sys.argv if x != "--"]
a = a[next(i for i, x in enumerate(a) if x.endswith(".json") and "/g" in x):]
EP = json.load(open(a[0])); X = globe.expand(EP); L = X["landen"]; FPS = globe.FPS
OUT = str(globe.PLATE); os.makedirs(OUT + "/vlag", exist_ok=True)
for l in L:
    svg = (globe.ROOT / f"public/flags/{l['c']}.svg").read_text()
    open(f"{OUT}/vlag/{l['c']}.png", "wb").write(bytes(resvg_py.svg_to_bytes(svg_string=svg, width=900)))
ATLAS = str(globe.ROOT / "data/countries-50m.json")
D=math.radians
def xyz(lon,lat,r=1): return Vector((r*math.cos(D(lat))*math.cos(D(lon)),r*math.cos(D(lat))*math.sin(D(lon)),r*math.sin(D(lat))))
clamp=lambda x:max(0.,min(1.,x))
def smooth(x): x=clamp(x); return x*x*x*(x*(6*x-15)+10)
mix=lambda p,q,k:p+(q-p)*k
# --- kaart
T=json.load(open(ATLAS)); sx,sy=T['transform']['scale']; tx,ty=T['transform']['translate']; ARC=[]
for arc in T['arcs']:
    x=y=0; o=[]
    for dx,dy in arc: x+=dx;y+=dy;o.append((x*sx+tx,y*sy+ty))
    ARC.append(o)
def ring(idx):
    o=[]
    for i in idx:
        s=ARC[i] if i>=0 else ARC[~i][::-1]; o+=s if not o else s[1:]
    u=[o[0]]
    for x,y in o[1:]:
        while x-u[-1][0]>180: x-=360
        while x-u[-1][0]<-180: x+=360
        u.append((x,y))
    if abs(u[-1][0]-u[0][0])>300: return u+[(u[-1][0],-89.9),(u[0][0],-89.9)]   # Antarctica loopt rond de pool
    return u[:-1]
def polys(g): 
    A=g['arcs'] if g['type']=='MultiPolygon' else [g['arcs']]
    return [[ring(r) for r in p] for p in A]
def binnen(P,rings):
    w=np.zeros(len(P),bool)
    for r in rings:
        r=np.array(r); q=np.roll(r,-1,0)
        for (x1,y1),(x2,y2) in zip(r,q):
            if y1==y2: continue
            c=((y1>P[:,1])!=(y2>P[:,1]))&(P[:,0]<(x2-x1)*(P[:,1]-y1)/(y2-y1)+x1); w^=c
    return w
def tri(rings,stap=3.0):
    V=[];E=[]
    for r in rings:
        b=len(V); V+=r; E+=[(b+i,b+(i+1)%len(r)) for i in range(len(r))]
    R=np.array(rings[0]); lo,hi=R.min(0),R.max(0)
    if max(hi-lo)>stap:
        g=np.array([(x,y) for x in np.arange(lo[0]+stap/2,hi[0],stap) for y in np.arange(lo[1]+stap/2,hi[1],stap)]).reshape(-1,2)
        if len(g): V+=[tuple(p) for p in g[binnen(g,rings)]]
    v,e,f,*_=delaunay_2d_cdt([Vector(p) for p in V],E,[],0,1e-7)
    if not f: return [],[]
    v=[(p.x,p.y) for p in v]; f=[t for t in f if len(t)==3]
    ok=binnen(np.array([np.mean([v[i] for i in t],0) for t in f]),rings)
    return v,[t for t,k in zip(f,ok) if k]
# --- materialen
def nieuw(n,rgb,rough=.5,metal=0,emit=0):
    m=bpy.data.materials.new(n); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*rgb,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    if emit: b.inputs['Emission Color'].default_value=(*rgb,1); b.inputs['Emission Strength'].default_value=emit
    return m
def vlagmat(c):
    m=nieuw('vlag'+c,(1,1,1),.45); nt=m.node_tree; t=nt.nodes.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(f'{OUT}/vlag/{c}.png'); t.extension='EXTEND'
    b=nt.nodes['Principled BSDF']; nt.links.new(t.outputs[0],b.inputs['Base Color']); nt.links.new(t.outputs[0],b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value=.18
    return m
def goud(n,c):
    m=nieuw('goud'+c,(1,.62,.08),.32,.35); nt=m.node_tree; N=nt.nodes.new; b=nt.nodes['Principled BSDF']
    g=N('ShaderNodeNewGeometry'); d=N('ShaderNodeVectorMath'); d.operation='DOT_PRODUCT'; d.inputs[1].default_value=n
    nt.links.new(g.outputs['Position'],d.inputs[0]); s=N('ShaderNodeMath'); s.operation='MULTIPLY'; s.inputs[1].default_value=30/max(l['H'] for l in L)   # 1 schijf = 10.000 dollar
    s1=N('ShaderNodeMath'); s1.operation='SUBTRACT'; s1.inputs[1].default_value=1.0
    nt.links.new(d.outputs['Value'],s1.inputs[0]); nt.links.new(s1.outputs[0],s.inputs[0]); fr=N('ShaderNodeMath'); fr.operation='FRACT'; nt.links.new(s.outputs[0],fr.inputs[0])
    r=N('ShaderNodeValToRGB'); e=r.color_ramp.elements; e[0].position=0; e[0].color=(.45,.17,.005,1); e[1].position=.12; e[1].color=(1,.55,.04,1); x=e.new(.85); x.color=(1,.72,.16,1); x=e.new(1); x.color=(1,.9,.45,1)
    nt.links.new(fr.outputs[0],r.inputs[0]); nt.links.new(r.outputs[0],b.inputs['Base Color']); nt.links.new(r.outputs[0],b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value=.12
    return m
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
link=lambda o:(sc.collection.objects.link(o),o)[1]
def mesh(n,V,F,mats=()):
    me=bpy.data.meshes.new(n); me.from_pydata(V,[],F); [me.materials.append(m) for m in mats]; return link(bpy.data.objects.new(n,me))
bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=7,radius=1); me=bpy.data.meshes.new('zee'); [setattr(f,'smooth',True) for f in bm.faces]; bm.to_mesh(me); me.materials.append(nieuw('zee',(.012,.20,.60),.75)); link(bpy.data.objects.new('zee',me))
GROEN=[nieuw(f'g{i}',c,.8) for i,c in enumerate([(.33,.60,.20),(.42,.67,.25),(.52,.72,.30),(.70,.72,.36),(.27,.53,.22)])]+[nieuw('ijs',(.9,.95,1),.7)]
G={g['properties']['name']:g for g in T['objects']['countries']['geometries']}
B=.003; VV=[];FF=[];MI=[]; hoofd={l['atlas'] for l in L}; BV=[];BE=[]
for k,(naam,g) in enumerate(G.items()):
    for p in polys(g):
        for r in p:
            b=len(BV); BV+=[xyz(*q,1+B+.0004) for q in r]; BE+=[(b+i,b+i+1) for i in range(len(r)-1) if r[i][1]>-89 and r[i+1][1]>-89]
        if naam in hoofd and 'breder' not in next(l for l in L if l['atlas']==naam): continue
        v,f=tri(p); b=len(VV); VV+=[xyz(*q,1+B) for q in v]; FF+=[[b+i for i in t] for t in f]; MI+=[5 if naam in('Antarctica','Greenland') else k%5]*len(f)
o=mesh('land',VV,FF,GROEN); o.data.polygons.foreach_set('material_index',MI)
cu=bpy.data.meshes.new('grens'); cu.from_pydata(BV,BE,[]); go=link(bpy.data.objects.new('grens',cu)); bpy.context.view_layer.objects.active=go; go.select_set(True); bpy.ops.object.convert(target='CURVE'); go.data.bevel_depth=.0009; go.data.bevel_resolution=0; go.data.materials.append(nieuw('lijn',(.95,1,.85),.9,0,.25))
# --- torens
for l in L:
    P=polys(G[l['atlas']]); P.sort(key=lambda p:-np.ptp(np.array(p[0]),0).prod()*math.cos(D(np.mean(np.array(p[0])[:,1]))))
    ar_=lambda p:np.ptp(np.array(p[0]),0).prod(); g0=max(map(ar_,P)); P=[p for p in P if ar_(p)>g0*l.get('mini',.004)]
    R=np.array(P[0][0]); c=(R.min(0)+R.max(0))/2
    if 'mid' in l: c=np.array(l['mid'])
    n=xyz(*c); oost=Vector((0,0,1)).cross(n).normalized(); noord=n.cross(oost); br=l.get('breder',1)
    H=l['H']; V=[];F=[];mi=[];zij=[]
    for p in P:
        if br>1 and p is not P[0]: continue
        v,f=tri(p,1.5); b=len(V)
        if br>1: v=[tuple(c+(np.array(q)-c)*br) for q in v]; p=[[tuple(c+(np.array(q)-c)*br) for q in r] for r in p]
        V+=[xyz(*q,1+B) for q in v]; F+=[[b+i for i in t] for t in f]; mi+=[0]*len(f); zij+=p
    nt=len(V); top=[True]*nt
    for r in zij:
        b=len(V); m=len(r); V+=[xyz(*q,.985) for q in r]+[xyz(*q,1+B) for q in r]; top+=[False]*m+[True]*m
        F+=[[b+i,b+(i+1)%m,b+m+(i+1)%m,b+m+i] for i in range(m)]; mi+=[1]*m
    o=mesh(l['c'],V,F,[vlagmat(l['c']),goud(n,l['c'])]); o.data.polygons.foreach_set('material_index',mi)
    Q=[(( (xyz(*(c+(np.array(q)-c)*br)) ).dot(oost)),(xyz(*(c+(np.array(q)-c)*br))).dot(noord)) for q in P[0][0]]; Q=np.array(Q); lo,hi=Q.min(0),Q.max(0); w,h=hi-lo; ar=l.get('ar',1.5)
    if w/h>ar: h2=w/ar;w2=w
    else: w2=h*ar;h2=h
    m0=(lo+hi)/2; uv=o.data.uv_layers.new()
    for lp in o.data.loops:
        q=o.data.vertices[lp.vertex_index].co; uv.data[lp.index].uv=((q.dot(oost)-m0[0])/w2+.5,(q.dot(noord)-m0[1])/h2+.5)
    o.shape_key_add(name='nul'); sk=o.shape_key_add(name='h')
    for i,t in enumerate(top):
        if t: sk.data[i].co=o.data.vertices[i].co+n*H
    if l.get('slot'): o.location=n*.0025
    l.update(o=o,sk=sk,n=n,H=H,noord=noord,maat=max(w,h))
# --- wolken
import random; rnd=random.Random(5); wm=nieuw('wolk',(1,1,1),.9,0,.25)
for i in range(0):
    p=xyz(rnd.uniform(-180,180),rnd.uniform(-60,65)); 
    if any(p.angle(l['n'])<l['maat']*.62+.09 for l in L): continue
    bm=bmesh.new(); s=rnd.uniform(.010,.02)
    for j in range(6):
        for v in bmesh.ops.create_icosphere(bm,subdivisions=2,radius=s*rnd.uniform(.6,1.1))['verts']: v.co=Vector((v.co.x+(j-2.5)*s*.9,v.co.y+0,v.co.z*.6))
    [setattr(f,'smooth',True) for f in bm.faces]; me=bpy.data.meshes.new('w'); bm.to_mesh(me); me.materials.append(wm); w=link(bpy.data.objects.new('w',me)); w.location=p*1.045; w.rotation_mode='QUATERNION'; w.rotation_quaternion=p.to_track_quat('Z','Y')
# --- licht en camera
zon=link(bpy.data.objects.new('zon',bpy.data.lights.new('zon','SUN'))); zon.data.energy=3.6; zon.data.angle=D(2); zon.data.color=(1,.95,.86); zon.rotation_mode='QUATERNION'
w=bpy.data.worlds.new('l'); sc.world=w; w.use_nodes=True; nt=w.node_tree; bg=nt.nodes['Background']; tc=nt.nodes.new('ShaderNodeTexCoord'); sp=nt.nodes.new('ShaderNodeSeparateXYZ'); rp=nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(tc.outputs['Window'],sp.inputs[0]); nt.links.new(sp.outputs['Y'],rp.inputs[0])
e=rp.color_ramp.elements; e[0].position=.35; e[0].color=(.30,.75,1,1); e[1].position=1; e[1].color=(.01,.09,.50,1)
lp=nt.nodes.new('ShaderNodeLightPath'); mx=nt.nodes.new('ShaderNodeMix'); mx.data_type='RGBA'; mx.inputs[6].default_value=(.45,.62,.9,1); nt.links.new(lp.outputs['Is Camera Ray'],mx.inputs[0]); nt.links.new(rp.outputs[0],mx.inputs[7]); nt.links.new(mx.outputs[2],bg.inputs[0]); bg.inputs[1].default_value=.85
cam=link(bpy.data.objects.new('cam',bpy.data.cameras.new('cam'))); sc.camera=cam; cam.data.sensor_fit='VERTICAL'; cam.data.sensor_height=36; cam.data.lens=40; cam.data.clip_start=.001; cam.rotation_mode='QUATERNION'
r=sc.render; r.engine='CYCLES'; k=sc.cycles; k.device='CPU'; k.samples=int(os.environ.get('GLOBE_SAMPLES',8)); k.use_denoising=True; k.use_adaptive_sampling=True; k.adaptive_threshold=.05
k.max_bounces,k.diffuse_bounces,k.glossy_bounces=3,2,2; k.caustics_reflective=k.caustics_refractive=False; r.use_persistent_data=True
r.resolution_x,r.resolution_y=1080,1920; r.resolution_percentage=int(os.environ.get('GLOBE_PCT',67)); r.image_settings.file_format='JPEG'; r.image_settings.quality=94
sc.view_settings.view_transform='Standard'; sc.view_settings.look='Medium High Contrast'
def groei(l,t):
    k=clamp((t-l['t0'])/l['duur']); return 1-(1-k)**3 if not l.get('slot') else smooth(k)
def kijk(l,t):
    """eenheid: richting, noord, hoogte die in beeld moet, afstand"""
    h=l['H']*groei(l,t); d=max(l['maat']*1.75,.42)+h*1.75; return l['n'],h,d*l.get('zoom',1),l.get('hoek',52)
def stand(t):
    i=max([j for j,l in enumerate(L) if t>=l['cam']],default=0); n,h,d,A=kijk(L[i],t)
    if i>0:
        k=smooth((t-L[i]['cam'])/L[i]['vlucht'])
        if k<1:
            n0,h0,d0,A0=kijk(L[i-1],t); hoek=n0.angle(n); as_=n0.cross(n).normalized(); n=Matrix.Rotation(hoek*k,3,as_)@n0; h=mix(h0,h,k); A=mix(A0,A,k); d=math.exp(mix(math.log(d0),math.log(d),k))+math.sin(math.pi*k)*min(.5,hoek*.35)
    return n,h,d,A
def pose(f):
    t=f/FPS
    for l in L:
        l['sk'].value=groei(l,t)
        if l.get('slot'): l['o'].hide_render=t<l['t0']
    n,h,d,A=stand(t); z=Vector((0,0,1)); no=(z-n*z.dot(n)).normalized(); oo=no.cross(n)*-1
    zw=D(math.sin(t*.8)*9+16*smooth((t-L[-1]['t0']-1)/4)); zijw=(-no*math.cos(zw)+oo*math.sin(zw))
    doel=n*(1+h*.5); pos=doel+(n*math.cos(D(A))+zijw*math.sin(D(A)))*d
    cam.location=pos; kijkr=(doel-pos).normalized(); re=kijkr.cross(n).normalized(); up=re.cross(kijkr); M=Matrix((re,up,-kijkr)).transposed(); cam.rotation_quaternion=M.to_quaternion()
    zd=(n*.75+oo*-.75-no*.55).normalized(); zon.rotation_quaternion=zd.to_track_quat('Z','Y'); bpy.context.view_layer.update()
    return pos
from bpy_extras.object_utils import world_to_camera_view as w2c
def info(f):
    pose(f); o=[]
    for l in L:
        g=groei(l,f/FPS); p=w2c(sc,cam,l['n']*(1+B+l['H']*g)); hid=(cam.location-l['n']*(1+l['H']*g)).normalized().dot(l['n'])
        o.append([round(p.x*1080),round((1-p.y)*1920),round(g,4)])
    return o
if a[1] == "still":
    todo = [int(x) for x in a[2].split(",")]
else:
    part, parts = int(a[1]), int(a[2])
    todo = range(part, X["frames"], parts)
if a[1] in ("0", "still"):
    json.dump([info(f) for f in range(X["frames"])], open(OUT + "/info.json", "w"))
for f in todo:
    pose(f)
    r.filepath = f"{OUT}/{f:05d}.jpg"
    bpy.ops.render.render(write_still=True)
    print("beeld", f, flush=True)
