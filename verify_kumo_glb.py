"""Verify kumo.glb: (1) raw GLB JSON parse, (2) Blender re-import listing.
    python3 verify_kumo_glb.py            # JSON parse only
    blender -b --factory-startup -noaudio --python verify_kumo_glb.py -- --blender
"""
import json
import os
import struct
import sys

OUT = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(OUT, "kumo.glb")
EXPECTED = ["idle", "walk", "claw1", "claw2", "claw3", "kick", "block",
            "hit", "knockdown", "getup", "victory", "web", "lunge"]
CORE = ["hips", "spine", "chest", "neck", "head",
        "shoulder.L", "upper_arm.L", "forearm.L", "hand.L",
        "shoulder.R", "upper_arm.R", "forearm.R", "hand.R",
        "thigh.L", "shin.L", "foot.L", "thigh.R", "shin.R", "foot.R"]

data = open(GLB, "rb").read()
gltf = json.loads(data[20:20 + struct.unpack("<I", data[12:16])[0]])
anims = {a["name"]: max(gltf["accessors"][s["input"]]["max"][0]
                        for s in a["samplers"])
         for a in gltf.get("animations", [])}
joints = [gltf["nodes"][j]["name"] for j in gltf["skins"][0]["joints"]]
tris = sum(gltf["accessors"][p["indices"]]["count"] // 3
           for m in gltf["meshes"] for p in m["primitives"])
print(f"GLB size={len(data)/1e6:.2f} MB meshes={len(gltf['meshes'])} "
      f"materials={len(gltf['materials'])} images={len(gltf.get('images', []))} "
      f"triangles={tris}")
print("joints", len(joints), joints)
print("core bones present:", all(c in joints for c in CORE))
print("animations", {k: round(v, 3) for k, v in sorted(anims.items())})
print("all expected animations:", sorted(anims) == sorted(EXPECTED))
# bounds from POSITION accessor min/max (node transforms are identity for
# skinned parts in this export; joints carry the pose)
mins = [min(gltf["accessors"][p["attributes"]["POSITION"]]["min"][i]
            for m in gltf["meshes"] for p in m["primitives"]) for i in range(3)]
maxs = [max(gltf["accessors"][p["attributes"]["POSITION"]]["max"][i]
            for m in gltf["meshes"] for p in m["primitives"]) for i in range(3)]
print("mesh bounds min", [round(v, 3) for v in mins],
      "max", [round(v, 3) for v in maxs])

if "--blender" in sys.argv:
    import bpy
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    bpy.ops.import_scene.gltf(filepath=GLB)
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    tris2 = 0
    for o in meshes:
        o.data.calc_loop_triangles()
        tris2 += len(o.data.loop_triangles)
    print("REIMPORT armatures", len(arms),
          "bones", [len(a.data.bones) for a in arms],
          "meshes", len(meshes), "triangles", tris2)
    print("REIMPORT actions", sorted(a.name for a in bpy.data.actions))
    print("REIMPORT bone names",
          sorted(b.name for a in arms for b in a.data.bones))
