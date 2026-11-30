"""Tests for check_variant_params: the catalog entry and its variant module must agree on names."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import orchestrate  # noqa: E402

SHOOT = """--!strict
local Shoot = {}

function Shoot.step(enemy: Model, entry: any, players: { Player }, _dt: number)
\tlocal params = entry.params
\tif entry.params.projectileSpeed then end
\tlocal dmg = params.damage
\treturn dmg
end

function Shoot.validate(entry: any): (boolean, string?)
\tlocal p = entry.params
\tif type(p.range) ~= "number" or p.range <= 0 then
\t\treturn false, "range must be > 0"
\tend
\tif type(p.damage) ~= "number" or p.damage <= 0 then
\t\treturn false, "damage must be > 0"
\tend
\treturn true, nil
end

return Shoot
"""

SLASH = """--!strict
local Slash = {}
function Slash.step() end
function Slash.validate(entry: any): (boolean, string?)
\tif type(entry.params.damage) ~= "number" then
\t\treturn false, "damage must be a number"
\tend
\treturn true, nil
end
return Slash
"""


SWEEP = """--!strict
local Sweep = {}
function Sweep.activate(ctx) end
function Sweep.validate(data: any): (boolean, string?)
\tif type(data.params) == "table" and data.params.slam ~= nil then
\t\tlocal slam = data.params.slam
\t\tif type(slam) ~= "table" then
\t\t\treturn false, "slam parameter must be a table"
\t\tend
\tend
\treturn true, nil
end
return Sweep
"""


def entry(variant, params):
    body = "".join(f"\t\t{k} = {v},\n" for k, v in params.items())
    return f'return {{\n\tid = "E",\n\tvariant = "{variant}",\n\tparams = {{\n{body}\t}},\n}}\n'


class VariantParamTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def place_variants(self):
        self.write("src/shared/EnemyVariants/Shoot.luau", SHOOT)
        self.write("src/shared/EnemyVariants/Slash.luau", SLASH)

    def test_missing_required_key_is_an_error(self):
        self.place_variants()
        self.write(
            "src/shared/Catalog/Enemies/Shooter.luau",
            entry("Shoot", {"range": 50, "projectileSpeed": 100, "projectileDamage": 15}),
        )
        errors, _ = orchestrate.check_variant_params({}, root=self.root)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("Catalog/Enemies/Shooter.luau", errors[0])
        self.assertIn("params.damage", errors[0])
        self.assertIn("Shoot.validate", errors[0])

    def test_matching_names_pass(self):
        self.place_variants()
        self.write(
            "src/shared/Catalog/Enemies/Shooter.luau",
            entry("Shoot", {"range": 50, "projectileSpeed": 100, "damage": 15}),
        )
        errors, warns = orchestrate.check_variant_params({}, root=self.root)
        self.assertEqual(errors, [])
        self.assertEqual(warns, [])

    def test_declared_key_the_variant_never_reads_is_a_warning(self):
        self.place_variants()
        self.write(
            "src/shared/Catalog/Enemies/Shooter.luau",
            entry("Shoot", {"range": 1, "damage": 1, "lifetime": 5}),
        )
        errors, warns = orchestrate.check_variant_params({}, root=self.root)
        self.assertEqual(errors, [])
        self.assertTrue(any("params.lifetime is declared" in w for w in warns), warns)

    def test_read_key_the_entry_lacks_is_a_warning(self):
        self.place_variants()
        self.write("src/shared/Catalog/Enemies/Shooter.luau", entry("Shoot", {"range": 1, "damage": 1}))
        self.write(
            "src/shared/Catalog/Enemies/Stray.luau",
            entry("Shoot", {"range": 1}),
        )
        errors, warns = orchestrate.check_variant_params({}, root=self.root)
        # Stray is missing the damage its variant requires; that is already an error.
        self.assertTrue(any("params.damage is required" in e for e in errors), errors)
        self.assertTrue(any("params.projectileSpeed" in w or "params.damage" in w for w in warns), warns)

    def test_optional_slam_is_not_reported(self):
        self.write("src/shared/WeaponVariants/Sweep.luau", SWEEP)
        self.write("src/shared/Catalog/Weapons/Sword.luau", entry("Sweep", {}))
        errors, warns = orchestrate.check_variant_params({}, root=self.root)
        self.assertEqual(errors, [])
        self.assertFalse(any("slam" in w for w in warns), warns)

    def test_freshly_written_entry_is_checked_from_files_dict(self):
        self.place_variants()
        rel = "src/shared/Catalog/Enemies/Shooter.luau"
        errors, _ = orchestrate.check_variant_params(
            {rel: entry("Shoot", {"range": 50, "projectileDamage": 15})}, root=self.root
        )
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("params.damage", errors[0])

    def test_unrelated_task_does_not_judge_catalog_data(self):
        self.place_variants()
        self.write(
            "src/shared/Catalog/Enemies/Shooter.luau",
            entry("Shoot", {"range": 1, "projectileDamage": 1}),
        )
        errors, warns = orchestrate.check_variant_params(
            {"src/shared/Config/Wave.luau": "return {}"}, root=self.root
        )
        self.assertEqual(errors, [])
        self.assertEqual(warns, [])

    def test_entry_without_a_variant_module_is_only_a_warning(self):
        self.place_variants()
        self.write("src/shared/Catalog/Enemies/Hauler.luau", entry("Chase", {"range": 1}))
        errors, warns = orchestrate.check_variant_params({}, root=self.root)
        self.assertEqual(errors, [])
        self.assertTrue(any("no module at" in w for w in warns), warns)


if __name__ == "__main__":
    unittest.main()
