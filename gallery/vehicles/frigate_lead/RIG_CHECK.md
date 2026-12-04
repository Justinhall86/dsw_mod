# Rig check: can revised A reuse rig 29 (RenegadeFrigate)? (2026-11-30)

Investigation only: nothing was changed. **[V]** = verified here from the files; **[I]** = my inference, not tested in game.

## What the current Thorvald frigate uses

| Item | Value | Source |
|---|---|---|
| Model rows | `Th_Frigate` and `A_Frigate` (working cdb): `rigName` 29, `inherit` RenegadeFrigate, scale 1.2, radius 10, height 5 / 6, mesh `VehMOD/Thorvald_Frigate/Prefab_Thorvald_Frigate.prefab` | data.cdb **[V]** |
| Animation folder | `props.json`: `{"hmd.animPaths": ["/Anim/RenegateFregate/"]}` (sic; the game's spelling) | 06_game_ready **[V]** |
| Clip list (`RenegadeFrigate` model row) | Run, Idle, FightIdle → `RenegadeFrigate_Run/Idle/FightIdle`; Death → `RenegadeFrigate_Death`. The mod added AirfieldIdle, Opening, Closing and Idle_Airfield, which reuse the Idle/FightIdle clips (vanilla has only the first four) | data.cdb, vanilla vs working **[V]** |
| In vanilla, rig 29 is used by | only `N_Renegade_Ship1`, whose mesh is the **Ravager** prefab. The Renegade_Frigate mesh itself is on no vanilla model row | data_vanilla_2026-11-09 **[V]** |

## What rig 29 and its clips expect from a model

**Skeleton** **[V]** (HMD skin of Renegade_Frigate and of the installed Thorvald HMD, identical):
- `B_ROOT`: root joint, rotated 90° about X (Y-up HMD data into the Z-up game).
- `B_Body`: child of B_ROOT. Bind pose: 1.315 m up and turned 90° about the vertical. The installed Thorvald HMD copies it exactly.
- No other bones. Everything is skinned to `B_Body` (the cruiser export skins 100% to B_Body: CLAUDE.md, `50_export_fbx.py`).

**Clips** **[V]** (decoded with the toolkit's `hmd_anim.py`):

| Clip | Frames (30 fps) | What moves |
|---|---|---|
| Idle, Run, FightIdle | 201, loop | Only `B_Body`: height 1.315 to 1.447 m (a 13 cm hover bob) and about ±1.4° of pitch/roll rock. Its rotation stays at the bind's 90° |
| Death | 91 | Tracks named `RIG_ROOT` and `RIG_Body` (fall of 5.7 m, 34° tilt). **Those names do not exist on the skeleton** |

So on this rig:
- **Hover motion** is just the B_Body bob/rock in the clips. The unit row adds `rotationSpeed` 0.5 and `rotatingTilt` −2 (turn speed and a lean while turning) **[V that the props exist; I what the engine does with them]**.
- **Death:** the clip's bone names don't match, so the ship most likely does not fall or tilt; only the death FX play **[I: Heaps matches animation objects to bones by name]**.
- **Missing clips:** there is no Spawn clip (other frigates drop in from 56 to 85 m) and no AttackRange clip **[V that they are missing; I what the engine does instead: probably keeps the current loop]**.
- **Deploy:** the Thorvald unit is a Cronos clone with a deploy ability (`deployAbility TFrigateDeploy`). Deploying already logs `Null access .subObjectAnim` (engine notes, 2026-11-12 playtest) **[V that it is logged; cause not traced]**.

**Where weapon fire comes from** **[V]**: the attack combo `Th_Frigate_Attack` fires 5 missiles from prefab objects named
`MuzzleA`, `MuzzleB`, `MuzzleC`, `MuzzleD`, `MuzzleE`. The prefab also has `MuzzleA_2..4` / `MuzzleB_2..4` (the Kraken attack's names, for the
`A_Frigate` slot). They sit under the model node in a `Muzzles` group. Their coordinates are B_Body-local (CLAUDE.md; verified by the earlier round trips, not by me).

**Where engine and other FX come from** **[V]**: the unit's effect events attach to the bone name `"B_Body"`:
- the reactor (`Fx/Vehicle/Ships/Thorvald/FX_Thorvald_Reactor.fx`, emitters `ReactorL`/`ReactorR` at x = ±1.21 placed for the cruiser's stern);
- death (`FX_Chronos_Death` on B_Body, plus a floor FX with no attachment);
- heal and spawn.

So FX positions are offsets from B_Body, written for the current hull.

**Names the game relies on** **[V]**:
- `B_Body` (FX attachment) and the bind pose;
- `MuzzleA`–`MuzzleE` (+ `MuzzleA_2..B_4` if the A_Frigate row keeps the Kraken attack);
- the HMD material name = the key in `materials.props`;
- the prefab path on the model row;
- the animation folder in `props.json`;
- unit ids `TH_*` (CLAUDE.md).

## Answer

**Yes, a mesh shaped like revised A can reuse rig 29 and its animations.** Rig 29 is a root plus one body bone, and A has no moving parts.
It is the same job the cruiser went through. A new mesh would have to match:
1. **Skeleton and bind:** skin the whole mesh 100% to `B_Body` and export against the Renegade bind (the cruiser's `50_export_fbx.py` → `51_convert_vehicle.py`
   → `53_fix_bind.py`). The toolkit writes a wrong B_Body bind unless 53 fixes it (CLAUDE.md).
2. **Nose direction:** in the Renegade frame (nose = raw −Z, which is +X in the round-trip Blender frame). The blockouts face −Y, so turn them 90° before export.
3. **Pivot and height:** the model sits relative to B_Body at 1.32 to 1.45 m. Keep the hull's height over the origin like the cruiser's (with the rest pose applied, its bottom is about 0.45 m above
   the origin in mesh units), or it will hover lower or higher than the other frigates **[I]**.
4. **Scale:** the blockouts are built at in-game size. Either divide by the row's 1.2, or set the row's scale to 1.
5. **Muzzles:** move `MuzzleA`–`E` to the new barrel tips. Revised A has 4 barrels and the attack wants 5 names, so one name doubles up (the cruiser already does this).
6. **Reactor FX:** move the emitters in `FX_Thorvald_Reactor.fx` to the new engine cap. It is one round cap at the stern, not two drums, so it is probably one emitter.
7. **Row values:** `radius`/`height` (10 / 5) still fit a 13.4 × 8.4 m ship **[I]**.

What reusing rig 29 does **not** fix (true for the current cruiser too): no spawn descent, no attack clip, a death clip that targets missing bones, and the deploy error.

## If those gaps matter: the smallest alternative

**The Kraken rig (rig 15, `inherit Kraken`, `/Anim/Kraken/`)** **[V for the files; I that it works for this mesh]**:
- **Skeleton:** the same two bones (`B_ROOT`, `B_Body`), so the mesh and muzzles carry over unchanged.
- **Clips:** a complete set: Idle, Run, FightIdle, AttackRange, Death (with `startFall`/`endFall` events) and Spawn (a 58 m drop, `endFall`). Only `B_Body` moves.
- **The catch:** Kraken's B_Body bind is different (0.97 m up, offset 2.36 m along the body, no 90° turn in the bind), so the mesh must be re-exported against the Kraken HMD.
  A cdb row change alone would put the ship in the wrong place.
- **Precedent:** the earlier Thorvald frigate versions went into the `A_Frigate` slot, which is `inherit Kraken` in vanilla (HANDOFF.md's header still says so).

Not recommended as the base: Chronos (rig 20) is the only frigate rig with deploy clips, but they move door and cannon bones
(`B_Door03` slides 10.5 m), so revised A would need a sliding deck part. The other vanilla frigates have extra bones for their own parts (Wraith rings and gas tubes, Monument turbines,
Overlord `B_Body_Broken`, Altar fabric strips, Folder Relay `JNT_*`).

Rigs are picked by the `rigName` enum index on the model row; a brand-new rig is not an option without new animation files **[I]**.
