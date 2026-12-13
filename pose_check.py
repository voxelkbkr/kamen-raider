"""Render key poses from kumo.blend into pose_sheet_kumo.png (visual QA).
    blender -b kumo.blend -noaudio --python pose_check.py
"""
import bpy
import os
from mathutils import Vector

OUT = os.path.dirname(os.path.abspath(__file__))
scene = bpy.context.scene
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
if not arm.animation_data:
    arm.animation_data_create()
cam = bpy.data.objects["Camera"]
scene.cycles.samples = 8
scene.render.resolution_x = 420
scene.render.resolution_y = 540

POSES = [("idle", 7), ("walk", 1), ("claw1", 5), ("claw3", 7),
         ("kick", 6), ("block", 3), ("knockdown", 17), ("web", 7),
         ("lunge", 9), ("victory", 8)]
paths = []
for name, frame in POSES:
    arm.animation_data.action = bpy.data.actions[name]
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    cam.location = (-2.1, -3.3, 1.35)
    cam.rotation_euler = (Vector((0, 0, 0.95)) - cam.location).to_track_quat(
        "-Z", "Y").to_euler()
    p = os.path.join(OUT, f"pose_{name}.png")
    scene.render.filepath = p
    bpy.ops.render.render(write_still=True)
    paths.append((name, p))
    print("POSE", name, frame)

import subprocess
sheet = (
    "import sys\n"
    "from PIL import Image, ImageDraw, ImageFont\n"
    "items=[x.split(':') for x in sys.argv[1:]]\n"
    "ims=[Image.open(p) for _,p in items]\n"
    "w,h=ims[0].size; cols=5; rows=(len(ims)+cols-1)//cols\n"
    "sheet=Image.new('RGB',(w*cols,h*rows),(30,32,36))\n"
    "d=ImageDraw.Draw(sheet)\n"
    "f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',26)\n"
    "for i,((name,_),im) in enumerate(zip(items,ims)):\n"
    "    x,y=(i%cols)*w,(i//cols)*h\n"
    "    sheet.paste(im,(x,y)); d.text((x+12,y+10),name,font=f,fill=(255,220,120))\n"
    "sheet.save(sys.argv[0].replace('sheet.py','pose_sheet_kumo.png') "
    "if False else '" + os.path.join(OUT, "pose_sheet_kumo.png") + "')\n"
)
subprocess.run(["python3", "-c", sheet] + [f"{n}:{p}" for n, p in paths],
               check=True)
for _, p in paths:
    os.remove(p)
print("DONE pose sheet")
