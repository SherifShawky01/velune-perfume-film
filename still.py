"""blender -b --factory-startup -P still.py -- OUT.png SCALE% SAMPLES [CROP x0,x1,y0,y1]
One still of the bottle. All materials are procedural PBR, textured in object space (mm); the scene is in cm."""
import bpy, sys, os, math, random
from mathutils import Vector
args = sys.argv[sys.argv.index("--")+1:]
out, pct, spp = os.path.abspath(args[0]), int(args[1]), int(args[2])
HERE = os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene

# ---------- node helpers ----------
class N:
    def __init__(s, name, **k):
        s.m = bpy.data.materials.new(name); s.m.use_nodes = True
        s.t = s.m.node_tree; s.b = s.t.nodes["Principled BSDF"]; s.o = s.t.nodes["Material Output"]
        s.co = s.t.nodes.new("ShaderNodeTexCoord").outputs["Object"]
        for key, v in k.items(): s.set(key.replace("_", " "), v)
    def put(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, sock)
        else: sock.default_value = v
    def set(s, key, v): s.put(s.b.inputs[key], v)
    def new(s, kind, **k):
        n = s.t.nodes.new("ShaderNode"+kind)
        for a, v in k.items(): setattr(n, a, v)
        return n
    def math(s, op, a, b=0.0, clamp=False):
        n = s.new("Math", operation=op, use_clamp=clamp); s.put(n.inputs[0], a); s.put(n.inputs[1], b); return n.outputs[0]
    def mul(s, a, b): return s.math('MULTIPLY', a, b)
    def add(s, a, b): return s.math('ADD', a, b)
    def ramp(s, v, a, b, lo=0.0, hi=1.0):
        n = s.new("MapRange", interpolation_type='SMOOTHSTEP')
        for i, x in enumerate((v, a, b, lo, hi)): s.put(n.inputs[i], x)
        return n.outputs[0]
    def xf(s, loc=(0,0,0), rot=(0,0,0), scale=(1,1,1), kind='TEXTURE'):
        n = s.new("Mapping", vector_type=kind); s.put(n.inputs[0], s.co)
        n.inputs["Location"].default_value = loc; n.inputs["Rotation"].default_value = rot; n.inputs["Scale"].default_value = scale
        return n.outputs[0]
    def noise(s, scale, detail=3, co=None, rough=.5):
        n = s.new("TexNoise"); s.put(n.inputs["Vector"], co or s.co)
        n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough
        return n.outputs[0]
    def mix(s, f, a, b):
        n = s.new("Mix", data_type='RGBA'); s.put(n.inputs[0], f); s.put(n.inputs[6], a); s.put(n.inputs[7], b); return n.outputs[2]
    def bump(s, h, dist, normal=None, strength=1.0):
        n = s.new("Bump"); s.put(n.inputs["Height"], h); n.inputs["Distance"].default_value = dist; n.inputs["Strength"].default_value = strength
        if normal: s.put(n.inputs["Normal"], normal)
        return n.outputs[0]
    def bevel(s, r):
        n = s.new("Bevel", samples=8); n.inputs[0].default_value = r; return n.outputs[0]
    # --- imperfections ---
    def scratches(s, amount, seed=0):
        """sparse hairlines in a few directions, broken up so they never run the full face"""
        tot = 0.0
        for i, a in enumerate((.35, 1.25, 2.3)):
            v = s.new("TexVoronoi"); s.put(v.inputs["Vector"], s.xf((seed*7+i*13, 0, i*5), (0, a, 0), (14, 9, .45)))
            line = s.ramp(v.outputs["Distance"], .0, .07, 1, 0)
            tot = s.add(tot, line)
        return s.mul(s.mul(s.math('MINIMUM', tot, 1.0), s.ramp(s.noise(.07, 2, s.xf((seed*31, 5, 9))), .48, .62)), amount)
    def smudge(s, seed=0):
        return s.ramp(s.noise(.05, 5, s.xf((seed*17, 3, 40), (0, .5, 0), (1, 1, 1.8)), .62), .48, .72)
    def finger(s, at, face, tilt, size=(6.5, 9)):
        """one fingerprint at a point (mm); face = 'y' (front) or 'x' (side)"""
        q = s.xf(at, (0, tilt, 0) if face == 'y' else (tilt, 0, math.pi/2), (1, 1, 1))
        sep = s.new("SeparateXYZ"); s.put(sep.inputs[0], q); x, y, z = sep.outputs
        d = s.math('SQRT', s.add(s.add(s.math('POWER', s.math('ABSOLUTE', s.math('DIVIDE', x, size[0])), 2), s.math('POWER', s.math('ABSOLUTE', s.math('DIVIDE', z, size[1])), 2)),
                                 s.math('POWER', s.math('ABSOLUTE', s.math('DIVIDE', y, 2.5)), 2)))
        w = s.new("TexWave", wave_type='RINGS', rings_direction='Y'); # off-centre, stretched and warped, so it reads as a loop pattern and not as a target
        nz = s.new("TexNoise"); s.put(nz.inputs["Vector"], q); nz.inputs["Scale"].default_value = .16; nz.inputs["Detail"].default_value = 1
        sub = s.new("VectorMath", operation='MULTIPLY_ADD'); s.put(sub.inputs[0], nz.outputs["Color"]); sub.inputs[1].default_value = (13, 0, 13); s.put(sub.inputs[2], q)
        mp = s.new("Mapping"); s.put(mp.inputs[0], sub.outputs[0]); mp.inputs["Location"].default_value = (-5, 0, -3); mp.inputs["Scale"].default_value = (1.25, 0, .7)
        s.put(w.inputs["Vector"], mp.outputs[0]); w.inputs["Scale"].default_value = .55
        ridges = s.ramp(w.outputs[1], .3, .7, .15, 1)
        return s.mul(s.mul(s.ramp(d, .35, 1.0, 1, 0), ridges), s.ramp(s.noise(.35, 3), .35, .6, .15, 1))
    def dust(s, cover, up=True):
        """fine specks, mostly on surfaces that face up; mixed in as a rough white layer"""
        tot = 0.0
        for sc, r in ((1.1, .15), (.42, .10)):
            v = s.new("TexVoronoi"); s.put(v.inputs["Vector"], s.co); v.inputs["Scale"].default_value = sc
            sep = s.new("SeparateColor"); s.put(sep.inputs[0], v.outputs["Color"])
            tot = s.add(tot, s.mul(s.ramp(v.outputs["Distance"], r*.6, r, 1, 0), s.math('LESS_THAN', sep.outputs[0], cover)))
        g = s.new("NewGeometry"); sep = s.new("SeparateXYZ"); s.put(sep.inputs[0], g.outputs["Normal"])
        if up: tot = s.mul(tot, s.ramp(sep.outputs[2], .1, .9, .07, 1))
        dif = s.new("BsdfDiffuse"); dif.inputs[0].default_value = (.55, .52, .48, 1)
        mx = s.new("MixShader"); s.put(mx.inputs[0], s.mul(s.math('MINIMUM', tot, 1.0), .7))
        s.put(mx.inputs[1], s.b.outputs[0]); s.put(mx.inputs[2], dif.outputs[0]); s.put(s.o.inputs[0], mx.outputs[0])
    def absorb(s, color, density):
        a = s.new("VolumeAbsorption"); a.inputs["Color"].default_value = color; a.inputs["Density"].default_value = density
        s.put(s.o.inputs["Volume"], a.outputs[0])

# ---------- materials ----------
g = N("glass", Base_Color=(1, 1, 1, 1), Transmission_Weight=1, IOR=1.51)
prints = g.add(g.finger((19, -15, 66), 'y', .45), g.finger((29, 1, 47), 'x', -.3))
g.set("Roughness", g.math('MINIMUM', g.add(g.add(g.mul(prints, .20), g.mul(g.smudge(1), .035)), g.scratches(.16, 1)), .3))
g.set("Normal", g.bump(g.scratches(1, 1), -.0006, g.bump(g.noise(.045, 1), .012)))      # moulded-glass waviness + hairlines
g.absorb((.80, .95, .90, 1), .035); g.dust(.16)

p = N("perfume", Base_Color=(1, 1, 1, 1), Transmission_Weight=1, IOR=1.36, Roughness=0)
p.absorb((.98, .82, .0, 1), 1.8)

def metal(name, base, dark, rough, turned):
    m = N(name, Metallic=1)
    blot = m.ramp(m.noise(.16, 5, rough=.6), .42, .72)
    m.set("Base Color", m.mix(m.mul(blot, .45), base, dark))                                # faint tarnish
    fine = m.noise(1, 2, m.xf(scale=(8, 8, .05) if turned else (3, 3, .3)))                # lathe / brush lines
    m.set("Roughness", m.add(m.add(m.add(rough, m.mul(blot, .13)), m.mul(fine, .10)), m.scratches(.2, 4)))
    m.set("Normal", m.bump(m.add(fine, m.scratches(.8, 4)), .0008, m.bevel(.012)))
    m.dust(.10); return m
gold = metal("gold", (1, .71, .34, 1), (.62, .36, .14, 1), .13, True)
foil = metal("foil", (1, .77, .42, 1), (.75, .48, .22, 1), .24, False)

l = N("lacquer", Coat_Weight=1, Coat_IOR=1.52)
prints = l.add(l.finger((5, -13.5, 107), 'y', -.35), l.finger((13.5, -3, 103), 'x', .3))
edge = l.new("VectorMath", operation='DOT_PRODUCT'); geo = l.new("NewGeometry")
l.put(edge.inputs[0], l.bevel(.05)); l.put(edge.inputs[1], geo.outputs["Normal"])
wear = l.mul(l.ramp(edge.outputs["Value"], .90, .995, 1, 0), l.ramp(l.noise(.6, 4), .5, .68))
l.set("Base Color", l.mix(l.mul(wear, .5), (.0055, .0055, .0065, 1), (.10, .085, .07, 1)))
l.set("Roughness", l.add(.30, l.mul(l.smudge(2), .12)))
l.set("Coat Roughness", l.math('MINIMUM', l.add(l.add(l.add(.025, l.mul(prints, .22)), l.mul(l.smudge(2), .06)), l.scratches(.25, 2)), .4))
l.set("Coat Normal", l.bump(l.scratches(1, 2), -.0008, l.bump(l.noise(.55, 1), .0011, l.bevel(.03))))     # orange peel
l.dust(.20)

t = N("tube", Base_Color=(.96, .97, .97, 1), Transmission_Weight=1, IOR=1.42)
t.set("Roughness", t.add(.06, t.mul(t.noise(.3, 3), .08)))

# honed dark stone: pale veins, mineral flecks, uneven polish, small pits
s = N("stone", IOR=1.5)
warp = s.new("VectorMath", operation='ADD'); wn = s.new("TexNoise"); s.put(wn.inputs["Vector"], s.co); wn.inputs["Scale"].default_value = .11; wn.inputs["Detail"].default_value = 5
wm = s.new("VectorMath", operation='SCALE'); s.put(wm.inputs[0], wn.outputs["Color"]); wm.inputs["Scale"].default_value = 9
s.put(warp.inputs[0], s.co); s.put(warp.inputs[1], wm.outputs[0])
v = s.new("TexVoronoi", feature='DISTANCE_TO_EDGE'); s.put(v.inputs["Vector"], warp.outputs[0]); v.inputs["Scale"].default_value = .075
vein = s.mul(s.ramp(v.outputs["Distance"], 0, .035, 1, 0), s.ramp(s.noise(.12, 4), .42, .68))
cloud = s.noise(.25, 8, rough=.65); pit = s.ramp(s.noise(5, 2), .68, .76)
base = s.mix(s.ramp(cloud, .35, .7), (.010, .014, .015, 1), (.034, .042, .043, 1))
s.set("Base Color", s.mix(s.mul(vein, .55), base, (.30, .27, .22, 1)))
s.set("Roughness", s.add(s.add(.17, s.mul(s.ramp(s.noise(.35, 6, rough=.65), .35, .7), .22)), s.mul(pit, .35)))
s.set("Normal", s.bump(pit, -.012, s.bump(cloud, .02)))

# painted plaster wall
w = N("wall", Roughness=.8)
tone = w.noise(.05, 6, rough=.6)
w.set("Base Color", w.mix(tone, (.022, .075, .085, 1), (.045, .125, .135, 1)))
w.set("Normal", w.bump(w.noise(.4, 8, rough=.6), .12))

# ---------- product ----------
for name, m in dict(glass=g.m, perfume=p.m, collar=gold.m, cap=l.m, band=gold.m, tube=t.m, wordmark=foil.m).items():
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.wm.stl_import(filepath=os.path.join(HERE, "model", name + ".stl"), global_scale=.1)
    o = bpy.context.selected_objects[0]; o.name = "P_" + name; bpy.context.view_layer.objects.active = o
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(25))
    o.data.materials.clear(); o.data.materials.append(m)
    if name == "perfume":      # overlap the glass slightly, so light sees no air gap between them
        for q in o.data.vertices: q.co.x *= 1.006; q.co.y *= 1.012
random.seed(5)
air = bpy.data.materials.new("bubble"); air.use_nodes = True; ab = air.node_tree.nodes["Principled BSDF"]
ab.inputs["Transmission Weight"].default_value = 1; ab.inputs["IOR"].default_value = 1/1.51; ab.inputs["Roughness"].default_value = 0
for i in range(9):             # seed bubbles trapped in the thick glass base
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=random.uniform(.010, .028),
        location=(random.uniform(-2.3, 2.3), random.uniform(-1.1, .9), random.uniform(.25, 1.0)))
    bpy.ops.object.shade_smooth(); bpy.context.object.data.materials.append(air)

# ---------- set and light ----------
def plane(name, loc, size, m, target=None, cam=True):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc); o = bpy.context.object; o.name = name; o.scale = (*size, 1)
    if target: o.rotation_euler = (Vector(target)-Vector(loc)).to_track_quat('Z', 'Y').to_euler()
    o.data.materials.append(m); o.visible_camera = cam; return o
def soft(name, color, power):   # softbox with a feathered edge
    m = bpy.data.materials.new(name); m.use_nodes = True; n = m.node_tree; n.nodes.clear()
    tc = n.nodes.new("ShaderNodeTexCoord"); mp = n.nodes.new("ShaderNodeMapping"); gr = n.nodes.new("ShaderNodeTexGradient"); gr.gradient_type = 'QUADRATIC_SPHERE'
    mp.inputs["Location"].default_value = (-1, -1, 0); mp.inputs["Scale"].default_value = (2, 2, 0)
    mu = n.nodes.new("ShaderNodeMath"); mu.operation = 'MULTIPLY'; mu.inputs[1].default_value = power
    e = n.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = color; tr = n.nodes.new("ShaderNodeBsdfTransparent")
    ad = n.nodes.new("ShaderNodeAddShader"); o = n.nodes.new("ShaderNodeOutputMaterial")
    for a, b in ((tc.outputs["UV"], mp.inputs[0]), (mp.outputs[0], gr.inputs[0]), (gr.outputs[1], mu.inputs[0]), (mu.outputs[0], e.inputs[1]),
                 (e.outputs[0], ad.inputs[0]), (tr.outputs[0], ad.inputs[1]), (ad.outputs[0], o.inputs[0])): n.links.new(a, b)
    return m
C = Vector((0, 0, 5.6))
def meshbox(name, dims, loc, m):   # object space stays in cm, texture scales above allow for it
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = bpy.context.object; o.name = name; o.scale = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    b = o.modifiers.new("b", 'BEVEL'); b.width = .12; b.segments = 4; o.data.materials.append(m); return o
meshbox("slab", (120, 44, 3), (0, 4, -1.5), s.m)
meshbox("wall", (160, 1, 90), (0, 30, 20), w.m)
az = math.radians(-66); cam_pos = Vector((46*math.cos(az), 46*math.sin(az), 13.5))
back = Vector((-cam_pos.x, -cam_pos.y, 0)).normalized()
glow = plane("glow", back*8 + Vector((0, 0, 4.6)), (11, 13), soft("glow", (1, .84, .62, 1), 2.7), (0, 0, 4.6), False); glow.visible_glossy = False
plane("key", (-17, -9, 15), (11, 24), soft("key", (1, .94, .86, 1), 13), C, False)
plane("rim", (18, 7, 10), (5, 24), soft("rim", (.80, .92, 1, 1), 15), C, False)
plane("top", (-2, 4, 26), (18, 11), soft("top", (1, .98, .95, 1), 6), C, False)
plane("front", (-6, -48, 16), (30, 30), soft("front", (1, .92, .80, 1), 4), C, False)
# seen as reflections in the vertical faces: one in the front of the cap / lettering, one in the right-hand side
plane("face", (-14, -23, 8), (17, 26), soft("face", (1, .95, .88, 1), 2.6), (0, 0, 8), False)
plane("side", (9, 24, 8), (9, 24), soft("side", (.85, .94, 1, 1), 2.2), (0, 0, 8), False)
plane("wash", (-9, 17, 24), (16, 12), soft("wash", (1, .93, .84, 1), 16), (-3, 30, 9), False)      # pool of light on the wall
# low card that only the lettering sees, so the foil catches light against the bright perfume
ld = bpy.data.lights.new("letters", 'AREA'); ld.shape = 'RECTANGLE'; ld.size = 12; ld.size_y = 5; ld.energy = 330; ld.color = (1, .93, .82)
lo = bpy.data.objects.new("letters", ld); S.collection.objects.link(lo); lo.location = (-6, -13, 2.8); lo.visible_camera = False
lo.rotation_euler = (Vector((0, -1.5, 4))-lo.location).to_track_quat('-Z', 'Y').to_euler()
only = bpy.data.collections.new("letters_only"); only.objects.link(bpy.data.objects["P_wordmark"]); lo.light_linking.receiver_collection = only
W = bpy.data.worlds.new("w"); S.world = W; W.use_nodes = True
W.node_tree.nodes["Background"].inputs[0].default_value = (.010, .014, .016, 1)

# ---------- camera ----------
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); S.collection.objects.link(cam); S.camera = cam
cam.location = cam_pos; tgt = Vector((0, 0, 5.75)); cam.rotation_euler = (tgt-cam_pos).to_track_quat('-Z', 'Y').to_euler()
cam.data.sensor_fit = 'VERTICAL'; cam.data.sensor_height = 36; cam.data.lens = 95; cam.data.clip_end = 1000
cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = .11; cam.data.dof.aperture_blades = 9      # cm scene: about f/11
cam.data.dof.focus_distance = (Vector((.6, -1.5, 5.5))-cam_pos).length

# ---------- render ----------
S.render.engine = 'CYCLES'
pr = bpy.context.preferences.addons["cycles"].preferences
pr.compute_device_type = 'OPTIX'; pr.get_devices()
for dv in pr.devices: dv.use = dv.type == 'OPTIX'
c = S.cycles; c.device = 'GPU'; c.samples = spp; c.use_adaptive_sampling = True; c.adaptive_threshold = .015
c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_use_gpu = True
c.max_bounces = 32; c.transmission_bounces = 32; c.glossy_bounces = 12; c.transparent_max_bounces = 32
c.caustics_reflective = True; c.caustics_refractive = True; c.sample_clamp_indirect = 8; c.blur_glossy = .3
S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = 2160, 2700, pct
if len(args) > 3:
    r = S.render; r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = map(float, args[3].split(","))
S.render.image_settings.file_format = 'PNG'; S.render.image_settings.color_depth = '16' if pct == 100 else '8'
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'
S.render.filepath = out; bpy.ops.render.render(write_still=True)
