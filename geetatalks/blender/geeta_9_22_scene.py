SLUG="geeta_9_22";TOTAL=672;SKY=(.98,.72,.45,1)

import bpy,math,os,sys,random
argv=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
def arg(n,d=None): return argv[argv.index(n)+1] if n in argv else d
CLIP=int(arg("--clip","0")); TEST="--test" in argv; RENDER="--render" in argv
BASE=os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() and __file__ else r'C:\Users\mayok\Documents\MuseChannels\darkhistory\scripts'
ROOT=os.path.dirname(BASE); OUT=os.path.join(ROOT,"output",SLUG+"_frames"); os.makedirs(OUT,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
if '--cycles' in argv:
 sc.render.engine='BLENDER_WORKBENCH';sc.display.shading.light='STUDIO';sc.display.shading.color_type='MATERIAL';sc.display.shading.show_cavity=True
else:
 try: sc.render.engine='BLENDER_EEVEE_NEXT'
 except: sc.render.engine='BLENDER_EEVEE'
sc.render.resolution_x,sc.render.resolution_y=(540,960) if TEST else (720,1280); sc.render.resolution_percentage=100
sc.render.fps=24; sc.render.image_settings.file_format='PNG'; sc.render.filepath=os.path.join(OUT,"frame_")
sc.render.use_file_extension=True; sc.render.use_overwrite=False  # resumable: existing PNGs skipped on re-run
sc.frame_start,sc.frame_end=(1,1) if TEST else ((1,TOTAL) if CLIP==0 else ((CLIP-1)*240+1,min(CLIP*240,TOTAL)))
if hasattr(sc,'eevee'):
 for a,v in (('taa_render_samples',32),('use_bloom',True),('bloom_threshold',0.75),('bloom_intensity',0.35),('use_ssr',False),('use_soft_shadows',True),('shadow_cube_size','1024'),('shadow_cascade_size','1024'),('use_volumetric_lights',False)):
  if hasattr(sc.eevee,a):
   try:setattr(sc.eevee,a,v)
   except:pass
sc.view_settings.view_transform='Filmic'; sc.view_settings.look='Medium Contrast'; sc.view_settings.exposure=0.15
world=bpy.data.worlds.new("World");sc.world=world;world.use_nodes=True
world.node_tree.nodes["Background"].inputs[0].default_value=SKY;world.node_tree.nodes["Background"].inputs[1].default_value=0.75
def mat(name,rgb,rough=.75,metal=0,emit=None,es=0,alpha=1):
 m=bpy.data.materials.new(name);m.use_nodes=True;b=m.node_tree.nodes["Principled BSDF"]
 b.inputs["Base Color"].default_value=(*rgb,1);b.inputs["Roughness"].default_value=rough
 if "Metallic" in b.inputs:b.inputs["Metallic"].default_value=metal
 if "Alpha" in b.inputs:b.inputs["Alpha"].default_value=alpha
 if emit:
  for k in ("Emission Color","Emission"):
   if k in b.inputs:b.inputs[k].default_value=(*emit,1)
  if "Emission Strength" in b.inputs:b.inputs["Emission Strength"].default_value=es
 # subtle procedural variation so surfaces are not flat plastic
 nt=m.node_tree;tex=nt.nodes.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=7;tex.inputs['Detail'].default_value=3
 ramp=nt.nodes.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].color=(*[c*.82 for c in rgb],1);ramp.color_ramp.elements[1].color=(*[min(1,c*1.12) for c in rgb],1)
 nt.links.new(tex.outputs['Fac'],ramp.inputs['Fac']);nt.links.new(ramp.outputs['Color'],b.inputs['Base Color'])
 bump=nt.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.12;nt.links.new(tex.outputs['Fac'],bump.inputs['Height']);nt.links.new(bump.outputs['Normal'],b.inputs['Normal'])
 return m
def smooth(o,sub=1):
 bpy.context.view_layer.objects.active=o
 try:bpy.ops.object.shade_smooth()
 except:pass
 if sub:
  mod=o.modifiers.new("smoothform",'SUBSURF');mod.levels=sub;mod.render_levels=sub
 return o
def ball(name,loc,scale,material,parent=None,sub=2):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=20,location=loc);o=bpy.context.object;o.name=name;o.scale=scale;smooth(o,sub);o.data.materials.append(material)
 if parent:o.parent=parent
 return o
def box(name,loc,scale,material,parent=None,bev=.035):
 bpy.ops.mesh.primitive_cube_add(location=loc);o=bpy.context.object;o.name=name;o.scale=scale;o.data.materials.append(material)
 if bev:
  m=o.modifiers.new("softedge",'BEVEL');m.width=bev;m.segments=3
 if parent:o.parent=parent
 return o
def cyl(name,loc,r,d,material,parent=None,verts=32):
 bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=r,depth=d,location=loc);o=bpy.context.object;o.name=name;smooth(o,1);o.data.materials.append(material)
 if parent:o.parent=parent
 return o
def cone(name,loc,r,d,material,parent=None):
 bpy.ops.mesh.primitive_cone_add(vertices=32,radius1=r,radius2=0,depth=d,location=loc);o=bpy.context.object;o.name=name;smooth(o,1);o.data.materials.append(material)
 if parent:o.parent=parent
 return o
def torus(name,loc,maj,minr,material,parent=None,rot=(0,0,0)):
 bpy.ops.mesh.primitive_torus_add(major_segments=40,minor_segments=14,major_radius=maj,minor_radius=minr,location=loc,rotation=rot);o=bpy.context.object;o.name=name;smooth(o,1);o.data.materials.append(material)
 if parent:o.parent=parent
 return o
def root(name,loc,parent=None):
 e=bpy.data.objects.new(name,None);e.location=loc;bpy.context.collection.objects.link(e)
 if parent:e.parent=parent
 return e
def text_obj(name,body,loc,size,material,parent=None):
 bpy.ops.object.text_add(location=loc,rotation=(math.radians(90),0,0));t=bpy.context.object;t.name=name;t.data.body=body;t.data.align_x='CENTER';t.data.align_y='CENTER';t.data.size=size;t.data.extrude=.015;t.data.bevel_depth=.004;t.data.materials.append(material)
 if parent:t.parent=parent
 return t
def key(obj,frame,loc=None,rot=None,scale=None):
 if loc:obj.location=loc;obj.keyframe_insert("location",frame=frame)
 if rot:obj.rotation_euler=tuple(math.radians(x) for x in rot);obj.keyframe_insert("rotation_euler",frame=frame)
 if scale:obj.scale=scale;obj.keyframe_insert("scale",frame=frame)
def bob(obj,f0,f1,base,amp=.045,step=12):
 f=f0
 while f<=f1:key(obj,f,loc=(base[0],base[1],base[2]+(amp if (f//step)%2 else 0)));f+=step
def person(name,loc,skin,cloth,accent,style='kurta'):
 r=root(name,loc)
 # tapered legs / shoes
 for sx in (-.15,.15):
  leg=cyl(name+f"_leg{sx}",(sx,0,.48),.135,.92,cloth,r);leg.scale=(1,.88,1)
  ball(name+f"_shoe{sx}",(sx,-.09,.07),(.14,.23,.08),accent,r)
 # layered torso: hips, belly/chest, shoulders, sash
 ball(name+"_hips",(0,0,.98),(.36,.27,.30),cloth,r);ball(name+"_torso",(0,0,1.38),(.40,.29,.46),cloth,r)
 ball(name+"_shoulders",(0,0,1.72),(.44,.27,.22),cloth,r)
 sash=box(name+"_sash",(0,-.27,1.42),(.42,.035,.10),accent,r,.02);sash.rotation_euler=(0,0,math.radians(-24))
 torus(name+"_belt",(0,0,1.08),.34,.045,accent,r)
 # articulated arms on shoulder pivots
 arms={}
 for side,sx in (('L',-.46),('R',.46)):
  pivot=root(name+f"_arm{side}_pivot",(sx,0,1.70),r)
  upper=cyl(name+f"_upper{side}",(sx*.18,0,-.28),.105,.58,cloth,pivot);upper.rotation_euler=(0,math.radians(10 if sx>0 else -10),0)
  ball(name+f"_hand{side}",(sx*.34,-.02,-.62),(.105,.105,.12),skin,pivot)
  arms[side]=pivot
 # head with cheeks, ears, brows, expressive eyes, nose, lips
 ball(name+"_neck",(0,0,1.88),(.15,.14,.16),skin,r);ball(name+"_head",(0,0,2.18),(.35,.33,.39),skin,r)
 for sx in (-.34,.34):ball(name+f"_ear{sx}",(sx,0,2.18),(.07,.05,.11),skin,r)
 for sx in (-.14,.14):
  ball(name+f"_cheek{sx}",(sx,-.29,2.08),(.11,.05,.09),skin,r)
  ball(name+f"_eye{sx}",(sx,-.305,2.26),(.082,.035,.105),mat(name+"eyeW",(.98,.97,.94),.25),r,1)
  ball(name+f"_iris{sx}",(sx,-.338,2.26),(.045,.018,.058),mat(name+"iris",(.16,.08,.04),.25),r,1)
  ball(name+f"_pupil{sx}",(sx,-.352,2.26),(.024,.012,.032),mat(name+"pupil",(.02,.02,.02),.2),r,1)
  brow=box(name+f"_brow{sx}",(sx,-.335,2.40),(.105,.018,.025),mat(name+"hair",(.08,.05,.04),.9),r,.01);brow.rotation_euler=(0,0,math.radians(8 if sx>0 else -8))
 ball(name+"_nose",(0,-.345,2.13),(.065,.07,.09),skin,r)
 lips=torus(name+"_mouth",(0,-.335,1.98),.075,.018,mat(name+"lips",(.48,.18,.14),.6),r,(90,0,0));lips.scale=(1.25,.55,1)
 if style=='akbar':
  ball(name+"_beard",(0,-.20,1.92),(.27,.17,.28),mat(name+"beard",(.10,.07,.06),.95),r)
  torus(name+"_turbanwrap",(0,0,2.50),.31,.13,accent,r);ball(name+"_turbantop",(0,0,2.58),(.30,.29,.18),accent,r)
  ball(name+"_jewel",(0,-.36,2.52),(.07,.035,.09),mat("ruby",(.65,.05,.10),.25,emit=(.5,.02,.05),es=.5),r,1)
  torus(name+"_necklace",(0,-.22,1.72),.22,.025,mat("gold",(.9,.64,.18),.3,metal=.75),r,(72,0,0))
 elif style=='turban':
  torus(name+"_turbanwrap",(0,0,2.48),.32,.14,accent,r);ball(name+"_turbantop",(.05,0,2.56),(.31,.30,.19),accent,r)
 elif style=='guard':
  ball(name+"_helmet",(0,0,2.48),(.37,.35,.22),accent,r);cyl(name+"_helmetbrim",(0,0,2.38),.42,.045,accent,r)
  box(name+"_spearhead",(.62,-.1,2.75),(.035,.035,.28),mat("steel",(.75,.78,.8),.3,metal=.8),r,.01)
  cyl(name+"_spear",(.62,-.1,1.55),.025,2.4,mat("wood",(.35,.2,.1),.85),r)
 elif style=='clerk':
  ball(name+"_hair",(0,.04,2.48),(.36,.34,.20),mat(name+"hair2",(.07,.05,.04),.95),r)
  for sx in (-.14,.14):torus(name+f"_glass{sx}",(sx,-.36,2.26),.105,.012,mat("glassframe",(.1,.1,.1),.4),r,(90,0,0))
 elif style=='farmer':
  ball(name+"_hair",(0,.05,2.47),(.35,.33,.18),mat(name+"hair3",(.08,.06,.05),.95),r)
  torus(name+"_gamcha",(0,-.18,1.80),.24,.05,accent,r,(65,0,0))
 return r,arms
def board(name,loc,texts):
 r=root(name,loc);box(name+"_panel",(0,0,2.55),(1.18,.09,.92),mat(name+"board",(.13,.10,.08),.65),r,.06)
 box(name+"_frame",(0,.035,2.55),(1.28,.045,1.02),mat(name+"frame",(.55,.34,.16),.7),r,.04)
 cyl(name+"_post",(0,0,.9),.075,1.8,mat(name+"post",(.35,.2,.1),.85),r)
 objs=[]
 for i,(body,show,hide) in enumerate(texts):
  t=text_obj(name+f"_text{i}",body,(loc[0],loc[1]-.14,2.55),.48 if len(body)<12 else .34,mat(name+f"chalk{i}",(1,.84,.42),.5,emit=(1,.65,.2),es=.75))
  key(t,1,scale=(.001,)*3);key(t,max(1,show-8),scale=(.001,)*3);key(t,show,scale=(1.22,)*3);key(t,show+16,scale=(1,)*3)
  if hide<=TOTAL:key(t,hide-1,scale=(1,)*3);key(t,hide,scale=(.001,)*3)
  objs.append(t)
 return r,objs
def arch(name,loc,w,h,material,parent=None):
 # pillars + lintel + semicircular arch stones (detailed Mughal/office arch)
 for sx in (-w/2,w/2):box(name+f"_pillar{sx}",(loc[0]+sx,loc[1],loc[2]+h/2),(.16,.18,h/2),material,parent,.04)
 box(name+"_lintel",(loc[0],loc[1],loc[2]+h+.12),(w/2+.25,.20,.16),material,parent,.04)
 for i in range(9):
  a=math.pi*i/8;x=loc[0]+math.cos(a)*w/2;z=loc[2]+h+math.sin(a)*.42
  s=box(name+f"_voussoir{i}",(x,loc[1],z),(.17,.19,.13),material,parent,.025);s.rotation_euler=(0,math.radians(90)-a,0)
def dome_building(name,loc,w,h,wall,trim):
 r=root(name,loc);box(name+"_base",(0,0,h/2),(w,.9,h/2),wall,r,.06)
 for x in (-w*.62,0,w*.62):arch(name+f"_arch{x}",(x,-.96,0),w*.42,h*.62,trim,r)
 box(name+"_parapet",(0,0,h+.12),(w+.18,1.0,.13),trim,r,.04)
 ball(name+"_dome",(0,0,h+.72),(w*.48,.72,.78),trim,r)
 cyl(name+"_finial",(0,0,h+1.62),.045,.55,mat(name+"gold",(.9,.64,.18),.3,metal=.7),r)
 for sx in (-w-.35,w+.35):
  cyl(name+f"_minaret{sx}",(sx,0,h*.55),.24,h*1.1,wall,r);ball(name+f"_minaretdome{sx}",(sx,0,h*1.18),(.34,.34,.42),trim,r)
 return r
def tree(name,loc,s=1):
 r=root(name,loc);cyl(name+"_trunk",(0,0,.7*s),.11*s,1.4*s,mat(name+"bark",(.30,.18,.10),.95),r)
 leaf=mat(name+"leaf",(.12,.34,.16),.95)
 for dx,dy,dz,sc_ in ((0,0,1.75,0.75),(-.45,0,1.45,.55),(.45,.05,1.5,.58),(0,-.25,1.35,.5)):
  ball(name+f"_canopy{dx}",(dx*s,dy*s,dz*s),(sc_*s,sc_*s,sc_*1.08*s),leaf,r)
 return r
def lights(sun_energy=3.4,sun_color=(1,.78,.55)):
 sun=bpy.data.lights.new("Sun",'SUN');sun.energy=sun_energy;sun.color=sun_color;sun.angle=.05
 so=bpy.data.objects.new("Sun",sun);so.rotation_euler=(math.radians(48),0,math.radians(20));bpy.context.collection.objects.link(so)
 fill=bpy.data.lights.new("Fill",'POINT');fill.energy=30;fill.color=(1,.86,.66)
 fo=bpy.data.objects.new("Fill",fill);fo.location=(0,-6,4.5);bpy.context.collection.objects.link(fo)
 rim=bpy.data.lights.new("Rim",'POINT');rim.energy=45;rim.color=(1,.62,.30)
 ro=bpy.data.objects.new("Rim",rim);ro.location=(4,5,5);bpy.context.collection.objects.link(ro)
def camera_path(points):
 cd=bpy.data.cameras.new("Cam");cd.lens=34;cd.dof.use_dof=True;cd.dof.focus_distance=8.5;cd.dof.aperture_fstop=5.6
 cam=bpy.data.objects.new("Cam",cd);bpy.context.collection.objects.link(cam);sc.camera=cam
 for f,loc,rx in points:key(cam,f,loc=loc,rot=(rx,0,0))
 return cam
def dust(n=90,area=(7,7,4)):
 m=mat("dust",(1,.82,.55),.5,emit=(1,.7,.35),es=.35)
 for i in range(n):
  random.seed(i+7);o=ball(f"dust{i}",(random.uniform(-area[0],area[0]),random.uniform(-2,area[1]),random.uniform(.3,area[2])),(0.018,)*3,m,sub=0)
  key(o,1,loc=o.location.copy());key(o,TOTAL,loc=(o.location.x+.7,o.location.y,o.location.z+.35))
def finish():
 blend=os.path.join(ROOT,"output",SLUG+".blend");os.makedirs(os.path.dirname(blend),exist_ok=True);bpy.ops.wm.save_as_mainfile(filepath=blend)
 print(f"[UntoldStories Blender] {SLUG} saved {blend} clip={CLIP} frames {sc.frame_start}-{sc.frame_end} -> {OUT}")
 if RENDER or TEST:bpy.ops.render.render(animation=not TEST);print("[UntoldStories Blender] render done")

# Geeta 9.22 yoga-kshema: devotee walks dawn path, unseen protection (branch halts, stones rise, bundle lightens). No Krishna figure - message first.
# LINES (old-man Hindi, captions TOP burned at mux): "Jo mujhe hi smaran karte hue, ananya bhaav se meri upasana karte hain..." / "Un nitya-yukt bhakton ka yog-kshem..." / "Main swayam vahen karta hoon." Title: Bhagwan khud bojh uthate hain | Geeta Adhyay 9 Shloka 22 #Shorts
ground=mat("path earth",(.42,.34,.22),.95);grass=mat("grass",(.16,.38,.18),.95)
box("ground",(0,6,-.12),(11,14,.12),grass)
for i in range(9): box(f"pathstone{i}",((.35 if i%2 else -.35),-1+i*1.35,.03),(.85,.55,.05),mat("stone",(.62,.56,.46),.9),bev=.05)
for x,y,s in ((-4.5,3,1.2),(4.6,4.5,1.35),(-5,8,1.5),(5.2,9,1.4),(-3.8,11,1.1),(4,12,1.2)): tree(f"tree{x}_{y}",(x,y,0),s)
# river band + rising stepping stones
box("river",(0,6.2,.02),(11,.85,.03),mat("river",(.16,.38,.55),.25,emit=(.05,.15,.25),es=.3),bev=0)
stones=[]
for i,x in enumerate((-1.6,-.55,.55,1.6)):
    st=cyl(f"risestone{i}",(x,6.2,-.25),.42,.5,mat("wet stone",(.5,.52,.5),.6));stones.append(st)
    key(st,300+i*35,loc=(x,6.2,-.25));key(st,360+i*35,loc=(x,6.2,.12))
skin=mat("skin",(.66,.45,.30),.62)
dev,dev_arms=person("Devotee",(0,-.5,0),skin,mat("dhoti kurta",(.92,.82,.62),.85),mat("saffron sash",(.92,.45,.12),.8),'farmer')
bundle=root("Bundle",(.62,-.35,1.55));ball("bundlebody",(0,0,0),(.34,.30,.38),mat("bundle cloth",(.55,.30,.16),.9),bundle);torus("bundlerope",(0,0,0),.34,.03,mat("rope",(.75,.62,.4),.9),bundle,(90,0,0))
lamp=root("Lamp",(-.62,-.45,1.25));cyl("lampbase",(0,0,0),.16,.08,mat("brass",(.8,.55,.18),.3,metal=.7),lamp);ball("flame",(0,0,.22),(.09,.09,.16),mat("flame",(.98,.62,.15),.4,emit=(1,.55,.1),es=2.2),lamp,sub=1)
# protective warm light disc following devotee
halo=torus("protective light",(0,-.5,.06),1.05,.045,mat("divine light",(.98,.75,.3),.4,emit=(1,.65,.2),es=1.4),rot=(0,0,0))
# falling branch that halts mid-air
branch=root("Branch",(2.6,3.4,3.4));cyl("branchlog",(0,0,0),.09,2.2,mat("bark",(.3,.18,.1),.95),branch)
for dx in (-.7,0,.7): ball(f"branchleaf{dx}",(dx,0,.25),(.42,.42,.42),mat("leaf",(.14,.36,.16),.95),branch)
branch.rotation_euler=(0,1.1,.4)
key(branch,1,loc=(2.6,3.4,3.6));key(branch,210,loc=(1.1,2.2,2.35));key(branch,300,loc=(1.1,2.2,2.35));key(branch,430,loc=(3.4,3.8,.35))
lights(3.2,(1,.8,.55));camera_path([(1,(0,-8.6,2.6),84),(240,(-1.2,-7.2,2.4),85),(470,(1.2,-7.6,2.9),83),(672,(0,-10.5,3.8),80)]);dust(70)
# walk cycle: forward + bob + arm swing, lamp steady, bundle lightens (shrinks/rises) at end
for f in range(1,673,24):
    t=(f-1)/671; y=-.5+t*8.6; x=.55*math.sin(t*5.2)
    key(dev,f,loc=(x,y,abs(math.sin(f*.55))*.07))
    key(dev_arms['L'],f,rot=(-38+22*math.sin(f*.55),0,18));key(dev_arms['R'],f,rot=(-72,0,-30))
    key(lamp,f,loc=(x-.62,y-.45,1.25+abs(math.sin(f*.55))*.05))
    key(halo,f,loc=(x,y,.06))
key(bundle,1,loc=(.62,-.85,1.55),scale=(1,1,1));key(bundle,470,loc=(.9,5.2,1.62),scale=(.92,)*3);key(bundle,672,loc=(.55,7.7,1.95),scale=(.62,)*3)
key(dev,640,rot=(0,0,0));key(dev_arms['L'],672,rot=(-150,0,35));key(dev_arms['R'],672,rot=(-150,0,-35))
finish()
