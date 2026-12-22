"""Print the settled water height near the edge of the simulated square."""
import bpy, statistics as st
S = bpy.context.scene; d = bpy.data.objects["domain"]
for f in (5, S.frame_end):
    S.frame_set(f); o = d.evaluated_get(bpy.context.evaluated_depsgraph_get()); m = o.to_mesh()
    z = [v.z for v in (o.matrix_world @ x.co for x in m.vertices) if abs(v.x) > 9 and v.z > .8 and abs(v.x) < 12]
    print("LEVEL", f, len(m.vertices), st.median(z), max(z))
