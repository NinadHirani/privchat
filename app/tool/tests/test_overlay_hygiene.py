import importlib.util
import pathlib
import tempfile
import unittest

path = pathlib.Path(__file__).resolve().parents[1] / "setup_platforms.py"
spec = importlib.util.spec_from_file_location("setup_platforms", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class OverlayHygieneTests(unittest.TestCase):
    def test_native_files_copy_but_signing_material_does_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = pathlib.Path(tmp) / "source"
            dst = pathlib.Path(tmp) / "generated"
            src.mkdir()
            names = ["NativeActivity.kt", "fixture.jks", "fixture.KEYSTORE",
                     "fixture.p12", "fixture.pfx", "key.properties"]
            for name in names:
                (src / name).write_text("synthetic fixture", encoding="utf-8")
            module.copy_tree(str(src), str(dst))
            self.assertEqual(sorted(p.name for p in dst.iterdir()), ["NativeActivity.kt"])

    def test_generated_legacy_configuration_stops_before_overlay(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = module.ROOT
            try:
                module.ROOT = tmp
                app = pathlib.Path(tmp) / "android" / "app"
                app.mkdir(parents=True)
                gradle = app / "build.gradle.kts"
                gradle.write_text("// legacy reference: privchat-release.jks", encoding="utf-8")
                with self.assertRaisesRegex(SystemExit, "Legacy release signing config"):
                    module.android()
                self.assertEqual(gradle.read_text(), "// legacy reference: privchat-release.jks")
            finally:
                module.ROOT = original

if __name__ == "__main__":
    unittest.main()
