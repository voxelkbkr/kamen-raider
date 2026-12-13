# Kamen Rider Arena Teaser — Rider 1 vs Kumo-Otoko

Playable browser arena-fighter teaser inspired by the 1998 PlayStation
*Kamen Rider* fighter's presentation, with the Shin-style Rider 1 v2 model
and a new Kumo-Otoko (Spider Man kaijin) built in the same pipeline.
Everything procedural — no ripped assets, no downloaded textures/audio.

## Play

Open `index.html` in a browser (5.7 MB, both GLBs embedded base64).
Three.js 0.160.0 loads from the jsDelivr CDN, so it needs internet;
everything else is in the one file. Serving also works:

```sh
cd ~/workspace/kamen-rider-arena && python3 -m http.server 8000
# http://localhost:8000/
```

Click **START** (unlocks audio), watch the episode card, fight.

## Controls

| Input | Action |
|---|---|
| W A S D / arrows | Move (A/D along arena, W/S depth) |
| J | Punch combo (chain ×3 with timing) |
| K | Kick (knockdown; air kick while jumping) |
| L (or hold away) | Block (chip damage only) |
| Space | Jump |
| U or J+K | **Rider Kick** finisher — when meter is full or Kumo HP ≤ 25% |
| Mash J/K | Escape Kumo's web bind faster |
| Esc / P | Pause |
| M | Mute |
| F2 / button | Toggle PS1 pixelation |
| Touch | Virtual stick + パンチ/キック/必殺/ガード/ジャンプ buttons |

Best of 3 rounds, 99 s timer, round pips, rematch button at match end.

## Presentation

480p internal render with pixelation (toggleable), rocky cave arena with
white ring boundary, painted-gradient backdrop, blob shadows, thin
segmented health bars (green→yellow→red) with 1P/CPU markers and Japanese
names （仮面ライダー1号 vs 蜘蛛男）, episode card （第1戦）, 戦闘開始 /
勝利！ / 敗北 / ライダーキック！ banners, red starburst + blue ring hit
effects, hit-stop, screen shake, damage numbers, synthesised Web Audio
SFX + BGM loop (no audio files).

Kumo AI: approach/strafe, claw combos, web projectile that binds Rider
briefly, mid-range lunge, probabilistic blocking, retreats when the
Rider Kick is ready.

## Models & animation

| | Rider 1 | Kumo-Otoko |
|---|---|---|
| Triangles | 7,296 | 8,932 |
| Bones | 20 | 27 (19 core matching Rider + 8 spider-leg) |
| GLB | `rider1.glb` 2.46 MB | `kumo.glb` 1.75 MB |
| Blend | `rider1_anim.blend` | `kumo.blend` |

Both: segmented parts, rigid single-bone weighting, analytic UVs,
procedural painted base/normal/roughness textures, Cycles AO baking,
embedded textures, facing +Z, feet at y=0.

**Scale (fixed 2026-12-14 after playtest):** Kumo is a kaijin and reads
bigger than Rider. Measured in idle pose on the same ground line
(`scale_check.png`): Rider helmet top 1.83 m (antenna tips 2.01 m);
Kumo head top 2.10 m hunched, eye line 1.94 m, spider-leg arc 2.29 m.
The original bug: the game normalised both models to the same total
height (2.0), and Kumo's bounding box tops out at his spider-leg arc,
so his head ended up below Rider's helmet. Fix: Kumo's model/rig was
scaled ×1.13 in Blender (`CHAR_SCALE` in `build_kumo.py`, animations
re-keyed with scaled hips offsets) and the game now normalises to
per-fighter target heights (Rider 2.0, Kumo 2.32). Kumo's claw/lunge
ranges, body radius, blob shadow, web origin height and the camera
framing were adjusted to match. Kumo design: bulkier hunched
silhouette, dark mottled fur, 8 amber eyes, mandibles/fangs, clawed
hands/feet, 4 two-segment spider legs from the back, torn cloth vest,
Shocker-style belt with abstract winged buckle — Shin-Augment-leaning to
match Rider, classic Kumo readability kept (see `KUMO_NOTES.md`).

Blender-keyframed actions in both GLBs (20 fps, linear, in-place, stiff
PS1 feel): Rider — idle, walk, punch1/2/3, kick, block, hit, knockdown,
getup, victory, rider_kick, jump. Kumo — idle, walk, claw1/2/3, kick,
block, hit, knockdown, getup, victory, web, lunge. Game code falls back
to idle gracefully if a clip is missing.

## Files / rebuild

- `index.html` — final playable single file (generated; don't edit)
- `index_template.html` + `embed_glbs.py` — `python3 embed_glbs.py`
  re-embeds `rider1.glb` + `kumo.glb` into `index.html`
- `test_game.mjs` — `node test_game.mjs` (60 headless logic tests)
- `build_kumo.py`, `gen_kumo_textures.py`, `textures_kumo/` — Kumo build
- `animate_rider1.py` — Rider animation build (opens prototype blend)
- `contact_sheet_kumo.png`, `pose_sheet_kumo.png`,
  `anim_contact_sheet.png`, `teaser_versus.png`, `scale_check.png`
  (+ `scale_check.py`) — QA / teaser renders
- `KUMO_NOTES.md`, `RIDER_ANIM_NOTES.md` — per-model details
- Rider model source: `~/workspace/kamen-rider-prototype/`
- Blender 4.2.9: `~/workspace/tools/blender-4.2.9-linux-x64/`

## Verification

- Both GLBs re-imported in Blender and JSON-parsed: all 13+13 animation
  clips present with exact names/durations, tri counts as above.
- Embedded base64 in `index.html` verified byte-for-byte against the
  GLB files; served over HTTP 200 at full size.
- 60/60 headless logic tests pass: start flow, movement/bounds, combo,
  damage/block chip, web bind/mash/expire, finisher availability/flight/
  launch, KO→rounds→match→rematch, AI behaviour (seeded), syntax checks.
- **No real-browser screenshot was possible in this environment** (no
  Chromium/Playwright; Eevee headless also fails). Rendering is
  syntax-checked and logic simulation-tested; models/poses were visually
  QA'd via Blender Cycles renders. First open in a real browser is the
  visual check for HUD layout/camera framing.

## Honest limitations

- Procedural primitives, not sculpted: Kumo's vest is flat slabs, fur is
  painted, mandibles read slightly tusk-like front-on; Rider's chest
  plates/fists/hair limits carry over from v2.
- Rigid weighting gaps at extreme joint angles (period-correct);
  in-place walk animations can foot-slide; scarf/spider legs are stiff
  keyframed, no cloth/IK.
- Painted/baked shading doesn't react to light direction.
- Balance (round ~60–90 s) tuned by numbers + AI cooldowns and
  simulation, not human playtesting. Rider Kick guard-breaks by design
  (AI otherwise blocks the finisher too reliably).
