--!strict
--[[
================================================================================
WAVE SURVIVAL - STUDIO CUSTOMIZATION & TEMPLATE GUIDE
================================================================================

This is a TEMPLATE, not a finished game. Every number, name, color and text you
may want to change is a value in Config or a field in a catalog entry. No file
under src/ has a gameplay number written into its logic.

WHERE THINGS LIVE
  ReplicatedStorage.Shared.Config           values, one file per system
  ReplicatedStorage.Shared.Catalog          content, one file per entry
  ReplicatedStorage.Shared.EnemyVariants    enemy behaviour modules
  ReplicatedStorage.Shared.WeaponVariants   weapon attack modules (Sweep today)
  ServerStorage.Weapons                     the Tools, built from the entries
  StarterGui.WaveHud                        the HUD, built by the build script
  Workspace                                 the lobby and one Model per arena

1. VALUES (ReplicatedStorage.Shared.Config)
   Config is a folder of files merged by Config/init.luau, so you read every
   name as Config.NAME. Each field has a comment with its meaning, unit and
   normal range and is marked -- EDIT:.
   - Config/Shared.luau    instance names, tags, attribute names, state strings
   - Config/Wave.luau      wave timing, plus the HUD texts and label formats
   - Config/Combat.luau    STARTING_WEAPONS, hit flash and hitmarker values, the
                           weapon limits (WEAPON_MIN_PARTS, WEAPON_MAX_PARTS,
                           WEAPON_MAX_LENGTH) and the swing values
                           (SWING_REHIT_SECONDS, WEAPON_TRAIL_NAME,
                           ATTR_WEAPON_HIT, SLAM_GROUND_TOLERANCE)
   - Config/Match.luau     lobby, countdown, results and arena spacing
   - Config/Remotes.luau   remote names and the minimum interval between calls
   - Config/Progress.luau  saved data names and save settings
   To add a value, add a field to the file of that system. To add a whole
   system, add one Config file: init.luau finds it by itself, so no list needs
   editing.

2. CONTENT (ReplicatedStorage.Shared.Catalog)
   One entry is one file. A loader reads every other ModuleScript in its own
   folder, so adding a thing means adding a file, never editing a list.
   - Enemies: id, variant, health, speed, style, params
   - Weapons: id, toolName, variant, damage, cooldown, unlockLevel, look,
              swing, params
   - Waves:   id, order, groups, healthMultiplier, speedMultiplier
   Modes and arenas are catalog entries too; their fields are in the contract
   slice of their phase. A bad entry prints one message with the file name and
   the field and is skipped, and the other entries still load.

3. WEAPONS (entry fields in src/shared/Catalog/Weapons)
   A weapon is welded primitive parts, built from its entry by the build script
   in Studio. Do not hand-edit the Tool: the next force rebuild replaces it from
   the entry, so a hand edit is lost.
   - look.parts: the parts, part 1 being the Handle. Each part has shape (Block,
     Cylinder, Ball, Wedge), size {x,y,z}, offset {x,y,z} from the Handle,
     rotation {x,y,z}, color, material and hit (true on the parts that hurt).
     Model the blade along -Z: forward is -Z, right is +X, and a negative
     rotation about Y turns clockwise seen from above.
   - look.grip: offset and rotation of the Handle in the hand when the Tool is
     held. The build script sets Tool.Grip from it.
   - look.trail: baseOffset and tipOffset, two points on the edges of the hit
     part. A Trail named Config.WEAPON_TRAIL_NAME is built between them and the
     swing turns it on, so put both points on the edge that sweeps: that is the
     swoosh, and it should cover the area the hit part passes through.
   - swing.duration in seconds (at most the entry cooldown) and swing.keyframes,
     a list of {t, pose {offset, rotation}, shoulder}. t runs from 0 to 1, pose is
     the Handle relative to the character root, and the values between keyframes
     are interpolated. Two keyframes in a row may differ by at most 120 degrees;
     a full turn needs a keyframe every 90 degrees.
   - limits: Config.WEAPON_MIN_PARTS, WEAPON_MAX_PARTS and WEAPON_MAX_LENGTH
     (the longest side of the whole model) are checked when the catalog loads.
     WorldTest also checks the built Tools; its grip tolerance is a local
     GRIP_MAX_OFFSET constant of 10 degrees inside the test script, not a value
     in Config.
   A hit lands when a hit part touches an enemy, on the frame it touches, and a
   swing can hit the same enemy again after Config.SWING_REHIT_SECONDS. The
   damage of a hit is the entry damage times the player's damage attributes.
   The variants are in src/shared/WeaponVariants: Sweep does the swing, the
   optional slam and the re-hit timing. A new attack style is one new module
   there with the same activate and validate functions.
   params holds the numbers of the variant. A Hammer adds params.slam with a
   radius, a damage and a color, and the slam happens only when the head touches
   the ground: a weapon that never touches the ground never slams.

4. ENEMIES (entry fields in src/shared/Catalog/Enemies, own model optional)
   An enemy is built in code from its entry. To use your own model, put a Model
   in ServerStorage, inside the folder named Config.ENEMY_MODELS_FOLDER_NAME,
   and name the Model after the enemy id (for example Slasher). Every enemy that
   uses that id then uses your model; leave the folder out and the default look
   from the entry is used.
   The Model needs a Humanoid and a PrimaryPart, and its other parts must be
   welded to the PrimaryPart with WeldConstraint or Motor6D and be Anchored
   false. Keep CanCollide false on the parts that do not need to be walked on.
   Health, speed and reach still come from the entry, so a model changes the
   look and not the fight.
   An armed enemy carries a weapon table in its entry: the same fields as a
   weapon entry, without id, toolName, unlockLevel and cooldown. It hurts a
   player only when that weapon touches the player, and it holds the weapon at
   IdleWeld until it swings.

5. THE HUD (StarterGui.WaveHud)
   The build script creates a ScreenGui named Config.WAVE_HUD_NAME with
   ResetOnSpawn false and three TextLabels:
     Config.WAVE_LABEL_NAME     "Wave 3 / 5", or "Wave 3" in an endless mode
     Config.ENEMIES_LABEL_NAME  the enemies left
     Config.STATUS_LABEL_NAME   the state text
   The client script writes only Text and the ScreenGui's Enabled: the HUD is
   shown during a round and during the results, and hidden in the lobby and
   during the countdown. Every label needs a Size that is not zero on both axes,
   set with Scale so it fits any screen; a label with no size shows nothing even
   when its text is right. Keep the three names, because the client finds the
   labels by name.
   You may add frames, UICorner, UIStroke, UIGradient and your own layout. The
   texts and the label formats are values in Config/Wave.luau.
================================================================================
]]

return {}
