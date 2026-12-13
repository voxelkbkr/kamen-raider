"""
Kumo-Otoko (Spider Man kaijin) — PS1-era segmented rig + animations.

Procedural build for Blender 4.2 LTS, headless:
    python3 gen_kumo_textures.py
    blender -b --factory-startup -noaudio --python build_kumo.py
    ... -- --quick       front/three-quarter only, lower res
    ... -- --skip-bake   reuse textures_kumo/*_ao_bake.png

Conventions match rider1.glb exactly: character faces -Y in Blender, so the
exported GLB (Y-up) faces +Z, feet at y=0. Rest pose IS the hunched ready
stance; animations are keyed from it. Core bone names match Rider 1
(hips/spine/chest/neck/head, shoulder/upper_arm/forearm/hand .L/.R,
thigh/shin/foot .L/.R); spider legs add spider1a/1b.L/.R and spider2a/2b.L/.R
(a = base segment, b = tip segment). Rigid single-bone weighting throughout.
Everything procedural — no ripped assets, no downloaded textures.
"""
import bpy
import math
import os
import subprocess
import sys
from mathutils import Vector, Matrix, Euler, Quaternion

OUT = os.path.dirname(os.path.abspath(__file__))
# Intended size: Kumo is a kaijin and must read BIGGER than Rider 1
# (Rider GLB: helmet top ~1.86, antenna tips 2.04). The proportions below
# are authored at ~1.88 head-top hunched / 2.06 spider-leg arc, which read
# shorter than Rider in game, so the whole character (rig + meshes) is
# uniformly scaled by CHAR_SCALE after building: head top ~2.12 hunched,
# spider arc ~2.33, ~2.2 m if he stood straight vs Rider ~1.85 m.
CHAR_SCALE = 1.13
TEX = os.path.join(OUT, "textures_kumo")
QUICK = "--quick" in sys.argv
SKIP_BAKE = "--skip-bake" in sys.argv
V = Vector

# ---------------------------------------------------------------- scene reset
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
for block in (bpy.data.meshes, bpy.data.armatures, bpy.data.materials,
              bpy.data.cameras, bpy.data.lights, bpy.data.actions):
    for item in list(block):
        block.remove(item)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.render.fps = 20  # PS1-ish; makes every clip duration a whole frame count

# ---------------------------------------------------------------- joints
# Hunched ready stance, facing -Y. Character's left is -X.
J = {
    "pelvis":     V((0.00,  0.06, 0.92)),
    "waist":      V((0.00,  0.02, 1.08)),
    "chest_low":  V((0.00, -0.06, 1.28)),
    "neck_base":  V((0.00, -0.16, 1.46)),
    "head_base":  V((0.00, -0.22, 1.52)),
    "head_top":   V((0.00, -0.27, 1.80)),
    "shoulder.L": V((-0.30, -0.14, 1.42)),
    "elbow.L":    V((-0.56, -0.06, 1.08)),
    "wrist.L":    V((-0.50, -0.34, 0.86)),
    "handtip.L":  V((-0.48, -0.54, 0.76)),
    "shoulder.R": V(( 0.30, -0.12, 1.42)),
    "elbow.R":    V(( 0.58, -0.02, 1.10)),
    "wrist.R":    V(( 0.52, -0.30, 0.90)),
    "handtip.R":  V(( 0.50, -0.50, 0.80)),
    "hip.L":   V((-0.17,  0.05, 0.92)),
    "knee.L":  V((-0.38, -0.14, 0.52)),
    "ankle.L": V((-0.42, -0.10, 0.14)),
    "toe.L":   V((-0.44, -0.40, 0.05)),
    "hip.R":   V(( 0.17,  0.07, 0.92)),
    "knee.R":  V(( 0.40, -0.06, 0.54)),
    "ankle.R": V(( 0.46,  0.10, 0.14)),
    "toe.R":   V(( 0.54, -0.16, 0.05)),
    # spider legs: 1 = upper pair, 2 = lower pair; base / knee / tip
    "spider1_base.L": V((-0.16, 0.10, 1.40)),
    "spider1_knee.L": V((-0.74, 0.34, 1.96)),
    "spider1_tip.L":  V((-1.04, 0.08, 1.16)),
    "spider1_base.R": V(( 0.16, 0.10, 1.40)),
    "spider1_knee.R": V(( 0.74, 0.34, 1.96)),
    "spider1_tip.R":  V(( 1.04, 0.08, 1.16)),
    "spider2_base.L": V((-0.19, 0.13, 1.16)),
    "spider2_knee.L": V((-0.82, 0.40, 1.44)),
    "spider2_tip.L":  V((-1.12, 0.20, 0.46)),
    "spider2_base.R": V(( 0.19, 0.13, 1.16)),
    "spider2_knee.R": V(( 0.82, 0.40, 1.44)),
    "spider2_tip.R":  V(( 1.12, 0.20, 0.46)),
}

# ---------------------------------------------------------------- armature
arm_data = bpy.data.armatures.new("KumoRig")
armature = bpy.data.objects.new("KumoOtoko", arm_data)
scene.collection.objects.link(armature)
bpy.context.view_layer.objects.active = armature
bpy.ops.object.mode_set(mode="EDIT")

BONES = [  # name, head joint, tail joint, parent — core names match Rider 1
    ("hips",        "pelvis", "waist", None),
    ("spine",       "waist", "chest_low", "hips"),
    ("chest",       "chest_low", "neck_base", "spine"),
    ("neck",        "neck_base", "head_base", "chest"),
    ("head",        "head_base", "head_top", "neck"),
    ("shoulder.L",  "neck_base", "shoulder.L", "chest"),
    ("upper_arm.L", "shoulder.L", "elbow.L", "shoulder.L"),
    ("forearm.L",   "elbow.L", "wrist.L", "upper_arm.L"),
    ("hand.L",      "wrist.L", "handtip.L", "forearm.L"),
    ("shoulder.R",  "neck_base", "shoulder.R", "chest"),
    ("upper_arm.R", "shoulder.R", "elbow.R", "shoulder.R"),
    ("forearm.R",   "elbow.R", "wrist.R", "upper_arm.R"),
    ("hand.R",      "wrist.R", "handtip.R", "forearm.R"),
    ("thigh.L",     "hip.L", "knee.L", "hips"),
    ("shin.L",      "knee.L", "ankle.L", "thigh.L"),
    ("foot.L",      "ankle.L", "toe.L", "shin.L"),
    ("thigh.R",     "hip.R", "knee.R", "hips"),
    ("shin.R",      "knee.R", "ankle.R", "thigh.R"),
    ("foot.R",      "ankle.R", "toe.R", "shin.R"),
    ("spider1a.L", "spider1_base.L", "spider1_knee.L", "chest"),
    ("spider1b.L", "spider1_knee.L", "spider1_tip.L", "spider1a.L"),
    ("spider1a.R", "spider1_base.R", "spider1_knee.R", "chest"),
    ("spider1b.R", "spider1_knee.R", "spider1_tip.R", "spider1a.R"),
    ("spider2a.L", "spider2_base.L", "spider2_knee.L", "spine"),
    ("spider2b.L", "spider2_knee.L", "spider2_tip.L", "spider2a.L"),
    ("spider2a.R", "spider2_base.R", "spider2_knee.R", "spine"),
    ("spider2b.R", "spider2_knee.R", "spider2_tip.R", "spider2a.R"),
]
for name, head, tail, parent in BONES:
    b = arm_data.edit_bones.new(name)
    b.head, b.tail = J[head], J[tail]
    if parent:
        b.parent = arm_data.edit_bones[parent]
    b.use_connect = False
bpy.ops.object.mode_set(mode="OBJECT")
BONE_NAMES = [b[0] for b in BONES]

# ---------------------------------------------------------------- materials
# texset -> (metallic, emission strength)
MAT_PROPS = {
    "fur_torso": (0.0, 0.0), "fur_limb": (0.0, 0.0), "head": (0.0, 0.0),
    "spider": (0.05, 0.0), "cloth": (0.0, 0.0), "belt": (0.35, 0.0),
    "claw": (0.05, 0.0), "eye": (0.0, 0.55), "dark": (0.0, 0.0),
}


def load_image(filename, non_color=False):
    img = bpy.data.images.load(os.path.join(TEX, filename), check_existing=True)
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    return img


MATS = {}
for texset, (metallic, emission) in MAT_PROPS.items():
    m = bpy.data.materials.new(f"Kumo_{texset}")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Metallic"].default_value = metallic

    def tex_node(filename, non_color=False, y=300, nt=nt):
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = load_image(filename, non_color)
        node.location = (-600, y)
        return node

    base = tex_node(f"{texset}_base.jpg", y=420)
    nt.links.new(base.outputs["Color"], bsdf.inputs["Base Color"])
    rough = tex_node(f"{texset}_rough.jpg", non_color=True, y=140)
    nt.links.new(rough.outputs["Color"], bsdf.inputs["Roughness"])
    nrm_tex = tex_node(f"{texset}_normal.jpg", non_color=True, y=-140)
    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.location = (-320, -140)
    nrm.inputs["Strength"].default_value = 0.9
    nt.links.new(nrm_tex.outputs["Color"], nrm.inputs["Color"])
    nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])
    if emission:
        nt.links.new(base.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission
    MATS[texset] = m

# ---------------------------------------------------------------- part helpers
PARTS = []


def register(obj, bone, texset, uv_spec, smooth=True):
    """Rigid PS1-style skinning: every vertex fully weighted to one bone."""
    obj.data.materials.append(MATS[texset])
    for poly in obj.data.polygons:
        poly.use_smooth = smooth
    vg = obj.vertex_groups.new(name=bone)
    vg.add(range(len(obj.data.vertices)), 1.0, "REPLACE")
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = armature
    obj.parent = armature
    obj["uv_spec"] = repr(uv_spec)
    PARTS.append(obj)
    return obj


def add_mesh(name, verts, faces, bone, texset, uv_spec, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    obj = bpy.data.objects.new(name, me)
    scene.collection.objects.link(obj)
    return register(obj, bone, texset, uv_spec, smooth)


def basis(axis):
    a = axis.normalized()
    ref = V((1, 0, 0)) if abs(a.x) < 0.9 else V((0, 1, 0))
    u = (ref - a * ref.dot(a)).normalized()
    return a, u, a.cross(u)


def sweep(name, points, radii, bone, texset, radial=11, ellipse=(1.0, 1.0),
          smooth=True, uv_axis=None):
    """Tapered/bulged tube through points — muscle-shaped segments, claws."""
    pts = [V(p) for p in points]
    verts, faces, rings = [], [], []
    for i, (p, r) in enumerate(zip(pts, radii)):
        if i == 0:
            axis = pts[1] - pts[0]
        elif i == len(pts) - 1:
            axis = pts[-1] - pts[-2]
        else:
            axis = pts[i + 1] - pts[i - 1]
        _, u, v = basis(axis)
        ring = []
        for k in range(radial):
            t = 2 * math.pi * k / radial
            off = u * (math.cos(t) * r * ellipse[0]) + \
                v * (math.sin(t) * r * ellipse[1])
            ring.append(len(verts))
            verts.append(p + off)
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(radial):
            a, b = rings[i][k], rings[i][(k + 1) % radial]
            c, d = rings[i + 1][(k + 1) % radial], rings[i + 1][k]
            faces.append((a, b, c, d))
    c = len(verts); verts.append(pts[0])
    for k in range(radial):
        faces.append((c, rings[0][(k + 1) % radial], rings[0][k]))
    c = len(verts); verts.append(pts[-1])
    for k in range(radial):
        faces.append((c, rings[-1][k], rings[-1][(k + 1) % radial]))
    uv = uv_axis or ("axis", tuple(pts[0]), tuple(pts[-1]))
    return add_mesh(name, verts, faces, bone, texset, uv, smooth)


def limb(name, p1, p2, profile, bone, texset, radial=11, ellipse=(1.0, 1.0),
         uv_axis=None):
    p1, p2 = V(p1), V(p2)
    pts = [p1.lerp(p2, t) for t, _ in profile]
    return sweep(name, pts, [r for _, r in profile], bone, texset,
                 radial=radial, ellipse=ellipse, uv_axis=uv_axis)


def ellipsoid(name, center, radii, bone, texset, seg=12, rings=8,
              rotation=(0, 0, 0), smooth=True, uv=None):
    c = V(center)
    rot = Euler(rotation).to_matrix()
    verts, faces = [], []
    for i in range(rings + 1):
        phi = math.pi * i / rings
        for k in range(seg):
            theta = 2 * math.pi * k / seg
            p = V((math.sin(phi) * math.cos(theta) * radii[0],
                   math.sin(phi) * math.sin(theta) * radii[1],
                   math.cos(phi) * radii[2]))
            verts.append(c + rot @ p)
    for i in range(rings):
        for k in range(seg):
            a, b = i * seg + k, i * seg + (k + 1) % seg
            faces.append((a, b, b + seg, a + seg))
    uv = uv or ("sph", tuple(c), radii[2])
    return add_mesh(name, verts, faces, bone, texset, uv, smooth)


def prim(obj, bone, texset, uv_spec, smooth=True):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.select_set(False)
    return register(obj, bone, texset, uv_spec, smooth)


def box(name, center, size, bone, texset, rotation=(0, 0, 0), bevel=0.0,
        uv=None):
    bpy.ops.mesh.primitive_cube_add(location=center)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    obj.rotation_euler = rotation
    if bevel:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 1
    return prim(obj, bone, texset, uv or ("planar",), smooth=bool(bevel))


def torus(name, center, major, minor, bone, texset, rotation=(0, 0, 0),
          scale=(1, 1, 1), uv=None):
    bpy.ops.mesh.primitive_torus_add(location=center, major_radius=major,
                                     minor_radius=minor, major_segments=16,
                                     minor_segments=6)
    obj = bpy.context.object
    obj.name = name
    obj.rotation_euler = rotation
    obj.scale = scale
    return prim(obj, bone, texset,
                uv or ("cyl_z", center[0], center[1],
                       center[2] - minor, center[2] + minor), smooth=True)


def cone_spike(name, base, tip, radius, bone, texset, radial=7):
    base, tip = V(base), V(tip)
    mid = base.lerp(tip, 0.55)
    return sweep(name, [base, mid, tip], [radius, radius * 0.55, 0.0015],
                 bone, texset, radial=radial)

# ---------------------------------------------------------------- torso
# Bulkier and hunched vs Rider: wide chest, back hump, thick neck, low head.
ellipsoid("Pelvis", (0, 0.055, 0.93), (0.215, 0.155, 0.165), "hips",
          "fur_torso", seg=12, rings=8,
          uv=("cyl_z", 0, 0.03, 0.78, 1.10))
limb("Abdomen", (0, 0.04, 0.98), (0, -0.06, 1.32),
     [(0, 0.190), (0.35, 0.175), (0.75, 0.200), (1, 0.220)],
     "spine", "fur_torso", radial=14, ellipse=(1.25, 0.85),
     uv_axis=("cyl_z", 0, 0.0, 0.95, 1.35))
limb("Chest", (0, -0.04, 1.24), (0, -0.16, 1.50),
     [(0, 0.225), (0.4, 0.260), (0.75, 0.240), (1, 0.155)],
     "chest", "fur_torso", radial=14, ellipse=(1.35, 0.85),
     uv_axis=("cyl_z", 0, -0.05, 1.20, 1.55))
ellipsoid("BackHump", (0, 0.10, 1.38), (0.245, 0.165, 0.245), "chest",
          "fur_torso", seg=12, rings=8, uv=("cyl_z", 0, 0.05, 1.15, 1.60))
for s, sx in (("L", -1), ("R", 1)):  # trapezius masses into the shoulders
    ellipsoid(f"Trap.{s}", (sx * 0.20, -0.06, 1.46), (0.150, 0.120, 0.110),
              "chest", "fur_torso", seg=10, rings=7)

# torn cloth vest: open front panels, back panel, hanging skirt flaps
for s, sx in (("L", -1), ("R", 1)):
    box(f"VestPanel.{s}", (sx * 0.175, -0.238, 1.34), (0.165, 0.030, 0.290),
        "chest", "cloth", rotation=(-0.14, sx * 0.38, sx * -0.12), bevel=0.010)
    box(f"VestSkirt.{s}", (sx * 0.225, -0.06, 0.99), (0.130, 0.028, 0.210),
        "hips", "cloth", rotation=(0.10, sx * 0.35, sx * 0.10), bevel=0.010)
box("VestBack", (0, 0.235, 1.30), (0.400, 0.035, 0.380), "chest", "cloth",
    rotation=(0.22, 0, 0), bevel=0.012)
box("VestSkirtBack", (0, 0.20, 0.98), (0.340, 0.030, 0.260), "hips", "cloth",
    rotation=(-0.14, 0, 0), bevel=0.010)

# back fur spikes (bristle ridge)
for i, (z, ln) in enumerate(((1.58, 0.16), (1.46, 0.20), (1.33, 0.21),
                             (1.20, 0.18), (1.08, 0.14))):
    cone_spike(f"BackSpike{i}", (0, 0.20, z), (0, 0.20 + ln, z + 0.07),
               0.038, "chest" if z > 1.25 else "spine", "dark", radial=5)

# ---------------------------------------------------------------- belt
torus("Belt", (0, 0.03, 1.065), 0.205, 0.052, "hips", "belt",
      scale=(1.16, 0.90, 0.92))
# buckle: planar UV cropped to the painted winged emblem at texture centre
box("BeltBuckle", (0, -0.205, 1.065), (0.210, 0.050, 0.150), "hips", "belt",
    bevel=0.014, uv=("planar_crop", 0.375, 0.625, 0.03, 0.97))
for s, sx in (("L", -1), ("R", 1)):
    box(f"BeltPouch.{s}", (sx * 0.225, 0.03, 1.05), (0.045, 0.090, 0.110),
        "hips", "dark", bevel=0.012)

# ---------------------------------------------------------------- head
limb("Neck", (0, -0.14, 1.42), (0, -0.22, 1.58),
     [(0, 0.105), (1, 0.092)], "neck", "fur_limb", radial=11)
ellipsoid("Head", (0, -0.26, 1.65), (0.166, 0.170, 0.180), "head", "head",
          seg=14, rings=10, uv=("cyl_z", 0, -0.26, 1.47, 1.83))
ellipsoid("Brow", (0, -0.375, 1.725), (0.152, 0.072, 0.062), "head", "head",
          seg=10, rings=7, uv=("cyl_z", 0, -0.26, 1.55, 1.82))
ellipsoid("Jaw", (0, -0.335, 1.505), (0.112, 0.105, 0.082), "head", "head",
          seg=10, rings=7, uv=("cyl_z", 0, -0.26, 1.42, 1.62))
ellipsoid("Muzzle", (0, -0.415, 1.575), (0.088, 0.062, 0.066), "head", "head",
          seg=10, rings=7, uv=("cyl_z", 0, -0.30, 1.48, 1.66))

# eye cluster: 2 main + 2 secondary + 2 crown + 2 side = 8 glossy eyes
EYES = [  # x, y, z, radius
    (0.078, -0.410, 1.685, 0.050), (0.138, -0.338, 1.745, 0.033),
    (0.046, -0.385, 1.788, 0.027), (0.158, -0.258, 1.625, 0.023),
]
for s, sx in (("L", -1), ("R", 1)):
    for i, (x, y, z, r) in enumerate(EYES):
        ellipsoid(f"EyeSocket.{s}{i}", (sx * x, y + 0.012, z),
                  (r * 1.22, r * 0.95, r * 1.22), "head", "dark",
                  seg=8, rings=5, smooth=False)
        ellipsoid(f"Eye.{s}{i}", (sx * x, y, z), (r, r * 0.82, r),
                  "head", "eye", seg=8, rings=6, smooth=False,
                  uv=("planar",))

# mandibles (curved, claw-textured) + fangs + teeth
for s, sx in (("L", -1), ("R", 1)):
    sweep(f"Mandible.{s}",
          [(sx * 0.095, -0.375, 1.535), (sx * 0.160, -0.470, 1.460),
           (sx * 0.145, -0.550, 1.445), (sx * 0.085, -0.580, 1.495)],
          [0.030, 0.024, 0.016, 0.004], "head", "claw", radial=7)
    cone_spike(f"FangUpper.{s}", (sx * 0.052, -0.450, 1.560),
               (sx * 0.058, -0.468, 1.445), 0.021, "head", "claw")
    cone_spike(f"FangLower.{s}", (sx * 0.036, -0.440, 1.475),
               (sx * 0.038, -0.455, 1.565), 0.015, "head", "claw")
    cone_spike(f"CheekSpike.{s}", (sx * 0.145, -0.300, 1.580),
               (sx * 0.225, -0.330, 1.620), 0.020, "head", "dark", radial=5)
for i, x in enumerate((-0.045, -0.015, 0.015, 0.045)):
    cone_spike(f"Tooth{i}", (x, -0.462, 1.545), (x, -0.470, 1.485),
               0.010, "head", "claw", radial=5)
# crown bristles swept back
for i, (x, z, ln) in enumerate(((-0.07, 1.80, 0.15), (0.0, 1.83, 0.18),
                                (0.07, 1.80, 0.15))):
    cone_spike(f"CrownSpike{i}", (x, -0.20, z), (x * 1.5, -0.20 + ln, z + 0.05),
               0.026, "head", "dark", radial=5)

# ---------------------------------------------------------------- arms
for s in ("L", "R"):
    sx = -1 if s == "L" else 1
    sh, el, wr = J[f"shoulder.{s}"], J[f"elbow.{s}"], J[f"wrist.{s}"]
    ellipsoid(f"ShoulderMass.{s}", sh + V((sx * 0.02, 0, 0.02)),
              (0.132, 0.125, 0.132), f"upper_arm.{s}", "fur_limb",
              seg=11, rings=8)
    limb(f"UpperArm.{s}", sh, el,
         [(0, 0.098), (0.32, 0.112), (0.68, 0.092), (1, 0.070)],
         f"upper_arm.{s}", "fur_limb", radial=11)
    ellipsoid(f"Elbow.{s}", el, (0.078, 0.078, 0.078), f"forearm.{s}",
              "fur_limb", seg=10, rings=7)
    cone_spike(f"ElbowSpike.{s}", el + V((sx * 0.04, 0.05, 0)),
               el + V((sx * 0.08, 0.13, 0.04)), 0.024, f"forearm.{s}",
               "dark", radial=5)
    limb(f"Forearm.{s}", el, wr,
         [(0, 0.082), (0.35, 0.112), (0.75, 0.096), (1, 0.068)],
         f"forearm.{s}", "fur_limb", radial=11)
    # palm + 4 curved claws + thumb claw
    palm = wr.lerp(J[f"handtip.{s}"], 0.45)
    ellipsoid(f"Palm.{s}", palm, (0.092, 0.106, 0.084), f"hand.{s}",
              "fur_limb", seg=10, rings=7,
              uv=("axis", tuple(wr), tuple(J[f"handtip.{s}"])))
    for i in range(4):
        off = (i - 1.5) * 0.042
        base = palm + V((off, -0.075, -0.010 + abs(i - 1.5) * -0.012))
        mid = base + V((off * 0.55, -0.105, -0.045))
        tip = mid + V((off * 0.35, -0.075, -0.085))
        sweep(f"Claw.{s}{i}", [base, mid, tip], [0.021, 0.015, 0.002],
              f"hand.{s}", "claw", radial=6)
    tbase = palm + V((-sx * 0.070, -0.045, -0.030))
    sweep(f"ThumbClaw.{s}",
          [tbase, tbase + V((-sx * 0.055, -0.075, -0.040)),
           tbase + V((-sx * 0.075, -0.115, -0.105))],
          [0.020, 0.014, 0.002], f"hand.{s}", "claw", radial=6)

# ---------------------------------------------------------------- legs
for s in ("L", "R"):
    sx = -1 if s == "L" else 1
    hip, knee, ank, toe = (J[f"hip.{s}"], J[f"knee.{s}"], J[f"ankle.{s}"],
                           J[f"toe.{s}"])
    limb(f"Thigh.{s}", hip, knee,
         [(0, 0.132), (0.32, 0.148), (0.72, 0.112), (1, 0.084)],
         f"thigh.{s}", "fur_limb", radial=11, ellipse=(0.95, 1.05))
    ellipsoid(f"Knee.{s}", knee + V((0, -0.025, 0)), (0.088, 0.082, 0.088),
              f"shin.{s}", "fur_limb", seg=10, rings=7)
    cone_spike(f"KneeSpike.{s}", knee + V((0, -0.07, 0.01)),
               knee + V((0, -0.17, 0.05)), 0.024, f"shin.{s}", "dark",
               radial=6)
    limb(f"Shin.{s}", knee, ank + V((0, -0.02, -0.07)),
         [(0, 0.086), (0.28, 0.104), (0.68, 0.078), (1, 0.060)],
         f"shin.{s}", "fur_limb", radial=11)
    # broad foot + 3 toe claws (feet flat: sole at z=0)
    foot_c = ank.lerp(toe, 0.55)
    box(f"Foot.{s}", (foot_c.x, foot_c.y - 0.01, 0.058), (0.172, 0.325, 0.116),
        f"foot.{s}", "fur_limb", rotation=(0, 0, sx * -0.10), bevel=0.035)
    for i in range(3):
        off = (i - 1) * 0.052
        base = V((toe.x + off, toe.y - 0.03, 0.045))
        sweep(f"ToeClaw.{s}{i}",
              [base, base + V((off * 0.4, -0.085, -0.018)),
               base + V((off * 0.6, -0.150, -0.038))],
              [0.023, 0.016, 0.002], f"foot.{s}", "claw", radial=6)

# ---------------------------------------------------------------- spider legs
for n in (1, 2):
    for s in ("L", "R"):
        sx = -1 if s == "L" else 1
        base = J[f"spider{n}_base.{s}"]
        knee = J[f"spider{n}_knee.{s}"]
        tip = J[f"spider{n}_tip.{s}"]
        parent_bone = "chest" if n == 1 else "spine"
        ellipsoid(f"Spider{n}Socket.{s}", base, (0.085, 0.075, 0.085),
                  parent_bone, "dark", seg=10, rings=7)
        limb(f"Spider{n}Upper.{s}", base, knee,
             [(0, 0.052), (0.45, 0.043), (1, 0.036)],
             f"spider{n}a.{s}", "spider", radial=9)
        ellipsoid(f"Spider{n}Knee.{s}", knee, (0.058, 0.058, 0.058),
                  f"spider{n}b.{s}", "spider", seg=10, rings=7)
        mid = knee.lerp(tip, 0.55) + V((sx * 0.05, 0.03, 0.02))
        sweep(f"Spider{n}Lower.{s}", [knee, mid, tip],
              [0.038, 0.025, 0.005], f"spider{n}b.{s}", "spider", radial=9)
        # bristle spikes along the upper segment
        for i, t in enumerate((0.3, 0.55, 0.8)):
            p = base.lerp(knee, t)
            cone_spike(f"Spider{n}Bristle.{s}{i}", p + V((0, 0.03, 0.02)),
                       p + V((sx * 0.03, 0.11, 0.10)), 0.014,
                       f"spider{n}a.{s}", "dark", radial=5)

# ---------------------------------------------------------------- analytic UVs
def uv_fn(obj):
    spec = eval(obj["uv_spec"])  # own data, written above
    kind = spec[0]
    if kind == "cyl_z":
        _, cx, cy, z0, z1 = spec
        def fn(p):
            u = 0.5 + math.atan2(p.x - cx, -(p.y - cy)) / (2 * math.pi)
            return (u, (p.z - z0) / max(1e-6, z1 - z0))
        return fn
    if kind == "axis":
        p1, p2 = V(spec[1]), V(spec[2])
        axis = (p2 - p1)
        length = axis.length
        a = axis.normalized()
        ref = V((0, -1, 0))
        u_ref = ref - a * ref.dot(a)
        if u_ref.length < 0.05:
            u_ref = V((1, 0, 0)) - a * a.x
        u_ref.normalize()
        v_ref = a.cross(u_ref)
        def fn(p):
            d = p - p1
            ang = math.atan2(d.dot(v_ref), d.dot(u_ref))
            return (0.5 + ang / (2 * math.pi), d.dot(a) / length)
        return fn
    if kind == "sph":
        c, rz = V(spec[1]), spec[2]
        def fn(p):
            u = 0.5 + math.atan2(p.x - c.x, -(p.y - c.y)) / (2 * math.pi)
            return (u, 0.5 + (p.z - c.z) / (2 * rz))
        return fn
    # planar (x,z) over bbox, optionally cropped to a texture sub-rect
    vs = [v.co for v in obj.data.vertices]
    xs = [v.x for v in vs]; zs = [v.z for v in vs]
    x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
    if kind == "planar_crop":
        _, cu0, cu1, cv0, cv1 = spec
    else:
        cu0, cu1, cv0, cv1 = 0.0, 1.0, 0.0, 1.0
    def fn(p):
        u = (p.x - x0) / max(1e-6, x1 - x0)
        v = (p.z - z0) / max(1e-6, z1 - z0)
        return (cu0 + u * (cu1 - cu0), cv0 + v * (cv1 - cv0))
    return fn


for obj in PARTS:
    me = obj.data
    if me.uv_layers:
        me.uv_layers.remove(me.uv_layers.active)
    layer = me.uv_layers.new(name="UVMap")
    fn = uv_fn(obj)
    for loop in me.loops:
        layer.data[loop.index].uv = fn(me.vertices[loop.vertex_index].co)
    # weld the cylindrical seam: push wrapped u values across the 0/1 edge
    for poly in me.polygons:
        us = [layer.data[li].uv.x for li in poly.loop_indices]
        if max(us) - min(us) > 0.5:
            for li in poly.loop_indices:
                uv = layer.data[li].uv
                if uv.x < 0.5:
                    uv.x += 1.0

# smooth-by-angle on organic parts, flat on eyes/plates
FLAT = ("Eye.", "EyeSocket", "Vest", "BeltBuckle", "BeltPouch", "Foot.")
for obj in PARTS:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if obj.name.startswith(FLAT):
        bpy.ops.object.shade_flat()
    else:
        try:
            bpy.ops.object.shade_smooth_by_angle(angle=math.radians(42))
        except Exception:
            bpy.ops.object.shade_smooth()

# ---------------------------------------------------------------- scale up
# Apply CHAR_SCALE to rig + meshes (unparent first so the parent scale does
# not double-transform the parts), then re-parent. Uniform scale preserves
# proportions/UVs/rigid weighting; animations are keyed afterwards and
# hips_loc offsets are scaled in the keying loop.
for obj in PARTS:
    obj.parent = None
for obj in [armature] + PARTS:
    obj.scale = (CHAR_SCALE, CHAR_SCALE, CHAR_SCALE)
bpy.ops.object.select_all(action="DESELECT")
armature.select_set(True)
for obj in PARTS:
    obj.select_set(True)
bpy.context.view_layer.objects.active = armature
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
for obj in PARTS:
    obj.parent = armature
bpy.context.view_layer.update()
print(f"SCALED character x{CHAR_SCALE}")

# ---------------------------------------------------------------- AO baking
scene.render.engine = "CYCLES"
scene.cycles.samples = 24
scene.cycles.device = "CPU"
scene.cycles.use_denoising = False
BY_NAME = {o.name: o for o in PARTS}
BAKE_SETS = {
    "fur_torso": (["Pelvis", "Abdomen", "Chest", "BackHump"], 1024),
    "head": (["Head", "Brow", "Jaw", "Muzzle"], 1024),
}
bake_images = {}
for texset, (names, size) in BAKE_SETS.items():
    img = bpy.data.images.new(f"AO_{texset}", size, size, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    img.pixels = [1.0, 1.0, 1.0, 1.0] * (size * size)
    bake_images[texset] = img
    mat = MATS[texset]
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.name = "BakeTarget"
    node.image = img
    mat.node_tree.nodes.active = node
    if not SKIP_BAKE:
        for name in names:
            obj = BY_NAME[name]
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.bake(type="AO", margin=12, use_clear=False)
            print("AO baked", name)
        img.filepath_raw = os.path.join(TEX, f"{texset}_ao_bake.png")
        img.file_format = "PNG"
        img.save()
    mat.node_tree.nodes.remove(node)

# composite AO into base maps with system python (PIL lives there)
composite = (
    "import os,sys\n"
    "from PIL import Image\n"
    "import numpy as np\n"
    "tex=sys.argv[1]\n"
    "for s in ('fur_torso','head'):\n"
    "    ao_p=os.path.join(tex,s+'_ao_bake.png')\n"
    "    if not os.path.exists(ao_p): continue\n"
    "    base_p=os.path.join(tex,s+'_base.jpg')\n"
    "    orig=os.path.join(tex,s+'_base_orig.jpg')\n"
    "    if not os.path.exists(orig):\n"
    "        Image.open(base_p).save(orig,quality=92)\n"
    "    base=np.asarray(Image.open(orig).convert('RGB'),np.float32)\n"
    "    ao=np.asarray(Image.open(ao_p).convert('L').resize(\n"
    "        (base.shape[1],base.shape[0])),np.float32)/255.0\n"
    "    ao=np.flipud(ao)  # blender image rows are bottom-up\n"
    "    out=base*(0.50+0.50*ao)[...,None]\n"
    "    Image.fromarray(np.clip(out,0,255).astype('uint8')).save(base_p,quality=86)\n"
    "    print('AO composited',s)\n"
)
subprocess.run(["python3", "-c", composite, TEX], check=True)
for img in bpy.data.images:
    if img.filepath and "_base" in img.filepath:
        img.reload()
for img in bake_images.values():
    bpy.data.images.remove(img)

# ---------------------------------------------------------------- animations
# Pose spec: bone -> [(world axis, degrees), ...]; axes in armature space:
# X = pitch (+ = bow forward / head down), Y = roll, Z = yaw.
# Limb swings: negative X raises a downward limb forward.
# Optional "hips_loc": world-space offset for the hips bone only.
REST_ROT = {}
for b in arm_data.bones:
    REST_ROT[b.name] = b.matrix_local.to_quaternion()


def world_to_local(bone, axis_degrees):
    q_world = Quaternion()
    for axis, deg in axis_degrees:
        q_world = Quaternion(V(axis), math.radians(deg)) @ q_world
    qr = REST_ROT[bone]
    return qr.inverted() @ q_world @ qr


def spider(sway=0.0, flare=0.0, raise_=0.0, curl=0.0):
    """Spider-leg pose fragment. sway alternates sides; flare spreads tips."""
    p = {}
    for n in (1, 2):
        for s, sx in (("L", -1), ("R", 1)):
            ph = sway * sx * (1 if n == 1 else -1)
            p[f"spider{n}a.{s}"] = [((0, 1, 0), sx * (flare + raise_)),
                                    ((1, 0, 0), ph)]
            p[f"spider{n}b.{s}"] = [((0, 1, 0), sx * (curl - flare * 0.6)),
                                    ((1, 0, 0), -ph * 0.7)]
    return p


def merge(*dicts):
    out = {}
    for d in dicts:
        for k, v in d.items():
            if k == "hips_loc":
                out[k] = v
            else:
                out[k] = out.get(k, []) + list(v)
    return out


def arm(s, upper, fore, hand=None):
    p = {f"upper_arm.{s}": upper, f"forearm.{s}": fore}
    if hand:
        p[f"hand.{s}"] = hand
    return p


X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)

IDLE_A = merge(
    {"chest": [(X, 3)], "head": [(X, -2)],
     "hips_loc": (0, 0, 0.0)},
    arm("L", [(X, 4)], [(X, -6)]), arm("R", [(X, -3)], [(X, -4)]),
    spider(sway=5))
IDLE_B = merge(
    {"chest": [(X, 7)], "spine": [(X, 3)], "head": [(X, 2)],
     "hips_loc": (0, 0, -0.022)},
    arm("L", [(X, -4)], [(X, -10)]), arm("R", [(X, 5)], [(X, -8)]),
    spider(sway=-5, flare=3))

WALK_A = merge(  # left leg forward
    {"hips": [(Z, 8), (Y, 4)], "chest": [(Z, -10), (X, 5)],
     "hips_loc": (0, 0, -0.03),
     "thigh.L": [(X, -30)], "shin.L": [(X, 14)], "foot.L": [(X, 10)],
     "thigh.R": [(X, 24)], "shin.R": [(X, 30)], "foot.R": [(X, -18)]},
    arm("L", [(X, 20)], [(X, -14)]), arm("R", [(X, -24)], [(X, -20)]),
    spider(sway=7, flare=2))
WALK_MID = merge(
    {"chest": [(X, 6)], "hips_loc": (0, 0, 0.005),
     "thigh.L": [(X, -4)], "shin.L": [(X, 26)],
     "thigh.R": [(X, -2)], "shin.R": [(X, 8)]},
    arm("L", [(X, -2)], [(X, -16)]), arm("R", [(X, -2)], [(X, -16)]),
    spider(sway=0, flare=4))
WALK_B = merge(  # right leg forward (mirror of A)
    {"hips": [(Z, -8), (Y, -4)], "chest": [(Z, 10), (X, 5)],
     "hips_loc": (0, 0, -0.03),
     "thigh.R": [(X, -30)], "shin.R": [(X, 14)], "foot.R": [(X, 10)],
     "thigh.L": [(X, 24)], "shin.L": [(X, 30)], "foot.L": [(X, -18)]},
    arm("R", [(X, 20)], [(X, -14)]), arm("L", [(X, -24)], [(X, -20)]),
    spider(sway=-7, flare=2))

CLAW1_WIND = merge(
    {"chest": [(Z, 22), (X, 2)], "head": [(Z, 8)], "hips_loc": (0, 0, -0.02)},
    arm("R", [(X, 38), (Z, -18)], [(X, -52)]),
    arm("L", [(X, -18)], [(X, -24)]), spider(flare=8, sway=4))
CLAW1_HIT = merge(
    {"chest": [(Z, -26), (X, 12)], "spine": [(Z, -10)],
     "hips_loc": (0, 0, -0.05)},
    arm("R", [(X, -55), (Z, 34)], [(X, 18)], [(Z, 20)]),
    arm("L", [(X, 22)], [(X, -30)]), spider(flare=-6, sway=-6))
CLAW2_WIND = merge(
    {"chest": [(Z, -22), (X, 2)], "head": [(Z, -8)],
     "hips_loc": (0, 0, -0.02)},
    arm("L", [(X, 38), (Z, 18)], [(X, -52)]),
    arm("R", [(X, -18)], [(X, -24)]), spider(flare=8, sway=-4))
CLAW2_HIT = merge(
    {"chest": [(Z, 26), (X, 12)], "spine": [(Z, 10)],
     "hips_loc": (0, 0, -0.05)},
    arm("L", [(X, -55), (Z, -34)], [(X, 18)], [(Z, -20)]),
    arm("R", [(X, 22)], [(X, -30)]), spider(flare=-6, sway=6))

CLAW3_WIND = merge(
    {"chest": [(X, -14)], "head": [(X, -10)], "hips_loc": (0, 0, 0.01),
     "thigh.L": [(X, -8)], "thigh.R": [(X, -8)]},
    arm("L", [(X, -158), (Y, -14)], [(X, -30)]),
    arm("R", [(X, -158), (Y, 14)], [(X, -30)]),
    spider(raise_=16, flare=6))
CLAW3_HIT = merge(
    {"chest": [(X, 30)], "spine": [(X, 12)], "head": [(X, 8)],
     "hips_loc": (0, 0, -0.10),
     "thigh.L": [(X, -22)], "shin.L": [(X, 30)],
     "thigh.R": [(X, -22)], "shin.R": [(X, 30)]},
    arm("L", [(X, -38), (Z, -12)], [(X, 6)]),
    arm("R", [(X, -38), (Z, 12)], [(X, 6)]),
    spider(flare=-10, curl=14))

KICK_CHAMBER = merge(
    {"chest": [(X, 8), (Z, 10)], "hips_loc": (0, 0, -0.04),
     "thigh.R": [(X, -58)], "shin.R": [(X, 78)], "foot.R": [(X, 20)],
     "thigh.L": [(X, -6)], "shin.L": [(X, 10)]},
    arm("L", [(X, -30)], [(X, -26)]), arm("R", [(X, 26)], [(X, -18)]),
    spider(flare=10))
KICK_HIT = merge(
    {"chest": [(X, -8), (Z, 16)], "hips": [(Z, -14)],
     "hips_loc": (0, 0, 0.02),
     "thigh.R": [(X, -88)], "shin.R": [(X, 4)], "foot.R": [(X, -24)],
     "thigh.L": [(X, 4)], "shin.L": [(X, 6)]},
    arm("L", [(X, -52)], [(X, -12)]), arm("R", [(X, 42)], [(X, -10)]),
    spider(flare=14, sway=5))

BLOCK = merge(
    {"chest": [(X, 14)], "head": [(X, 10)], "hips_loc": (0, 0, -0.06),
     "thigh.L": [(X, -14)], "shin.L": [(X, 20)],
     "thigh.R": [(X, -14)], "shin.R": [(X, 20)]},
    arm("L", [(X, -38), (Z, -26)], [(X, -28), (Z, -18)]),
    arm("R", [(X, -38), (Z, 26)], [(X, -28), (Z, 18)]),
    spider(curl=-16, flare=-8))  # spider legs wrap forward as a shield

HIT = merge(
    {"chest": [(X, -20), (Z, 10)], "head": [(X, -24), (Z, 12)],
     "hips_loc": (0, 0.045, 0.01),
     "thigh.L": [(X, 8)], "thigh.R": [(X, 10)]},
    arm("L", [(X, 34), (Y, -22)], [(X, -16)]),
    arm("R", [(X, 40), (Y, 22)], [(X, -20)]),
    spider(flare=18, curl=10))

FLAT = merge(  # lying on back, sprawled — knockdown end / getup start
    {"hips": [(X, -82)], "spine": [(X, -6)], "chest": [(X, -4)],
     "head": [(X, 14)], "hips_loc": (0, 0.10, -0.60),
     "thigh.L": [(X, 10), (Y, -10)], "shin.L": [(X, 16)],
     "thigh.R": [(X, 4), (Y, 12)], "shin.R": [(X, 26)]},
    arm("L", [(X, 26), (Y, -38)], [(X, -24)]),
    arm("R", [(X, 18), (Y, 42)], [(X, -34)]),
    spider(curl=26, flare=12))
FALLING = merge(
    {"hips": [(X, -46)], "chest": [(X, -16)], "head": [(X, -12)],
     "hips_loc": (0, 0.06, -0.30),
     "thigh.L": [(X, -26)], "shin.L": [(X, 20)],
     "thigh.R": [(X, -14)], "shin.R": [(X, 34)]},
    arm("L", [(X, -64), (Y, -30)], [(X, -18)]),
    arm("R", [(X, -58), (Y, 30)], [(X, -26)]),
    spider(flare=20, curl=8))
CROUCH = merge(
    {"chest": [(X, 34)], "spine": [(X, 14)], "head": [(X, -6)],
     "hips_loc": (0, 0.02, -0.24),
     "thigh.L": [(X, -52)], "shin.L": [(X, 66)], "foot.L": [(X, -14)],
     "thigh.R": [(X, -40)], "shin.R": [(X, 58)], "foot.R": [(X, -12)]},
    arm("L", [(X, 30)], [(X, -40)]),  # claws planted / pushing up
    arm("R", [(X, -34)], [(X, -30)]),
    spider(flare=12, curl=-8))

VICTORY = merge(
    {"chest": [(X, -13)], "head": [(X, -16)], "hips_loc": (0, 0, 0.015),
     "thigh.L": [(X, -4)], "thigh.R": [(X, -4)]},
    arm("L", [(X, -152), (Y, -12)], [(X, -10)], [(Y, -14)]),
    arm("R", [(X, -152), (Y, 12)], [(X, -10)], [(Y, 14)]),
    spider(raise_=22, flare=14))
VICTORY_ROAR = merge(VICTORY, {"head": [(X, 6)], "chest": [(X, 4)],
                               "hips_loc": (0, 0, -0.02)})

WEB = merge(  # both claws thrust forward, web-shooting pose
    {"chest": [(X, 16)], "spine": [(X, 8)], "head": [(X, -4)],
     "hips_loc": (0, 0, -0.05),
     "thigh.L": [(X, -16)], "shin.L": [(X, 22)],
     "thigh.R": [(X, 10)], "shin.R": [(X, 14)]},
    arm("L", [(X, -58), (Z, -10)], [(X, 28)], [(Y, -18)]),
    arm("R", [(X, -58), (Z, 10)], [(X, 28)], [(Y, 18)]),
    spider(flare=16, curl=6))
WEB_WIND = merge(
    {"chest": [(X, -6)], "hips_loc": (0, 0, -0.02)},
    arm("L", [(X, 30)], [(X, -64)]), arm("R", [(X, 30)], [(X, -64)]),
    spider(flare=8))

LUNGE_WIND = merge(
    {"chest": [(X, 18)], "hips_loc": (0, 0.02, -0.13),
     "thigh.L": [(X, -38)], "shin.L": [(X, 52)],
     "thigh.R": [(X, 22)], "shin.R": [(X, 30)]},
    arm("L", [(X, 36)], [(X, -44)]), arm("R", [(X, 36)], [(X, -44)]),
    spider(curl=12, flare=6))
LUNGE = merge(  # airborne pounce pose; game code moves the root
    {"chest": [(X, 26)], "spine": [(X, 10)], "head": [(X, -10)],
     "hips_loc": (0, 0, 0.06),
     "thigh.L": [(X, -44)], "shin.L": [(X, 58)], "foot.L": [(X, 26)],
     "thigh.R": [(X, 38)], "shin.R": [(X, 44)], "foot.R": [(X, 30)]},
    arm("L", [(X, -68), (Z, -16)], [(X, 20)]),
    arm("R", [(X, -68), (Z, 16)], [(X, 20)]),
    spider(flare=-12, curl=-10))  # legs trail/stream back

REST = {}
# name -> (duration seconds, [(frame, pose), ...]) at 20 fps, frame 1 based
ANIMS = {
    "idle":      (1.2,  [(1, IDLE_A), (7, IDLE_B), (13, IDLE_A),
                         (19, IDLE_B), (25, IDLE_A)]),
    "walk":      (0.8,  [(1, WALK_A), (5, WALK_MID), (9, WALK_B),
                         (13, WALK_MID), (17, WALK_A)]),
    "claw1":     (0.4,  [(1, REST), (3, CLAW1_WIND), (5, CLAW1_HIT),
                         (9, IDLE_A)]),
    "claw2":     (0.4,  [(1, REST), (3, CLAW2_WIND), (5, CLAW2_HIT),
                         (9, IDLE_A)]),
    "claw3":     (0.5,  [(1, REST), (4, CLAW3_WIND), (7, CLAW3_HIT),
                         (11, IDLE_A)]),
    "kick":      (0.5,  [(1, REST), (4, KICK_CHAMBER), (6, KICK_HIT),
                         (11, IDLE_A)]),
    "block":     (0.4,  [(1, REST), (3, BLOCK), (6, BLOCK), (9, IDLE_A)]),
    "hit":       (0.35, [(1, REST), (3, HIT), (8, IDLE_A)]),
    "knockdown": (0.8,  [(1, HIT), (6, FALLING), (11, FLAT),
                         (13, merge(FLAT, {"hips_loc": (0, 0.10, -0.575)})),
                         (17, FLAT)]),
    "getup":     (0.7,  [(1, FLAT), (6, CROUCH), (11, IDLE_B), (15, IDLE_A)]),
    "victory":   (1.6,  [(1, REST), (8, VICTORY), (14, VICTORY_ROAR),
                         (20, VICTORY), (26, VICTORY_ROAR), (33, VICTORY)]),
    "web":       (0.6,  [(1, REST), (4, WEB_WIND), (7, WEB), (10, WEB),
                         (13, IDLE_A)]),
    "lunge":     (0.7,  [(1, REST), (5, LUNGE_WIND), (9, LUNGE),
                         (12, LUNGE), (15, IDLE_A)]),
}

armature.animation_data_create()
for pb in armature.pose.bones:
    pb.rotation_mode = "QUATERNION"

for anim_name, (dur, keys) in ANIMS.items():
    action = bpy.data.actions.new(anim_name)
    action.use_fake_user = True
    armature.animation_data.action = action
    for frame, pose in keys:
        scene.frame_set(frame)
        for bone in BONE_NAMES:
            pb = armature.pose.bones[bone]
            pb.rotation_quaternion = world_to_local(bone, pose.get(bone, []))
            pb.keyframe_insert("rotation_quaternion", frame=frame)
        hips = armature.pose.bones["hips"]
        delta = V(pose.get("hips_loc", (0, 0, 0))) * CHAR_SCALE
        hips.location = REST_ROT["hips"].inverted() @ delta
        hips.keyframe_insert("location", frame=frame)
    for fc in action.fcurves:  # stiff PS1 feel: straight-line interpolation
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    print(f"ANIM {anim_name} {dur}s frames 1-{keys[-1][0]}")

# back to rest pose for stills / save
armature.animation_data.action = None
scene.frame_set(1)
for pb in armature.pose.bones:
    pb.rotation_quaternion = Quaternion()
    pb.location = (0, 0, 0)
bpy.context.view_layer.update()

# ---------------------------------------------------------------- stats
deps = bpy.context.evaluated_depsgraph_get()
total_tris = 0
for obj in PARTS:
    ev = obj.evaluated_get(deps)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    total_tris += len(me.loop_triangles)
    ev.to_mesh_clear()
max_z = -1e9
for obj in PARTS:
    ev = obj.evaluated_get(deps)
    me = ev.to_mesh()
    for v in me.vertices:
        max_z = max(max_z, (ev.matrix_world @ v.co).z)
    ev.to_mesh_clear()
print(f"STATS parts={len(PARTS)} bones={len(BONE_NAMES)} "
      f"triangles={total_tris} rest_height={max_z:.3f}")

# ---------------------------------------------------------------- studio
world = bpy.data.worlds.new("Studio")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.20, 0.23, 0.27, 1)
bg.inputs[1].default_value = 0.75

bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
ground = bpy.context.object
ground.name = "Ground"
gmat = bpy.data.materials.new("GroundMat")
gmat.use_nodes = True
gmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = \
    (0.13, 0.14, 0.16, 1)
ground.data.materials.append(gmat)
ground.is_shadow_catcher = True


def area_light(name, loc, energy, size, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy, ld.shape, ld.size, ld.color = energy, "DISK", size, color
    obj = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = (V((0, 0, 1.25)) - V(loc)).to_track_quat(
        "-Z", "Y").to_euler()
    return obj


area_light("Key", (-2.6, -3.2, 3.6), 950, 3.0)
area_light("Fill", (3.0, -2.4, 1.8), 340, 3.0)
area_light("Rim", (0.6, 3.4, 3.2), 700, 2.5)

cam_data = bpy.data.cameras.new("Camera")
cam = bpy.data.objects.new("Camera", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam


def set_cam(loc, target=(0, 0, 1.16), focal=50):
    cam.location = loc
    cam_data.lens = focal
    cam.rotation_euler = (V(target) - V(loc)).to_track_quat(
        "-Z", "Y").to_euler()


scene.cycles.samples = 16 if QUICK else 28
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 4
scene.render.resolution_x = 720 if QUICK else 810
scene.render.resolution_y = 960 if QUICK else 1080
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Base Contrast"

# save + export (character only, all actions)
try:
    bpy.ops.file.pack_all()
except Exception as e:
    print("pack_all failed:", e)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "kumo.blend"))

bpy.ops.object.select_all(action="DESELECT")
armature.select_set(True)
for obj in PARTS:
    obj.select_set(True)
bpy.context.view_layer.objects.active = armature
bpy.ops.export_scene.gltf(
    filepath=os.path.join(OUT, "kumo.glb"), export_format="GLB",
    use_selection=True, export_apply=True, export_yup=True,
    export_skins=True, export_animations=True,
    export_animation_mode="ACTIONS", export_anim_slide_to_zero=True)
print("EXPORTED kumo.glb")

# ---------------------------------------------------------------- renders
def render(name):
    scene.render.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)
    print("RENDERED", name)


set_cam((0, -4.4, 1.32))
render("render_kumo_front.png")
set_cam((-2.85, -3.55, 1.56))
render("render_kumo_threequarter.png")
if not QUICK:
    set_cam((-4.4, 0.1, 1.32))
    render("render_kumo_side.png")
    set_cam((1.7, 4.2, 1.47))
    render("render_kumo_back.png")
    import numpy as np
    imgs = []
    for n in ("render_kumo_front.png", "render_kumo_threequarter.png",
              "render_kumo_side.png", "render_kumo_back.png"):
        im = bpy.data.images.load(os.path.join(OUT, n))
        w, h = im.size
        imgs.append(np.array(im.pixels[:], np.float32).reshape(h, w, 4))
        bpy.data.images.remove(im)
    sheet = np.concatenate(imgs, axis=1)
    out_im = bpy.data.images.new("contact", sheet.shape[1], sheet.shape[0],
                                 alpha=True)
    out_im.pixels = sheet.ravel().tolist()
    out_im.filepath_raw = os.path.join(OUT, "contact_sheet_kumo.png")
    out_im.file_format = "PNG"
    out_im.save()
    print("RENDERED contact_sheet_kumo.png")
print("DONE")
