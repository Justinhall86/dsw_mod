# Thorvald frigate, vertical concept: kitbash model (v5, 2026-12-02)

A tall, upright frigate built from the owner's vertical concept (`01_input/concept_vertical_clean.png`, the five-view sheet
with antennas, domes and hatches removed) and parts of the vanilla frigates. **Not rigged, not exported to HMD, nothing
installed**; no game or mod data was changed. Status: designed / built / not tested in game.

## Files

| What | Where |
|---|---|
| Model (one mesh, one material, textures packed) | `03_blender/Thorvald_FrigateV_baked.blend` |
| FBX (static, unrigged; textures copied to `Thorvald_FrigateV.fbm/`) | `05_fbx_export/Thorvald_FrigateV.fbx` |
| Textures, 1024 px, vanilla layout | `04_textures/Thorvald_FrigateV_Albedo.png`, `_MetallicGlossAOEmiss.png` (R metal, G gloss, B AO, A emissive), `_Normal.png` |
| Live-material builds (before baking) | `03_blender/frigate_v1..v5.blend` (+ `.json` with sizes and the parts list) |
| Sheets | `02_progress_photos/30_sheets/`: `01_LINEUP_silhouette.png`, `02_LINEUP_grey.png`, `03_LINEUP_ingame_camera.png`, `04_tq_front_back.png`, `05_vs_concept.jpg` |
| Iterations | `02_progress_photos/10_v1` … `14_v5`, `20_baked` (each has `vs_concept.jpg`) |
| Donor survey | `02_progress_photos/00_donor_survey/` (island maps, UV-over-albedo sheets, `parts_sheet.png` = every usable part, textured) |

Size 5.49 × 6.06 × 10.79 m (W × L × H) at in-game size; 3,960 triangles; 1 material; 3 textures.
For comparison: Monument 7.4 × 9.7 × 11.0 m, Folder Relay 6.3 × 6.3 × 10.8 m.

## Vanilla parts used, and where

| Area of the concept | Part | Donor (island #, see `parts_sheet.png`) | Treatment |
|---|---|---|---|
| Round cannon housings, two per side (the "8") | Ring with inner face | Monument #5 (1.27 m) × 4 | scaled 1.1, faced outwards, repainted bare metal |
| Housing back plates | Slotted disc | Monument #7 × 4 | inside each ring, repainted |
| Twin cannons | Round stepped barrel with breech | Overlord #2, #3, #4 (one used twice) | scaled 0.55, muzzle forward (-Y), repainted metal |
| Blue lights | Curved plate with a round light | Overlord #9 × 2 | red light → emissive blue, plate repainted |
| Tapering chin tip | Cone | Monument #3 | under the lower body |
| Hull plating detail | Kraken albedo + normal | Kraken (whole atlas) | box-projected at low strength, luminance only |
| Glowing panel + emblem | painted, not a part | the concept's front view | projected from the front; emblem = the concept's three-part triangle |
| Hull shape | not a part | the concept's side and front views | volume from the two silhouettes, corners chamfered, smoothed, decimated, flat facets |

Not used, though looked at: the Cronos cannon blocks (square, gold-tipped; the concept's barrels are round), the Kraken hexagon
(a clean cut came out partial; the concept's own panel shape was more faithful), Cronos trims and bars (kept for the next pass).

## How it was made (all scripts in `08_scripts/`, run with Blender 5.3 as a Python module)

1. `10_survey_donors.py`, `11_part_closeups.py`: islands, UV layouts, textured close-ups of every donor part (`donors.py` holds the helpers).
2. `20_silhouettes.py`: cuts the concept sheet into five view masks. `30_visual_hull.py`: body volume from view 1 (side) and the left half of
   view 2 mirrored (front), barrels opened away, outlines smoothed, every horizontal section chamfered (octagon), plus the panel mask.
3. `45_emblem.py`: emblem mask. `40_build.py -- <out.blend> [spec.json]`: hull (smooth, decimate to 1,400, merge flat facets, per-facet value
   variation), paint (dark neutral, lighter edges, faint Kraken plating, projected panel), parts placed by raycasting onto the hull, all repainted.
4. `48_preview.py`: front / side / 3/4 previews and the sheet next to the concept. `50_bake.py`: join, new UVs, bake albedo, metal, gloss,
   AO, emissive mask and normal to 1024 px, one material, export FBX.
5. Sheets: `gallery/vehicles/frigate_lead/scripts/10_render.py <out> --set TV --tq TV --blend TV=<baked.blend>` then `61_sheets.py`.

## Judgement (mine; taste calls are listed separately)

- **Reads like the concept?** Partly. The outline (tall body, crest, taper, chin), the hexagonal teal panel with the emblem, the twin cannons
  in round housings and the dark hull are there. Missing: the concept's big flat plates with seams, the raised side plate with its thick rim
  around the cannons, the crest's overhang and the vertical rib down the chin. Close up it reads as rough-cut stone more than plated armour.
- **Sits next to the vanilla frigates?** In height and in the game-camera thumbnails, yes: it is as tall as the Monument and the Folder Relay
  and the teal panel reads at every zoom. Top-down it is a plain chamfered octagon (the concept's width does not change much in plan), weaker
  than the vanilla top silhouettes.
- **Avoids looking like one vanilla ship?** Yes. No vanilla outline is used; the Monument contributes only small round parts.

## For the owner to decide (taste)

- **Emblem design:** I used the concept's three-part triangle. The 16-triangle version from the emblem task is still undecided.
- **Hull value:** I followed "dark neutral hull"; the concept's hull is a lighter blue-grey. Darker reads as heavier but hides the facets.
- **Cannons:** Overlord barrels instead of the Cronos cannons you suggested (round, like the concept). Easy to swap.
- **Top-down shape:** a plain octagon from above. If the frigate should read distinctively from the top camera, the crest needs to widen in plan.

## Next steps (in order of value)

1. Model the plates: inset the big front and side faces into raised plates with a rim (bevel-and-extrude on the hull), using Cronos side
   strips (#20, #21) and dark bars (#8–#12) as trims along the seams.
2. A raised side plate behind the "8" housings, and the chin rib (Cronos bar or Monument #3 stretched).
3. Crest overhang: pull the crest's rear edge back and up.
4. Tighter UV packing (the atlas has empty space) and a 2-sample AO/edge bake for crisper edges.
5. Rig: Kraken rig 15 (see `gallery/vehicles/frigate_lead/RIG_CHECK.md`): skin to B_Body against the Kraken bind, nose to the rig's
   forward, hover height like the Kraken's, prefab muzzles at the four barrel tips.
