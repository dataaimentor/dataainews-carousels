import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image

from scripts.validate_carousels import build_index, validate_package


def make_package(root, date="2026-12-18", size=(1080, 1350),
                 caption="📘 Comment BRIEF and I'll DM you the sources\n"
                         "Follow @dataainews for daily updates"):
    folder = Path(root) / date
    folder.mkdir(parents=True)
    for i in range(1, 5):
        Image.new("RGB", size, "#071426").save(folder / f"{i:02d}-slide.jpg",
                                               "JPEG")
    (folder / "caption.txt").write_text(caption, encoding="utf-8")
    (folder / "metadata.json").write_text(json.dumps({
        "date_ist": date, "cover_title": "Test",
        "stories": [{"subject": "x", "sources": ["https://example.com/a"]}],
    }), encoding="utf-8")
    return folder


class ValidateTests(unittest.TestCase):
    def test_good_package_passes_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = make_package(tmp)
            errors, warnings, info = validate_package(folder)
            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])
            self.assertEqual(info["slide_count"], 4)

    def test_historical_issues_are_warnings_not_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = make_package(
                tmp, size=(2160, 2700),
                caption="🚀 Data AI News\nFollow @dataaimentor for updates")
            errors, warnings, _ = validate_package(folder)
            self.assertEqual(errors, [])
            self.assertTrue(any("BRIEF" in w for w in warnings))
            self.assertTrue(any("@dataaimentor" in w for w in warnings))
            self.assertTrue(any("2160x2700" in w for w in warnings))

    def test_bad_package_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "2026-12-18"
            folder.mkdir()
            Image.new("RGB", (1000, 1000), "#000000").save(
                folder / "01.jpg", "JPEG")
            (folder / "caption.txt").write_text("x" * 2300, encoding="utf-8")
            (folder / "metadata.json").write_text("{not json", encoding="utf-8")
            errors, _, _ = validate_package(folder)
            self.assertTrue(any("not 4:5" in e for e in errors))
            self.assertTrue(any("2200" in e for e in errors))
            self.assertTrue(any("does not parse" in e for e in errors))
            self.assertTrue(any("no sources" in e for e in errors))

    def test_build_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_package(tmp, "2026-12-17")
            make_package(tmp, "2026-12-18")
            (Path(tmp) / "brand").mkdir()
            index = build_index(tmp)
            self.assertEqual(index["package_count"], 2)
            self.assertEqual(index["packages"][0]["date"], "2026-12-17")


if __name__ == "__main__":
    unittest.main()
