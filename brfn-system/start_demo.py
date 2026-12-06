"""Start or reopen a local UC3 rehearsal on macOS."""

import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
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


def install(directory):
    runtime = directory / f"c8run-{VERSION}"
    if (runtime / "c8run").is_file():
        return runtime
    machine = os.uname().machine
    architecture = {"arm64": "aarch64", "x86_64": "x86_64"}.get(machine)
    if not architecture:
        raise RuntimeError(f"No Camunda Run package for {machine}.")
    archive = Path(os.environ.get("BRFN_CAMUNDA_ARCHIVE", Path.home() / "Downloads" /
                                  f"camunda8-run-{VERSION}-darwin-{architecture}.zip")).expanduser()
    if not archive.is_file():
        raise FileNotFoundError(f"Download the Camunda Run ZIP to {archive}, then reopen Start BRFN System.")
    # Extract beside the final path so an interrupted unzip can be retried.
    with tempfile.TemporaryDirectory(prefix="extract-", dir=directory) as scratch:
        subprocess.run(["/usr/bin/unzip", "-q", str(archive), "-d", scratch], check=True)
        extracted = Path(scratch) / runtime.name
        if not (extracted / "c8run").is_file():
            raise ValueError(f"Expected {runtime.name}/c8run inside {archive.name}.")
        extracted.rename(runtime)
    return runtime


def reachable(client):
    try:
        return {broker["version"] for broker in client.request("GET", "/topology")["brokers"]} == {VERSION}
    except CamundaError:
        return False


def runtime_running(runtime):
    try:
        pid = int((runtime / "camunda.process").read_text(encoding="utf-8").strip())
        if pid <= 1:
            return False
        result = subprocess.run(["/bin/ps", "-p", str(pid), "-o", "command="],
                                capture_output=True, text=True, check=False)
        return "camunda" in result.stdout.lower()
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
        env = os.environ | {"C8RUN_SECRETS_DIR": str(runtime / "secrets"),
                            "CAMUNDA_CLUSTER_NETWORK_PORTOFFSET": str(config["offset"]),
                            "MANAGEMENT_SERVER_PORT": str(config["management"])}
        log_path = directory / "camunda-start.log"
        print(f"Starting Camunda on port {config['port']}. Log: {log_path}", flush=True)
        with log_path.open("ab") as log:
            subprocess.run([str(runtime / "c8run"), "start", "--no-browser", "--disable-connectors",
                            "--port", str(config["port"]), "--config", "practice.yaml"],
                           cwd=runtime, env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=180)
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
        os.kill(pid, 0)
        return True
    except (OSError, KeyError, ValueError):
        return False


def open_apps(url):
    origin = url.removesuffix("/v2")
    subprocess.run(["/usr/bin/open", origin + "/operate", origin + "/tasklist"], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    select = parser.add_mutually_exclusive_group()
    select.add_argument("--fresh", action="store_true", help="Start a separate empty rehearsal.")
    select.add_argument("--reply", metavar="REPORT", help="Send the fictional producer reply to the current rehearsal.")
    select.add_argument("--status", action="store_true", help="Check the current rehearsal.")
    parser.add_argument("--request-id", help="Choose a pending request for --reply.")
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
    open_apps(url)
    print("Start Functionality A in Tasklist. Keep the worker terminal open.", flush=True)
    if worker:
        try:
            return worker.wait()
        except KeyboardInterrupt:
            if worker.poll() is None:
                worker.send_signal(signal.SIGTERM)
            return worker.wait()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
