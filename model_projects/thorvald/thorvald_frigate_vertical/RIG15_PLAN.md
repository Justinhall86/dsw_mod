# Getting the vertical frigate into the game on the Kraken rig (rig 15): plan only

Written 2026-12-03 for v7.3; still valid for v7.4 (the main files). **Nothing here has been done**: no game file, pak or `data.cdb` was touched. **[V]** = verified from the
files; **[I]** = inference, to be checked in the game. Background: `gallery/vehicles/frigate_lead/RIG_CHECK.md` (rig 29 vs rig 15).

## Where things stand now

| Item | Value now | Source |
|---|---|---|
| Unit `TH_Frigate` | inherits `Frigate`; props `deployAbility TFrigateDeploy` (Cronos deploy), `deployTime 5`, `rotationSpeed 0.5`, `rotatingTilt -2`, `targetPitching 0`; reactor FX event → `Fx/Vehicle/Ships/Thorvald/FX_Thorvald_Reactor.fx` | `mod_files/data.cdb` **[V]** |
| Model row `Th_Frigate` | mesh `VehMOD/Thorvald_Frigate/Prefab_Thorvald_Frigate.prefab` (the cruiser), `rigName` 29, `inherit` RenegadeFrigate, scale 1.2, radius 10, height 5, audio Cronos | data.cdb **[V]** |
| Model row `A_Frigate` | the same cruiser prefab on rig 29 (vanilla: Kraken prefab, rig 15, `inherit Kraken`, scale 1.6) | data.cdb, `data_vanilla_2026-10-28.cdb` **[V]** |
| Kraken rig 15 | bones `B_ROOT` > `B_Body` only; clips Run, Idle, FightIdle, AttackRange, Death (fall events), Spawn (58 m drop); anim folder `/Anim/Kraken/`; B_Body bind 0.97 m up, 2.36 m along the body, no 90° turn | RIG_CHECK.md, data.cdb `Kraken` row **[V]** |
| Vanilla Kraken prefab | `model Kraken` > `Muzzles` group (x 0.07, y −0.21, z 3.65, rotX −90, rotY −90) > `MuzzleA`, `MuzzleA_2..4`, `MuzzleB`, `MuzzleB_2..4`; plus a `constraint` node | `model_inputs/Vehicle/Atreide/Kraken/Prefab_Kraken.prefab` **[V]** |
| Our model | static, one mesh, one material, 1024 px Albedo / MetallicGlossAOEmiss / Normal; about 5.75k tris; built at in-game size (W 4.95 × L 6.5 × H 10.1 m), nose −Y, z up, bottom at z 0 | `03_blender/Thorvald_FrigateV_baked.blend` (v7.4) **[V]** |

## Steps

The cruiser went through the same steps on rig 29 (`thorvald_frigate/08_scripts/80`–`84`). The new scripts would be adapted copies, retargeted from the
Renegade to the Kraken.

1. **Export source:** the main baked `.blend` (v7.4, sigil inlaid in the crest).
2. **Export (new `80_export_rig15.py`, from `thorvald_frigate/08_scripts/80_export_cruiser.py`):**
   - Join into one mesh with one material (already the case).
   - Turn it so the nose matches the Kraken's raw nose direction. RIG_CHECK did not record which way that is: **read it from the Kraken HMD first [to check]**.
   - Scale: keep the row's 1.6 and export at 1/1.6, or set the row to 1.0 and export at full size. Keeping 1.6 means the Kraken clips' hover bob and rock come out the size they do on the Kraken.
   - Height over the origin: put the bottom at about the Kraken's own bottom, so it hovers with the other frigates **[I]**.
   - Take world to raw data with the inverse of the **Kraken's** skin matrix, and skin 100% to `B_Body`.
   - Write the 4 barrel-tip positions (the `Cannon8_*` muzzle centres) through the same transform.
3. **Convert (new `81_convert_rig15.py`, from `81_convert_cruiser.py`)** into a **new folder** `06_game_ready/VehMOD/Thorvald_FrigateV/`. The cruiser's
   `VehMOD/Thorvald_Frigate/` stays untouched; that is what makes switching back easy.
   - Run the toolkit's `convert_fbx.py`, with the skeleton taken from the vanilla Kraken HMD (`model_inputs/Vehicle/Atreide/Kraken/Kraken.fbx`).
   - Write the RGBA textures, `materials.props` (key = the HMD material name) and `props.json` `{"hmd.animPaths": ["/Anim/Kraken/"]}`.
   - **Bind fix:** run `thorvald_ship/08_scripts/53_fix_bind.py <hmd> <Kraken HMD>`. The toolkit writes a wrong B_Body bind that would pitch or roll the ship (CLAUDE.md).
   - **Prefab:** `Prefab_Thorvald_FrigateV.prefab`, cloned from `Prefab_Kraken.prefab` (model node, `Muzzles` group, `constraint`), with the muzzles moved onto the barrel tips
     in raw HMD coordinates.
   - **Muzzle names:** the Thorvald attack `Th_Frigate_Attack` fires 5 missiles from `MuzzleA`–`MuzzleE`, so with 4 barrels one name doubles up (as on the cruiser).
     If the `A_Frigate` slot ever uses this model, also add `MuzzleA_2..4` and `MuzzleB_2..4`, the Kraken attack's names.
4. **Round-trip check (new `82_roundtrip_rig15.py`):** convert the HMD back and render it through its armature next to the vanilla Kraken (the vehicle-preview
   skill's `build()`). Both must sit level and face the same way, the muzzle points must sit on the barrel tips, and the hover height must look right next to the Kraken.
5. **FX:** the unit's FX attach to `B_Body`, and B_Body's place changes with the rig.
   - Reactor: `FX_Thorvald_Reactor.fx` puts two emitters at x = ±1.21, sized for the cruiser's stern bells. The vertical frigate has no bells, so it needs a new
     `FX_Thorvald_FrigateV_Reactor.fx`: one emitter under the chin, or a faint glow at the two ember lights **[design call]**.
   - Death and spawn FX: check their offsets against the new B_Body in the round trip.
6. **data.cdb (new `84_cdb_rig15.py` with `--dry` and `--revert`; it saves `07_data_cdb/data_BEFORE_frigateV.cdb` first):**
   - Model row `Th_Frigate`:
     - mesh → `VehMOD/Thorvald_FrigateV/Prefab_Thorvald_FrigateV.prefab`
     - `rigName` 29 → **15**
     - `inherit` RenegadeFrigate → **Kraken**
     - scale 1.2 → **1.6** (or 1.0, per step 2)
     - radius 10 → about 5, height 5 → about 10, for a 5 × 6.5 m footprint and 10.1 m height **[I: what the engine uses them for (selection, health bar, impacts) is worth a look with the hlboot skill]**
     - Audio stays Cronos.
   - **`A_Frigate` stays on the cruiser.** The vertical frigate goes on the Thorvald row only.
   - Unit `TH_Frigate`:
     - reactor FX event → the new FX file (step 5).
     - The Cronos deploy (`deployAbility`) stays as it is, though the Kraken rig has no deploy clips either. Deploying already logs `Null access .subObjectAnim` on rig 29 (RIG_CHECK).
       Whether the Thorvald frigate keeps a deploy at all is an owner decision.
   - No new rows, so the row-order rule (insert next to a vanilla sibling) does not come into play.
7. **Validate:** `cdb_validate.py --vanilla mod_files/data_vanilla_2026-10-28.cdb` (target 0 NEW), `engine_preflight.py` (0 FAIL), `mod_files/status.py`.
8. **Stage and pack (only when you ask):**
   - Copy `VehMOD/Thorvald_FrigateV/` and the new FX into the editor res tree (`C:\dsw_mod\D4XEditor\res\res\...`).
   - Build the pak from the repo (`mod_files/stage_and_pack.py`, then `repackage.py --quiet --no-launch`) and log the install in `agent_log.md`.
9. **Test in game:**
   - `game.log` must contain `[DataCache] Modified data.cdb`.
   - Check: hover height, facing, turn lean, the Spawn drop, the Death fall, muzzle flashes on the barrels, and the selection circle size.
   - Afterwards, `save_inspect.py` shows what spawned.

## What rig 15 gives over the current rig 29

- A Spawn clip (the 58 m drop-in), an AttackRange clip, and a Death clip whose bone names match, with `startFall`/`endFall`. On rig 29 the death targets bones that don't exist.
- The same two-bone skeleton, so the static mesh needs no extra rigging.

## Risks [I]

- **Rock and bob:** the Kraken clips were made for a 3 m flat ship that pivots on a B_Body 0.97 m up. A 10.1 m tower rocks about its foot, so ±1.4° (the Renegade's figure) moves the crest about 0.25 m.
  Probably fine; it shows in the first test.
- **Death fall:** the Kraken's tilt may push the tall crest into the ground before the death FX hides it.
- **Nose direction and bind:** only the round trip (step 4) proves these; the toolkit bind bug is known (CLAUDE.md).

## Switching back to the cruiser

1. `python 84_cdb_rig15.py --revert`. It puts the `Th_Frigate` row back (cruiser prefab, rig 29, `inherit` RenegadeFrigate, scale 1.2, radius 10, height 5) and the
   reactor FX path. Prefer this over copying `data_BEFORE_frigateV.cdb` back, which would undo any other cdb change made since.
2. The cruiser's files were never touched: `VehMOD/Thorvald_Frigate/` and `FX_Thorvald_Reactor.fx` stay in the res tree.
   The new `Thorvald_FrigateV` folder can stay; nothing references it then.
3. Validate, build the pak from the repo, install, and log it in `agent_log.md`.
