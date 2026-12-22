"""Water splash. 1 Blender unit = 1 cm with g = 9.81 units/s^2, so it plays 10x slower than life.
blender -b -P sim.py -- RES CACHE_DIR END_FRAME"""
import bpy, sys, math, os
res, cache, end = int(sys.argv[-3]), os.path.abspath(sys.argv[-2]), int(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
S.render.fps, S.frame_start, S.frame_end = 24, 1, end

def box(name, lo, hi):
    c = [(a+b)/2 for a, b in zip(lo, hi)]
    bpy.ops.mesh.primitive_cube_add(size=1, location=c)
    o = bpy.context.object; o.name = name
    o.scale = [b-a for a, b in zip(lo, hi)]
    bpy.ops.object.transform_apply(location=False, scale=True)
    return o

X, Y0, Y1, TOP, DEPTH = 13, -20, 12, 16, 1.9
dom = box("domain", (-X, Y0, 0), (X, Y1, TOP))
water = box("water", (-X-1, Y0-1, -1), (X+1, Y1+1, DEPTH))
bottle = box("bottle", (-2.9, -1.5, 0), (2.9, 1.5, 12))
bev = bottle.modifiers.new("b", "BEVEL"); bev.width, bev.segments = .5, 4
bpy.ops.object.select_all(action='DESELECT')
bottle.select_set(True); bpy.context.view_layer.objects.active = bottle
bpy.ops.object.modifier_apply(modifier="b")
bpy.ops.object.origin_set(type='ORIGIN_CURSOR')   # origin at base centre

# Free fall to 1 cm above the floor at frame 16, then the water cushions it to rest.
HIT, V = 16, 24.0
for f in range(1, end+1):
    t = (HIT-f)/24
    z = 1 + V*t - .5*9.81*t*t if t > 0 else math.exp(V*t)
    bottle.location = (0, 0, z + .02); bottle.keyframe_insert("location", frame=f)

def fluid(o, kind):
    m = o.modifiers.new("Fluid", "FLUID"); m.fluid_type = kind; return m
d = fluid(dom, "DOMAIN").domain_settings
d.domain_type = 'LIQUID'; d.resolution_max = res
d.cache_directory = cache; d.cache_type = 'ALL'
d.cache_frame_start, d.cache_frame_end = 1, end
d.use_adaptive_timesteps = True; d.cfl_condition = 3; d.timesteps_min, d.timesteps_max = 2, 8
d.flip_ratio = .97; d.particle_radius = 1.4; d.particle_number = 2
d.use_fractions = True
d.use_mesh = True; d.mesh_scale = 2; d.mesh_particle_radius = 1.6
d.mesh_concave_upper, d.mesh_concave_lower = 3.0, .5
d.mesh_smoothen_pos, d.mesh_smoothen_neg = 1, 1
f = fluid(water, "FLOW").flow_settings; f.flow_type = 'LIQUID'; f.flow_behavior = 'GEOMETRY'
e = fluid(bottle, "EFFECTOR").effector_settings; e.effector_type = 'COLLISION'; e.surface_distance = .001; e.subframes = 4
bpy.context.view_layer.objects.active = dom
bpy.ops.wm.save_as_mainfile(filepath=cache + ".blend")
with bpy.context.temp_override(object=dom, active_object=dom, selected_objects=[dom]):
    print("BAKE", bpy.ops.fluid.bake_all())
