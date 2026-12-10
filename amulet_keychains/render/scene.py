"""Blender (4.0) product render: 3 amulet keychains hanging from wooden wall pegs.
run: blender -b -P scene.py -- OUT.png [W H SAMPLES] [shot]   (units: 1 BU = 1 mm)"""
import bpy, sys, json, math, os
from mathutils import Vector, Euler

argv = sys.argv[sys.argv.index('--') + 1:]
OUT = argv[0]; W = int(argv[1]) if len(argv) > 1 else 1500; H = int(argv[2]) if len(argv) > 2 else 1000
SPP = int(argv[3]) if len(argv) > 3 else 128; SHOT = argv[4] if len(argv) > 4 else 'hero'
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
holes = json.load(open(os.path.join(HERE, 'holes.json')))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple((v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c) + (1,)

def node_mat(name):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True          # always on (deprecated) in Blender 5.x
    except Exception: pass
    N = m.node_tree.nodes
    p = N.get('Principled BSDF')
    if p is None:                     # make sure a Principled BSDF -> Output exists on any version
        p = N.new('ShaderNodeBsdfPrincipled')
        o = N.get('Material Output') or N.new('ShaderNodeOutputMaterial')
        m.node_tree.links.new(p.outputs['BSDF'], o.inputs['Surface'])
    return m, N, m.node_tree.links, p

def pla(name, hexcol, rough=0.42):
    m, N, L, p = node_mat(name)
    p.inputs['Base Color'].default_value = srgb(hexcol)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Subsurface Weight'].default_value = 0.08
    p.inputs['Subsurface Radius'].default_value = (0.6, 0.35, 0.25)
    p.inputs['Subsurface Scale'].default_value = 0.5
    tc = N.new('ShaderNodeTexCoord')
    # layer lines (0.16 mm) on the side walls: bands along local Z
    w = N.new('ShaderNodeTexWave'); w.wave_type = 'BANDS'; w.bands_direction = 'Z'
    w.inputs['Scale'].default_value = 2 * math.pi / (10 * 0.16) / (2 * math.pi) * (2 * math.pi)  # ~3.93
    w.inputs['Distortion'].default_value = 0.4
    L.new(tc.outputs['Object'], w.inputs['Vector'])
    # top-surface infill lines at 45 deg
    mp = N.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value = (0, 0, math.radians(45))
    L.new(tc.outputs['Object'], mp.inputs['Vector'])
    w2 = N.new('ShaderNodeTexWave'); w2.wave_type = 'BANDS'; w2.bands_direction = 'X'
    w2.inputs['Scale'].default_value = 1.5
    L.new(mp.outputs['Vector'], w2.inputs['Vector'])
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 3.0
    L.new(tc.outputs['Object'], nz.inputs['Vector'])
    mix = N.new('ShaderNodeMath'); mix.operation = 'ADD'
    L.new(w.outputs['Fac'], mix.inputs[0])
    m2 = N.new('ShaderNodeMath'); m2.operation = 'MULTIPLY'; m2.inputs[1].default_value = 0.35
    L.new(w2.outputs['Fac'], m2.inputs[0]); L.new(m2.outputs[0], mix.inputs[1])
    mix2 = N.new('ShaderNodeMath'); mix2.operation = 'ADD'
    L.new(mix.outputs[0], mix2.inputs[0]); L.new(nz.outputs['Fac'], mix2.inputs[1])
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.12; bump.inputs['Distance'].default_value = 0.02
    L.new(mix2.outputs[0], bump.inputs['Height']); L.new(bump.outputs['Normal'], p.inputs['Normal'])
    return m

def metal(name, hexcol, rough=0.22):
    m, N, L, p = node_mat(name)
    p.inputs['Base Color'].default_value = srgb(hexcol); p.inputs['Metallic'].default_value = 1.0
    p.inputs['Roughness'].default_value = rough
    return m

def wood():
    m, N, L, p = node_mat('wood')
    tc = N.new('ShaderNodeTexCoord')
    mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1, 0.15, 1)
    L.new(tc.outputs['Object'], mp.inputs['Vector'])
    wv = N.new('ShaderNodeTexWave'); wv.wave_type = 'RINGS'; wv.inputs['Scale'].default_value = 0.08
    wv.inputs['Distortion'].default_value = 6; wv.inputs['Detail'].default_value = 4
    L.new(mp.outputs['Vector'], wv.inputs['Vector'])
    cr = N.new('ShaderNodeValToRGB')
    cr.color_ramp.elements[0].color = srgb('8a5a34'); cr.color_ramp.elements[1].color = srgb('c99a6a')
    L.new(wv.outputs['Fac'], cr.inputs['Fac']); L.new(cr.outputs['Color'], p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.55
    return m

def linen():
    m, N, L, p = node_mat('linen')
    tc = N.new('ShaderNodeTexCoord')
    a = N.new('ShaderNodeTexWave'); a.bands_direction = 'X'; a.inputs['Scale'].default_value = 0.9; a.inputs['Distortion'].default_value = 1.5
    b = N.new('ShaderNodeTexWave'); b.bands_direction = 'Z'; b.inputs['Scale'].default_value = 0.9; b.inputs['Distortion'].default_value = 1.5
    for t in (a, b): L.new(tc.outputs['Object'], t.inputs['Vector'])
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.05; nz.inputs['Detail'].default_value = 6
    L.new(tc.outputs['Object'], nz.inputs['Vector'])
    ad = N.new('ShaderNodeMath'); ad.operation = 'ADD'; L.new(a.outputs['Fac'], ad.inputs[0]); L.new(b.outputs['Fac'], ad.inputs[1])
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.12; bump.inputs['Distance'].default_value = 0.15
    L.new(ad.outputs[0], bump.inputs['Height']); L.new(bump.outputs['Normal'], p.inputs['Normal'])
    cr = N.new('ShaderNodeValToRGB')
    cr.color_ramp.elements[0].color = srgb('ddd5c8'); cr.color_ramp.elements[1].color = srgb('efe9df')
    L.new(nz.outputs['Fac'], cr.inputs['Fac']); L.new(cr.outputs['Color'], p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.9
    return m

SILVER = metal('nickel', 'd2d2d0', 0.16)
MATS = {
    'pingan': (pla('red_p', 'b0121a'), pla('yel_p', 'f7c600', 0.38)),
    'cai':    (pla('red_c', '9e0d14'), pla('yel_c', 'f5b800', 0.38)),
    'yong':   (pla('blk_y', '141414', 0.35), pla('yel_y', 'ffe100', 0.38)),
}

def load_stl(path, mat):
    bpy.ops.wm.stl_import(filepath=path)
    o = bpy.context.selected_objects[0]
    o.data.materials.append(mat)
    for poly in o.data.polygons: poly.use_smooth = False
    bv = o.modifiers.new('bevel', 'BEVEL'); bv.width = 0.12; bv.segments = 2
    bv.limit_method = 'ANGLE'; bv.angle_limit = math.radians(40)
    return o

def torus(R, r, loc, rot, mat, name):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=96, minor_segments=24,
                                     location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name; o.data.materials.append(mat)
    bpy.ops.object.shade_smooth(); return o

# ---- environment ----
WALL_Y = 6.0
bpy.ops.mesh.primitive_plane_add(size=1200, location=(0, WALL_Y, 0), rotation=(math.radians(90), 0, 0))
wall = bpy.context.active_object; wall.data.materials.append(linen())
WOOD = wood()
bpy.ops.mesh.primitive_plane_add(size=1200, location=(0, 0, -20))
shelf = bpy.context.active_object; shelf.data.materials.append(WOOD)

PEG_R, PEG_Z, Y_K = 3.5, 112.0, -12.0
# hardware matching the user's kit: split ring ~25 mm + 4-link chain + small end jump ring (nickel)
RS, WS = 11.9, 0.6       # split ring (2 coils)
LR, LW, LS = 1.9, 0.42, 1.5   # chain link: torus radius, wire radius, vertical stretch
A = LS * (LR - LW)       # inner half-length of a link
RE, WE = 2.9, 0.45       # end jump ring
NLINK = 4

def link(loc, plane, name):
    # plane 'XZ' (faces camera) or 'YZ' (edge-on); stretched vertically
    if plane == 'XZ':
        o = torus(LR, LW, loc, (math.radians(90), 0, 0), SILVER, name); o.scale = (1, LS, 1)
    else:
        o = torus(LR, LW, loc, (0, math.radians(90), 0), SILVER, name); o.scale = (LS, 1, 1)
    return o

layout = [('pingan', -62, 9), ('cai', 0, -6), ('yong', 58, 12)]
SOLO = (SHOT.split('_', 1)[1] if '_' in SHOT else 'pingan') if SHOT.startswith('close') else None
for name, X, yaw in layout:
    if SOLO and name != SOLO: continue          # close-ups show a single keychain
    bpy.ops.mesh.primitive_cylinder_add(radius=PEG_R, depth=30, location=(X, WALL_Y - 15, PEG_Z), rotation=(math.radians(90), 0, 0))
    peg = bpy.context.active_object; peg.data.materials.append(WOOD)
    bv = peg.modifiers.new('b', 'BEVEL'); bv.width = 1.2; bv.segments = 4
    bpy.ops.object.shade_smooth()
    cs = PEG_Z + PEG_R - (RS - WS)                  # split ring rests on peg
    for dy in (-WS, WS):                            # two coils, ring plane XZ
        torus(RS, WS, (X, Y_K + dy * 0.95, cs), (math.radians(90), 0, 0), SILVER, f'split_{name}')
    z = (cs - RS) + WS - A                          # link 1 hangs on split-ring bottom wire
    piv = bpy.data.objects.new(f'piv_{name}', None); sc.collection.objects.link(piv)
    piv.location = (X, Y_K, z + A); piv.rotation_euler = (0, 0, math.radians(yaw))
    parts = []
    for k in range(NLINK):                          # alternate YZ / XZ
        parts.append(link((X, Y_K, z), 'YZ' if k % 2 == 0 else 'XZ', f'link{k}_{name}'))
        if k < NLINK - 1: z -= 2 * A
    ze = z - A - RE + WE                            # end ring (plane YZ) hangs on last link (XZ)
    parts.append(torus(RE, WE, (X, Y_K, ze), (0, math.radians(90), 0), SILVER, f'end_{name}'))
    hx, hy = holes[name]['hole']; rh = holes[name]['r']
    zh = ze - RE + WE - rh                          # hole top rests on end ring wire
    for part, mat in zip(('base', 'yellow'), MATS[name]):
        o = load_stl(os.path.join(ROOT, f'{name}_{part}.stl'), mat)
        o.rotation_euler = (math.radians(90), 0, 0)
        o.location = (X - hx, Y_K + 1.5, zh - hy)   # local (x,y,z) -> world (x, -z, y)
        parts.append(o)
    for o in parts:
        o.parent = piv; o.matrix_parent_inverse = piv.matrix_world.inverted()

# ---- lights ----
def area(loc, size, power, col='fff3e6'):
    bpy.ops.object.light_add(type='AREA', location=loc)
    l = bpy.context.active_object; l.data.size = size; l.data.energy = power; l.data.color = srgb(col)[:3]
    d = Vector((0, Y_K, 66)) - l.location; l.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); return l
area((-220, -260, 260), 220, 3.2e6)             # soft key, upper left (window light)
area((260, -200, 90), 260, 0.9e6, 'eef3ff')     # cool fill
area((0, -60, 320), 120, 0.45e6)                 # top
world = bpy.data.worlds.new('w'); sc.world = world
try: world.use_nodes = True
except Exception: pass
bg = world.node_tree.nodes.get('Background')
if bg is None:
    bg = world.node_tree.nodes.new('ShaderNodeBackground')
    wo = world.node_tree.nodes.get('World Output') or world.node_tree.nodes.new('ShaderNodeOutputWorld')
    world.node_tree.links.new(bg.outputs['Background'], wo.inputs['Surface'])
bg.inputs['Color'].default_value = srgb('f2ebe0')
bg.inputs['Strength'].default_value = 0.12

# ---- camera ----
cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_d); sc.collection.objects.link(cam); sc.camera = cam
XPOS = {n: x for n, x, _ in layout}
if SHOT == 'hero':
    cam.location = (-70, -430, 115); tgt = Vector((0, Y_K, 68)); cam_d.lens = 80; focus = Vector((0, Y_K, 60))
else:  # close-ups: 'close' (= 平安), 'close_pingan', 'close_cai', 'close_yong'
    who = SHOT.split('_', 1)[1] if '_' in SHOT else 'pingan'
    X = XPOS[who]
    tgt = Vector((X, Y_K, 70)); cam.location = tgt + Vector((-98, -316, 11)); cam_d.lens = 85
    focus = Vector((X, Y_K, 50))
cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()
cam_d.dof.use_dof = True; cam_d.dof.focus_distance = (focus - cam.location).length; cam_d.dof.aperture_fstop = 5.6 if SHOT == 'hero' else 4.0
cam_d.clip_start = 1; cam_d.clip_end = 5000

# ---- render ----
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = SPP
# use a GPU when one is available (OptiX/CUDA on NVIDIA, HIP on AMD, Metal on Mac, oneAPI on Intel)
try:
    cp = bpy.context.preferences.addons['cycles'].preferences
    for t in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
        try:
            cp.compute_device_type = t; cp.get_devices()
        except Exception:
            continue
        devs = [d for d in cp.devices if d.type == t]
        if devs:
            for d in cp.devices: d.use = (d.type == t)
            sc.cycles.device = 'GPU'; print('GPU:', t, [d.name for d in devs]); break
except Exception as e:
    print('GPU setup skipped:', e)
# official Blender builds ship OpenImageDenoise; the Ubuntu apt build does not
try:
    sc.cycles.use_denoising = True; sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    if not getattr(bpy.app.build_options, 'openimagedenoise', True): raise RuntimeError
except Exception:
    sc.cycles.use_denoising = False
print('device', sc.cycles.device, 'denoise', sc.cycles.use_denoising)
sc.cycles.max_bounces = 8
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.view_settings.view_transform = 'AgX'
for lk in ('AgX - Medium High Contrast', 'Medium High Contrast'):   # look names differ across versions
    try: sc.view_settings.look = lk; break
    except Exception: pass
sc.render.filepath = OUT; sc.render.image_settings.file_format = 'PNG'
bpy.ops.render.render(write_still=True)
print('RENDERED', OUT)
