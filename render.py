"""blender -b SIM.blend -P render.py -- OUT_DIR SCALE% SAMPLES FRAMES(e.g. 1-54 or 5,40)
Film frames: 1-54 macro, 55-150 splash (sim 1-96), 151-240 hero (sim 97-186)."""
import bpy, sys, os, math
from mathutils import Vector
out, pct, spp, spec = os.path.abspath(sys.argv[-4]), int(sys.argv[-3]), int(sys.argv[-2]), sys.argv[-1]
HERE = os.path.dirname(os.path.abspath(__file__))
S = bpy.context.scene
A_END, B_END, END = 54, 150, 240

# ---------- materials ----------
def mat(name, **k):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    for key, v in k.items(): b.inputs[key.replace("_", " ")].default_value = v
    return m
def absorb(m, color, density):
    n = m.node_tree; a = n.nodes.new("ShaderNodeVolumeAbsorption")
    a.inputs["Color"].default_value = color; a.inputs["Density"].default_value = density
    n.links.new(a.outputs[0], n.nodes["Material Output"].inputs["Volume"])
def emitter(name, color, power, falloff=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; n = m.node_tree; n.nodes.clear()
    e = n.nodes.new("ShaderNodeEmission"); o = n.nodes.new("ShaderNodeOutputMaterial")
    e.inputs[0].default_value = color; e.inputs[1].default_value = power
    n.links.new(e.outputs[0], o.inputs[0])
    if falloff:   # soft radial edge, like a real diffused light
        tc = n.nodes.new("ShaderNodeTexCoord"); mp = n.nodes.new("ShaderNodeMapping")
        mp.inputs["Location"].default_value = (-1, -1, 0); mp.inputs["Scale"].default_value = (2, 2, 0)
        g = n.nodes.new("ShaderNodeTexGradient"); g.gradient_type = 'QUADRATIC_SPHERE'
        mu = n.nodes.new("ShaderNodeMath"); mu.operation = 'MULTIPLY'; mu.inputs[1].default_value = power
        n.links.new(tc.outputs["UV"], mp.inputs[0]); n.links.new(mp.outputs[0], g.inputs[0])
        n.links.new(g.outputs[1], mu.inputs[0]); n.links.new(mu.outputs[0], e.inputs[1])
        tr = n.nodes.new("ShaderNodeBsdfTransparent"); ad = n.nodes.new("ShaderNodeAddShader")   # light only, no black card corners
        n.links.new(e.outputs[0], ad.inputs[0]); n.links.new(tr.outputs[0], ad.inputs[1]); n.links.new(ad.outputs[0], o.inputs[0])
    return m

glass = mat("glass", Base_Color=(1, 1, 1, 1), Transmission_Weight=1, IOR=1.5, Roughness=0)
perfume = mat("perfume", Base_Color=(1, 1, 1, 1), Transmission_Weight=1, IOR=1.36, Roughness=0)
absorb(perfume, (1, .56, .04, 1), 1.0)
gold = mat("gold", Base_Color=(1, .70, .32, 1), Metallic=1, Roughness=.14)
foil = mat("foil", Base_Color=(1, .80, .45, 1), Metallic=1, Roughness=.22, Emission_Color=(1, .74, .36, 1), Emission_Strength=.9)
lacquer = mat("lacquer", Base_Color=(.004, .004, .005, 1), Roughness=.28, Coat_Weight=1, Coat_Roughness=.02)
clear = mat("tube", Base_Color=(1, 1, 1, 1), Transmission_Weight=1, IOR=1.42, Roughness=.05)
watermat = mat("water", Base_Color=(1, 1, 1, 1), Transmission_Weight=1, IOR=1.333, Roughness=0)
floor_m = mat("floor", Base_Color=(.003, .005, .006, 1), Roughness=.25)

# ---------- product (real 3D Builds model, mm -> cm) ----------
rig = bpy.data.objects["bottle"]; rig.hide_render = True
bpy.data.objects["water"].hide_render = True
for name, m in dict(glass=glass, perfume=perfume, collar=gold, cap=lacquer, band=gold, tube=clear, wordmark=foil).items():
    p = os.path.join(HERE, "model", name + ".stl")
    if not os.path.exists(p): print("MISSING", name); continue
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.wm.stl_import(filepath=p, global_scale=.1)
    o = bpy.context.selected_objects[0]; o.name = "P_" + name
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(25))
    o.data.materials.clear(); o.data.materials.append(m)
    if name == "perfume":      # overlap the glass slightly, so light sees no air gap between them
        for v in o.data.vertices: v.co.x *= 1.006; v.co.y *= 1.012
    o.parent = rig

dom = bpy.data.objects["domain"]
dom.data.materials.clear(); dom.data.materials.append(watermat)
for p in dom.data.polygons: p.use_smooth = True

def plane(name, loc, size, m, target=None, vis_cam=True):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc)
    o = bpy.context.object; o.name = name; o.scale = (*size, 1)
    if target: o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('Z', 'Y').to_euler()
    o.data.materials.append(m); o.visible_camera = vis_cam
    return o
floor = plane("floor", (0, 0, -.01), (400, 400), floor_m)
# still water beyond the simulated square, so its edge never shows
L, z = 200, float(os.environ.get('WATER_Z', 1.98))
h, y0, y1 = 12.9, -19.9, 11.9
ring = bpy.data.meshes.new("ring")
ring.from_pydata([(-h,y0,z),(h,y0,z),(h,y1,z),(-h,y1,z),(-L,-L,z),(L,-L,z),(L,L,z),(-L,L,z)], [], [(4,5,1,0),(5,6,2,1),(6,7,3,2),(7,4,0,3)])
ring.materials.append(mat("still", Base_Color=(.003, .006, .007, 1), Roughness=.04, IOR=1.333))
ring_o = bpy.data.objects.new("ring", ring); S.collection.objects.link(ring_o)
C = (0, 0, 5)
backdrop = plane("backdrop", (0, 60, 10), (90, 110), emitter("bd", (.03, .20, .24, 1), .55, True), (0, 0, 8))
glow = plane("glow", (0, 9, 5.2), (12, 15), emitter("glow", (1, .74, .46, 1), 4.2, True), C, vis_cam=False)
glow.visible_glossy = False
left = plane("left", (-15, -3, 9), (5, 24), emitter("l", (1, .95, .88, 1), 9, True), C, False)
right = plane("right", (14, 3, 9), (3, 24), emitter("r", (.72, .90, 1, 1), 11, True), C, False)
top = plane("top", (0, 4, 24), (16, 9), emitter("t", (1, 1, 1, 1), 5, True), C, False)
front = plane("front", (2, -46, 9), (44, 34), emitter("f", (1, .90, .74, 1), 2.2, True), C, False)   # fills the gold and the cap face
sweep = plane("sweep", (-10, -16, 11), (2.2, 22), emitter("s", (1, .97, .92, 1), 14, True), C, False)
w = bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (.002, .004, .005, 1)

# ---------- camera ----------
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); S.collection.objects.link(cam); S.camera = cam
cam.data.sensor_fit = 'VERTICAL'; cam.data.sensor_height = 36
cam.data.dof.use_dof = True
ease = lambda u: u*u*(3-2*u)
lerp = lambda a, b, u: tuple(x+(y-x)*u for x, y in zip(a, b))
def look(pos, tgt, lens, fstop, focus):
    cam.location = pos
    cam.rotation_euler = (Vector(tgt)-Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens; cam.data.dof.aperture_fstop = fstop
    # work in cm: Blender reads units as metres, so scale the aperture to keep real macro blur
    cam.data.dof.focus_distance = (Vector(focus)-Vector(pos)).length

def setup(f):
    if f <= A_END:
        u = (f-1)/(A_END-1)
        S.frame_set(60)
        dom.hide_render = ring_o.hide_render = True
        look(lerp((-13, -30, 12.5), (-6, -33, 9.5), ease(u)), lerp((.2, 0, 10.2), (0, 0, 6.6), ease(u)), 105, .12, lerp((0, -1.35, 9), (0, -1.5, 5), ease(u)))
        sweep.location = lerp((-24, -14, 12), (20, -16, 10), u)
    else:
        dom.hide_render = ring_o.hide_render = False
        S.frame_set(f - A_END)
        if f <= B_END:
            u = (f-A_END-1)/(B_END-A_END-1)
            a = math.radians(-100 + 10*u); r = 38 - 3*u
            look((r*math.cos(a), r*math.sin(a), 6.2), (0, 0, 6.3), 70, .09, (0, -1.5, 5))
            sweep.location = (-10, -16, 11)
        else:
            u = (f-B_END-1)/(END-B_END-1)
            a = math.radians(-78 - 14*ease(u)); r = 36 - 5*ease(u)
            look((r*math.cos(a), r*math.sin(a), 7.0), (0, 0, 5.9), 66, .09, (0, -1.5, 5))
            sweep.location = lerp((-26, -14, 11), (22, -16, 11), ease(u))
    d = Vector((-cam.location.x, -cam.location.y, 0)).normalized()      # keep the back glow behind the bottle
    glow.location = d*9 + Vector((0, 0, 4.8)); glow.rotation_euler = (-d).to_track_quat('Z', 'Y').to_euler()
    sweep.rotation_euler = (Vector(C)-sweep.location).to_track_quat('Z', 'Y').to_euler()

# ---------- render settings ----------
S.render.engine = 'CYCLES'
pr = bpy.context.preferences.addons["cycles"].preferences
pr.compute_device_type = 'OPTIX'; pr.get_devices()
for dv in pr.devices: dv.use = dv.type == 'OPTIX'
c = S.cycles; c.device = 'GPU'; c.samples = spp; c.use_adaptive_sampling = True; c.adaptive_threshold = .02
c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_use_gpu = True
c.max_bounces = 24; c.transmission_bounces = 24; c.glossy_bounces = 8; c.volume_bounces = 0
c.caustics_reflective = False; c.caustics_refractive = True; c.sample_clamp_indirect = 6; c.blur_glossy = .3
S.render.use_persistent_data = True
S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = 1080, 1920, pct
S.render.image_settings.file_format = 'PNG'
S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Punchy'
frames = [int(x) for x in spec.split(",")] if "," in spec else (lambda a: range(int(a[0]), int(a[-1])+1))(spec.split("-"))
for f in frames:
    path = os.path.join(out, f"{f:04d}.png")
    if os.path.exists(path) and pct == 100: continue     # resumable
    setup(f); S.render.filepath = path; bpy.ops.render.render(write_still=True)
