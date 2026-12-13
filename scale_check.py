"""
Orthographic front-view height comparison: Rider 1 vs Kumo-Otoko on the
same ground line, both in idle pose, with measured height guides.
Blender headless, Cycles CPU:
    blender -b --factory-startup -noaudio --python scale_check.py
Writes scale_check.png. Heights are measured from the evaluated meshes
in idle pose and printed; guide lines are drawn at those heights.
"""
import bpy
import os
import subprocess
from mathutils import Vector, Matrix

OUT = os.path.dirname(os.path.abspath(__file__))
V = Vector

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
for block in (bpy.data.meshes, bpy.data.armatures, bpy.data.materials,
              bpy.data.cameras, bpy.data.lights, bpy.data.actions):
    for item in list(block):
        block.remove(item)
scene = bpy.context.scene


def import_fighter(path, x, action_hint):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(path))
    new = [o for o in bpy.data.objects if o not in before]
    roots = [o for o in new if o.parent is None]
    for o in new:
        if o.type == "ARMATURE":
            act = next((a for a in bpy.data.actions
                        if a.name.startswith("idle")
                        and action_hint in a.name), None)
            if act:
                if not o.animation_data:
                    o.animation_data_create()
                o.animation_data.action = act
    scene.frame_set(7)
    for r in roots:
        r.matrix_world = Matrix.Translation((x, 0, 0)) @ r.matrix_world
    bpy.context.view_layer.update()
    return new


def measure(objs, head_names, eye_hint):
    dg = bpy.context.evaluated_depsgraph_get()
    top = head_top = eye_top = -1e9
    bottom = 1e9
    for o in objs:
        if o.type != "MESH" or o.name.startswith("Icosphere"):
            continue
        eo = o.evaluated_get(dg)
        me = eo.to_mesh()
        for v in me.vertices:
            z = (eo.matrix_world @ v.co).z
            top = max(top, z)
            bottom = min(bottom, z)
            if o.name in head_names:
                head_top = max(head_top, z)
            if eye_hint in o.name and "Socket" not in o.name \
                    and "Rim" not in o.name:
                eye_top = max(eye_top, z)
        eo.to_mesh_clear()
    return bottom, top, head_top, eye_top


rider = import_fighter(os.path.join(OUT, "rider1.glb"), -1.05, "Rider")
kumo = import_fighter(os.path.join(OUT, "kumo.glb"), 1.15, "Kumo")
rb, rt, rh, re_ = measure(rider, ("Helmet", "HelmetRidge"), "Eye")
kb, kt, kh, ke = measure(kumo, ("Head", "CrownSpike1"), "Eye")
print(f"RIDER idle: feet={rb:.3f} helmet_top={rh:.3f} eye_top={re_:.3f} "
      f"antenna_top={rt:.3f}")
print(f"KUMO  idle: feet={kb:.3f} head_top={kh:.3f} eye_top={ke:.3f} "
      f"spider_arc={kt:.3f}")

# studio
world = bpy.data.worlds.new("Studio")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.16, 0.18, 0.22, 1)
bg.inputs[1].default_value = 0.8
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0))
ground = bpy.context.object
gmat = bpy.data.materials.new("GroundMat")
gmat.use_nodes = True
gmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"] \
    .default_value = (0.10, 0.11, 0.13, 1)
ground.data.materials.append(gmat)
ground.is_shadow_catcher = True


def area_light(name, loc, energy, size):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy, ld.shape, ld.size = energy, "DISK", size
    o = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (V((0, 0, 1.1)) - V(loc)).to_track_quat(
        "-Z", "Y").to_euler()


area_light("Key", (-2.6, -3.6, 4.2), 1100, 3.0)
area_light("Fill", (3.0, -2.8, 2.0), 420, 3.0)
area_light("Rim", (0.6, 3.6, 3.4), 800, 2.5)

cam_data = bpy.data.cameras.new("Camera")
cam_data.type = "ORTHO"
cam_data.ortho_scale = 4.8
cam = bpy.data.objects.new("Camera", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
CAM_Z = 1.30
cam.location = (0, -9, CAM_Z)
cam.rotation_euler = (V((0, 0, CAM_Z)) - cam.location).to_track_quat(
    "-Z", "Y").to_euler()

scene.render.engine = "CYCLES"
scene.cycles.samples = 28
scene.cycles.use_denoising = True
scene.cycles.device = "CPU"
scene.render.resolution_x = 1600
scene.render.resolution_y = 1000
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Base Contrast"
raw = os.path.join(OUT, "scale_check_raw.png")
scene.render.filepath = raw
bpy.ops.render.render(write_still=True)
print("RENDERED scale_check_raw.png")

# overlay: ground line + measured height guides (PIL via system python)
overlay = r'''
import sys
from PIL import Image, ImageDraw, ImageFont
raw, out = sys.argv[1], sys.argv[2]
rh, kh, rt, kt = [float(v) for v in sys.argv[3:7]]
im = Image.open(raw).convert("RGB")
W, H = im.size
ortho_w, cam_z = 4.8, 1.30
ortho_h = ortho_w * H / W
def y_of(z):
    return (cam_z + ortho_h / 2 - z) / ortho_h * H
d = ImageDraw.Draw(im)
try:
    font = ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 30)
    small = ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24)
except Exception:
    font = small = ImageFont.load_default()
d.line([(0, y_of(0)), (W, y_of(0))], fill=(255, 255, 255), width=3)
for z, col, label in [
        (rh, (80, 220, 255), f"Rider helmet {rh:.2f} m"),
        (kh, (255, 170, 60), f"Kumo head {kh:.2f} m"),
        (kt, (255, 90, 90), f"Kumo spider arc {kt:.2f} m")]:
    y = y_of(z)
    for x in range(0, W, 46):
        d.line([(x, y), (x + 26, y)], fill=col, width=3)
    d.text((18, y - 38), label, fill=col, font=small,
           stroke_width=2, stroke_fill=(0, 0, 0))
d.text((W // 2 - 330, 22), "SCALE CHECK — idle pose, same ground line",
       fill=(255, 255, 255), font=font, stroke_width=2,
       stroke_fill=(0, 0, 0))
im.save(out)
print("WROTE", out)
'''
subprocess.run(["python3", "-c", overlay, raw,
                os.path.join(OUT, "scale_check.png"),
                f"{rh:.3f}", f"{kh:.3f}", f"{rt:.3f}", f"{kt:.3f}"],
               check=True)
print("DONE scale_check")
