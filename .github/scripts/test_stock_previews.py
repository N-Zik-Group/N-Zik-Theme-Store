import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import pyvips

import validate_catalog as catalog


class StockPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image = pyvips.Image.black(862, 1920, bands=3).copy(interpretation="srgb")
        cls.content = cls.image.webpsave_buffer()

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        (self.folder / "previews").mkdir()
        self.index = {"schemaVersion": 1, "previews": []}
        for path in sorted(catalog.STOCK_PREVIEW_PATHS):
            scene = Path(path).stem.rsplit("-", 2)[0]
            self.index["previews"].append({"path": path, "role": catalog.PREVIEW_ROLES.get(scene, "other"),
                "sha256": hashlib.sha256(self.content).hexdigest(), "caption": scene})
            (self.folder / path).write_bytes(self.content)
        self.write_index()

    def write_index(self):
        (self.folder / "index.json").write_text(json.dumps(self.index), encoding="utf-8")

    def replace_first_image(self, content):
        entry = self.index["previews"][0]
        (self.folder / entry["path"]).write_bytes(content)
        entry["sha256"] = hashlib.sha256(content).hexdigest()
        self.write_index()

    def test_complete_stock_gallery(self):
        opener = Mock(wraps=pyvips.Image.webpload_buffer)
        with patch.dict(catalog.IMAGE_LOADERS, {".webp": ("WEBP", opener)}):
            self.assertEqual(catalog.validate_stock_previews(self.folder), self.index)
        self.assertEqual(opener.call_count, 64)
        for call in opener.call_args_list:
            self.assertIsInstance(call.args[0], bytes)
            self.assertEqual(call.args[0], self.content)

    def test_rejects_bad_contracts(self):
        original = copy.deepcopy(self.index)
        cases = [
            lambda d: d.update(schemaVersion=True),
            lambda d: d.update(appearance={}),
            lambda d: d["previews"].pop(),
            lambda d: d["previews"].__setitem__(1, d["previews"][0]),
            lambda d: d["previews"][0].update(path="../escape.webp"),
            lambda d: d["previews"][0].update(role="player"),
            lambda d: d["previews"][0].update(sha256="A" * 64),
            lambda d: d["previews"][0].update(caption="x" * 161),
            lambda d: d["previews"][0].update(caption=None),
            lambda d: d["previews"][0].pop("sha256"),
            lambda d: d["previews"][0].update(extra=True),
        ]
        for mutate in cases:
            with self.subTest(mutate=mutate):
                self.index = copy.deepcopy(original)
                mutate(self.index)
                self.write_index()
                with self.assertRaises(ValueError):
                    catalog.validate_stock_previews(self.folder)

    def test_rejects_modified_image(self):
        (self.folder / self.index["previews"][0]["path"]).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            catalog.validate_stock_previews(self.folder)

    def test_rejects_wrong_size_even_with_matching_hash(self):
        self.replace_first_image(self.image.crop(0, 0, 8, 8).webpsave_buffer())
        with self.assertRaisesRegex(ValueError, "862x1920"):
            catalog.validate_stock_previews(self.folder)

    def test_rejects_animation_even_with_matching_hash_and_size(self):
        frames = self.image.join(self.image.invert(), "vertical")
        animation = frames.webpsave_buffer(page_height=self.image.height, keep="none")
        # Keep the WebP animation header and only the first frame in the RIFF container.
        end = animation.rindex(b"ANMF")
        single = animation[:4] + (end - 8).to_bytes(4, "little") + animation[8:end]
        self.assertEqual(pyvips.Image.webpload_buffer(single).get_n_pages(), 1)
        for content in (animation, single):
            with self.subTest(length=len(content)):
                self.replace_first_image(content)
                with self.assertRaisesRegex(ValueError, "static"):
                    catalog.validate_stock_previews(self.folder)

    def test_rejects_invalid_or_oversized_images_even_with_matching_hash(self):
        self.replace_first_image(b"invalid")
        with self.assertRaisesRegex(ValueError, "invalid WEBP"):
            catalog.validate_stock_previews(self.folder)
        self.replace_first_image(self.content.ljust(catalog.PREVIEW_LIMIT + 1))
        with self.assertRaisesRegex(ValueError, "exceeds"):
            catalog.validate_stock_previews(self.folder)

    def test_rejects_symlinks_in_stock_paths(self):
        for name in ("index.json", "previews", self.index["previews"][0]["path"]):
            with self.subTest(path=name), patch.object(Path, "is_symlink", lambda path: path == self.folder / name):
                with self.assertRaisesRegex(ValueError, "symlink"):
                    catalog.validate_stock_previews(self.folder)

    def test_rejects_missing_asset_before_decoding(self):
        (self.folder / self.index["previews"][-1]["path"]).unlink()
        with patch.object(catalog, "validate_image") as opener:
            with self.assertRaisesRegex(ValueError, "unexpected Stock assets"):
                catalog.validate_stock_previews(self.folder)
            opener.assert_not_called()

    def test_rejects_extra_assets(self):
        (self.folder / "appearance.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "unexpected Stock assets"):
            catalog.validate_stock_previews(self.folder)

    def test_rejects_duplicate_keys_and_oversized_index(self):
        path = self.folder / "index.json"
        path.write_text('{"schemaVersion":1,"schemaVersion":1,"previews":[]}')
        with self.assertRaisesRegex(ValueError, "duplicate JSON member"):
            catalog.validate_stock_previews(self.folder)
        path.write_bytes(b" " * (catalog.STOCK_INDEX_LIMIT + 1))
        with self.assertRaisesRegex(ValueError, "exceeds"):
            catalog.validate_stock_previews(self.folder)


if __name__ == "__main__":
    unittest.main()
