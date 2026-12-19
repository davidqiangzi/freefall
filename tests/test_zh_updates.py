"""Offline checks for the production HTTPS channel with disposable signing keys."""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path[:0] = [str(Path.cwd() / "src"), str(Path.cwd() / "tests")]
from fake_github import keygen, manifest_for, sign
from freefall import update


class ChineseRelease(unittest.TestCase):
    def setUp(self):
        self.key, self.pub = keygen()
        self.feed = update.Feed()
        self.assertEqual(self.feed.repo, "davidqiangzi/freefall")
        self.release = dict(tag_name="zh-v0.3.1", draft=False, prerelease=False,
                            assets=[dict(name=name) for name in (update.MANIFEST_NAME, update.SIGNATURE_NAME, update.ZH_ASSET)])
        self.data = manifest_for("0.3.1", {"macos-arm64": b"test image"})
        self.data["assets"]["macos-arm64"]["name"] = update.ZH_ASSET
        self.data.update(tag=self.release["tag_name"], notes_url=self.feed.releases_page + "/tag/zh-v0.3.1")

    def check(self, current="0.3.0"):
        raw = json.dumps(self.data).encode()
        responses = [json.dumps([self.release]).encode(), raw, sign(self.key, raw)]
        with patch.object(update, "fetch", side_effect=responses), patch.object(update, "load_keys", return_value=[self.pub]):
            return update.check(current, "macos-arm64", self.feed)

    def test_upgrade(self):
        self.assertEqual(self.check()["tag"], "zh-v0.3.1")
        self.assertEqual(self.check("0.3.1")["status"], "up_to_date")
        self.assertEqual(self.check("0.3.2")["status"], "up_to_date")

    def test_skip_unpublished_and_official(self):
        for changes in [dict(draft=True), dict(prerelease=True), dict(tag_name="v9.0.0")]:
            with patch.dict(self.release, changes):
                self.assertEqual(self.check()["status"], "up_to_date")

    def test_wrong_key(self):
        self.key, _ = keygen()
        with self.assertRaises(update.UpdateError):
            self.check()

    def test_wrong_asset(self):
        self.data["assets"]["macos-arm64"]["name"] = "Freefall-macOS.dmg"
        with self.assertRaises(update.UpdateError):
            self.check()

    def test_wrong_notes(self):
        self.data["notes_url"] = "https://github.com/walidboulanouar/freefall/releases/tag/v0.3.1"
        with self.assertRaises(update.UpdateError):
            self.check()


if __name__ == "__main__":
    unittest.main()
