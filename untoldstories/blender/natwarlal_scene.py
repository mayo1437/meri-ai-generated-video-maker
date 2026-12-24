"""Dark History Ep1: Natwarlal sells the Taj Mahal (x3).
BACKGROUND render only, no GUI:  blender -b --python natwarlal_scene.py -- --clip 1
Weak-PC Eevee: 720x1280, 16 samples, PNG sequence (resumable per clip).
Stylized smooth characters (NOT Roblox/blocky), sepia-gold archival light,
in-world scoreboard prop SOLD x1->x2->x3, no captions/title cards.
Timeline 40s @24fps = 960 frames, 4 clips x 240f (10s each).
"""
import bpy, math, os, sys
argv = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
CLIP = int(argv[argv.index("--clip")+1]) if "--clip" in argv else 0  # 0=all
BASE = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() and __file__ else r'C:\Users\mayok\Documents\MuseChannels\darkhistory\scripts'
OUT = os.path.join(os.path.dirname(BASE), "output", "natwarlal_frames")
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
try: sc.render.engine = 'BLENDER_EEVEE_NEXT'
except Exception: sc.render.engine = 'BLENDER_EEVEE'
sc.render.resolution_x, sc.render.resolution_y = 720, 1280
sc.render.resolution_percentage = 100
sc.render.fps = 24
sc.render.image_settings.file_format = 'PNG'
sc.render.filepath = os.path.join(OUT, "frame_")
sc.frame_start, sc.frame_end = (1, 960) if CLIP == 0 else ((CLIP-1)*240+1, CLIP*240)
if hasattr(sc, 'eevee'):
    for a, v in (('taa_render_samples', 16), ('use_bloom', True), ('use_ssr', False),
                 ('shadow_cube_size', '512'), ('shadow_cascade_size', '512')):
        if hasattr(sc.eevee, a):
            try: setattr(sc.eevee, a, v)
            except Exception: pass
sc.view_settings.view_transform = 'Filmic'
world = bpy.data.worlds.new("Dawn"); sc.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.85, 0.62, 0.38, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.7

def mat(name, rgb, rough=0.8, emit=None, es=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = rough
    if emit:
        for k in ("Emission Color", "Emission"):
            if k in b.inputs: b.inputs[k].default_value = (*emit, 1)
        if "Emission Strength" in b.inputs: b.inputs["Emission Strength"].default_value = es
    return m

def ball(name, loc, scale, material, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, location=loc)
    o = bpy.context.object; o.name = name; o.scale = scale
    bpy.ops.object.shade_smooth(); o.data.materials.append(material)
    if parent: o.parent = parent
    return o

def box(name, loc, scale, material, parent=None):
    bpy.ops.mesh.primitive_cube_add(location=loc); o = bpy.context.object
    o.name = name; o.scale = scale; o.data.materials.append(material)
    bev = o.modifiers.new("soft", 'BEVEL'); bev.width = 0.03; bev.segments = 2
    if parent: o.parent = parent
    return o

def cyl(name, loc, r, d, material, parent=None):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d, location=loc)
    o = bpy.context.object; o.name = name; bpy.ops.object.shade_smooth()
    o.data.materials.append(material)
    if parent: o.parent = parent
    return o

def root(name, loc):
    e = bpy.data.objects.new(name, None); e.location = loc
    bpy.context.collection.objects.link(e); return e

# ---------- set: Taj backdrop (stylized), plaza, scoreboard ----------
marble = mat("marble", (0.93, 0.90, 0.84), 0.55); sand = mat("sandstone", (0.72, 0.42, 0.28), 0.9)
box("plaza", (0, 4, -0.1), (9, 12, 0.1), mat("plaza", (0.78, 0.66, 0.52), 0.95))
box("taj_base", (0, 13, 1.2), (4.6, 1.2, 1.2), marble)
box("taj_body", (0, 13.4, 3.4), (2.6, 1.0, 1.6), marble)
ball("taj_dome", (0, 13.4, 5.6), (1.7, 1.0, 1.5), marble)
cyl("taj_finial", (0, 13.4, 7.3), 0.07, 0.7, mat("gold", (0.85, 0.62, 0.2), 0.35))
for sx in (-4.2, 4.2):
    cyl(f"minaret{sx}", (sx, 12.6, 3.2), 0.32, 6.4, marble)
    ball(f"minaret_top{sx}", (sx, 12.6, 6.7), (0.5, 0.5, 0.6), marble)
for sx in (-6.5, 6.5):
    box(f"gate{sx}", (sx, 9, 1.4), (1.4, 0.8, 1.4), sand)
for i, x in enumerate((-3.2, -1.6, 1.6, 3.2)):  # cypress trees
    ball(f"cypress{i}", (x, 7.5, 1.1), (0.32, 0.32, 1.15), mat("leaf", (0.10, 0.28, 0.14), 1))

board = root("Scoreboard", (2.55, 2.2, 0))
box("board_panel", (0, 0, 2.5), (1.05, 0.08, 0.85), mat("board", (0.16, 0.12, 0.09), 0.7), board)
cyl("board_post", (0, 0, 0.85), 0.07, 1.7, sand, board)
sold_texts = []
for i in range(3):
    bpy.ops.object.text_add(location=(2.55, 2.08, 2.5), rotation=(math.radians(90), 0, 0))
    t = bpy.context.object; t.name = f"SOLDx{i+1}"; t.data.body = f"SOLD x{i+1}"
    t.data.align_x = 'CENTER'; t.data.align_y = 'CENTER'; t.data.size = 0.52
    t.data.materials.append(mat(f"chalk{i}", (1, 0.85, 0.4), 0.6, emit=(1, 0.7, 0.25), es=0.6))
    sold_texts.append(t)

# ---------- characters: smooth stylized, big expressive eyes ----------
def person(name, loc, skin, clothes, hat=None):
    r = root(name, loc)
    ball(name+"_hips", (0, 0, 0.95), (0.34, 0.26, 0.30), clothes, r)
    ball(name+"_torso", (0, 0, 1.35), (0.38, 0.28, 0.42), clothes, r)
    ball(name+"_head", (0, 0, 2.05), (0.34, 0.32, 0.36), skin, r)
    for sx in (-0.13, 0.13):
        ball(name+f"_eye{sx}", (sx, -0.29, 2.12), (0.075, 0.04, 0.095), mat("eyeW", (1, 1, 1), 0.3), r)
        ball(name+f"_pupil{sx}", (sx, -0.325, 2.12), (0.038, 0.02, 0.05), mat("pupil", (0.05, 0.04, 0.04), 0.3), r)
        ball(name+f"_leg{sx}", (sx, 0, 0.45), (0.14, 0.14, 0.48), clothes, r)
        ball(name+f"_arm{sx}", (sx*2.6, 0, 1.35), (0.11, 0.11, 0.40), clothes, r)
        ball(name+f"_hand{sx}", (sx*2.6, 0, 0.92), (0.10, 0.10, 0.10), skin, r)
    ball(name+"_nose", (0, -0.33, 1.98), (0.06, 0.06, 0.07), skin, r)
    if hat == 'fedora':
        cyl(name+"_hat", (0, 0, 2.36), 0.42, 0.05, mat("hat", (0.25, 0.18, 0.12), 0.8), r)
        cyl(name+"_hattop", (0, 0, 2.48), 0.27, 0.22, mat("hat", (0.25, 0.18, 0.12), 0.8), r)
    if hat == 'turban':
        ball(name+"_turban", (0, 0, 2.34), (0.38, 0.36, 0.24), mat("turban", (0.9, 0.45, 0.12), 0.9), r)
    if hat == 'cap':
        cyl(name+"_cap", (0, 0, 2.34), 0.36, 0.14, mat("khaki", (0.45, 0.42, 0.28), 0.9), r)
    return r

skin1 = mat("skin1", (0.62, 0.42, 0.28), 0.65); skin2 = mat("skin2", (0.85, 0.65, 0.5), 0.65)
nat = person("Natwarlal", (-0.9, 0, 0), skin1, mat("suit", (0.16, 0.18, 0.30), 0.8), 'fedora')
buyer = person("Buyer", (0.9, 0.3, 0), skin2, mat("tourist", (0.75, 0.30, 0.22), 0.85), 'turban')
cop = person("Policeman", (-4.5, 3.5, 0), skin1, mat("uniform", (0.45, 0.42, 0.28), 0.9), 'cap')
box("briefcase", (-1.45, -0.15, 0.75), (0.34, 0.12, 0.26), mat("leather", (0.35, 0.2, 0.1), 0.7))
deed = box("Deed", (0, -0.35, 1.45), (0.30, 0.02, 0.40), mat("paper", (0.96, 0.93, 0.85), 0.9))

# ---------- light + camera ----------
sun = bpy.data.lights.new("Sun", 'SUN'); sun.energy = 3.2; sun.color = (1, 0.78, 0.55); sun.angle = 0.06
so = bpy.data.objects.new("Sun", sun); so.rotation_euler = (math.radians(48), 0, math.radians(18))
bpy.context.collection.objects.link(so)
fill = bpy.data.lights.new("Fill", 'POINT'); fill.energy = 25; fill.color = (1, 0.85, 0.65)
fo = bpy.data.objects.new("Fill", fill); fo.location = (0, -6, 4); bpy.context.collection.objects.link(fo)
cam_data = bpy.data.cameras.new("Cam"); cam_data.lens = 32
cam = bpy.data.objects.new("Cam", cam_data); bpy.context.collection.objects.link(cam); sc.camera = cam

# ---------- animation helpers ----------
def key(obj, frame, loc=None, rotz=None, scale=None):
    if loc: obj.location = loc; obj.keyframe_insert("location", frame=frame)
    if rotz is not None:
        obj.rotation_euler = (0, 0, math.radians(rotz)); obj.keyframe_insert("rotation_euler", frame=frame)
    if scale: obj.scale = scale; obj.keyframe_insert("scale", frame=frame)

def bob(obj, f0, f1, base, amp=0.05, step=12):
    f = f0
    while f <= f1:
        key(obj, f, loc=(base[0], base[1], base[2] + (amp if (f//step) % 2 else 0))); f += step

# Clip1 (1-240): result-first hook — deed + handshake, board SOLD x1 pops
key(cam, 1, loc=(0, -8.5, 2.6)); cam.rotation_euler = (math.radians(84), 0, 0)
cam.keyframe_insert("rotation_euler", frame=1)
key(cam, 240, loc=(0.6, -7.2, 2.4)); key(cam, 480, loc=(-1.2, -7.6, 2.8))
key(cam, 720, loc=(1.4, -8.8, 3.2)); key(cam, 960, loc=(0, -10.5, 3.6))
bob(nat, 1, 960, (-0.9, 0, 0)); bob(buyer, 1, 700, (0.9, 0.3, 0))
key(nat, 1, rotz=18); key(nat, 200, rotz=-8); key(nat, 480, rotz=25)
key(nat, 700, rotz=-30); key(nat, 960, rotz=0)
key(deed, 1, loc=(0, -0.35, 1.45)); key(deed, 120, loc=(0.45, -0.3, 1.5))
key(deed, 240, loc=(0.9, -0.1, 1.45)); key(deed, 480, loc=(-0.4, -0.3, 1.5))
key(deed, 720, loc=(0.2, -0.35, 1.45))
# scoreboard: x1 at f150, x2 at f470, x3 at f700 (scale pop, hide others)
for i, t in enumerate(sold_texts):
    show = (150, 470, 700)[i]; hide = (470, 700, 961)[i]
    key(t, 1, scale=(0.001,)*3); key(t, max(1, show-6), scale=(0.001,)*3)
    key(t, show, scale=(1.25,)*3); key(t, show+14, scale=(1,)*3)
    if hide <= 960: key(t, hide-1, scale=(1,)*3); key(t, hide, scale=(0.001,)*3)
# Clip2-3: repeat sales, buyer swaps side; Clip4: cop chases, Natwarlal tips hat & vanishes behind gate
key(buyer, 480, loc=(-2.2, 0.6, 0)); key(buyer, 700, loc=(2.0, 0.2, 0))
key(cop, 1, loc=(-4.5, 3.5, 0)); key(cop, 700, loc=(-4.5, 3.5, 0))
bob(cop, 720, 900, (-2.0, 1.5, 0), amp=0.09, step=8)
key(cop, 720, loc=(-4.2, 3.2, 0)); key(cop, 840, loc=(-1.8, 1.2, 0)); key(cop, 960, loc=(0.4, 0.8, 0))
key(nat, 840, loc=(1.6, 1.8, 0)); key(nat, 920, loc=(3.4, 4.5, 0)); key(nat, 960, loc=(5.2, 7.5, 0))

blend = os.path.join(os.path.dirname(BASE), "output", "natwarlal.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend)
print(f"[DarkHistory] scene saved {blend} clip={CLIP} frames {sc.frame_start}-{sc.frame_end}")
if "--render" in argv:
    bpy.ops.render.render(animation=True)
    print("[DarkHistory] render done ->", OUT)
