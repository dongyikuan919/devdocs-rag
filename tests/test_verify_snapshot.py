import json
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.verify_snapshot import SNAPSHOT, verify


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = shutil.copytree(SNAPSHOT, Path(directory.name) / "snapshot")
        self.index = self.root / "sources.json"
        self.manifest = json.loads(self.index.read_text(encoding="utf-8"))
        self.first = self.manifest["documents"][0]

    def test_checked_in_files(self):
        self.assertEqual(verify(self.root), (15, self.manifest["commit"]))

    def test_same_length_edit(self):
        path = self.root / self.first["document_path"]
        path.write_bytes(b"!" + path.read_bytes()[1:])
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            verify(self.root)

    def test_missing_original(self):
        (self.root / self.first["original_path"]).unlink()
        with self.assertRaises(FileNotFoundError):
            verify(self.root)

    def test_unlisted_document(self):
        (self.root / "documents/extra.md").touch()
        with self.assertRaisesRegex(ValueError, "unlisted file"):
            verify(self.root)

    def test_duplicate_id(self):
        self.manifest["documents"].append(self.first)
        self.index.write_text(json.dumps(self.manifest), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate entry"):
            verify(self.root)

    def test_wrong_source(self):
        self.first["source_url"] += ".old"
        self.index.write_text(json.dumps(self.manifest), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "source URL mismatch"):
            verify(self.root)

    def test_changed_license(self):
        (self.root / self.manifest["license"]["local_path"]).write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "License Git blob mismatch"):
            verify(self.root)
