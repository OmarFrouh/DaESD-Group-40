"""Exercise deployment, repeat preparation and worker restart using temporary run folders."""
import io
import json
import os
from contextlib import redirect_stdout
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest
import time
from types import SimpleNamespace
from unittest.mock import Mock, patch

DEMO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DEMO))
import run_demo


def response():
    entries = [{"processDefinition": {"processDefinitionId": name,
                                      "processDefinitionKey": str(index)}, "form": None}
               for index, name in enumerate(("BRFN_FunctionalityA", "BRFN_FunctionalityB", "BRFN_ProducerReply"), start=100)]
    for path in sorted(DEMO.glob("*/forms/*.form")):
        entries.append({"processDefinition": None, "form": {"formId": json.loads(path.read_text(encoding="utf-8"))["id"]}})
    return {"deployments": entries}


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.run = Path(self.folder.name)

    def test_supervisor_resume_keeps_simulator_configuration(self):
        config = {"url": run_demo.DEFAULT_URL, "definitions": {}}
        with patch.dict(os.environ, {
            "BRFN_NOTIFICATION_SCENARIO": "mixed",
            "BRFN_NOTIFICATION_POLICY_PATH": "runtime/notification-demo.json",
            "BRFN_REVIEW_POLICY_PATH": "runtime/review-demo.json",
        }, clear=True):
            run_demo.save_simulator_settings(self.run, config)
        with patch.dict(os.environ, {}, clear=True):
            reopened = run_demo.load_run(self.run)
            run_demo.save_simulator_settings(self.run, reopened)
            env = run_demo.worker_env(self.run, reopened)
        self.assertEqual(env["BRFN_NOTIFICATION_SCENARIO"], "mixed")
        self.assertEqual(env["BRFN_NOTIFICATION_POLICY_PATH"], "runtime/notification-demo.json")
        self.assertEqual(env["BRFN_REVIEW_POLICY_PATH"], "runtime/review-demo.json")

    def test_multipart_deployment_handles_null_discriminators(self):
        with patch("camunda.Camunda.request_bytes", return_value=response()) as send:
            result = run_demo.deploy("http://localhost:18084/v2")
        method, path, payload, content_type = send.call_args.args
        self.assertEqual((method, path), ("POST", "/deployments"))
        self.assertIn(b'filename="operational-a.bpmn"', payload)
        self.assertIn(b'filename="operational-b.bpmn"', payload)
        self.assertIn(b'filename="producer-reply.bpmn"', payload)
        self.assertEqual(payload.count(b'name="resources";'), 28)
        self.assertIn("multipart/form-data; boundary=", content_type)
        self.assertEqual(result, {
            "BRFN_FunctionalityA": "100",
            "BRFN_FunctionalityB": "101",
            "BRFN_ProducerReply": "102",
        })

    def test_definition_validation_waits_for_deployment_index(self):
        client = Mock()
        client.request.side_effect = [
            run_demo.CamundaError(404, "Not indexed"),
            {"processDefinitionId": "BRFN_FunctionalityA", "processDefinitionKey": "100"},
        ]
        with patch("run_demo.time.sleep"):
            run_demo.verify_definitions(client, {"BRFN_FunctionalityA": "100"})
        self.assertEqual(client.request.call_count, 2)

    def test_incomplete_deployment_rejected(self):
        incomplete = response()
        incomplete["deployments"].pop()
        with patch("camunda.Camunda.request_bytes", return_value=incomplete), self.assertRaises(RuntimeError):
            run_demo.deploy("http://localhost:18084/v2")

    def test_repeat_prepare_and_retry_preserve_database(self):
        topology = {"brokers": [{"version": "8.10.9"}]}
        definitions = {
            "BRFN_FunctionalityA": "100",
            "BRFN_FunctionalityB": "101",
            "BRFN_ProducerReply": "102",
        }
        names_by_key = {key: name for name, key in definitions.items()}
        # Suppress child process output while running the real database commands.
        real_run = subprocess.run
        with (patch("camunda.Camunda.request", side_effect=lambda method, path: topology if path == "/topology" else
                     {"processDefinitionId": names_by_key[path.rsplit("/", 1)[-1]],
                      "processDefinitionKey": path.rsplit("/", 1)[-1]}),
              patch("run_demo.subprocess.run", side_effect=lambda *a, **kw: real_run(*a, capture_output=True, **kw)),
              patch("run_demo.deploy", side_effect=[RuntimeError("temporarily unavailable"), definitions]) as deploy,
              redirect_stdout(io.StringIO())):
            with self.assertRaisesRegex(RuntimeError, "temporarily unavailable"):
                run_demo.prepare(self.run, None)
            db = self.run / "brfn-demo.sqlite"
            identity = db.stat().st_ino
            self.assertFalse(run_demo.load_run(self.run)["definitions"])
            run_demo.prepare(self.run, None)
            run_demo.prepare(self.run, None)
            self.assertEqual(deploy.call_count, 2)
            self.assertEqual(db.stat().st_ino, identity)
            self.assertEqual(run_demo.load_run(self.run)["definitions"], definitions)
            db.unlink()
            with self.assertRaisesRegex(FileNotFoundError, "prepared database"):
                run_demo.prepare(self.run, None)
            self.assertFalse(db.exists())

    def test_prepare_preserves_existing_unmanaged_database(self):
        db = self.run / "brfn-demo.sqlite"
        db.write_text("prior work", encoding="utf-8")
        with self.assertRaisesRegex(FileExistsError, "Existing database"):
            run_demo.prepare(self.run, None)
        self.assertEqual(db.read_text(encoding="utf-8"), "prior work")

    def test_supervisor_restarts_only_exited_child_and_stops_cleanly(self):
        (self.run / "brfn-demo.sqlite").touch()
        run_demo.write_json(self.run / "run.json", {"url": run_demo.DEFAULT_URL,
                                                    "definitions": {
                                                        "BRFN_FunctionalityA": "100",
                                                        "BRFN_FunctionalityB": "101",
                                                        "BRFN_ProducerReply": "102",
                                                    }})
        script = self.run / "worker.py"
        script.write_text("import time\ntime.sleep(60)\n", encoding="utf-8")
        commands = {side: [sys.executable, script] for side in ("A", "B")}
        launched = []
        real_popen = subprocess.Popen
        monotonic = 0
        first = {}
        ticks = 0

        def launch(*args, **kwargs):
            proc = real_popen(*args, **kwargs)
            launched.append(proc)
            return proc

        def tick(seconds):
            nonlocal first, ticks, monotonic
            ticks += 1
            monotonic += seconds
            workers = json.loads((self.run / "workers.json").read_text(encoding="utf-8"))["workers"]
            if ticks == 1:
                first = workers
                launched[1].terminate()
                launched[1].wait(timeout=5)
            elif len(launched) == 3:
                self.assertEqual(workers["A"], first["A"])
                self.assertNotEqual(workers["B"], first["B"])
                signal.getsignal(signal.SIGINT)(signal.SIGINT, None)
            if ticks > 6:
                self.fail("Supervisor did not restart B")

        with (patch("run_demo.verify_definitions"), patch("run_demo.worker_commands", return_value=commands), patch("run_demo.subprocess.Popen", side_effect=launch),
              patch("run_demo.time", SimpleNamespace(monotonic=lambda: monotonic, sleep=tick, time=time.time)),
              redirect_stdout(io.StringIO())):
            run_demo.run_workers(self.run)
        self.assertTrue(all(proc.poll() is not None for proc in launched))
        state = json.loads((self.run / "workers.json").read_text(encoding="utf-8"))
        self.assertIsNone(state["supervisor"])
        self.assertEqual(state["workers"], {})


if __name__ == "__main__":
    unittest.main()
