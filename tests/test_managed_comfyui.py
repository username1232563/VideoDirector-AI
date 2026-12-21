import tempfile
import unittest
from pathlib import Path

from app import managed_comfyui


class ManagedComfyUITests(unittest.TestCase):
    def test_finds_official_portable_layout(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "ComfyUI_windows_portable"
            (root / "python_embeded").mkdir(parents=True)
            (root / "ComfyUI").mkdir()
            (root / "python_embeded" / "python.exe").write_bytes(b"test")
            (root / "ComfyUI" / "main.py").write_text("# test", encoding="utf-8")
            self.assertEqual(managed_comfyui._find_portable_root(Path(temp)), root)

    def test_rejects_incomplete_archive_layout(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "ComfyUI").mkdir()
            with self.assertRaises(RuntimeError):
                managed_comfyui._find_portable_root(root)


if __name__ == "__main__":
    unittest.main()
