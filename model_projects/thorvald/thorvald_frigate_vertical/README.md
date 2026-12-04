# Thorvald frigate, vertical concept: model v7.6 + lower-body variants A/B/C (v7.7, choice pending, 2026-12-04)

A tall, upright frigate built from the owner's vertical concept (`01_input/concept_vertical_clean.png`, the five-view sheet
with antennas, domes and hatches removed) and parts of the vanilla frigates. **Not rigged, not exported to HMD, nothing
installed**; no game or mod data was changed. Status: designed / built / not tested in game.

## Files

| What | Where |
|---|---|
| Model (one mesh, one material, textures packed) | `03_blender/Thorvald_FrigateV_baked.blend` |
| FBX (static, unrigged; textures copied to `Thorvald_FrigateV.fbm/`) | `05_fbx_export/Thorvald_FrigateV.fbx` |
| Textures, 1024 px, vanilla layout | `04_textures/Thorvald_FrigateV_Albedo.png`, `_MetallicGlossAOEmiss.png` (R metal, G gloss, B AO, A emissive), `_Normal.png` |
| Live-material builds (before baking) | `03_blender/v7_3/*/frigate_v7_3_*.blend` (current), `frigate_v7_2.blend` (v7.2 A), `frigate_v7_1.blend` and `frigate_v7.blend` (v7.0, `--` `08_scripts/specs/v7_0.json`), built by `42_build_v7.py`; `frigate_v1..v6.blend` (built by `40_build.py`) (+ `.json` with sizes and the parts list) |
| Main version | **v7.6**: build `03_blender/frigate_v7_6.blend` (spec `08_scripts/specs/v7_6.json` = the SPEC defaults; `v7_5.json` = `front: bands`; `v7_4.json` switches the v7.5 parts off); baked `03_blender/Thorvald_FrigateV_baked.blend`, `04_textures/`, `05_fbx_export/` |
| v7.3 emblem options (archived) | `_archive/v7_3_options/{a_top,b_badge,c_flank,d_none}/` (build, baked blend, `textures/`, `fbx/`) |
| Game plan (rig 15) | `RIG15_PLAN.md`: steps, data.cdb changes and switching back. Report only, nothing done |
| Older baked sets (archived) | `_archive/v6_baked/`, `_archive/v7_0_baked/`, `_archive/v7_1_baked/`, `_archive/v7_2_A_baked/`, `_archive/v7_2_B_dark_crest/`, `_archive/v7_4_baked/`, `_archive/v7_5_baked/` (blend, textures, FBX) |
| Sheets (current, v7.6) | `02_progress_photos/38_sheets_v7_6/` (01-05 as before with v7.5 beside v7.6 in the lineups, `06_options_tq_front.png`, `07_side.png`, `08_closeup_vs_vanilla.png`); previews `28_v7_6/`. v7.5 sheets: `37_sheets_v7_5/`; previews `27_v7_5/`. v7.4 sheets: `36_sheets_v7_4/` (01-05 as before, `07_side.png`); previews `26_v7_4/` (shading check `26_v7_4/diag/`, outline vs v7.3 `26_v7_4/silhouette_v7_3_vs_v7_4.png`). v7.3 sheets (options a-d) | `02_progress_photos/35_sheets_v7_3/` (01-05 as before for option a; `03` has all four; `06_options_tq_front.png` = each option's 3/4 front); previews per option in `25_v7_3/<option>/` (`c_flank/c_side_front_rear.png` shows where c's plaques are). v7.2 sheets: `34_sheets_v7_2/`; v7.2 previews `24_v7_2/baked_A`, `baked_B`, sigil check `24_v7_2/sigil_redraw.png`. v7.1 sheets: `33_sheets_v7_1/` (same files); v7.1 baked previews, `palette_v7_1.png`, `closeup_emblem_guns.png` in `23_baked_v7_1/`. v7.0 sheets: `32_sheets_v7/`; v7 baked previews and `copper_variants.jpg` in `22_baked_v7/`; shading check in `16_v7_diag/`. v6 sheets: `02_progress_photos/31_sheets_v6/`: `01_LINEUP_silhouette.png`, `02_LINEUP_grey.png`, `03_LINEUP_ingame_camera.png`, `04_tq_front_back.png`, `05_vs_concept.jpg` |
| Iterations | `02_progress_photos/10_v1` … `15_v6`, `20_baked` (v5), `21_baked_v6`; v5 sheets in `30_sheets/` (each has `vs_concept.jpg`) |
| Donor survey | `02_progress_photos/00_donor_survey/` (island maps, UV-over-albedo sheets, `parts_sheet.png` = every usable part, textured) |

Size 5.28 × 6.37 × 9.84 m (W × L × H; v7.5: 4.96 × 6.47 × 9.84, the bands' radial step is gone so the body carries the figure-8s a little further out; the suspensor replaces the pointed chin; v7.4: 4.95 × 6.47 × 10.11; v7.3: 5.20 × 6.47 × 10.67, the crest facet cut takes 0.56 m off the top; v7.2: 5.45 × 6.57 × 10.66) at in-game size; about 5,060 triangles (v7.5: 5,741; v7.4: 5,751; v7.3: 3,482-3,930 because its seam bevels had collapsed; v7.2: 5,460; v7.1: 5,746; v7.0: 5,257); 1 material; 3 textures (1024 px). (v6: 5.48 × 6.36 × 10.92 m, 4,346 tris;
the height difference is v6's chin cone, removed in v7; the hull itself is unchanged in outline.)
For comparison: Monument 7.4 × 9.7 × 11.0 m, Folder Relay 6.3 × 6.3 × 10.8 m.

## v7.7 lower-body variants (2026-12-04; choice pending, main files stay v7.6)

The narrow lower body with the drum on its end reads as a pogo stick. Three variants, identical above the guns (crest, sigil, crest vents, guns and
breeches, body panelling, rear grille and lights); each cuts the hull at z 3.45 m (where the main body starts) and replaces what was below. SPEC `lower`,
specs `08_scripts/specs/v7_7_{short,block,pods}.json`, builds and bakes in `03_blender/v7_7/<variant>/`, previews `02_progress_photos/29_v7_7/`,
sheets `02_progress_photos/39_sheets_v7_7/` (v7.6, A, B, C side by side).

| Variant | What | Height | Tris |
|---|---|---|---|
| A short stem | a wide drum stack (radius 1.7 m, 2.5 m tall: gunmetal drum, steel collars, ember ring, dark lower drum, steel foot) directly under the main body; two front ember lights on the upper drum | 9.07 m | ~4,690 |
| B machinery block | a brushed-steel block (chamfered, sized from the body's underside), two big grilles per side and one on the rear, an ember band at its base and a dark foot; two front ember lights low at its corners; the front face stays plain | 8.92 m | ~4,330 |
| C side pods | four squared armoured pods (gunmetal shell, steel cap, ember band, dark foot) on steel struts, set out from the hull in front of and behind the guns, beside the body's lower edge; front ember lights on the front pods | 8.12 m | ~4,700 |

v7.6 is 9.84 m: removing the shaft costs height in every variant; C most, because its pods sit beside the body rather than under it (hung lower they
read as legs). All three move the front steel-tile row up to z 3.75 m (just above the cut) and drop the two flank tiles (they sat on the removed lower body).

## v7.6 (2026-12-03; body below the crest only)

The stepped armour bands are gone: they read as stacked tyres and made the ship look small. Everything else is v7.5 (suspensor, steel breeches,
crest-side vents, stern grille and lights, oxblood crest with the copper band, the sigil, the painted layer).

| Change | Detail |
|---|---|
| Body | `front: panels`: no band cuts, flare or lips; the body is the smooth faceted hull with v7.5's silhouette and taper (outline vs v7.5 in `28_v7_6/silhouette_v7_5_vs_v7_6.png`). The body's facets are grouped into fewer, larger plates (22°, at least 1 m², half-flattened) so only real panel boundaries carry a seam; the crest keeps v7.5's plates and no plate crosses from crest to body. SPEC `front`, `panel_plate_deg`, `panel_plate_min_area`, `panel_plate_flatten` |
| Seams | two fine horizontal seams painted into the texture (z 6.0 and 4.0 m: a dark groove with a faint worn lip under it), plus the plate boundaries' soft bevels. SPEC `panel_seams_z`, `seam_w` |
| Steel tiles | five brushed-steel inset tiles, each in a dark border so it reads inset: a row of three low on the front (a row, not a pair, so the front does not read as a face) and one on each flank below the figure-8. From the reference only the body's panelling and tiles were taken; its round port and front grille were left out. SPEC `steel_tiles` |
| Side effect | the copper flank plate under each figure-8 is now one larger plate reaching up to the crest band (bigger plates on the body) |

## v7.5 (2026-12-03; components and material variety, after the Wraith and Overlord)

Kept: shape, size and proportions, the oxblood crest with the copper band, the flush copper sigil on top, the plain banded front, the
twin-barrel guns in their figure-8 housings, the ember lights. The crest top stays oxblood (no copper there).

| Component | Material | Detail |
|---|---|---|
| Suspensor (hover unit) | gunmetal drum, brushed-steel collars and foot, dark lower drum, **ember ring** (#E87024, glowing) | replaces the pointed chin: the chin is cut at z 1.25 m and capped; a short wide drum stack (radius 1.05 m, 1.1 m tall) sits underneath. SPEC `hover`, `hover_z`, `hover_r` |
| Crest vents | dark grille (slats painted, not modelled) | two per side on the near-vertical part of the crest's side band, mirrored; none on the top or the front. SPEC `crest_grilles`, `grille_len`, `grille_h` |
| Stern | dark grille + two small ember lights | on the rear of the hull, band 2 and band 3. SPEC `rear_grille`, `rear_lights` |
| Brushed steel (#ACAEB2, picked) | the light values | gun breeches (drums and collars), light rims, suspensor collars and foot; streaks painted. SPEC `steel` |
| Solid cannons | | the muzzles are a shallow dark face (2.5 cm), no open bore. SPEC `muzzle_depth` |
| Hand-painted layer | every non-glowing material, baked into the albedo | lighter top fading to a darker underside (height and facing), a soft mottle, worn highlights on convex plate edges and band lips (a bevel-normal probe split by AO), faint darker seams in concave edges, a little grime low down and in crevices; the hull's gunmetal top is 1.45× lighter and plates vary ±12 % so the layer has room to show. SPEC `paint`, `wear`, `grime`, `paint_hull_lift`, `plate_variation_v75`; the bake now uses 128 samples for the albedo |
| Budget | | 5,741 tris (v7.4: 5,751): fewer segments on the drums, barrels, lights and figure-8 outline pay for the new parts |

## v7.4 (2026-12-03; owner's notes on v7.3: B crest, banded front and ember lights kept)

| Change | Detail |
|---|---|
| Emblem | a variation of option a: **one central facet of the crest top is flattened** (a cut on the full-resolution hull before decimation: the plane sits at the 20th percentile of the crest under the sigil, everything above it within 1.5 m is pushed onto it, fading out over the next 1 m so there is no step or crease where the facet meets the dome) and the **copper hammer sigil is inlaid flush** in it (top 6 mm above the facet, against z-fighting; the facet is flat to 9 mm under the whole sigil). Same size as option a (1.72 m), so it reads at default zoom. No deck panel. Tried and dropped: a fill to a high plane (built a box-like plateau); a shallower cut (45th percentile, 0.15 m more crest, but the sigil stood 10 cm proud at one corner and showed a dark wall); filling just the low corner (made a steep ledge that took the bright copper of the crest band). SPEC `emblem_place: inlay`, `inlay_h`, `inlay_level_pct`, `inlay_cut_r`, `inlay_fall` (`inlay_fill` off) |
| Bands | each band's vertical profile straightened between its top and bottom edge (`band_flatten` 0.8), lips kept. Also fixed: in v7.3 the seam bevel had collapsed (tiny edges from the band cuts made the global overlap clamp shrink every bevel to nothing, and the cleanup then dropped the custom normals), so the bands were smooth-shaded across their facets: the "stacked tyres" look. Now vertices near a cut are snapped onto it, near-duplicates merged (shortest edge 4.8 cm), normals are rebuilt after the cleanup (weighted normals, sharp seams kept), and the build stops if the custom normals are ever lost |
| Front | plain banded armour: no viewports, slits, seams or panel lines (the ember lights stay on the chin) |
| Lights | lenses face mostly forward (35 % of the chin's surface normal): one sideways chin facet had turned a lens sideways |
| Sizes | crest 0.56 m lower (the facet cut), 10.11 m tall: still taller than all vanilla frigates but the Monument (11.0 m) |

## v7.3 (2026-12-03; owner chose the dark crest B)

| Change | Detail |
|---|---|
| Base | B: oxblood crest with a bright copper band, bright copper trim (now the SPEC defaults). Chosen because the copper crest read like the Fremen Altar's dome at the farthest zoom |
| Front | no panel, no window, no face emblem. The body is cut into **stacked horizontal armour bands** (seams at z 7.35 / 6.05 / 4.75 / 3.45 m): each band flares out towards its bottom edge and laps over the next with a 0.12 m lip (step 0.32 m), the chin is the last band. Each horizontal slice is scaled about its own centre so the facets stay flat; lip faces are their own plates (seams). SPEC `front`, `band_z`, `band_flare`, `band_lip`. Reference: the owner's banded image (crest colour and sheen ignored) |
| Crest | width trimmed (x 0.86, blended in over 1 m) so it is closer to the banded body. SPEC `crest_trim` |
| Oxblood | matte paint: roughness 0.78, metallic 0.12 (no pink highlights). SPEC `oxblood_rough`, `oxblood_metal` |
| Lights | ember orange #E87024 instead of blue. SPEC `light_colour` |
| Emblem options | identical builds apart from the emblem (SPEC `emblem_place`): **a** `top`: copper hammer sigil on a flat dark deck panel on the crest (the Kraken's deck emblem); **b** `badge`: a raised bright-copper block on the crest's front corner (the one the game camera faces) with a dark sigil (the Cronos's gold block); **c** `flank`: small dark sigils on bright-copper plaques behind each figure-8 (the Overlord's small side emblem; there is no copper hull at that spot, so each has its own plaque; they show from the side and rear, not from the usual 3/4-front camera); **d** `none` (Altar, Monument, Folder Relay) |
| Scripts | `61_sheets.py --letter X --var <preview> <letter> <label>` (any number of options) adds `06_options_tq_front.png`; `10_render.py --set TV,TV2,TV3,TV4` lines up four |

## v7.2 (2026-12-02; owner's notes on v7.1, guns kept)

| Change | Detail |
|---|---|
| Emblem | the **hammer sigil** (`house_thorvald/images/thorvald_sigil.webp`), now canon in `house_thorvald/art_direction.md` (gear-and-star superseded). Redrawn as vectors in `46_sigil.py`; the model uses style `simple` (the spiral as one bold hook) because the original's spiral is gone below ~20 px; at default zoom only the hammer outline reads. Painted dark gunmetal (#23201C) on the plate, raised 1.5 cm, no glow. SPEC `emblem`, `sigil_style`, `sigil_h`, `emblem_colour` |
| Face | no glow: the glass is now a **flat plate in the house copper** (#B26E3C) inside the kept frame, like the vanilla frigates' colour fields, with **grey accent lines** (#8E9196): an inset outline and two bars each side of the haft. SPEC `face` (`flat` / `glass`), `accent_lines` |
| Crest variants | **A** (built, main files): copper crest, as v7.1. **B** (`03_blender/variant_B_dark_crest/`): crest top oxblood (#652929), a bright copper (#D8894A) band round the crest sides, bright copper figure-8 rims and frame top. Both are in the game-camera lineup (`34_sheets_v7_2/03_LINEUP_ingame_camera.png`). SPEC `crest_style`, `trim`, `frame_copper` |
| Guns, everything else | as v7.1 |
| Scripts | `50_bake.py` takes an optional output folder (variant bakes); `61_sheets.py --b <preview dir> <label>` puts a second ship (key TV2) in every sheet |

## v7.1 (2026-12-02, same builder; owner's notes on v7)

| Change | Detail |
|---|---|
| Palette | oxblood and the "by eye" colours are intended parts of the palette (owner). Copper-bronze **#BF8A50** (picked): emblem and figure-8 rims. Ember orange **#E87024** (the Thorvald infantry recolour value): glass glow. Oxblood **#652929** (the Thorvald ship/frigate builder value): glass edge and figure-8 recesses. Copper 0xB26E3C and gunmetal as v7.0. Rust-brown #48241A not used (cloth only). Card: `02_progress_photos/23_baked_v7_1/palette_v7_1.png`. SPEC `palette` |
| Emblem | the three triangles were too close to a well-known emblem. Now the **canon house emblem** from `house_thorvald/art_direction.md` ("Emblem (canon)": a gear ring with a star inside, as on the councillor banner): 10-tooth gear, five-point star, raised geometry, glowing copper-bronze. SPEC `emblem` (`gear_star` / `triangles`). Note: `house_thorvald/images/thorvald_sigil.webp` shows a different emblem (hammer and swirl); it is not in the image index and the art direction page names the gear and star as canon |
| Guns | barrels about a third of their visible length (2.6 → 1.25 m from the drum centre, about 0.7 m showing) and thicker (Ø 0.54 → 0.72 m), short and stubby; drums taller (0.32 → 0.5 m) to carry them |
| Everything else | as v7.0. `specs/v7_0.json` rebuilds v7.0 (the barrel collar length differs slightly) |

## v7: surface pass (2026-12-02, `08_scripts/42_build_v7.py`)

Owner's brief: keep the silhouette, size and stance; make the surface read as a few large smooth armour plates with soft bevels;
framed recessed glass panel with a crisp emblem; clean twin barrels in figure-8 housings, 1.5 to 2 times larger; remove the light
outline lines and the spindly lower parts; keep the blue lights; House Thorvald colours.

**Why v6 looked crumpled** (`02_progress_photos/16_v7_diag/diag_layers.jpg`, script `70_diag_shading.py`): the baked normal map
(Kraken plating box-projected + plate-rim triangles: 34 % of texels bent more than 10°), a random value on every triangle plus light rim
lines in the albedo, and flat shading of a decimated hull. v7: 1.1 % of texels over 10° (the rest is the flat map of a smooth mesh).

| Change | How |
|---|---|
| Plates | hull flattened under the panel, decimated to 360 tris (the concept is a low-poly faceted hull, so seams become long straight lines), facets grouped into 93 plates by normal (14°), plate interiors pulled flat; sharp edges and a 2-segment soft bevel (7 cm) only on seams; everything else smooth-shaded; zero-area bevel slivers dissolved |
| Paint | one value per plate (±7 %), soft top light; no Kraken overlay, no pointiness edges, no rim lines |
| Panel | flat glass in a raised (12 cm), bevelled gunmetal frame; glass = house copper, glowing at the centre and darkening to the frame; emblem (three-part triangle) as raised geometry, brightest copper |
| Cannons | per side one figure-8 plate (two circles, filleted waist, copper rim, recessed dark centre), fitted to the hull side; breech drum in each circle; clean barrel: collar, slightly tapered tube, muzzle sleeve, dark bore. R 1.05 m (v6 rings 0.70 m), barrel Ø 0.54 m, 2.6 m long |
| Removed | Monument rings, caps, chin cone; Overlord barrels, light plates, backplates; Cronos chin rib; Kraken overlay |
| Lights | round blue lenses in gunmetal rims, on the lower front |
| Colours | copper 0xB26E3C (data.cdb faction `Thorvald` `color`) for glass, glow, emblem, figure-8 rims and the colour mass (crest top + the flank plate under each figure-8); gunmetal #2B2721 / #23201C (art_direction.md) for the hull; parts a step lighter. Blue lights unchanged |
| Bake fix | `50_bake.py` emission mask: a Math input was never set (0.5), so glow strength came out as the glow colour's luminance; copper glow nearly vanished. Now strength × colour brightness |

Silhouette check: `72_silhouette_diff.py` (v6 vs v7, aligned on the hull bottom): overlap 0.874 front (bigger figure-8s; rib, cone and
light blades gone), 0.961 side, 0.955 top. Plate map: `71_plate_map.py`. Copper placement: SPEC keys `copper_under_cannons`, `copper_crest`
(specs in `08_scripts/specs/`); variants A/B/C in `22_baked_v7/copper_variants.jpg`.

**Departure from the kitbash brief:** after this pass no vanilla part is left on the model. The clean figure-8s, barrels, panel frame and
lenses are modelled, because the vanilla parts could not give those shapes cleanly. The v6 kitbash (parts table below) is in `40_build.py` and `_archive/v6_baked/`.

## v6 (kept for reference)

### Vanilla parts used in v6, and where

| Area of the concept | Part | Donor (island #, see `parts_sheet.png`) | Treatment |
|---|---|---|---|
| Round cannon housings, two per side (the "8") | Ring with inner face | Monument #5 (1.27 m) × 4 | scaled 1.1, faced outwards, repainted bare metal |
| Housing back plates | Slotted disc | Monument #7 × 4 | inside each ring, repainted |
| Twin cannons | Round stepped barrel with breech | Overlord #2, #3, #4 (one used twice) | scaled 0.55, muzzle forward (-Y), repainted metal |
| Blue lights | Curved plate with a round light | Overlord #9 × 2 | red light → emissive blue, plate repainted |
| Tapering chin tip | Cone | Monument #3 | under the lower body |
| Raised side plate behind each "8" | Curved plate with an inner panel | Overlord #11 × 2 | scaled 2.1, faced outwards, sunk 0.22 m so the rings sit on it, repainted metal |
| Chin rib down the front of the lower body | Dark bar with window detail | Cronos #8 × 2 segments | stretched along the surface between two raycast points, repainted metal |
| Hull plating detail | Kraken albedo + normal | Kraken (whole atlas) | box-projected at low strength, luminance only |
| Glowing panel + emblem | painted, not a part | the concept's front view | projected from the front; emblem = the concept's three-part triangle |
| Hull shape | not a part | the concept's side and front views | volume from the two silhouettes, corners chamfered, smoothed, decimated, flat facets |

Not used, though looked at: the Cronos cannon blocks (square, gold-tipped; the concept's barrels are round), the Kraken hexagon
(a clean cut came out partial; the concept's own panel shape was more faithful).

**v6 changes (2026-12-02):** big convex facets became raised plates with a bevelled rim (inset 0.13 m, raised 0.06 m, rims painted
lighter; the panel area is kept free of rims); concave facets are split first so they can be plated. Crest overhang: the upper rear is
sheared back 0.7 m and up 0.2 m. Side backplates (Overlord #11) behind the housings, housings pushed out to sit on them. Chin rib
(Cronos #8). UVs packed tighter. Every new feature is a SPEC key in `40_build.py` (0 / null switches it off).

## How it was made (all scripts in `08_scripts/`, run with Blender 5.3 as a Python module)

1. `10_survey_donors.py`, `11_part_closeups.py`: islands, UV layouts, textured close-ups of every donor part (`donors.py` holds the helpers).
2. `20_silhouettes.py`: cuts the concept sheet into five view masks. `30_visual_hull.py`: body volume from view 1 (side) and the left half of
   view 2 mirrored (front), barrels opened away, outlines smoothed, every horizontal section chamfered (octagon), plus the panel mask.
3. `45_emblem.py`: emblem mask. `40_build.py -- <out.blend> [spec.json]`: hull (smooth, decimate to 1,400, merge flat facets, per-facet value
   variation), paint (dark neutral, lighter edges, faint Kraken plating, projected panel), parts placed by raycasting onto the hull, all repainted.
4. `48_preview.py`: front / side / 3/4 previews and the sheet next to the concept. `50_bake.py`: join, new UVs, bake albedo, metal, gloss,
   AO, emissive mask and normal to 1024 px, one material, export FBX.
5. Sheets: `gallery/vehicles/frigate_lead/scripts/10_render.py <out> --set TV --tq TV --blend TV=<baked.blend>` then `61_sheets.py`.
6. v7 instead of step 3: `42_build_v7.py -- <out.blend> [spec.json]` (then 50_bake, 48_preview, sheets as above). Checks: `70_diag_shading.py` (shading layers),
   `71_plate_map.py` (plates), `72_silhouette_diff.py` (outline against another build).

## Judgement (v7, still valid for v7.1; mine; taste calls are listed separately)

- **Surface:** reads as large smooth plates with soft bevels at every zoom; no crumple, no rim lines. The plates are the concept's kind of
  low-poly facets, but their layout comes from the decimation, not from a planned panel design.
- **Panel:** framed, recessed, glowing copper glass with a crisp emblem; the emblem stays readable at default zoom.
- **Cannons:** the figure-8s and barrels read at default zoom (they did not in v6).
- **House colour:** the copper crest makes it read as Thorvald from the game camera, the way the vanilla frigates read by their colours.
- **Weak spots:** the crest copper catches a bright specular highlight under a strong sun (preview lighting); the hull below the
  crest is plain dark gunmetal, with no secondary detail; a small dimple on the rear crest (a bevel corner); top-down it is still a plain octagon.

## For the owner to decide (taste)

- **Copper placement:** A crest + flanks (built), B flanks only, C crest only: `02_progress_photos/22_baked_v7/copper_variants.jpg`.
  My pick is A: from the game camera the crest is the biggest visible surface, so it carries the house colour, and the flank plates tie the
  cannons in. One SPEC key each to switch.
- **By-eye colours (v7.1):** copper-bronze #BF8A50 is my pick; ember #E87024 and oxblood #652929 reuse existing Thorvald values. Each is one constant at the top of `42_build_v7.py`.
- **Kitbash vs modelled:** v7 has no vanilla parts left. If you want vanilla texture detail back, the next step would be vanilla
  greebles (vents, hatches) on the plain lower hull, not the old housings.
- **How far to push the painted texture:** v7.5's layer is procedural (wear, seams, mottle, grime). It reads at the closest zoom but is plainer than the vanilla frigates' hand-painted panels and decals; a real hand-paint pass over the baked albedo (panel shapes, scratches, a few markings) is the next step if you want that level.
- **Crest height vs flush sigil:** the clean facet costs 0.56 m of crest height. `inlay_level_pct` 45 keeps 0.15 m of it but the sigil then sits proud at one corner.
- **Emblem colour on the plate:** dark gunmetal; `emblem_colour` oxblood or bronze are one switch away.

## Next steps (in order of value)

0. Game export on the Kraken rig: `RIG15_PLAN.md` (owner's go-ahead needed).

1. Planned plate seams (a few cut planes: crest band, side plate outline, chin) instead of decimation seams, plus two or three vanilla
   greebles on the lower hull.
2. A sculpted crest top (two swept ridges) and the small holes on the lower body from the concept.
3. Rig: Kraken rig 15 (see `gallery/vehicles/frigate_lead/RIG_CHECK.md`): skin to B_Body against the Kraken bind, nose to the rig's
   forward, hover height like the Kraken's, prefab muzzles at the four barrel tips (`Cannon8_*` muzzle centres).
