import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from paper_perf import InputError, paper_yaml, plan


class ProfileTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.server = Path(temporary.name)
        (self.server / "config").mkdir()

    def write(self, name, text):
        path = self.server / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_fragment_profiles_are_complete(self):
        balanced = plan("balanced", None, [])["settings"]
        compact = plan("compact", None, [])["settings"]
        self.assertEqual(len(balanced), 6)
        self.assertEqual(len(compact), 6)
        for wider, tighter in zip(balanced, compact, strict=True):
            self.assertEqual(wider["setting"], tighter["setting"])
            self.assertGreater(wider["recommended"], tighter["recommended"])

    def test_report_only_exposes_valid_allowlisted_values(self):
        properties = self.write("server.properties", "view-distance: 10\nsimulation-distance=6\nmotd=InvisibleExample\n")
        global_file = self.write("config/paper-global.yml", "chunk-loading-basic:\n  player-max-chunk-generate-rate: -1.0\n"
                                 "  player-max-chunk-send-rate: PrivateExample\nelsewhere:\n  sample: HiddenExample\n")
        worlds = self.write("config/paper-world-defaults.yml", "chunks:\n  max-auto-save-chunks-per-tick: 24\n")
        before = [path.read_bytes() for path in (properties, global_file, worlds)]
        result = plan("balanced", self.server, [])
        self.assertEqual([entry["current"] for entry in result["settings"]], [10, 6, -1.0, None, "invalid", 24])
        self.assertFalse(result["settings"][1]["change"])
        for private in ("InvisibleExample", "HiddenExample", "PrivateExample"):
            self.assertNotIn(private, json.dumps(result))
        self.assertEqual(before, [path.read_bytes() for path in (properties, global_file, worlds)])

    def test_present_world_overrides_are_reported_by_order(self):
        first = self.write("world-one.yml", "chunks:\n  max-auto-save-chunks-per-tick: 32\n")
        other = self.write("world-two.yml", "chunks:\n  prevent-moving-into-unloaded-chunks: false\n")
        self.assertEqual(plan("compact", None, [first, other])["world_overrides"], [{
            "input": 1, "setting": "chunks.max-auto-save-chunks-per-tick", "current": 32,
        }])

    def test_aliases_duplicates_and_malformed_yaml_fail(self):
        for text in ("chunks: 1\nchunks: 2", "chunks: &x [*x]", "chunks: [wrong"):
            with self.subTest(text=text), self.assertRaises(InputError):
                paper_yaml(text)

    def test_missing_file_error_does_not_disclose_path(self):
        result = subprocess.run(
            [sys.executable, "-m", "paper_perf", "compact", "--server", str(self.server)],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("server.properties", result.stderr)
        self.assertNotIn(str(self.server), result.stderr)
