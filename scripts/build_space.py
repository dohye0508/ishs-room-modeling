# 공간 하나를 만든다: blender -b --factory-startup --python build_space.py -- <EX-CAD> <out_spaces> <이름> [norender]
import importlib
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "spaces"))
import bpy  # noqa: E402
import kit as k  # noqa: E402

NAME = k.ARGS[2]
mod = importlib.import_module(NAME)
mod.build(k)
print("BUILD", NAME, k.COUNT, "seconds", round(k.time.time() - k.T0, 1), flush=True)

if k.textures is not None:
    k.textures.auto()
for m in bpy.data.materials:
    if m.name.endswith("_glass") and hasattr(m, "use_transparent_shadow"):
        m.use_transparent_shadow = True
scene = bpy.context.scene
world = scene.world or bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.85, 0.88, 0.92, 1)
bg.inputs[1].default_value = getattr(mod, "WORLD", 0.3)
scene.render.resolution_x, scene.render.resolution_y = 1280, 800
scene.view_settings.view_transform = "Standard"
out = k.OUT / NAME
out.mkdir(parents=True, exist_ok=True)
if k.CAMS:
    scene.camera = next(iter(k.CAMS.values()))
scene["hide_in_overview"] = ",".join(getattr(mod, "HIDE_IN_OVERVIEW", ("Ceiling",)))
bpy.ops.wm.save_as_mainfile(filepath=str(out / f"{NAME}.blend"))
print("SAVED", NAME, flush=True)
