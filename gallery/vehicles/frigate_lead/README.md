# Lead Thorvald frigate: scale and readability test (2026-11-29)

Two blockouts of the owner's capital-ship concept (`concept_sketch.jpg`, `concept_render.jpg`) next to the seven vanilla
frigates, at in-game size. Shape and readability only: no textures and no final colour. Nothing was installed, and no game,
cdb, pak or model file was changed. The installed Thorvald cruiser was not touched or shown.

**Status: designed / blocked out / not tested in game.** Widened A (third pass, below) is the current lead.

## Third pass (2026-12-01): A widened to 10 m

The 112 m² footprint lock is lifted so the sponsons can read as wings. Widened A (`A3`, `scripts/03_build_widened.py`,
`blockouts/Thorvald_Lead_A3.blend/.fbx`; `blockout_v2.build_v2(..., body_W=8.37, hull_lift=0.6)`):

- **Width 8.37 → 10.0 m** (about the Cronos's 10.4 m), length unchanged at 13.39 m (now 134 m²). **All of the extra width is in the wings**:
  hull, bay, nose panel, pods, fins and engine cap keep revised A's sizes; each wing reaches about 0.8 m further out, to 3.5 m past the hull side.
- **Hull top raised 0.6 m** (height 3.69 → 4.29 m; the wings stay where they were). Without it the wider ship looked flatter, like a toy plane in the 3/4 view;
  with it the hull reads as a heavier body sitting above the wings. The bay, nose panel and fins move up with the deck.
- Unchanged from revised A: two short gun stubs per side, nose panel, bay with light rim, flattened fins, hover pods, engine cap.

| File | What it is |
|---|---|
| `09_LINEUP_silhouette_v3.png` | Black top-down silhouettes: 7 vanilla, then revised A and widened A |
| `10_LINEUP_grey_v3.png` | The same in grey values |
| `11_LINEUP_ingame_camera_v3.png` | Game-camera thumbnails at closest / default / farthest zoom, native pixels |
| `12_tq_revisedA_vs_widenedA.png` | 3/4 from the default-zoom pitch: revised A (left), widened A (right) |
| `views_v3/` | Raw renders and camera data |

Render: `10_render.py <out> --set A2,A3 --tq A3`, then `20_sheets.py <out> . --v3`. Build: `03_build_widened.py blockouts`.

## Second pass (2026-11-30): A chosen, A revised

**A chosen over B:** at game zoom the two are nearly indistinguishable, and A is closer to the vanilla frigate proportions.
Revised A (`A2`, `scripts/blockout_v2.py`, `blockouts/Thorvald_Lead_A2.blend/.fbx`) keeps A's footprint (13.39 × 8.37 m = 112 m²), bay with rim,
hover pods and engine cap. Changes:

| # | Change | Why |
|---|---|---|
| 1 | Sponsons are now broad, flat, swept wing-like plates from the hull side to near the full width (hull narrowed 0.56 W → 0.44 W) | So it reads wide from above, not as a narrow hull with rails |
| 2 | Two short, thick barrels per side at the wing tips (was three thin ones) | Three thin barrels read as insect legs in the silhouette |
| 3 | Colour field is a panel on the top of the nose only, toned to #A0A0A0 (was the whole nose incl. its sides, #C8C8C8) | The bay should be the strongest contrast on the ship |
| 4 | Fins canted 72° from vertical (was 42°) | So they read as flat tailplanes, not rocket fins |

Height dropped from 4.95 to 3.69 m because the fins lie flatter. Sheets (same tests, same scale, same camera as the first pass):

| File | What it is |
|---|---|
| `05_LINEUP_silhouette_v2.png` | Black top-down silhouettes: 7 vanilla, then original A and revised A |
| `06_LINEUP_grey_v2.png` | The same in grey values |
| `07_LINEUP_ingame_camera_v2.png` | Game-camera thumbnails at closest / default / farthest zoom, native pixels |
| `08_tq_A_vs_revisedA.png` | 3/4 from the default-zoom pitch: original A (left), revised A (right) |
| `views_v2/` | Raw renders and camera data |
| `RIG_CHECK.md` | What rig 29 / the RenegadeFrigate animations need from a new mesh, and the fallback |

Render: `10_render.py <out> --set A,A2 --tq A2`, then `20_sheets.py <out> . --v2`. Build: `02_build_v2.py blockouts`.

## Files (first pass, A and B)

| File | What it is |
|---|---|
| `01_LINEUP_silhouette.png` | **The main test.** Black top-down silhouettes, one scene and one ortho camera: the 7 vanilla frigates, then A and B. 10 m bar |
| `02_LINEUP_grey.png` | The same scene in grey values (vanilla: shipped textures turned to luminance; A/B: their four greys) |
| `03_LINEUP_ingame_camera.png` | Each ship through the game camera at closest, default and farthest zoom, at the real on-screen pixel size on a 1080p screen |
| `04_tq_A_B.png` | A and B in 3/4 from the game camera's pitch (default zoom), 20 m across each half (same scale as `../frigate_reference`) |
| `blockouts/Thorvald_Lead_A.blend`, `_B.blend` (+ `.fbx`) | The blockout meshes (Blender 5.3 file; FBX for anything else). `blockouts.json` has the sizes |
| `views/` | Raw renders and camera data; `blockout_build_check.png` = top / 3/4 / side of both |
| `scripts/` | `blockout.py` (parametric builder), `01_build.py`, `10_render.py`, `20_sheets.py` |

## The blockouts

| | Length (nose to engine cap) | Width (barrel tip to barrel tip) | Height | L / W | Top-down bbox area | Triangles |
|---|---|---|---|---|---|---|
| A | 13.39 m | 8.37 m | 4.95 m | 1.6 | 112 m² | 5,650 |
| B | 14.97 m | 7.48 m | 4.71 m | 2.0 | 112 m² | 5,650 |

- **Size:** from `../frigate_reference/stats.json` (in-game = mesh × cdb scale). The median vanilla top-down bbox area is 104 m² (Wraith);
  median length × median width is 12.8 × 9.6 = 123 m². Both blockouts are 112 m², between the two, so they keep the same area and only the
  proportion changes. Both lengths sit inside the vanilla range (6.3 to 16.3 m).
- **Parts** (only what the brief lists, plus the round engine cap at the stern that both concept images show): rounded forward hull
  (blunt round nose, boxy rear, chamfered top edge); light-grey colour field on the forward top deck and around the forward hull sides;
  rectangular launch bay mid-ship (near-black liner, light rim); a sponson per side with three stubby barrels; four round hover pods underneath;
  two rear fins canted 42° outwards. Big smooth plates, no small detail.
- **Colours:** hull #707070, colour field #C8C8C8, bay #141414, rim #D2D2D2. Nothing else.
- The fins are the widest/tallest pieces after the barrels; their span is capped so the barrel tips set the width.

## The game camera (for the thumbnail sheet and the 3/4 views)

From the data.cdb constants: `Camera_FOV` 60, `Camera_PitchMin` 22.5 / `PitchMax` 55, `Camera_DistMin` 70 / `DistMax` 210,
`Camera_DefaultZoom` 0.6, `Camera_PitchCurve` 0.6, `Camera_TargetZOffset` 2.

- Closest (70 m, 22.5°) and farthest (210 m, 55°) are the constants' end points (pairing min distance with min pitch is my reading).
- **Default zoom is a guess:** 154 m at 46.4°, from distance = linear in zoom and pitch = min + (max − min) × zoom^curve.
- FOV is treated as vertical (Heaps cameras use `fovY`). If the game's 60° is horizontal, ships appear about 1.8× bigger than shown.
- Ships are rendered at ground level, though frigates hover in the game. Height above ground changes the on-screen size very little at 70 to 210 m.

## Approximations (read these)

- **The design is my interpretation** of two concept images, not exact dimensions. The concept's dorsal bridge/superstructure and turret
  were left out because the brief does not list them; the engine cap was kept.
- **Grey values for vanilla** are their real textures converted to luminance under the same light as before, so they show texture value
  patterns too, not just shading.
- **Thumbnails are rendered one ship at a time at screen centre** rather than as one screenshot. In one wide shot the row did not fit at the
  closest zoom, and a second row in perspective would have looked bigger. Each tile is a crop of a full 1920 × 1080 frame, not resized.
- **Ship facing:** top-down views have every nose down (vanilla noses judged by eye, see `../frigate_reference/README.md`); in the camera
  views every ship is turned 35° to show a three-quarter view.
- Renderer: Cycles CPU in the cloud container (bpy 5.3), not EEVEE, as for the reference sheets.

## Rebuild

```
export FRIG_WORK=<scratch with the converted fbx/ from ../frigate_reference/scripts/00_prepare.py>
<bpy python> scripts/01_build.py blockouts
<bpy python> scripts/10_render.py <scratch>/lead
<bpy python> scripts/20_sheets.py <scratch>/lead .
```
