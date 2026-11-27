import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import orchestrate  # noqa: E402


class BuildScanTests(unittest.TestCase):
    def test_reading_the_catalog_is_refused(self):
        # Studio's execute_luau refuses require, so no spelling of it can work: all of these are refused
        # with a message that says why, and the build script has to inline the values instead.
        cases = [
            # handle on Shared
            'local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")\n'
            'local Arenas = require(Shared:WaitForChild("Catalog"):WaitForChild("Arenas"))\n',
            # handle on the service itself
            'local ReplicatedStorage = game:GetService("ReplicatedStorage")\n'
            'local Arenas = require(ReplicatedStorage.Shared.Catalog.Arenas)\n',
            # inline, no local at all
            'local Arenas = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared")'
            ':WaitForChild("Catalog"):WaitForChild("Arenas"))\n',
            # service handle first, Shared built from it
            'local ReplicatedStorage = game:GetService("ReplicatedStorage")\n'
            'local Shared = ReplicatedStorage:WaitForChild("Shared")\n'
            'local ArenaCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Arenas"))\n',
            # dot access on game
            'local ArenaCatalog = require(game.ReplicatedStorage.Shared.Catalog.Arenas)\n',
            # just a read, no require at all
            'local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")\n'
            'local n = Shared:GetChildren()\n',
            # the other three services
            'local s = game:GetService("ServerScriptService")\n',
            'local p = game:GetService("StarterPlayer")\n',
            'local c = game:GetService("StarterPlayerScripts")\n',
        ]
        for text in cases:
            with self.subTest(text=text):
                problems = orchestrate.scan_build_script(text)
                self.assertTrue(problems)
                self.assertTrue(any("a Rojo-managed service" in p for p in problems), problems)
                self.assertTrue(any("refuses require" in p for p in problems), problems)

    def test_comment_naming_a_service_is_not_a_use(self):
        text = (
            '-- This file creates nothing in ReplicatedStorage or ServerScriptService\n'
            'local folder = Instance.new("Folder")\n'
            'folder.Parent = game:GetService("Workspace")\n'
            'print("BUILD_OK")\n'
        )
        self.assertEqual(orchestrate.scan_build_script(text), [])

    def test_parenting_into_replicated_storage_is_refused(self):
        cases = [
            'local part = Instance.new("Part")\n'
            'part.Parent = game:GetService("ReplicatedStorage")\n',
            'local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")\n'
            'local arenas = Shared:WaitForChild("Catalog"):WaitForChild("Arenas")\n'
            'Instance.new("Folder").Parent = arenas\n',
        ]
        for text in cases:
            with self.subTest(text=text):
                problems = orchestrate.scan_build_script(text)
                self.assertTrue(problems)
                self.assertTrue(any("not allowed" in p for p in problems), problems)

    def test_source_use_is_refused(self):
        for text in ('local s = workspace.Foo.Source\n', 'local s = x\nprint(s.Source)\n'):
            with self.subTest(text=text):
                problems = orchestrate.scan_build_script(text)
                self.assertTrue(any(".Source" in p for p in problems), problems)

    def test_writes_and_script_creation_stay_denied(self):
        cases = [
            # parent a part into ReplicatedStorage
            'local part = Instance.new("Part")\n'
            'part.Parent = game:GetService("ReplicatedStorage")\n',
            # write through the Shared handle
            'local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")\n'
            'Shared.Catalog.Arenas:Destroy()\n',
            # write through the service handle
            'local ReplicatedStorage = game:GetService("ReplicatedStorage")\n'
            'ReplicatedStorage.Shared.Catalog.Arenas.Name = "x"\n',
            # script creation and edits
            'local s = Instance.new("Script")\ns.Source = "print(1)"\n',
            'local m = Instance.new("ModuleScript")\n',
            # network and data services
            'local h = game:GetService("HttpService")\n',
            'local d = game:GetService("DataStoreService")\n',
            'local f = loadstring("print(1)")\n',
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertTrue(orchestrate.scan_build_script(text))


class AttemptLogTests(unittest.TestCase):
    # The attempt log shows the first line of the failure plus a few detail lines: a lint error is
    # only a header on its first line, and the Rojo refusal carries its reason on the second.
    def test_lint_header_keeps_its_detail(self):
        err = ("Selene (lint):\nsrc/shared/Feat.luau:3:3: unused variable `x`\n"
               "src/shared/Feat.luau:9:1: undefined variable `y`\n")
        lines = orchestrate.attempt_log_lines(err)
        self.assertEqual(lines[0], "Selene (lint):")
        self.assertIn("unused variable", lines[1])
        self.assertIn("undefined variable", lines[2])

    def test_a_single_line_error_stays_one_line(self):
        self.assertEqual(orchestrate.attempt_log_lines("Studio build FAILED. x"),
                         ["Studio build FAILED. x"])

    def test_the_rojo_reason_is_its_own_line(self):
        problems = orchestrate.scan_build_script('local r = game:GetService("ReplicatedStorage")\n')
        self.assertEqual(problems[0].splitlines()[0],
                         "Build script uses a Rojo-managed service, which is not allowed. Remove it.")
        self.assertIn("refuses require", problems[0].splitlines()[1])


if __name__ == "__main__":
    unittest.main()
