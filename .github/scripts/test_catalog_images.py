import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pyvips

import validate_catalog as catalog


class CatalogImageTests(unittest.TestCase):
    def validate_bytes(self, suffix, content):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / f"preview{suffix}"
            path.write_bytes(content)
            catalog.validate_image(path, hashlib.sha256(content).hexdigest())

    def test_decodes_animation_within_total_pixel_and_frame_limits(self):
        first = pyvips.Image.black(8, 8, bands=3).copy(interpretation="srgb")
        frames = first.join(first.invert(), "vertical")
        for suffix in (".gif", ".webp"):
            with self.subTest(suffix=suffix):
                content = frames.write_to_buffer(suffix, page_height=8)
                with patch.object(catalog, "IMAGE_PIXEL_LIMIT", 128):
                    self.validate_bytes(suffix, content)
                with patch.object(catalog, "IMAGE_PIXEL_LIMIT", 127):
                    with self.assertRaisesRegex(ValueError, "exceeds decoding limits"):
                        self.validate_bytes(suffix, content)
                with patch.object(catalog, "IMAGE_FRAME_LIMIT", 1):
                    with self.assertRaisesRegex(ValueError, "exceeds decoding limits"):
                        self.validate_bytes(suffix, content)

    def test_rejects_a_long_edge_even_with_few_pixels(self):
        image = pyvips.Image.black(catalog.IMAGE_EDGE_LIMIT + 1, 1)
        with self.assertRaisesRegex(ValueError, "exceeds decoding limits"):
            self.validate_bytes(".png", image.pngsave_buffer())

    def test_rejects_corrupt_pixels_with_valid_png_header_and_trailer(self):
        image = pyvips.Image.black(8, 8, bands=3).copy(interpretation="srgb")
        content = bytearray(image.pngsave_buffer())
        content[content.index(b"IDAT") + 5] ^= 1
        with self.assertRaisesRegex(ValueError, "invalid PNG"):
            self.validate_bytes(".png", bytes(content))

    def test_previews_in_revisions_no_longer_in_the_indexes(self):
        themes = catalog.CATALOG / "themes"
        indexed = {
            themes / entry["themeId"] / str(entry["revision"]) / "manifest.json"
            for name in ("index.json", "index-v2.json", "index-v3.json")
            for entry in catalog.load_json(themes / name)["themes"]
        }
        expected = []
        for manifest in themes.glob("*/*/manifest.json"):
            folder = manifest.parent
            if manifest in indexed:
                continue
            with self.subTest(revision=folder.relative_to(themes)):
                previews = catalog.load_json(manifest)["previews"]
                hashes = {entry["path"]: entry["sha256"] for entry in previews}
                paths = {path.relative_to(folder).as_posix(): path for path in folder.glob("previews/*")
                         if path.suffix in catalog.IMAGE_LOADERS}
                self.assertEqual(paths.keys(), hashes.keys())
                for name, path in paths.items():
                    expected.append((path, hashes[name]))
        with patch.object(catalog, "validate_image", wraps=catalog.validate_image) as validate:
            catalog.validate_historical_previews(themes, indexed)
        self.assertCountEqual([call.args for call in validate.call_args_list], expected)

    def test_candidate_validates_historical_hash_and_decodes_pixels(self):
        image = pyvips.Image.black(8, 8).pngsave_buffer()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "catalog"
            shutil.copytree(catalog.CATALOG / "schemas", root / "schemas")
            (root / "creators").mkdir()
            for name, field in (("index", "creators"), ("verified", "githubIds"), ("blocked", "accounts")):
                (root / f"creators/{name}.json").write_text(json.dumps({"schemaVersion": 1, field: []}))
            revision = root / "themes/791a6aa9-72e1-43eb-997a-7d3ce3130d1f/1"
            (revision / "previews").mkdir(parents=True)
            for name in ("index.json", "index-v2.json", "index-v3.json"):
                index = catalog.load_json(catalog.CATALOG / "themes" / name)
                (root / "themes" / name).write_text(json.dumps({**index, "themes": []}))
            for content, digest, failure in (
                (image, "0" * 64, "SHA-256 mismatch"),
                (image[:-4], hashlib.sha256(image[:-4]).hexdigest(), "invalid PNG"),
            ):
                with self.subTest(failure=failure), patch.object(catalog, "CATALOG", root):
                    (revision / "previews/test.png").write_bytes(content)
                    preview = {"path": "previews/test.png", "sha256": digest}
                    (revision / "manifest.json").write_text(json.dumps({"previews": [preview]}))
                    with self.assertRaisesRegex(ValueError, failure):
                        catalog.main()

    def test_historical_preview_cannot_read_outside_its_revision(self):
        with tempfile.TemporaryDirectory() as temporary:
            themes = Path(temporary)
            folder = themes / "theme/1"
            folder.mkdir(parents=True)
            preview = {"path": "../other.png", "sha256": "0" * 64}
            (folder / "manifest.json").write_text(json.dumps({"previews": [preview]}))
            with self.assertRaisesRegex(ValueError, "historical preview path"):
                catalog.validate_historical_previews(themes, set())


if __name__ == "__main__":
    unittest.main()
