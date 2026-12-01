import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import transform


DATA_FILES = ("repomap.json", "pes-events.json", "leapp_upgrade_repositories.repo")
KEY_NAME = "RPM-GPG-KEY-Rocky-10"
ORIGINAL_MAP = {
    "mapping": [
        {
            "source_major_version": "9",
            "target_major_version": "10",
            "entries": [
                {"source": "baseos", "target": {"default": ["almalinux10-baseos"]}},
                {"source": "sap", "target": {"default": ["almalinux10-sap"]}},
            ],
        }
    ],
    "repositories": [
        {
            "pesid": "baseos",
            "entries": [{"distro": "almalinux", "repoid": "baseos", "major_version": "9"}],
        },
        {
            "pesid": "almalinux10-baseos",
            "entries": [
                {"distro": "almalinux", "repoid": "almalinux10-baseos", "major_version": "10"}
            ],
        },
    ],
}
ORIGINAL_PES = b'{"repositories": ["baseos", "almalinux10-baseos"]}\n'
FIXTURE_KEY = b"fixture key, never used to verify packages\n"


def write_fixture(files):
    files.mkdir(parents=True, exist_ok=True)
    (files / DATA_FILES[0]).write_text(json.dumps(ORIGINAL_MAP), encoding="utf-8")
    (files / DATA_FILES[1]).write_bytes(ORIGINAL_PES)
    (files / DATA_FILES[2]).write_text("[original]\n", encoding="utf-8")


class TransformTests(unittest.TestCase):
    def test_first_run_and_rerun(self):
        with tempfile.TemporaryDirectory() as tmp:
            files, backup, gpg = (Path(tmp) / part for part in ("files", "backup", "gpg"))
            write_fixture(files)
            original = {name: (files / name).read_bytes() for name in DATA_FILES}
            with patch.multiple(
                transform, FILES_DIR=str(files), BACKUP_DIR=str(backup), GPG_DIR=str(gpg)
            ), patch.object(transform.urllib.request, "urlopen") as fetch:
                fetch.return_value.__enter__.return_value.read.return_value = FIXTURE_KEY
                transform.main()
                first = {name: (files / name).read_bytes() for name in DATA_FILES}
                transform.main()
                fetch.assert_called_once_with(transform.GPG_URL, timeout=60)

            mapping = json.loads(first["repomap.json"])
            self.assertEqual(
                mapping["mapping"][0]["entries"],
                [{"source": "baseos", "target": {"default": ["rocky10-baseos"]}}],
            )
            self.assertEqual(
                [(repo["pesid"], repo["entries"][0]["distro"]) for repo in mapping["repositories"]],
                [("baseos", "almalinux"), ("baseos", "rocky"),
                 ("almalinux10-baseos", "almalinux"), ("rocky10-baseos", "rocky")],
            )
            self.assertEqual(
                first["pes-events.json"], b'{"repositories": ["baseos", "rocky10-baseos"]}\n'
            )
            for name in (b"HighAvailability-10", b"RT-10", b"NFV-10"):
                self.assertIn(b"&repo=" + name + b"\n", first["leapp_upgrade_repositories.repo"])
            self.assertEqual((gpg / KEY_NAME).read_bytes(), FIXTURE_KEY)
            for name in DATA_FILES:
                self.assertEqual((files / name).read_bytes(), first[name])
                self.assertEqual((backup / name).read_bytes(), original[name])

    def test_missing_input_fails_before_backup_or_key_download(self):
        with tempfile.TemporaryDirectory() as tmp:
            files, backup, gpg = (Path(tmp) / part for part in ("files", "backup", "gpg"))
            write_fixture(files)
            (files / "pes-events.json").unlink()
            repomap = (files / "repomap.json").read_bytes()
            with patch.multiple(
                transform, FILES_DIR=str(files), BACKUP_DIR=str(backup), GPG_DIR=str(gpg)
            ), patch.object(transform.urllib.request, "urlopen") as fetch:
                with self.assertRaisesRegex(SystemExit, "pes-events.json not found"):
                    transform.main()
                fetch.assert_not_called()
            self.assertEqual((files / "repomap.json").read_bytes(), repomap)
            self.assertFalse(backup.exists())
            self.assertFalse(gpg.exists())


if __name__ == "__main__":
    unittest.main()
