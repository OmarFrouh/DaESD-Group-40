"""Start or reopen a local UC3 rehearsal on macOS, Windows or Linux."""

import argparse
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import webbrowser
import zipfile
from pathlib import Path

from camunda import Camunda, CamundaError
from run_demo import DEMO, run_lock, write_json

LOCAL = DEMO / ".local"
LAUNCHER = LOCAL / "launcher"
VERSION = "8.10.9"


def choose_ports():
    # Camunda Run offsets its broker ports from the standard 26500 range.
    for offset in range(2000, 3000, 10):
        ports = (16200 + offset, 16500 + offset, *(26500 + offset + step for step in range(4)))
        sockets = []
        try:
            for port in ports:
                sock = socket.socket()
                sockets.append(sock)
                sock.bind(("127.0.0.1", port))
            return ports[0], ports[1], offset
        except OSError:
            continue
        finally:
            for sock in sockets:
                sock.close()
    raise RuntimeError("No free local ports for another Camunda rehearsal.")


def current_run(fresh=False):
    pointer = LAUNCHER / "current.json"
    if pointer.exists() and not fresh:
        name = json.loads(pointer.read_text(encoding="utf-8"))["run"]
        if not name.startswith("run-") or not name[4:].isdecimal():
            raise ValueError("Invalid saved rehearsal name.")
        directory = LAUNCHER / name
        if not (directory / "runtime.json").is_file():
            raise FileNotFoundError(f"Missing rehearsal settings in {directory}.")
        return directory

    number = max((int(p.name[4:]) for p in LAUNCHER.glob("run-*") if p.name[4:].isdecimal()), default=0) + 1
    directory = LAUNCHER / f"run-{number}"
    directory.mkdir()
    port, management, offset = choose_ports()
    write_json(directory / "runtime.json", {"port": port, "management": management, "offset": offset})
    write_json(pointer, {"run": directory.name})
    return directory


def is_windows():
    return sys.platform == "win32"


def c8run_binary_name():
    return "c8run.exe" if is_windows() else "c8run"


def default_archive():
    if sys.platform == "darwin":
        system = "darwin"
    elif sys.platform == "win32":
        system = "windows"
    elif sys.platform.startswith("linux"):
        system = "linux"
    else:
        raise RuntimeError(f"Unsupported operating system: {sys.platform}.")
    machine = platform.machine().lower()
    architecture = {"arm64": "aarch64", "aarch64": "aarch64", "x86_64": "x86_64", "amd64": "x86_64"}.get(machine)
    if not architecture:
        raise RuntimeError(f"No Camunda Run package for {machine}.")
    return Path.home() / "Downloads" / f"camunda8-run-{VERSION}-{system}-{architecture}.zip"


def extract_archive(archive, destination):
    unzip = None if is_windows() else shutil.which("unzip")
    if unzip:
        subprocess.run([unzip, "-q", str(archive), "-d", str(destination)], check=True)
        return
    with zipfile.ZipFile(archive) as bundle:
        for info in bundle.infolist():
            extracted = Path(bundle.extract(info, destination))
            if not is_windows() and not info.is_dir():
                mode = (info.external_attr >> 16) & 0o777
                if mode:
                    extracted.chmod(mode)


def install(directory):
    binary = c8run_binary_name()
    runtime = directory / f"c8run-{VERSION}"
    if (runtime / binary).is_file():
        return runtime
    archive_env = os.environ.get("BRFN_CAMUNDA_ARCHIVE")
    archive = Path(archive_env).expanduser() if archive_env else default_archive()
    if not archive.is_file():
        raise FileNotFoundError(
            f"Download the Camunda Run {VERSION} ZIP to {archive} (or set BRFN_CAMUNDA_ARCHIVE), then run start_demo.py again."
        )
    # Extract beside the final path so an interrupted unzip can be retried.
    with tempfile.TemporaryDirectory(prefix="extract-", dir=directory) as scratch:
        extract_archive(archive, scratch)
        matches = [path.parent for path in Path(scratch).rglob(binary) if path.is_file()]
        if len(matches) != 1:
            raise ValueError(f"Expected one {binary} binary inside {archive.name}.")
        matches[0].rename(runtime)
    return runtime


def reachable(client):
    try:
        return {broker["version"] for broker in client.request("GET", "/topology")["brokers"]} == {VERSION}
    except CamundaError:
        return False


def windows_process_matches(pid, names=None):
    result = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                            capture_output=True, text=True, check=False)
    for line in result.stdout.splitlines():
        fields = [field.strip('"') for field in line.split(",")]
        if len(fields) >= 2 and fields[1] == str(pid):
            image = fields[0].lower()
            return True if names is None else any(name in image for name in names)
    return False


def launch_dir(runtime):
    if not is_windows() or " " not in str(runtime):
        return runtime
    import ctypes
    buf = ctypes.create_unicode_buffer(4096)
    length = ctypes.windll.kernel32.GetShortPathNameW(str(runtime), buf, len(buf))
    return Path(buf.value) if 0 < length < len(buf) else runtime


def runtime_running(runtime):
    try:
        pids = [int(line.strip()) for line in (runtime / "camunda.process").read_text(encoding="utf-8").splitlines()
                if line.strip()]
        pids = [pid for pid in pids if pid > 1]
        if not pids:
            return False
        if is_windows():
            # c8run.exe launches Camunda via cmd.exe and writes one PID per line (cmd.exe,
            # conhost.exe, and sometimes java.exe) to camunda.process.
            return any(windows_process_matches(pid, ("java", "camunda", "cmd")) for pid in pids)
        for pid in pids:
            result = subprocess.run(["ps", "-p", str(pid), "-o", "command="],
                                    capture_output=True, text=True, check=False)
            if "camunda" in result.stdout.lower():
                return True
        return False
    except (OSError, ValueError):
        return False


def start_camunda(directory, config):
    runtime = install(directory)
    client = Camunda(f"http://127.0.0.1:{config['port']}/v2")
    if not runtime_running(runtime):
        # A different process may have claimed the saved port since this run stopped.
        with socket.socket() as listener:
            try:
                listener.bind(("127.0.0.1", config["port"]))
            except OSError as error:
                raise RuntimeError(f"Port {config['port']} is already in use. Close its service or run --fresh.") from error
        (runtime / "practice.yaml").write_bytes((DEMO / "runtime/camunda-local.yaml").read_bytes())
        for name in ("secrets", "log", "camunda-data"):
            (runtime / name).mkdir(exist_ok=True)
        cwd = launch_dir(runtime)
        env = os.environ | {"C8RUN_SECRETS_DIR": str(cwd / "secrets"),
                            "CAMUNDA_CLUSTER_NETWORK_PORTOFFSET": str(config["offset"]),
                            "MANAGEMENT_SERVER_PORT": str(config["management"])}
        log_path = directory / "camunda-start.log"
        print(f"Starting Camunda on port {config['port']}. Log: {log_path}", flush=True)
        with log_path.open("ab") as log:
            starter = subprocess.Popen(
                [str(cwd / c8run_binary_name()), "start", "--detached", "--no-browser", "--disable-connectors",
                 "--port", str(config["port"]), "--config", "practice.yaml"],
                cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT,
            )
        ready = False
        try:
            for _ in range(180):
                if reachable(client):
                    ready = True
                    return client.url
                code = starter.poll()
                if code is not None and code != 0 and not runtime_running(runtime):
                    raise RuntimeError(f"Camunda exited during startup ({code}). See {log_path}.")
                time.sleep(1)
        finally:
            if starter.poll() is None:
                # c8run traps SIGTERM and stops the detached Camunda JVM, so stop only the
                # waiting wrapper once Camunda is reachable; terminate cleanly on failure.
                if ready:
                    starter.kill()
                    starter.wait()
                else:
                    starter.terminate()
                    try:
                        starter.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        starter.kill()
                        starter.wait()
        raise RuntimeError(f"Camunda did not become ready. See {log_path}.")
    for _ in range(60):
        if reachable(client):
            return client.url
        time.sleep(1)
    raise RuntimeError(f"Camunda did not become ready. See {directory / 'camunda-start.log'}.")


def supervisor_running(directory):
    try:
        state = json.loads((directory / "workers.json").read_text(encoding="utf-8"))
        pid = state.get("supervisor")
        if not isinstance(pid, int) or pid <= 1 or not 0 <= time.time() - state["updated"] < 5:
            return False
        if is_windows():
            return windows_process_matches(pid)
        os.kill(pid, 0)
        return True
    except (OSError, KeyError, ValueError):
        return False


def open_apps(url):
    origin = url.removesuffix("/v2")
    webbrowser.open(origin + "/operate")
    webbrowser.open(origin + "/tasklist")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    select = parser.add_mutually_exclusive_group()
    select.add_argument("--fresh", action="store_true", help="Start a separate empty rehearsal.")
    select.add_argument("--reply", metavar="REPORT", help="Send the fictional producer reply to the current rehearsal.")
    select.add_argument("--status", action="store_true", help="Check the current rehearsal.")
    parser.add_argument("--request-id", help="Choose a pending request for --reply.")
    parser.add_argument("--no-browser", action="store_true", help="Do not open Operate and Tasklist in a browser.")
    args = parser.parse_args()
    if args.request_id and not args.reply:
        parser.error("--request-id requires --reply.")
    LAUNCHER.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, "-B", str(DEMO / "run_demo.py")]
    if args.reply or args.status:
        if not (LAUNCHER / "current.json").exists():
            parser.error("Start the demo before using --reply or --status.")
        directory = current_run()
        options = ["--run-dir", str(directory)]
        if args.reply:
            if args.request_id:
                options.append("--request-id=" + args.request_id)
            return subprocess.call(command + ["reply", *options, "--", args.reply])
        return subprocess.call(command + ["status", *options])

    worker = None
    with run_lock(LAUNCHER):
        directory = current_run(args.fresh)
        options = ["--run-dir", str(directory)]
        config = json.loads((directory / "runtime.json").read_text(encoding="utf-8"))
        url = start_camunda(directory, config)
        if not supervisor_running(directory):
            subprocess.run(command + ["prepare", *options, "--url", url], check=True)
            worker = subprocess.Popen(command + ["workers", *options])
            try:
                for _ in range(90):
                    if worker.poll() is not None:
                        raise RuntimeError("The workers could not start.")
                    if supervisor_running(directory):
                        break
                    time.sleep(0.25)
                else:
                    raise RuntimeError("The workers did not report ready.")
            except BaseException:
                worker.terminate()
                worker.wait()
                raise
    origin = url.removesuffix("/v2")
    if not args.no_browser:
        open_apps(url)
    print(f"Operate:  {origin}/operate", flush=True)
    print(f"Tasklist: {origin}/tasklist", flush=True)
    print("Start Functionality A in Tasklist. Keep this terminal open while working.", flush=True)
    if worker:
        try:
            return worker.wait()
        except KeyboardInterrupt:
            if worker.poll() is None:
                if is_windows():
                    try:
                        return worker.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        worker.terminate()
                else:
                    worker.terminate()
            return worker.wait()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
