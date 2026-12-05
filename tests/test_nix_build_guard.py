import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

source = Path(__file__).resolve().parents[1] / "scripts/nix-build-guard.py"
spec = importlib.util.spec_from_file_location("guard", source)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


class BuildGuardTest(unittest.TestCase):
    def test_limit_two_repeated_stalls_then_recover_and_deliver_missed_warning(self):
        both = {"niri.service", "noctalia.service"}
        samples = [set(), both, {"niri.service"}, both, both, {"niri.service"}, {"niri.service"}, {"niri.service"}]
        with tempfile.TemporaryDirectory() as directory:
            runtime = Path(directory)
            (runtime / "bus").touch()
            with (patch.object(guard, "RUNTIME", runtime),
                  patch.object(guard, "stalled_units", side_effect=samples),
                  patch.object(guard, "set_limits") as limits,
                  patch.object(guard.time, "monotonic", side_effect=[0, 3, 6, 9, 12, 15, 44, 45]),
                  patch.object(guard.time, "sleep"),
                  patch.object(guard, "session_command") as notify):
                notify.side_effect = [subprocess.TimeoutExpired("notify-send", 3)] * 3 + [
                    subprocess.CompletedProcess([], 0)]
                with self.assertRaises(StopIteration):
                    guard.monitor()
                self.assertEqual([call.args[0] for call in limits.call_args_list],
                                 [False, False, False, False, False, True, True, True, False])
                message = notify.call_args.args[0][-1]
                self.assertIn("bromsas", message)
                self.assertIn("igen", message)

    def test_two_resources_in_one_application_count_once(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            unit = root / "app.slice/kitty-test.scope"
            unit.mkdir(parents=True)
            for resource in ("cpu", "memory", "io"):
                (unit / f"{resource}.pressure").write_text(
                    "some avg10=98.00 avg60=2.00\nfull avg10=25.00 avg60=1.00\n")
            with patch.object(guard, "SESSION", root), patch.object(guard, "RUNTIME", root):
                self.assertEqual(guard.stalled_units(), {unit.name})

    def test_restore_releases_cpu_and_memory_throttles(self):
        with tempfile.TemporaryDirectory() as directory:
            group = Path(directory)
            cpu = group / "cpu.max"
            memory = group / "memory.high"
            cpu.write_text("max 100000")
            memory.write_text("max")
            with patch.object(guard, "NIX", group), patch.dict(guard.os.environ, clear=True):
                guard.set_limits(True)
                self.assertEqual(cpu.read_text(), "200000 100000")
                self.assertEqual(memory.read_text(), str(14 * 1024**3))
                guard.set_limits(False)
                self.assertEqual(cpu.read_text(), "max 100000")
                self.assertEqual(memory.read_text(), "max")
