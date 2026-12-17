import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from TopologyInputs import device_count, save_topology


class DeviceCountTests(unittest.TestCase):
    def test_device_before_node_before_unqualified_number(self):
        for text, expected in [
            ("VLAN 20, 5-node lab with 4 ROUTERS", 4),
            ("VLAN 20, 5-node lab", 5),
            ("VLAN 20, 7   equipment", 7),
            ("3 switches, 2 hosts", 3),
            ("ring of 6", 6),
            ("ring", None),
        ]:
            with self.subTest(text=text):
                self.assertEqual(device_count(text), expected)

    def test_long_runs_are_consumed_as_a_unit(self):
        digits = "7" * 100_000
        self.assertIsNone(device_count(digits + " routers"))
        self.assertIsNone(device_count(digits + " - other"))
        self.assertEqual(device_count(digits + " unrelated, 8 nodes"), 8)
        self.assertEqual(device_count("4" + " " * 100_000 + "hosts"), 4)


class SaveTopologyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(tmp.name)
        self.folders = ("custom_templates", "saved_models")

    def test_save_and_replace(self):
        for folder in self.folders:
            path = save_topology(folder, " Lab 1-v2.0 ", {"id": 1})
            self.assertEqual(path, Path(folder, "Lab 1-v2.0.json"))
            save_topology(folder, "Lab 1-v2.0", {"id": 2})
            self.assertEqual(json.loads(path.read_text()), {"id": 2})

    def test_reject_invalid_names_before_creating_files(self):
        for folder in self.folders:
            for name in ("", "  ", ".", "..", "../other", r"..\other", "/root",
                         "nested/file", "a:b", "lab／name", "bad\x00name", "a" * 101):
                with self.subTest(folder=folder, name=name):
                    with self.assertRaises(ValueError):
                        save_topology(folder, name, {})
        self.assertEqual(list(Path.cwd().iterdir()), [])

    def test_reject_links(self):
        Path("outside").mkdir()
        Path("custom_templates").symlink_to("outside", target_is_directory=True)
        with self.assertRaises(ValueError):
            save_topology("custom_templates", "lab", {})
        Path("saved_models").mkdir()
        Path("saved_models/lab.json").symlink_to("../outside/lab.json")
        with self.assertRaises(ValueError):
            save_topology("saved_models", "lab", {})
        self.assertFalse(Path("outside/lab.json").exists())

    def test_reject_redirected_folder_even_when_not_reported_as_symlink(self):
        # Emulate a Windows junction using a redirected directory on POSIX.
        outside = Path("outside")
        outside.mkdir()
        for folder in self.folders:
            Path(folder).symlink_to(outside, target_is_directory=True)
            with self.subTest(folder=folder), patch.object(Path, "is_symlink", return_value=False):
                with self.assertRaises(ValueError):
                    save_topology(folder, "lab", {})
        self.assertEqual(list(outside.iterdir()), [])

    def test_serialization_failure_preserves_previous_save(self):
        path = save_topology("saved_models", "lab", {"id": 1})
        with self.assertRaises(TypeError):
            save_topology("saved_models", "lab", {"invalid": object()})
        self.assertEqual(json.loads(path.read_text()), {"id": 1})
        self.assertEqual(list(path.parent.iterdir()), [path])
