# Lead Thorvald frigate: scale and readability test (2026-11-29)

Two blockouts of the owner's capital-ship concept (`concept_sketch.jpg`, `concept_render.jpg`) next to the seven vanilla
frigates, at in-game size. Shape and readability only: no textures and no final colour. Nothing was installed, and no game,
cdb, pak or model file was changed. The installed Thorvald cruiser was not touched or shown.

**Status: designed / blocked out / not tested in game.**

## Files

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
