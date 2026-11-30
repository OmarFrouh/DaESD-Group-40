"""Check rehearsal selection and reuse without starting Camunda."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import start_demo


class StartDemoTests(unittest.TestCase):
    def test_current_run_reuses_state_and_fresh_preserves_old_state(self):
        with tempfile.TemporaryDirectory() as scratch:
            folder = Path(scratch)
            with (patch.object(start_demo, "LAUNCHER", folder),
                  patch.object(start_demo, "choose_ports",
                               side_effect=[(18200, 18500, 2000), (18210, 18510, 2010)])):
                first = start_demo.current_run()
                database = first / "brfn-demo.sqlite"
                database.write_bytes(b"rehearsal data")
                self.assertEqual(start_demo.current_run(), first)
                fresh = start_demo.current_run(fresh=True)
                self.assertNotEqual(first, fresh)
                self.assertEqual(database.read_bytes(), b"rehearsal data")
                self.assertFalse((fresh / database.name).exists())
                self.assertEqual(start_demo.current_run(), fresh)
                self.assertEqual(json.loads((fresh / "runtime.json").read_text())["port"], 18210)

    def test_recent_heartbeat_from_exited_supervisor_does_not_block_restart(self):
        with tempfile.TemporaryDirectory() as scratch:
            folder = Path(scratch)
            start_demo.write_json(folder / "workers.json",
                                  {"supervisor": 34567, "updated": start_demo.time.time()})
            with patch.object(start_demo.os, "kill", side_effect=ProcessLookupError):
                self.assertFalse(start_demo.supervisor_running(folder))
