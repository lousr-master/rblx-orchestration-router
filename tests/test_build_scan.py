import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import orchestrate  # noqa: E402


class BuildScanTests(unittest.TestCase):
    def test_read_only_require_of_shared_is_allowed(self):
        cases = [
            # handle on Shared, used only in the require (the contract's form)
            'local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")\n'
            'local Arenas = require(Shared:WaitForChild("Catalog"):WaitForChild("Arenas"))\n',
            # handle on the service itself, used only in the require
            'local ReplicatedStorage = game:GetService("ReplicatedStorage")\n'
            'local Arenas = require(ReplicatedStorage.Shared.Catalog.Arenas)\n',
            # inline, no local at all
            'local Arenas = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared")'
            ':WaitForChild("Catalog"):WaitForChild("Arenas"))\n',
            # two modules from the same handle
            'local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")\n'
            'local Arenas = require(Shared.Catalog.Arenas)\n'
            'local Weapons = require(Shared.Catalog.Weapons)\n',
            # service handle first, Shared built from it
            'local ReplicatedStorage = game:GetService("ReplicatedStorage")\n'
            'local Shared = ReplicatedStorage:WaitForChild("Shared")\n'
            'local ArenaCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Arenas"))\n',
            # one require through the service handle
            'local ReplicatedStorage = game:GetService("ReplicatedStorage")\n'
            'local ArenaCatalog = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Catalog"))\n',
            # dot access on game
            'local ArenaCatalog = require(game.ReplicatedStorage.Shared.Catalog.Arenas)\n',
            # a comment that names the service is not a use of it
            '-- read-only: this file creates nothing in ReplicatedStorage\n'
            'local ArenaCatalog = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared")'
            ':WaitForChild("Catalog"):WaitForChild("Arenas"))\n'
            'print(ArenaCatalog.count())\n',
        ]
        for text in cases:
            with self.subTest(text=text):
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
            # require outside Shared
            'local m = require(game:GetService("ReplicatedStorage"):WaitForChild("Elsewhere"))\n',
            # the other three services
            'local s = game:GetService("ServerScriptService")\n',
            'local p = game:GetService("StarterPlayer")\n',
            'local c = game:GetService("StarterPlayerScripts")\n',
            # script creation and edits
            'local s = Instance.new("Script")\ns.Source = "print(1)"\n',
            'local m = Instance.new("ModuleScript")\n',
            # require something else through the service handle
            'local ReplicatedStorage = game:GetService("ReplicatedStorage")\n'
            'local m = require(ReplicatedStorage:WaitForChild("Elsewhere"))\n',
            # write through a Shared handle built from the service handle
            'local ReplicatedStorage = game:GetService("ReplicatedStorage")\n'
            'local Shared = ReplicatedStorage:WaitForChild("Shared")\n'
            'Shared.Catalog.Arenas:Destroy()\n',
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertTrue(orchestrate.scan_build_script(text))


if __name__ == "__main__":
    unittest.main()
