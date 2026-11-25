--!strict
--[[
================================================================================
WAVE SURVIVAL - STUDIO CUSTOMIZATION & TEMPLATE GUIDE
================================================================================

1. TUNING GAMEPLAY, VISUALS & FEEL (ReplicatedStorage.Shared.Config)
   Open `Config.luau` to adjust every game value in one place without touching
   game logic:
   - Gameplay & Wave Scaling: TOTAL_WAVES, FIRST_WAVE_DELAY, INTERMISSION_SECONDS,
     RESTART_SECONDS, BASE_ENEMIES, ENEMIES_PER_WAVE.
   - Enemies: ENEMY_BASE_HEALTH, ENEMY_HEALTH_PER_WAVE, ENEMY_SPEED,
     ENEMY_SPEED_PER_WAVE, ENEMY_MAX_SPEED, ENEMY_REACH, ENEMY_DAMAGE,
     ENEMY_ATTACK_COOLDOWN, plus colors/sizes inside `Config.Enemy`.
   - Weapons / Sword: SWORD_DAMAGE, SWORD_RANGE, SWORD_COOLDOWN, SWORD_GRIP,
     plus hit-flash and spark settings inside `Config.Sword`.
   - Arena & Lighting: Dimensions, materials, and colors in `Config.Arena` and
     atmosphere settings in `Config.Lighting`.
   - HUD: Panel size, position, colors, font, and status strings in `Config.Hud`.
   - Animations & Feel: Swing timings/angles, slash arc, enemy stride/lunge,
     and death fade settings in `Config.Animation`.

2. SWAPPING A CUSTOM ENEMY MODEL (ServerStorage.Enemies.Enemy)
   By default, WaveService builds a multi-part enemy from `Config.Enemy`.
   To replace it with your own custom Model in Roblox Studio:
   a) Create a Folder named `Enemies` inside `ServerStorage` (matching
      `Config.ENEMY_TEMPLATE_FOLDER`).
   b) Place your custom enemy `Model` inside `ServerStorage.Enemies` and name
      it `Enemy` (matching `Config.Templates.Enemy`).
   c) Model requirements:
      - Must have a `PrimaryPart` set (for example `HumanoidRootPart` or Torso).
      - Must contain a `Humanoid` instance (`WaveService` sets its MaxHealth,
        Health, and WalkSpeed using `WaveMath`).
      - All non-root parts must be joined to `PrimaryPart` using
        `WeldConstraint` or `Motor6D`, with `Anchored = false`.
      - Keep the model bounding-box size within `Config.ENEMY_MAX_SIZE` so it
        fits cleanly on spawn pads and passes geometry checks.
      - Include a `Head` (or `PrimaryPart`) so the overhead health bar attaches
        cleanly above the enemy.

3. REDESIGNING THE SWORD TOOL (ServerStorage.Weapons.Sword)
   To customize the player's sword in Studio:
   a) Open `ServerStorage.Weapons.Sword` (a `Tool` matching
      `Config.WEAPONS_FOLDER_NAME` and `Config.Templates.Sword`).
   b) Keep a `BasePart` directly inside the `Tool` named `Handle`.
   c) Attach any decorative parts (Guard, Blade, Pommel, Glow) to `Handle` using
      `WeldConstraint`s, with `Anchored = false` and `CanCollide = false` so
      they do not snag on the character or arena.
   d) Build the blade pointing along the Handle's `+Y` axis (upward) and keep
      `Tool.Grip` near `Config.SWORD_GRIP` (within `Config.SWORD_GRIP_TOLERANCE`)
      so the blade points forward in-hand when equipped.

4. CUSTOMIZING THE HUD (StarterGui.WaveHud)
   To restyle the HUD in Studio:
   a) Open `StarterGui.WaveHud` (a `ScreenGui` with `ResetOnSpawn = false`,
      matching `Config.HUD_NAME`).
   b) Keep three `TextLabel` descendants with exact names and non-zero sizes:
      - `WaveLabel`    (`Config.HUD_WAVE_LABEL`)
      - `EnemiesLabel` (`Config.HUD_ENEMIES_LABEL`)
      - `StatusLabel`  (`Config.HUD_STATUS_LABEL`)
   c) You are free to rearrange frames, add `UICorner`/`UIStroke`/`UIGradient`,
      or change layout/fonts. `WaveHud.client.luau` only updates `.Text` and
      status color on those three labels from Workspace attributes.
================================================================================
]]

return {}
