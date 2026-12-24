"""조명 그림의 잡음을 블렌더의 OIDN 으로 지운다: blender -b --factory-startup --python lm_oidn.py -- <폴더> 구역...  -> <구역>_dn.npy"""
import sys, time
from pathlib import Path
import bpy
import numpy as np
A = sys.argv[sys.argv.index("--") + 1:]
D = Path(__file__).parent / A[0]
sc = bpy.context.scene
for o in list(bpy.data.objects):
    if o.type != "CAMERA":
        bpy.data.objects.remove(o, do_unlink=True)
sc.render.engine = "BLENDER_WORKBENCH"
sc.render.resolution_percentage = 100
sc.view_settings.view_transform = "Raw"
s = sc.render.image_settings; s.file_format, s.color_depth, s.color_mode = "OPEN_EXR", "32", "RGB"
t = bpy.data.node_groups.new("dn", "CompositorNodeTree")
t.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
im, dn, out = t.nodes.new("CompositorNodeImage"), t.nodes.new("CompositorNodeDenoise"), t.nodes.new("NodeGroupOutput")
t.links.new(im.outputs[0], dn.inputs[0]); t.links.new(dn.outputs[0], out.inputs[0])
sc.compositing_node_group = t; sc.render.use_compositing = True
def dn_one(a, z):
    h, w = a.shape[:2]
    g = bpy.data.images.new(z, w, h, float_buffer=True, alpha=False, is_data=True)
    g.pixels.foreach_set(np.concatenate([a, np.ones((h, w, 1), np.float32)], 2).ravel()); g.update()
    im.image = g
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = str(D / f"{z}_dn.exr")
    bpy.ops.render.render(write_still=True)
    r = bpy.data.images.load(str(D / f"{z}_dn.exr")); r.colorspace_settings.name = "Non-Color"
    b = np.empty(w * h * 4, np.float32); r.pixels.foreach_get(b)
    im.image = None
    for q in (g, r): bpy.data.images.remove(q)                       # 비우지 않으면 뒤 구역에서 메모리가 모자라 죽는다
    return b.reshape(h, w, 4)[..., :3].astype(np.float16)


for z in A[1:]:
    t0 = time.time()
    a = np.load(D / f"{z}_fill.npy"); h = len(a); T, V = 4096, 128      # 큰 그림은 128줄씩 겹치게 잘라서
    b = np.empty(a.shape, np.float16)
    for y in range(0, h, T):
        p, q = max(0, y - V), min(h, y + T + V); b[y:y + T] = dn_one(a[p:q], z)[y - p:y - p + T]
    np.save(D / f"{z}_dn.npy", b)
    print("OIDN", z, "mean", a.mean().round(4), "->", b.mean(dtype=np.float64).round(4), "sec", round(time.time() - t0, 1), flush=True)
