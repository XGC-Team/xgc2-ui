"""Product commands execute in their authoritative source tree."""
import contextlib
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest import mock


SCRIPT = Path(__file__).with_name("product-frontend.py")


class ProductFrontendTests(unittest.TestCase):
    def test_xgc2_build_and_test_preserve_product_source(self):
        with tempfile.TemporaryDirectory() as directory:
            product = Path(directory)
            (product / "core-xgc").mkdir()
            (product / "core-xgc/go.mod").write_text("module fixture\n")
            (product / "web").mkdir()
            source = product / "web/local-edit.tsx"
            source.write_text("preserve product edit")
            for action, command in (("build", "build"), ("test", "test:unit"), ("typecheck", "typecheck")):
                with self.subTest(action=action), mock.patch.dict(os.environ, {"XGC2_PRODUCT_ROOT": str(product)}), mock.patch.object(sys, "argv", [str(SCRIPT), "xgc2", action]), mock.patch("subprocess.run") as run:
                    run.return_value.returncode = 0
                    with self.assertRaises(SystemExit) as stopped:
                        runpy.run_path(str(SCRIPT), run_name="__main__")
                    self.assertEqual(stopped.exception.code, 0)
                    run.assert_called_once_with(["npm", "run", command], cwd=product / "web")
                    self.assertEqual(source.read_text(), "preserve product edit")

    def test_xgc2_install_prepares_shared_agent_before_web_dependencies(self):
        with tempfile.TemporaryDirectory() as folder:
            product = Path(folder).resolve()
            (product / "core-xgc").mkdir()
            (product / "core-xgc/go.mod").touch()
            (product / "web").mkdir()
            with mock.patch.dict(os.environ, XGC2_PRODUCT_ROOT=str(product)), \
                    mock.patch.object(sys, "argv", [str(SCRIPT), "xgc2", "install"]), \
                    mock.patch("subprocess.run") as run, self.assertRaises(SystemExit) as stopped:
                run.return_value.returncode = 0
                runpy.run_path(str(SCRIPT), run_name="__main__")
            self.assertEqual(stopped.exception.code, 0)
            self.assertEqual(run.call_args_list, [
                mock.call([sys.executable, str(product / "scripts/prepare-native-agent.py")], check=True),
                mock.call([sys.executable, str(product / "scripts/ensure-web-dependencies.py")], cwd=product / "web"),
            ])

    def test_package_entries_target_only_the_ground_station(self):
        scripts = json.loads((SCRIPT.parent.parent / "package.json").read_text())["scripts"]
        self.assertEqual({name: cmd for name, cmd in scripts.items() if "product-frontend.py" in cmd},
                         {f"{action}:xgc2": f"python3 scripts/product-frontend.py xgc2 {action}"
                          for action in ("install", "build", "test")})
        with mock.patch.object(sys, "argv", [str(SCRIPT), "archived-product", "build"]), \
                contextlib.redirect_stderr(io.StringIO()), mock.patch("subprocess.run") as run, \
                self.assertRaises(SystemExit) as stopped:
            runpy.run_path(str(SCRIPT), run_name="__main__")
        self.assertEqual(stopped.exception.code, 2)
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
