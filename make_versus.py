"""
Versus teaser render: Rider 1 (from ../kamen-rider-prototype/rider1.glb) vs
Kumo-Otoko (kumo.glb) in a rocky cave arena. Blender headless, Cycles CPU:
    blender -b --factory-startup -noaudio --python make_versus.py
Renders teaser_versus_raw.png, then applies the episode-card overlay
(versus_overlay.py) to produce teaser_versus.png.
"""
import bpy
import math
import os
import random
import subprocess
from mathutils import Vector, Matrix

OUT = os.path.dirname(os.path.abspath(__file__))
RIDER_GLB = os.path.join(OUT, "..", "kamen-rider-prototype", "rider1.glb")
KUMO_GLB = os.path.join(OUT, "kumo.glb")
V = Vector
rng = random.Random(1971)

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
for block in (bpy.data.meshes, bpy.data.armatures, bpy.data.materials,
              bpy.data.cameras, bpy.data.lights, bpy.data.actions):
    for item in list(block):
        block.remove(item)
scene = bpy.context.scene


def import_fighter(path, x, yaw_deg, action_name=None, frame=1):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(path))
    new = [o for o in bpy.data.objects if o not in before]
    roots = [o for o in new if o.parent is None]
    for o in new:  # freeze any imported animation unless asked to pose
        if o.animation_data:
            o.animation_data.action = None
    if action_name and action_name in bpy.data.actions:
        for o in new:
            if o.type == "ARMATURE":
                if not o.animation_data:
                    o.animation_data_create()
                o.animation_data.action = bpy.data.actions[action_name]
        scene.frame_set(frame)
    for r in roots:
        # rotate about world Z (glTF roots carry an X-90 rotation, so plain
        # euler edits do not yaw the fighter), then offset in X
        r.matrix_world = (Matrix.Translation((x, 0, 0)) @
                          Matrix.Rotation(math.radians(yaw_deg), 4, "Z") @
                          r.matrix_world)
    bpy.context.view_layer.update()
    return roots


# GLB fighters face +Z (three.js) => -Y in Blender. Yaw so they face off:
# Rider on the left facing +X (yaw -90), Kumo on the right facing -X (+90),
# each angled slightly toward camera.
import_fighter(RIDER_GLB, -1.28, 68)
import_fighter(KUMO_GLB, 1.38, -68, action_name="claw1", frame=5)

# ---------------------------------------------------------------- cave arena
def rock_mat(name, color, rough=0.95):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rough
    noise = m.node_tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 6.0
    noise.inputs["Detail"].default_value = 5.0
    bump = m.node_tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6
    bump.inputs["Distance"].default_value = 0.08
    m.node_tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    m.node_tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    ramp = m.node_tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*[c * 0.45 for c in color], 1)
    ramp.color_ramp.elements[1].color = (*[min(1, c * 1.7) for c in color], 1)
    m.node_tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    m.node_tree.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return m


ROCK = rock_mat("CaveRock", (0.055, 0.048, 0.042))
ROCK_DARK = rock_mat("CaveRockDark", (0.028, 0.026, 0.030))

# ground: subdivided plane with noise displacement, flattened in the ring
bpy.ops.mesh.primitive_plane_add(size=26, location=(0, 1.5, 0))
ground = bpy.context.object
ground.name = "ArenaGround"
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.subdivide(number_cuts=40)
bpy.ops.object.mode_set(mode="OBJECT")
for v in ground.data.vertices:
    d = math.hypot(v.co.x, v.co.y - 0.0)
    lift = max(0.0, d - 2.6) * 0.16
    v.co.z = lift + rng.uniform(0, 0.10) * min(1.0, max(0.0, d - 2.2))
ground.data.materials.append(ROCK)
for p in ground.data.polygons:
    p.use_smooth = False

# white ring boundary (PS1 arena)
bpy.ops.mesh.primitive_torus_add(location=(0, 0, 0.015), major_radius=2.65,
                                 minor_radius=0.022, major_segments=56,
                                 minor_segments=6)
ring = bpy.context.object
ring.scale = (1.0, 0.78, 0.4)
rm = bpy.data.materials.new("RingWhite")
rm.use_nodes = True
rb = rm.node_tree.nodes["Principled BSDF"]
rb.inputs["Base Color"].default_value = (0.75, 0.76, 0.78, 1)
rb.inputs["Emission Color"].default_value = (0.85, 0.87, 0.9, 1)
rb.inputs["Emission Strength"].default_value = 0.30
ring.data.materials.append(rm)


def rock(name, loc, scale, mat=ROCK, subdiv=2):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=subdiv, radius=1.0,
                                          location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    o.rotation_euler = (rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3))
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for v in o.data.vertices:
        n = v.co.normalized()
        v.co += n * rng.uniform(-0.16, 0.16)
    for p in o.data.polygons:
        p.use_smooth = False
    o.data.materials.append(mat)
    return o


# back wall of boulders + stalactites + side rocks
for i in range(14):
    x = -6.5 + i * 1.0 + rng.uniform(-0.3, 0.3)
    rock(f"WallRock{i}", (x, 4.6 + rng.uniform(0, 1.2), rng.uniform(0.4, 1.6)),
         (rng.uniform(0.9, 1.6), rng.uniform(0.8, 1.3), rng.uniform(1.2, 2.4)),
         ROCK_DARK)
for i in range(9):
    x = rng.uniform(-5.5, 5.5)
    bpy.ops.mesh.primitive_cone_add(vertices=7, radius1=rng.uniform(0.25, 0.55),
                                    radius2=0.02, depth=rng.uniform(1.2, 2.4),
                                    location=(x, rng.uniform(2.5, 4.5), 4.6))
    o = bpy.context.object
    o.rotation_euler.x = math.pi
    o.data.materials.append(ROCK_DARK)
for i, (x, y) in enumerate(((-3.6, 1.2), (3.7, 0.9), (-3.1, -0.8), (3.3, -1.1),
                            (-2.7, 2.6), (2.9, 2.8))):
    rock(f"SideRock{i}", (x, y, 0.25), (rng.uniform(0.5, 0.9),
         rng.uniform(0.5, 0.8), rng.uniform(0.6, 1.2)))
for i in range(26):  # rubble
    a = rng.uniform(0, 2 * math.pi)
    r = rng.uniform(2.7, 4.6)
    rock(f"Rubble{i}", (math.cos(a) * r, math.sin(a) * r * 0.8, 0.05),
         (rng.uniform(0.08, 0.26),) * 3, ROCK, subdiv=1)

# ---------------------------------------------------------------- lighting
world = bpy.data.worlds.new("Cave")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.004, 0.006, 0.010, 1)
bg.inputs[1].default_value = 1.0


def light(name, loc, energy, size, color, target=(0, 0, 1.1)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy, ld.shape, ld.size, ld.color = energy, "DISK", size, color
    o = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (V(target) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


light("KeyCool", (-3.2, -3.4, 4.2), 1400, 3.0, (0.75, 0.92, 1.0),
      target=(-0.8, 0, 1.2))          # teal-white on Rider
light("KeyWarm", (3.4, -2.8, 3.4), 1100, 3.0, (1.0, 0.72, 0.45),
      target=(0.9, 0, 1.1))           # amber on Kumo
light("RimRed", (0.4, 3.6, 3.0), 850, 2.5, (1.0, 0.16, 0.10))
light("TopSpot", (0, -0.6, 5.2), 700, 2.0, (0.9, 0.95, 1.0))
light("FillLow", (0, -4.2, 0.7), 180, 4.0, (0.55, 0.65, 0.85))

cam_data = bpy.data.cameras.new("Camera")
cam = bpy.data.objects.new("Camera", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
cam.location = (0, -7.5, 1.72)
cam_data.lens = 42
cam.rotation_euler = (V((0, 0.25, 1.05)) - cam.location).to_track_quat(
    "-Z", "Y").to_euler()

scene.render.engine = "CYCLES"
scene.cycles.samples = 36
scene.cycles.use_denoising = True
scene.cycles.device = "CPU"
scene.cycles.max_bounces = 4
scene.render.resolution_x = 1600
scene.render.resolution_y = 900
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - High Contrast"
scene.render.filepath = os.path.join(OUT, "teaser_versus_raw.png")
bpy.ops.render.render(write_still=True)
print("RENDERED teaser_versus_raw.png")
subprocess.run(["python3", os.path.join(OUT, "versus_overlay.py")], check=True)
print("DONE versus")
