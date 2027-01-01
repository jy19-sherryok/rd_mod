"""Exercise the source selectors without any game or third-party assets."""
from pathlib import Path
import runpy
import shutil
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch


class ModelSources(unittest.TestCase):
    def test_incoming_batch_cannot_replace_archived_originals(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            tools = root / "development/tools/model_probe"
            tools.mkdir(parents=True)
            for name in ("model_sources.py", "batch46_source.py", "strait_sources.py"):
                shutil.copyfile(Path(__file__).with_name(name), tools / name)
            archive = root / "development/build/model-sources"
            inbox = root / "model resources"
            for folder in (inbox, archive):
                for name in ("CHI/052D-test.skp", "US/f-22-test.zip", "parachute.zip",
                             "CHI/CN093_FPV无人机.glb", "CHI/CN093_other.glb"):
                    path = folder / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.touch()

            sources = SimpleNamespace(**runpy.run_path(str(tools / "model_sources.py")))
            with patch.dict(sys.modules, model_sources=sources):
                chi = runpy.run_path(str(tools / "batch46_source.py"))
                us = runpy.run_path(str(tools / "strait_sources.py"))

            self.assertEqual(chi["source"]("D052D"), archive / "CHI/052D-test.skp")
            self.assertEqual(list(us["SRC"].glob(us["FILES"]["F22"])), [archive / "US/f-22-test.zip"])
            self.assertEqual(sources.SCV_FPV, archive / "CHI/CN093_FPV无人机.glb")
            self.assertEqual(sources.PARACHUTE, archive / "parachute.zip")
            self.assertEqual(sources.AIRPORT.parent, archive)
            self.assertEqual(sources.SOLDIER, archive / "CHI/soldier")
            (archive / "CHI/052D-test.skp").unlink()
            with self.assertRaises(ValueError):
                chi["source"]("D052D")


if __name__ == "__main__":
    unittest.main()
