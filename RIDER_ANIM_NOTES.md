# Rider 1 — animation set notes

PS1-style keyframed actions added to the Rider 1 v2 model
(`../kamen-rider-prototype/rider1.blend`, untouched) for the arena teaser.
Same model, textures, 20-bone rig and rigid weighting; animations embedded
in the GLB.

## Files

| File | What | Size |
|---|---|---|
| `animate_rider1.py` | Reproducible build: opens the prototype blend, adds all actions, saves blend, exports GLB, renders contact sheet | 29 KB |
| `rider1_anim.blend` | Scene with 13 actions, textures packed (45 images), 20 fps | 5.2 MB |
| `rider1.glb` | Model + textures + 13 animations (Y-up, faces +Z, feet y=0) | 2.58 MB |
| `anim_contact_sheet.png` | Key poses: top idle / punch3 / kick, bottom rider_kick / knockdown / victory | 2.4 MB |
| `anim_frames/*.png` | The six individual key-pose renders | — |
| `verify_anim_glb.py` | Parses the GLB JSON: animations, durations, joints, triangles | — |

Rebuild (headless, ~10 s without renders, ~7 min with):

```sh
~/workspace/tools/blender-4.2.9-linux-x64/blender -b -noaudio \
    --python ~/workspace/kamen-rider-arena/animate_rider1.py
# append `-- --no-render` to skip the contact sheet
python3 ~/workspace/kamen-rider-arena/verify_anim_glb.py
```

## Actions (verified in the exported GLB)

Scene fps is **20**, chosen so every duration is an exact frame count.
All actions are in-place: no root translation, only hips vertical
bob/travel. Linear interpolation everywhere except `idle` (bezier) for a
stiff late-PS1 feel; the exporter samples per frame, so the GLB carries
20 fps baked keys. Scarf bone is keyframed in every action (lag/stream).

| Action | Duration | Loop? | Notes |
|---|---|---|---|
| `idle` | 1.20 s | loop | Ready-stance bounce, fists guard, sway |
| `walk` | 0.80 s | loop | Advance steps in place, arm swing, hips bob |
| `punch1` | 0.35 s | once | Lead (L) jab; strike at ~0.10–0.15 s |
| `punch2` | 0.35 s | once | Rear (R) cross, hip twist |
| `punch3` | 0.45 s | once | L uppercut finisher; coil, rise, strike ~0.20 s |
| `kick` | 0.50 s | once | R front kick; chamber → extend ~0.20 s → rechamber |
| `block` | 0.40 s | hold end | Crossed-forearm guard; **ends in the guard pose — clamp/hold last frame, don't loop** |
| `hit` | 0.35 s | once | Recoil snap, stagger, recover to stance |
| `knockdown` | 0.80 s | hold end | Falls backward, bounce, ends lying flat |
| `getup` | 0.70 s | once | Lying → sit (hands planted) → crouch → stance; starts from `knockdown`'s end pose |
| `victory` | 1.60 s | hold end | Henshin-style arm sweep across → wide → R fist to the sky, pump, heroic hold |
| `rider_kick` | 1.10 s | once | Crouch → jump (hips +1.02) → tuck → flying side kick extended ~0.55–0.70 s → land in stance. Vertical only; game code moves the root horizontally |
| `jump` | 0.70 s | once | Crouch → jump (hips +0.56) → tuck → land crouch → stance |

Combo timing: `punch1`/`punch2`/`punch3` each start and end in the guard
stance, so they chain cleanly back-to-back or with crossfades.

## How poses are authored

Rest pose is already the ready stance, so `animate_rider1.py` defines each
key pose as **net world-axis rotations in degrees per bone** relative to
rest (pitch X: torso lean-forward +, limb raise-forward −, forearm
guard→punch +; roll Y; yaw Z), solved top-down through pose-bone matrices.
Unspecified bones keep rest orientation. Hips take a vertical offset only.
To tweak a pose, edit the degree tuples in the `ACTIONS` table and rerun.

glTF export: `export_animation_mode='ACTIONS'` (all 13 actions, no NLA
needed), `export_anim_slide_to_zero=True` (times start at 0),
`export_optimize_animation_keep_anim_armature=False` (drops constant scale
channels, −60 KB; verified all actions/durations survive).

## Verification done

- **GLB JSON parse** (`verify_anim_glb.py`): 13 animations with exact
  durations above, 40 channels each (rotation+translation × 20 bones),
  68 meshes, **7,296 triangles**, 15 materials, 45 images, 20 skin joints
  with the original bone names.
- **GLB re-import in Blender**: 1 armature, 20 bones, all 13 actions
  present (importer suffixes them `_Rider1`), durations exact.
- **Contact sheet rendered and eyeballed, iterated twice**: fixed drooping
  kick shin (rest shin angles back ~18° vs thigh), knockdown arms (now
  flat/spread on the ground), block height (forearms cross at chest),
  getup support hands (planted behind), and foot grounding. Extra
  low-sample renders checked block/walk/getup/victory-sweep poses.
- **Ground contact**: the build prints lowest mesh vertex per keyframe;
  grounded keys sit within ~±0.02 of y=0. Worst remaining clips are
  ~0.01–0.02 for a frame or two mid-knockdown/getup.

## Honest limits

- Rigid single-bone weighting: visible segment gaps at extreme joint
  angles (kick/rider-kick extension, uppercut) — period-correct, but
  there. No IK, so feet slide a little in `walk` and during recoveries;
  stride length is whatever the game code's root speed makes it.
- `walk` is a stylised advance in place (fists stay up); it will look
  like a shuffle if root speed is much faster than ~1.6 units/s
  (one 0.8 s cycle ≈ two steps).
- Scarf is one bone: it lags/streams as a stiff ribbon, no cloth.
  The scarf tail mesh hangs down the chest in rest pose, so streaming
  reads subtly from the front.
- `block`, `knockdown` and `victory` end in held poses: play once and
  clamp, or crossfade out — looping them snaps back to stance.
- `rider_kick`/`jump` hips travel is baked vertical only; horizontal
  travel, facing and landing position are game code's job. Apex hips
  +1.02 (rider_kick) / +0.56 (jump) in model units (character ≈1.84
  tall to helmet top, 2.04 to antenna tips).
- Animation data adds ~180 KB over the static GLB (2.40 → 2.58 MB);
  textures still dominate. Dropping 1024² base maps to 512² remains the
  lever if load size matters.
- Not tested in Three.js by this pass — verified by GLB JSON parse and
  Blender re-import only. Animation names in the GLB are exactly as
  tabled (no suffixes).
