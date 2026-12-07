"""Check rehearsal selection, cross-platform archive handling and startup without running Camunda."""

import json
import tempfile
import unittest
import zipfile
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
            with (patch.object(start_demo, "is_windows", return_value=False),
                  patch.object(start_demo.os, "kill", side_effect=ProcessLookupError)):
                self.assertFalse(start_demo.supervisor_running(folder))

    def test_supervisor_running_uses_tasklist_on_windows_instead_of_os_kill(self):
        with tempfile.TemporaryDirectory() as scratch:
            folder = Path(scratch)
            start_demo.write_json(folder / "workers.json",
                                  {"supervisor": 34567, "updated": start_demo.time.time()})
            alive = unittest.mock.Mock(stdout='"python.exe","34567","Console","1","30,000 K"\n')
            missing = unittest.mock.Mock(stdout="INFO: No tasks are running which match the specified criteria.\n")
            with (patch.object(start_demo, "is_windows", return_value=True),
                  patch.object(start_demo.os, "kill", side_effect=AssertionError("os.kill(pid, 0) sends CTRL_C_EVENT on Windows")),
                  patch.object(start_demo.subprocess, "run", side_effect=[alive, missing])):
                self.assertTrue(start_demo.supervisor_running(folder))
                self.assertFalse(start_demo.supervisor_running(folder))

    def test_default_archive_matches_macos_windows_and_linux(self):
        for plat, arch, expected in [
            ("darwin", "arm64", f"camunda8-run-{start_demo.VERSION}-darwin-aarch64.zip"),
            ("win32", "AMD64", f"camunda8-run-{start_demo.VERSION}-windows-x86_64.zip"),
            ("linux", "x86_64", f"camunda8-run-{start_demo.VERSION}-linux-x86_64.zip"),
        ]:
            with (patch.object(start_demo.sys, "platform", plat),
                  patch.object(start_demo.platform, "machine", return_value=arch)):
                self.assertEqual(start_demo.default_archive().name, expected)

    def test_install_extracts_zip_and_locates_binary_cross_platform(self):
        with tempfile.TemporaryDirectory() as scratch:
            directory = Path(scratch)
            archive = directory / "bundle.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr(f"c8run-{start_demo.VERSION}/c8run.exe", b"binary")
            with (patch.object(start_demo, "is_windows", return_value=True),
                  patch.dict(start_demo.os.environ, {"BRFN_CAMUNDA_ARCHIVE": str(archive)})):
                runtime = start_demo.install(directory)
            self.assertTrue((runtime / "c8run.exe").is_file())

    def test_runtime_running_supports_windows_tasklist(self):
        with tempfile.TemporaryDirectory() as scratch:
            runtime = Path(scratch)
            (runtime / "camunda.process").write_text("4321\n", encoding="utf-8")
            fake = unittest.mock.Mock(stdout='"java.exe","4321","Console","1","200,000 K"\n')
            with (patch.object(start_demo, "is_windows", return_value=True),
                  patch.object(start_demo.subprocess, "run", return_value=fake)):
                self.assertTrue(start_demo.runtime_running(runtime))

    def test_runtime_running_handles_multiline_windows_pidfile(self):
        with tempfile.TemporaryDirectory() as scratch:
            runtime = Path(scratch)
            (runtime / "camunda.process").write_text("15100\n3776\n", encoding="utf-8")
            outputs = [
                unittest.mock.Mock(stdout='"cmd.exe","15100","Console","1","10,000 K"\n'),
                unittest.mock.Mock(stdout='"conhost.exe","3776","Console","1","9,000 K"\n'),
            ]
            with (patch.object(start_demo, "is_windows", return_value=True),
                  patch.object(start_demo.subprocess, "run", side_effect=outputs)):
                self.assertTrue(start_demo.runtime_running(runtime))

    def test_runtime_running_ignores_partial_pid_substring_on_windows(self):
        with tempfile.TemporaryDirectory() as scratch:
            runtime = Path(scratch)
            (runtime / "camunda.process").write_text("432\n", encoding="utf-8")
            fake = unittest.mock.Mock(stdout='"java.exe","4321","Console","1","200,000 K"\n')
            with (patch.object(start_demo, "is_windows", return_value=True),
                  patch.object(start_demo.subprocess, "run", return_value=fake)):
                self.assertFalse(start_demo.runtime_running(runtime))

    def test_start_camunda_returns_when_topology_ready_even_if_c8run_healthcheck_waits(self):
        with tempfile.TemporaryDirectory() as scratch:
            directory = Path(scratch)
            runtime = directory / "c8run-8.10.9"
            runtime.mkdir()
            starter = unittest.mock.Mock()
            starter.poll.side_effect = [None, None, None]
            config = {"port": 18290, "management": 18590, "offset": 2090}
            with (patch.object(start_demo, "install", return_value=runtime),
                  patch.object(start_demo, "runtime_running", return_value=False),
                  patch.object(start_demo, "reachable", side_effect=[False, True]),
                  patch.object(start_demo.subprocess, "Popen", return_value=starter) as popen,
                  patch.object(start_demo.time, "sleep")):
                url = start_demo.start_camunda(directory, config)
            self.assertEqual(url, "http://127.0.0.1:18290/v2")
            cmd = popen.call_args.args[0]
            self.assertIn("--detached", cmd)
            starter.kill.assert_called_once()
            starter.terminate.assert_not_called()
            starter.wait.assert_called_once()

    def test_open_apps_uses_webbrowser_for_operate_and_tasklist(self):
        with patch.object(start_demo.webbrowser, "open") as open_url:
            start_demo.open_apps("http://127.0.0.1:18200/v2")
        self.assertEqual(
            [call.args[0] for call in open_url.call_args_list],
            ["http://127.0.0.1:18200/operate", "http://127.0.0.1:18200/tasklist"],
        )
