"""Parse rider1.glb JSON chunk: animations + durations, skins/bones, tris.

Usage: python3 verify_anim_glb.py [path/to/rider1.glb]
"""
import json
import os
import struct
import sys

path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "rider1.glb")
data = open(path, "rb").read()
assert data[:4] == b"glTF", "not a GLB"
clen, ctype = struct.unpack("<I4s", data[12:20])
assert ctype == b"JSON"
g = json.loads(data[20:20 + clen])

print(f"file {path} {len(data)/1e6:.2f} MB  generator={g['asset'].get('generator')}")
tris = 0
for mesh in g.get("meshes", []):
    for prim in mesh["primitives"]:
        idx = g["accessors"][prim["indices"]]["count"]
        tris += idx // 3
print(f"meshes={len(g.get('meshes', []))} triangles={tris} "
      f"materials={len(g.get('materials', []))} images={len(g.get('images', []))}")
for skin in g.get("skins", []):
    names = [g["nodes"][j].get("name") for j in skin["joints"]]
    print(f"skin joints={len(names)}: {', '.join(names)}")
anims = g.get("animations", [])
print(f"animations={len(anims)}")
for a in anims:
    dur = 0.0
    paths = set()
    for ch in a["channels"]:
        sampler = a["samplers"][ch["sampler"]]
        acc = g["accessors"][sampler["input"]]
        dur = max(dur, acc["max"][0])
        paths.add(ch["target"]["path"])
    print(f"  {a['name']:<12} {dur:.3f}s  channels={len(a['channels'])} "
          f"paths={sorted(paths)}")
