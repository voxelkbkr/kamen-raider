"""Add PS1-style keyframed actions to Rider 1 v2 and export an animated GLB.

Run headless (opens the prototype blend itself, never writes to it):
    ~/workspace/tools/blender-4.2.9-linux-x64/blender -b -noaudio \
        --python ~/workspace/kamen-rider-arena/animate_rider1.py
    # append `-- --no-render` to skip the contact-sheet renders

Outputs (this folder): rider1_anim.blend, rider1.glb, anim_contact_sheet.png
(+ the six individual key-pose frames under anim_frames/).

Pose authoring model
--------------------
The rest pose is already the ready stance, so every key pose is a set of
NET world-axis rotations (degrees) per bone, relative to rest orientation:
    pitch X: + tips an up-pointing segment forward (character faces -Y in
             Blender, +Z in the GLB); a down-pointing limb swings backward.
             So torso lean-forward = +X, arm/leg raise-forward = -X,
             forearm guard->punch extension = +X (rest forearm points
             up-forward, +46 deg makes it horizontal).
    roll  Y: + tips an up-pointing segment toward +X (the .R side);
             a down-pointing .L limb moves outward with +Y, .R with -Y.
    yaw   Z: + turns the facing direction toward +X (.R side).
"Net" means each bone's final orientation is rest rotated by its own
values, independent of its parent (FK solved top-down via pose-bone
matrices). Joint positions always stay connected; elbow/knee bend is the
difference between neighbouring bones' values. Unspecified bones keep
their rest orientation. Hips additionally take a vertical offset only
(in-place animation; game code moves the root).

Timing: scene fps = 20, so every requested duration is an exact frame
count. Keys start at frame 1; action span = duration. Linear
interpolation everywhere except idle (bezier, breathing) for a stiff
late-PS1 keyframed feel.
"""
import math
import os
import sys

import bpy
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "kamen-rider-prototype", "rider1.blend")
FPS = 20
NO_RENDER = "--no-render" in sys.argv

# ---------------------------------------------------------------- pose DSL
BONES = {
    "hips": "hips", "spine": "spine", "chest": "chest", "neck": "neck",
    "head": "head", "scarf": "scarf",
    "shL": "shoulder.L", "uaL": "upper_arm.L", "faL": "forearm.L",
    "haL": "hand.L", "shR": "shoulder.R", "uaR": "upper_arm.R",
    "faR": "forearm.R", "haR": "hand.R",
    "thL": "thigh.L", "snL": "shin.L", "ftL": "foot.L",
    "thR": "thigh.R", "snR": "shin.R", "ftR": "foot.R",
}


def merge(*dicts):
    out = {}
    for d in dicts:
        out.update(d)
    return out


def torso(p=0, y=0, r=0):
    """Spine/chest/neck/head/shoulders leaning together; head stabilises."""
    return {
        "spine": (p * 0.55, r * 0.55, y * 0.55),
        "chest": (p, r, y), "shL": (p, r, y), "shR": (p, r, y),
        "neck": (p * 0.9, r * 0.9, y * 0.9),
        "head": (p * 0.75, r * 0.75, y * 0.75),
    }


def arm(side, ua, fa):
    return {"ua" + side: ua, "fa" + side: fa, "ha" + side: fa}


def leg(side, th, sn, ft=(0, 0, 0)):
    return {"th" + side: th, "sn" + side: sn, "ft" + side: ft}


def allx(p):
    """Every bone pitched by p (rigid whole-body tilt, e.g. knockdown)."""
    return {k: (p, 0, 0) for k in BONES}


GUARD = {}

# ------------------------------------------------------------- action data
# name -> (duration_seconds, interpolation, [(frame_offset, hips_z, pose)])
ACTIONS = {}

ACTIONS["idle"] = (1.2, "BEZIER", [
    (0, 0.0, merge(torso(p=2, y=-4),
                   arm("L", (-5, 0, 0), (7, 0, 0)),
                   arm("R", (5, 0, 0), (-3, 0, 0)),
                   leg("L", (-4, 0, 0), (4, 0, 0)),
                   leg("R", (-2, 0, 0), (2, 0, 0)),
                   {"scarf": (5, 4, 0)})),
    (6, -0.03, merge(torso(p=6, y=0),
                      arm("L", (5, 0, 0), (-2, 0, 0)),
                      arm("R", (-7, 0, 0), (9, 0, 0)),
                      leg("L", (-11, 0, 0), (11, 0, 0), (-5, 0, 0)),
                      leg("R", (-8, 0, 0), (8, 0, 0), (-4, 0, 0)),
                      {"scarf": (-3, -5, 0)})),
    (12, 0.0, merge(torso(p=2, y=4),
                    arm("L", (5, 0, 0), (-3, 0, 0)),
                    arm("R", (-5, 0, 0), (7, 0, 0)),
                    leg("L", (-2, 0, 0), (2, 0, 0)),
                    leg("R", (-4, 0, 0), (4, 0, 0)),
                    {"scarf": (5, -4, 0)})),
    (18, -0.03, merge(torso(p=6, y=0),
                       arm("L", (-7, 0, 0), (9, 0, 0)),
                       arm("R", (5, 0, 0), (-2, 0, 0)),
                       leg("L", (-8, 0, 0), (8, 0, 0), (-4, 0, 0)),
                       leg("R", (-11, 0, 0), (11, 0, 0), (-5, 0, 0)),
                       {"scarf": (-3, 5, 0)})),
    (24, 0.0, None),  # = first key (loop)
])

_walk_a = merge(torso(p=6, y=7), {"hips": (0, 0, -6)},
                leg("L", (-32, 0, 0), (10, 0, 0), (-8, 0, 0)),
                leg("R", (24, 0, 0), (28, 0, 0), (24, 0, 0)),
                arm("L", (14, 0, 0), (18, 0, 0)),
                arm("R", (-20, 0, 0), (26, 0, 0)),
                {"scarf": (7, -6, 0)})
_walk_pass_l = merge(torso(p=6, y=0),
                     leg("L", (-6, 0, 0), (6, 0, 0), (6, 0, 0)),
                     leg("R", (-14, 0, 0), (50, 0, 0), (22, 0, 0)),
                     arm("L", (0, 0, 0), (10, 0, 0)),
                     arm("R", (-5, 0, 0), (15, 0, 0)),
                     {"scarf": (2, 0, 0)})
_walk_b = merge(torso(p=6, y=-7), {"hips": (0, 0, 6)},
                leg("R", (-32, 0, 0), (10, 0, 0), (-8, 0, 0)),
                leg("L", (24, 0, 0), (42, 0, 0), (6, 0, 0)),
                arm("R", (14, 0, 0), (18, 0, 0)),
                arm("L", (-20, 0, 0), (26, 0, 0)),
                {"scarf": (7, 6, 0)})
_walk_pass_r = merge(torso(p=6, y=0),
                     leg("R", (-6, 0, 0), (6, 0, 0), (6, 0, 0)),
                     leg("L", (-14, 0, 0), (50, 0, 0), (22, 0, 0)),
                     arm("R", (0, 0, 0), (10, 0, 0)),
                     arm("L", (-5, 0, 0), (15, 0, 0)),
                     {"scarf": (2, 0, 0)})
ACTIONS["walk"] = (0.8, "LINEAR", [
    (0, -0.03, _walk_a), (4, 0.005, _walk_pass_l),
    (8, -0.015, _walk_b), (12, 0.005, _walk_pass_r),
    (16, -0.03, None),
])

ACTIONS["punch1"] = (0.35, "LINEAR", [  # lead (L) jab
    (0, 0.0, GUARD),
    (1, -0.02, merge(torso(p=3, y=9),
                     arm("L", (12, 0, 0), (16, 0, 0)),
                     arm("R", (-6, 0, 0), (10, 0, 0)),
                     {"scarf": (-4, 0, 0)})),
    (3, 0.0, merge(torso(p=9, y=-20), {"head": (5, 0, -6)},
                      arm("L", (-85, 6, 0), (46, 0, -6)),
                      arm("R", (10, -6, 0), (22, 0, 0)),
                      leg("L", (-14, 0, 0), (12, 0, 0)),
                      leg("R", (8, 0, 0), (12, 0, 0), (8, 0, 0)),
                      {"scarf": (15, 5, 0)})),
    (4, -0.005, merge(torso(p=9, y=-18), {"head": (5, 0, -6)},
                     arm("L", (-82, 6, 0), (45, 0, -6)),
                     arm("R", (10, -6, 0), (22, 0, 0)),
                     leg("L", (-14, 0, 0), (12, 0, 0)),
                     leg("R", (8, 0, 0), (12, 0, 0), (8, 0, 0)),
                     {"scarf": (13, 5, 0)})),
    (7, 0.0, GUARD),
])

ACTIONS["punch2"] = (0.35, "LINEAR", [  # rear (R) cross
    (0, 0.0, GUARD),
    (1, -0.025, merge(torso(p=3, y=-12),
                      arm("R", (14, 0, 0), (18, 0, 0)),
                      arm("L", (-6, 0, 0), (10, 0, 0)),
                      {"scarf": (-5, 0, 0)})),
    (3, 0.0, merge(torso(p=11, y=24), {"head": (6, 0, 8)},
                     arm("R", (-86, -6, 0), (47, 0, 6)),
                     arm("L", (8, 6, 0), (24, 0, 0)),
                     leg("L", (-20, 0, 0), (18, 0, 0)),
                     leg("R", (14, 0, 6), (14, 0, 0), (10, 0, 18)),
                     {"scarf": (17, -6, 0)})),
    (4, -0.005, merge(torso(p=11, y=21), {"head": (6, 0, 8)},
                      arm("R", (-83, -6, 0), (46, 0, 6)),
                      arm("L", (8, 6, 0), (24, 0, 0)),
                      leg("L", (-20, 0, 0), (18, 0, 0)),
                      leg("R", (14, 0, 6), (14, 0, 0), (10, 0, 18)),
                      {"scarf": (15, -6, 0)})),
    (7, 0.0, GUARD),
])

ACTIONS["punch3"] = (0.45, "LINEAR", [  # L uppercut finisher
    (0, 0.0, GUARD),
    (2, -0.095, merge(torso(p=14, y=16), {"head": (2, 0, -4)},
                     arm("L", (16, 12, 0), (30, 0, 0)),
                     arm("R", (-8, 0, 0), (16, 0, 0)),
                     leg("L", (-24, 0, 0), (24, 0, 0), (-8, 0, 0)),
                     leg("R", (-16, 0, 0), (20, 0, 0), (-6, 0, 0)),
                     {"scarf": (-6, 0, 0)})),
    (4, 0.03, merge(torso(p=2, y=-26), {"head": (-6, 0, -8)},
                    arm("L", (-52, 28, 0), (-18, 0, -6)),
                    arm("R", (16, -10, 0), (34, 0, 0)),
                    leg("L", (-6, 0, 0), (6, 0, 0), (8, 0, 0)),
                    leg("R", (10, 0, 0), (12, 0, 0), (12, 0, 0)),
                    {"scarf": (19, 7, 0)})),
    (5, 0.02, merge(torso(p=3, y=-23), {"head": (-5, 0, -8)},
                    arm("L", (-50, 26, 0), (-22, 0, -6)),
                    arm("R", (16, -10, 0), (34, 0, 0)),
                    leg("L", (-6, 0, 0), (6, 0, 0), (8, 0, 0)),
                    leg("R", (10, 0, 0), (12, 0, 0), (12, 0, 0)),
                    {"scarf": (17, 7, 0)})),
    (7, -0.02, merge(torso(p=6, y=-8),
                     arm("L", (-30, 10, 0), (20, 0, 0)),
                     arm("R", (0, 0, 0), (12, 0, 0)),
                     leg("L", (-12, 0, 0), (12, 0, 0)),
                     {"scarf": (8, 3, 0)})),
    (9, 0.0, GUARD),
])

_kick_chamber = merge(torso(p=-4, y=14), {"head": (6, 0, 6)},
                      arm("L", (-24, 18, 0), (10, 0, 0)),
                      arm("R", (18, -14, 0), (20, 0, 0)),
                      leg("L", (-8, 0, 0), (8, 0, 0), (-4, 0, 0)),
                      leg("R", (-96, -6, 0), (58, 0, 0), (30, 0, 0)),
                      {"scarf": (9, -5, 0)})
ACTIONS["kick"] = (0.5, "LINEAR", [  # R front kick
    (0, 0.0, GUARD),
    (2, -0.02, _kick_chamber),
    (4, 0.0, merge(torso(p=-10, y=18), {"head": (10, 0, 8)},
                    arm("L", (-18, 30, 0), (16, 0, 0)),
                    arm("R", (24, -18, 0), (24, 0, 0)),
                    leg("L", (-4, 0, 0), (4, 0, 0)),
                    leg("R", (-84, -4, 0), (-100, 0, 0), (-48, 0, 0)),
                    {"scarf": (17, -7, 0)})),
    (5, -0.01, merge(torso(p=-9, y=17), {"head": (10, 0, 8)},
                    arm("L", (-18, 30, 0), (16, 0, 0)),
                    arm("R", (24, -18, 0), (24, 0, 0)),
                    leg("L", (-4, 0, 0), (4, 0, 0)),
                    leg("R", (-81, -4, 0), (-96, 0, 0), (-46, 0, 0)),
                    {"scarf": (15, -7, 0)})),
    (7, -0.02, _kick_chamber),
    (10, 0.0, GUARD),
])

_block_pose = merge(torso(p=12), {"head": (15, 0, 0)},
                    arm("L", (-58, -24, 0), (30, 18, 22)),
                    arm("R", (-54, 24, 0), (44, -18, -22)),
                    leg("L", (-18, 0, 0), (16, 0, 0), (-6, 0, 0)),
                    leg("R", (-14, 0, 0), (14, 0, 0), (-5, 0, 0)),
                    {"scarf": (7, 0, 0)})
ACTIONS["block"] = (0.4, "LINEAR", [  # crossed-forearm guard, holdable end
    (0, 0.0, GUARD),
    (2, -0.04, merge(torso(p=8), {"head": (10, 0, 0)},
                     arm("L", (-48, -20, 0), (36, 14, 18)),
                     arm("R", (-46, 20, 0), (48, -14, -18)),
                     leg("L", (-12, 0, 0), (11, 0, 0)),
                     leg("R", (-10, 0, 0), (10, 0, 0)),
                     {"scarf": (4, 0, 0)})),
    (4, -0.06, _block_pose),
    (8, -0.065, _block_pose),  # settled; game holds this end pose
])

ACTIONS["hit"] = (0.35, "LINEAR", [
    (0, 0.0, GUARD),
    (1, -0.03, merge(torso(p=-16, y=-10), {"head": (-23, 0, -8)},
                     arm("L", (28, 26, 0), (6, 0, 0)),
                     arm("R", (34, -30, 0), (0, 0, 0)),
                     leg("L", (-10, 0, 0), (10, 0, 0)),
                     leg("R", (18, 0, 0), (20, 0, 0), (10, 0, 0)),
                     {"scarf": (31, 9, 0)})),
    (3, -0.04, merge(torso(p=-8, y=6), {"head": (-11, 0, 4)},
                     arm("L", (10, 14, 0), (14, 0, 0)),
                     arm("R", (16, -16, 0), (10, 0, 0)),
                     leg("L", (-12, 0, 0), (12, 0, 0)),
                     leg("R", (24, 0, 0), (26, 0, 0), (12, 0, 0)),
                     {"scarf": (19, -7, 0)})),
    (7, 0.0, GUARD),
])

_lying = merge(allx(-89), {"head": (-78, 0, 8), "scarf": (-36, 10, 0)},
               arm("L", (-70, 52, 0), (38, 26, 0)),
               arm("R", (-62, -56, 0), (44, -26, 0)),
               leg("L", (-86, 6, 0), (-80, 0, 0), (-58, 0, 0)),
               leg("R", (-91, -8, 0), (-84, 0, 0), (-62, 0, 0)))
ACTIONS["knockdown"] = (0.8, "LINEAR", [
    (0, 0.0, GUARD),
    (2, -0.01, merge(torso(p=-20, y=-8), {"head": (-26, 0, -6)},
                     arm("L", (-42, 30, 0), (-12, 0, 0)),
                     arm("R", (-36, -34, 0), (-6, 0, 0)),
                     leg("L", (-8, 0, 0), (8, 0, 0)),
                     leg("R", (14, 0, 0), (16, 0, 0), (8, 0, 0)),
                     {"scarf": (35, 6, 0)})),
    (5, -0.09, merge(allx(-38), {"head": (-30, 0, 0), "scarf": (6, 10, 0)},
                     arm("L", (-95, 34, 0), (-60, 0, 0)),
                     arm("R", (-85, -38, 0), (-50, 0, 0)),
                     leg("L", (-55, 6, 0), (10, 0, 0), (6, 0, 0)),
                     leg("R", (-30, -6, 0), (16, 0, 0), (10, 0, 0)))),
    (8, -0.26, merge(allx(-66), {"head": (-52, 0, 0), "scarf": (-14, 12, 0)},
                     arm("L", (-120, 40, 0), (-90, 0, 0)),
                     arm("R", (-110, -44, 0), (-80, 0, 0)),
                     leg("L", (-78, 8, 0), (8, 0, 0), (10, 0, 0)),
                     leg("R", (-60, -8, 0), (22, 0, 0), (18, 0, 0)))),
    (10, -0.70, merge(allx(-88), {"head": (-76, 0, 6), "scarf": (-30, 14, 0)},
                      arm("L", (-76, 56, 0), (34, 28, 0)),
                      arm("R", (-66, -60, 0), (40, -28, 0)),
                      leg("L", (-84, 7, 0), (-76, 0, 0), (-54, 0, 0)),
                      leg("R", (-90, -9, 0), (-82, 0, 0), (-60, 0, 0)))),
    (12, -0.68, merge(allx(-86), {"head": (-73, 0, 6), "scarf": (-33, 12, 0)},
                      arm("L", (-72, 54, 0), (36, 27, 0)),
                      arm("R", (-64, -58, 0), (42, -27, 0)),
                      leg("L", (-85, 6, 0), (-78, 0, 0), (-56, 0, 0)),
                      leg("R", (-90, -8, 0), (-83, 0, 0), (-61, 0, 0)))),
    (16, -0.72, _lying),
])

ACTIONS["getup"] = (0.7, "LINEAR", [
    (0, -0.72, _lying),
    (3, -0.49, merge(torso(p=-34), {"hips": (-50, 0, 0),
                                    "head": (-18, 0, 0), "scarf": (-20, 6, 0)},
                     arm("L", (30, 22, 0), (158, 0, 0)),
                     arm("R", (30, -22, 0), (158, 0, 0)),
                     leg("L", (-72, 8, 0), (24, 0, 0), (-16, 0, 0)),
                     leg("R", (-78, -8, 0), (28, 0, 0), (-16, 0, 0)))),
    (6, -0.33, merge(torso(p=22), {"head": (6, 0, 0), "scarf": (4, 0, 0)},
                     arm("L", (-34, 10, 0), (24, 0, 0)),
                     arm("R", (-28, -10, 0), (20, 0, 0)),
                     leg("L", (-58, 6, 0), (28, 0, 0), (-10, 0, 0)),
                     leg("R", (-48, -6, 0), (34, 0, 0), (-8, 0, 0)))),
    (9, -0.09, merge(torso(p=10), {"scarf": (11, -4, 0)},
                     arm("L", (-14, 0, 0), (16, 0, 0)),
                     arm("R", (-8, 0, 0), (12, 0, 0)),
                     leg("L", (-26, 0, 0), (20, 0, 0), (-6, 0, 0)),
                     leg("R", (-18, 0, 0), (16, 0, 0), (-4, 0, 0)))),
    (11, -0.03, merge(torso(p=4), {"scarf": (7, -2, 0)},
                      arm("L", (-6, 0, 0), (8, 0, 0)),
                      arm("R", (-3, 0, 0), (6, 0, 0)),
                      leg("L", (-10, 0, 0), (9, 0, 0)),
                      leg("R", (-7, 0, 0), (7, 0, 0)))),
    (14, 0.0, GUARD),
])

_victory_peak = merge(torso(p=-6, y=12), {"head": (-16, 0, 10),
                                          "scarf": (23, -8, 0)},
                      arm("R", (-160, -18, 0), (-50, 0, 0)),
                      arm("L", (18, 14, 0), (48, 10, 0)),
                      leg("L", (-12, 10, 0), (10, 0, 0), (-6, 0, -8)),
                      leg("R", (8, -10, 0), (10, 0, 0), (14, 0, 10)))
ACTIONS["victory"] = (1.6, "LINEAR", [  # henshin sweep -> fist to the sky
    (0, 0.0, GUARD),
    (5, -0.055, merge(torso(p=10, y=-14), {"head": (12, 0, -6),
                                          "scarf": (-4, 6, 0)},
                     arm("L", (-34, -30, 0), (30, 0, 26)),
                     arm("R", (-30, 26, 0), (38, 0, -22)),
                     leg("L", (-20, 0, 0), (18, 0, 0)),
                     leg("R", (-12, 0, 0), (12, 0, 0)))),
    (10, -0.045, merge(torso(p=-7), {"head": (-12, 0, 0), "scarf": (15, 0, 0)},
                      arm("L", (-10, 80, 0), (-6, -84, 0)),
                      arm("R", (-10, -80, 0), (-6, 84, 0)),
                      leg("L", (-8, 8, 0), (8, 0, 0)),
                      leg("R", (-6, -8, 0), (6, 0, 0)))),
    (15, 0.0, _victory_peak),
    (19, -0.02, merge(torso(p=-3, y=10), {"head": (-12, 0, 8),
                                          "scarf": (18, -6, 0)},
                      arm("R", (-146, -14, 0), (-30, 0, 0)),
                      arm("L", (16, 12, 0), (46, 10, 0)),
                      leg("L", (-14, 10, 0), (12, 0, 0), (-6, 0, -8)),
                      leg("R", (6, -10, 0), (10, 0, 0), (12, 0, 10)))),
    (23, 0.01, merge(torso(p=-7, y=13), {"head": (-17, 0, 10),
                                         "scarf": (25, -9, 0)},
                     arm("R", (-165, -20, 0), (-53, 0, 0)),
                     arm("L", (18, 14, 0), (48, 10, 0)),
                     leg("L", (-11, 10, 0), (9, 0, 0), (-6, 0, -8)),
                     leg("R", (9, -10, 0), (10, 0, 0), (15, 0, 10)))),
    (27, 0.0, _victory_peak),
    (32, 0.0, _victory_peak),  # heroic end pose, holdable
])

_crouch = merge(torso(p=20), {"head": (4, 0, 0), "scarf": (-8, 0, 0)},
                arm("L", (38, 10, 0), (6, 0, 0)),
                arm("R", (38, -10, 0), (6, 0, 0)),
                leg("L", (-38, 4, 0), (42, 0, 0), (-14, 0, 0)),
                leg("R", (-32, -4, 0), (38, 0, 0), (-12, 0, 0)))
ACTIONS["jump"] = (0.7, "LINEAR", [
    (0, 0.0, GUARD),
    (3, -0.25, _crouch),
    (5, 0.28, merge(torso(p=-4), {"head": (-2, 0, 0), "scarf": (-17, 0, 0)},
                    arm("L", (-132, 26, 0), (-52, 0, 0)),
                    arm("R", (-132, -26, 0), (-52, 0, 0)),
                    leg("L", (10, 4, 0), (8, 0, 0), (48, 0, 0)),
                    leg("R", (14, -4, 0), (10, 0, 0), (52, 0, 0)))),
    (7, 0.56, merge(torso(p=4), {"scarf": (-6, 6, 0)},
                    arm("L", (-96, 44, 0), (-30, 0, 0)),
                    arm("R", (-96, -44, 0), (-30, 0, 0)),
                    leg("L", (-48, 6, 0), (58, 0, 0), (30, 0, 0)),
                    leg("R", (-38, -6, 0), (50, 0, 0), (34, 0, 0)))),
    (10, 0.16, merge(torso(p=8), {"scarf": (13, -5, 0)},
                     arm("L", (-42, 24, 0), (8, 0, 0)),
                     arm("R", (-42, -24, 0), (8, 0, 0)),
                     leg("L", (-18, 4, 0), (16, 0, 0), (12, 0, 0)),
                     leg("R", (-14, -4, 0), (14, 0, 0), (14, 0, 0)))),
    (12, -0.21, merge(torso(p=18), {"head": (5, 0, 0), "scarf": (21, 0, 0)},
                      arm("L", (-26, 12, 0), (18, 0, 0)),
                      arm("R", (-26, -12, 0), (18, 0, 0)),
                      leg("L", (-34, 4, 0), (38, 0, 0), (-12, 0, 0)),
                      leg("R", (-29, -4, 0), (34, 0, 0), (-10, 0, 0)))),
    (14, 0.0, GUARD),
])

_rk_extend = merge(torso(p=-16, y=16), {"head": (13, 0, -10),
                                        "scarf": (35, -10, 0)},
                   arm("L", (26, 38, 0), (18, 0, 0)),
                   arm("R", (-36, -30, 0), (30, 0, 0)),
                   leg("R", (-84, -5, 0), (-98, 0, 0), (-46, 0, 0)),
                   leg("L", (-54, 10, 0), (66, 0, 0), (36, 0, 0)))
ACTIONS["rider_kick"] = (1.1, "LINEAR", [
    (0, 0.0, GUARD),
    (3, -0.27, merge(torso(p=22, y=-8), {"head": (2, 0, 4),
                                         "scarf": (-10, 4, 0)},
                     arm("L", (40, 12, 0), (4, 0, 0)),
                     arm("R", (40, -12, 0), (4, 0, 0)),
                     leg("L", (-40, 4, 0), (44, 0, 0), (-14, 0, 0)),
                     leg("R", (-34, -4, 0), (40, 0, 0), (-12, 0, 0)))),
    (5, 0.38, merge(torso(p=-2, y=6), {"scarf": (-21, 0, 0)},
                    arm("L", (-138, 30, 0), (-56, 0, 0)),
                    arm("R", (-120, -34, 0), (-44, 0, 0)),
                    leg("L", (12, 4, 0), (10, 0, 0), (50, 0, 0)),
                    leg("R", (16, -4, 0), (12, 0, 0), (54, 0, 0)))),
    (8, 0.88, merge(torso(p=16, y=10), {"head": (-4, 0, -6),
                                        "scarf": (-12, -8, 0)},
                    arm("L", (-70, 36, 0), (-6, 0, 0)),
                    arm("R", (-54, -40, 0), (4, 0, 0)),
                    leg("L", (-76, 8, 0), (72, 0, 0), (24, 0, 0)),
                    leg("R", (-84, -6, 0), (78, 0, 0), (28, 0, 0)))),
    (11, 1.02, _rk_extend),
    (14, 0.94, merge(torso(p=-14, y=15), {"head": (12, 0, -10),
                                          "scarf": (31, -8, 0)},
                     arm("L", (24, 36, 0), (17, 0, 0)),
                     arm("R", (-34, -28, 0), (29, 0, 0)),
                     leg("R", (-82, -5, 0), (-96, 0, 0), (-45, 0, 0)),
                     leg("L", (-52, 10, 0), (64, 0, 0), (35, 0, 0)))),
    (17, 0.42, merge(torso(p=2, y=8), {"head": (4, 0, -4),
                                       "scarf": (19, 6, 0)},
                     arm("L", (-52, 30, 0), (6, 0, 0)),
                     arm("R", (-52, -30, 0), (6, 0, 0)),
                     leg("R", (-52, -4, 0), (30, 0, 0), (16, 0, 0)),
                     leg("L", (-36, 6, 0), (42, 0, 0), (14, 0, 0)))),
    (19, -0.23, merge(torso(p=20, y=-4), {"head": (5, 0, 2),
                                         "scarf": (25, 0, 0)},
                      arm("L", (-28, 14, 0), (20, 0, 0)),
                      arm("R", (-28, -14, 0), (20, 0, 0)),
                      leg("L", (-36, 4, 0), (40, 0, 0), (-12, 0, 0)),
                      leg("R", (-30, -4, 0), (36, 0, 0), (-10, 0, 0)))),
    (22, 0.0, GUARD),
])

ORDER = ["idle", "walk", "punch1", "punch2", "punch3", "kick", "block",
         "hit", "knockdown", "getup", "victory", "rider_kick", "jump"]

# ------------------------------------------------------------------- build
bpy.ops.wm.open_mainfile(filepath=os.path.normpath(SRC))
scene = bpy.context.scene
scene.render.fps = FPS
scene.render.fps_base = 1.0
arm = bpy.data.objects["Rider1"]
parts = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == arm]
print(f"loaded {len(parts)} parts, {len(arm.data.bones)} bones")

# bone order top-down + rest matrices
order = []


def _walk(b):
    order.append(b.name)
    for c in b.children:
        _walk(c)


for b in arm.data.bones:
    if not b.parent:
        _walk(b)
rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}
rest_head = {b.name: Vector(b.head_local) for b in arm.data.bones}
parent = {b.name: (b.parent.name if b.parent else None)
          for b in arm.data.bones}

bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="POSE")
if not arm.animation_data:
    arm.animation_data_create()


def apply_pose(pose, hips_z):
    """Set every pose bone from net world-axis offsets (degrees)."""
    final_r, head_pos = {}, {}
    for name in order:
        short = next(k for k, v in BONES.items() if v == name)
        deg = pose.get(short, (0, 0, 0))
        net = Euler([math.radians(a) for a in deg], "XYZ").to_matrix()
        par = parent[name]
        if par:
            prel = final_r[par] @ rest[par].to_3x3().inverted()
            hp = head_pos[par] + prel @ (rest_head[name] - rest_head[par])
        else:
            hp = rest_head[name] + Vector((0, 0, hips_z))
        final_r[name] = net @ rest[name].to_3x3()
        head_pos[name] = hp
        m = final_r[name].to_4x4()
        m.translation = hp
        arm.pose.bones[name].matrix = m
        bpy.context.view_layer.update()


def min_mesh_z():
    dg = bpy.context.evaluated_depsgraph_get()
    lo = 1e9
    for o in parts:
        eo = o.evaluated_get(dg)
        mw = eo.matrix_world
        for v in eo.data.vertices:
            lo = min(lo, (mw @ v.co).z)
    return lo


for name in ORDER:
    dur, interp, keys = ACTIONS[name]
    n_frames = round(dur * FPS)
    assert keys[-1][0] == n_frames, (name, keys[-1][0], n_frames)
    if keys[-1][2] is None:  # loop closure = first pose
        keys[-1] = (keys[-1][0], keys[-1][1], keys[0][2])
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    arm.animation_data.action = act
    for off, hips_z, pose in keys:
        frame = 1 + off
        scene.frame_set(frame)
        apply_pose(pose, hips_z)
        for pb in arm.pose.bones:
            pb.keyframe_insert("rotation_quaternion", frame=frame)
            pb.keyframe_insert("location", frame=frame)
        print(f"  {name} f{frame} hips_z={hips_z:+.3f} "
              f"min_mesh_z={min_mesh_z():+.3f}")
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = interp
            if interp == "BEZIER":
                kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
    print(f"ACTION {name} {dur}s frames 1..{1 + n_frames} {interp}")

# rest on idle frame 1
arm.animation_data.action = bpy.data.actions["idle"]
scene.frame_start, scene.frame_end = 1, 1 + round(ACTIONS["idle"][0] * FPS)
scene.frame_set(1)

try:
    bpy.ops.file.pack_all()
except Exception as e:  # textures are already packed in the source
    print("pack_all failed:", e)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "rider1_anim.blend"))
print("SAVED rider1_anim.blend")

# ------------------------------------------------------------------ export
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
for o in parts:
    o.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.export_scene.gltf(
    filepath=os.path.join(HERE, "rider1.glb"), export_format="GLB",
    use_selection=True, export_apply=True, export_yup=True,
    export_skins=True, export_animations=True,
    export_animation_mode="ACTIONS",
    export_frame_step=1, export_anim_slide_to_zero=True,
    export_optimize_animation_size=True,
    # False drops the constant scale channels (~60 KB); verified all
    # 13 actions/durations survive in the GLB
    export_optimize_animation_keep_anim_armature=False)
print("EXPORTED rider1.glb")

# ------------------------------------------------------------ contact sheet
if not NO_RENDER:
    import numpy as np
    shots = [  # (action, frame_offset, cam_loc, cam_target)
        ("idle", 6, (-2.5, -3.3, 1.35), (0, 0, 0.95)),
        ("punch3", 4, (-2.5, -3.3, 1.35), (0, 0, 0.95)),
        ("kick", 4, (-2.7, -3.2, 1.3), (0, -0.15, 0.9)),
        ("rider_kick", 11, (-3.1, -3.6, 1.9), (0, -0.2, 1.5)),
        ("knockdown", 16, (-2.9, -3.1, 2.1), (0, 0.15, 0.25)),
        ("victory", 23, (-2.5, -3.4, 1.4), (0, 0, 1.05)),
    ]
    frames_dir = os.path.join(HERE, "anim_frames")
    os.makedirs(frames_dir, exist_ok=True)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.render.resolution_x, scene.render.resolution_y = 540, 675
    scene.render.resolution_percentage = 100
    cam = bpy.data.objects["Camera"]
    for act_name, off, loc, target in shots:
        arm.animation_data.action = bpy.data.actions[act_name]
        scene.frame_set(1 + off)
        cam.location = loc
        cam.data.lens = 52
        cam.rotation_euler = (Vector(target) - Vector(loc)
                              ).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(
            frames_dir, f"{act_name}.png")
        bpy.ops.render.render(write_still=True)
        print("RENDERED", act_name)
    imgs = []
    for act_name, *_ in shots:
        im = bpy.data.images.load(os.path.join(frames_dir, act_name + ".png"))
        w, h = im.size
        imgs.append(np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4))
        bpy.data.images.remove(im)
    top = np.concatenate(imgs[:3], axis=1)
    bottom = np.concatenate(imgs[3:], axis=1)
    sheet = np.concatenate([bottom, top], axis=0)  # image rows are bottom-up
    out = bpy.data.images.new("anim_contact", sheet.shape[1], sheet.shape[0],
                              alpha=True)
    out.pixels = sheet.ravel().tolist()
    out.filepath_raw = os.path.join(HERE, "anim_contact_sheet.png")
    out.file_format = "PNG"
    out.save()
    print("RENDERED anim_contact_sheet.png "
          "(top: idle punch3 kick / bottom: rider_kick knockdown victory)")
    arm.animation_data.action = bpy.data.actions["idle"]
    scene.frame_set(1)
print("DONE")
