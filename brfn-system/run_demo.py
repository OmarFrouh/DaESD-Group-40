"""Prepare the joint UC3 demo, run its workers, inspect status or publish a producer reply."""
import argparse
import json
import os
import signal
import sqlite3
import subprocess
import sys
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from camunda import Camunda, CamundaError

DEMO = Path(__file__).resolve().parent
A = DEMO / "a/workers"
B = DEMO / "b/workers"
DEFAULT_RUN = DEMO / ".local/demo-practice"
DEFAULT_URL = "http://127.0.0.1:18084/v2"


def write_json(path, value):
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


@contextmanager
def run_lock(directory):
    """The OS releases this lock even if a supervisor is killed."""
    with (directory / "run.lock").open("a+b") as lock:
        if lock.tell() == 0:
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise RuntimeError("Another prepare or worker supervisor is using this run directory.") from error
        yield


def deploy_resources(url, resources):
    boundary = "brfn-" + uuid.uuid4().hex
    parts = []
    for name, data in resources.items():
        if not name or any(c in name for c in ('\r', '\n', '"', '/', '\\')):
            raise ValueError("Expected a resource filename.")
        header = (f'--{boundary}\r\nContent-Disposition: form-data; name="resources"; filename="{name}"'
                  '\r\nContent-Type: application/octet-stream\r\n\r\n')
        parts.extend([header.encode(), data, b"\r\n"])
    parts.append(f"--{boundary}--\r\n".encode())
    return Camunda(url).request_bytes("POST", "/deployments", b"".join(parts), f"multipart/form-data; boundary={boundary}")


REQUIRED_DEFINITIONS = {"BRFN_FunctionalityA", "BRFN_FunctionalityB", "BRFN_ProducerReply"}


def deploy(url):
    models = DEMO.parent / "models"
    files = [models / "operational-a.bpmn", models / "operational-b.bpmn", models / "producer-reply.bpmn",
             *sorted((DEMO / "a/forms").glob("*.form")), *sorted((DEMO / "b/forms").glob("*.form"))]
    result = deploy_resources(url, {path.name: path.read_bytes() for path in files})
    entries = result.get("deployments", [])
    definitions = {entry["processDefinition"]["processDefinitionId"]: str(entry["processDefinition"]["processDefinitionKey"])
                   for entry in entries if entry.get("processDefinition")}
    form_ids = {json.loads(path.read_text(encoding="utf-8"))["id"] for path in files if path.suffix == ".form"}
    returned_forms = {entry["form"]["formId"] for entry in entries if entry.get("form")}
    if (set(definitions) != REQUIRED_DEFINITIONS
            or not all(key.isdecimal() for key in definitions.values())
            or returned_forms != form_ids or len(form_ids) != 25):
        raise RuntimeError("Expected definitions for A, B, ProducerReply and all 25 Forms in the deployment response.")
    return definitions


def load_run(directory):
    path = directory / "run.json"
    if not path.is_file():
        raise ValueError("Run prepare in this directory first.")
    config = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(config, dict) or not isinstance(config.get("url"), str)
            or not isinstance(config.get("definitions"), dict)):
        raise ValueError(f"Invalid run settings in {path}.")
    if config["definitions"] and (set(config["definitions"]) != REQUIRED_DEFINITIONS
                                  or not all(isinstance(key, str) and key.isdecimal()
                                             for key in config["definitions"].values())):
        raise ValueError(f"Invalid deployed definition keys in {path}.")
    return config


def verify_definitions(client, definitions):
    for name, key in definitions.items():
        deadline = time.monotonic() + 15
        while True:
            try:
                deployed = client.request("GET", f"/process-definitions/{key}")
                break
            except CamundaError as error:
                if error.status != 404 or time.monotonic() >= deadline:
                    raise
                time.sleep(0.25)
        if deployed.get("processDefinitionId") != name or str(deployed.get("processDefinitionKey")) != key:
            raise ValueError(f"Saved definition {key} for {name} does not match this Camunda installation.")


SIMULATOR_DEFAULTS = {
    "BRFN_NOTIFICATION_SCENARIO": "accept-all",
    "BRFN_NOTIFICATION_POLICY_PATH": "runtime/notification-accepted-demo.json",
    "BRFN_REVIEW_POLICY_PATH": "runtime/review-accepted-demo.json",
}


def worker_env(directory, config):
    simulator = config.get("simulator", {})
    return {**os.environ, "PYTHONUNBUFFERED": "1", "CAMUNDA_AUTH_STRATEGY": "BASIC",
            "CAMUNDA_BASIC_AUTH_USERNAME": os.environ.get("CAMUNDA_BASIC_AUTH_USERNAME", "demo"),
            "CAMUNDA_BASIC_AUTH_PASSWORD": os.environ.get("CAMUNDA_BASIC_AUTH_PASSWORD", "demo"),
            "BRFN_DB_PATH": str(directory / "brfn-demo.sqlite"), "CAMUNDA_REST_ADDRESS": config["url"],
            **{key: simulator.get(key, os.environ.get(key, default))
               for key, default in SIMULATOR_DEFAULTS.items()}}


def save_simulator_settings(directory, config):
    if "simulator" not in config:
        config["simulator"] = {key: os.environ.get(key, default)
                               for key, default in SIMULATOR_DEFAULTS.items()}
        write_json(directory / "run.json", config)


def prepare(directory, url):
    directory.mkdir(parents=True, exist_ok=True)
    database = directory / "brfn-demo.sqlite"
    with run_lock(directory):
        if (directory / "run.json").exists():
            config = load_run(directory)
            if url and config["url"] != Camunda(url).url:
                if config["definitions"]:
                    raise ValueError("This run is already associated with another Camunda address.")
                config["url"] = Camunda(url).url
        else:
            if database.exists():
                raise FileExistsError(f"Existing database without a run manifest: {database}. Choose another run directory.")
            config = {"url": Camunda(url or os.environ.get("CAMUNDA_REST_ADDRESS", DEFAULT_URL)).url, "definitions": {}}
        client = Camunda(config["url"])
        topology = client.request("GET", "/topology")
        versions = {broker["version"] for broker in topology.get("brokers", [])}
        if versions != {"8.10.9"}:
            raise ValueError(f"Expected Camunda 8.10.9. Connected broker versions: {sorted(versions)}")
        if config["definitions"] and not database.exists():
            raise FileNotFoundError(f"The prepared database is missing: {database}")
        if config["definitions"]:
            verify_definitions(client, config["definitions"])
        else:
            write_json(directory / "run.json", config)
        if not database.exists():
            subprocess.run([sys.executable, B / "database_cli.py", "init", "--profile", "catalog",
                            "--path", database], check=True)
        subprocess.run([sys.executable, A / "init_a_storage.py", database], check=True)
        if not config["definitions"]:
            config["definitions"] = deploy(config["url"])
            write_json(directory / "run.json", config)
        print(f"Prepared A, B, ProducerReply and 25 Forms. A definition {config['definitions']['BRFN_FunctionalityA']}.")
        print(f"Database: {database}\nRun settings: {directory / 'run.json'}")


def worker_commands(config):
    a_command = [sys.executable, A / "run_a_worker.py", "--definition-key", config["definitions"]["BRFN_FunctionalityA"]]
    if "BRFN_ProducerReply" in config["definitions"]:
        a_command.extend(["--producer-reply-definition-key", config["definitions"]["BRFN_ProducerReply"]])
    return {"A": a_command, "B": [sys.executable, B / "run_b_workers.py"]}


def run_workers(directory):
    config = load_run(directory)
    if not config["definitions"]:
        raise ValueError("Preparation is incomplete. Run prepare again.")
    if not (directory / "brfn-demo.sqlite").is_file():
        raise FileNotFoundError("The prepared database is missing.")
    verify_definitions(Camunda(config["url"]), config["definitions"])
    commands = worker_commands(config)
    for command in commands.values():
        if not command[1].is_file():
            raise FileNotFoundError(command[1])
    children = {}
    stopped = False

    def stop(*_):
        nonlocal stopped
        stopped = True

    with run_lock(directory):
        config = load_run(directory)
        save_simulator_settings(directory, config)
        previous = {sig: signal.signal(sig, stop) for sig in (signal.SIGTERM, signal.SIGINT)}
        env = worker_env(directory, config)
        starts = {name: 0 for name in commands}
        retries = {name: 0 for name in commands}
        next_start = {name: 0 for name in commands}
        try:
            while not stopped:
                now = time.monotonic()
                for name, command in commands.items():
                    child = children.get(name)
                    if child and child.poll() is not None:
                        print(f"Worker {name} exited ({child.returncode}). Restarting on the same database.", flush=True)
                        children.pop(name)
                        retries[name] = 1 if now - starts[name] >= 30 else retries[name] + 1
                        next_start[name] = now + min(10, retries[name])
                    if name not in children and now >= next_start[name]:
                        with (directory / f"worker-{name}.log").open("ab") as log:
                            children[name] = subprocess.Popen(command, cwd=DEMO, env=env, stdout=log,
                                                              stderr=subprocess.STDOUT)
                        print(f"Started {name}, PID {children[name].pid}. Log: {directory / f'worker-{name}.log'}", flush=True)
                        starts[name] = now
                write_json(directory / "workers.json", {"updated": time.time(), "supervisor": os.getpid(),
                           "workers": {name: child.pid for name, child in children.items()}})
                time.sleep(1)
        finally:
            for child in children.values():
                if child.poll() is None:
                    child.terminate()
            for child in children.values():
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
            write_json(directory / "workers.json", {"updated": time.time(), "supervisor": None, "workers": {}})
            for sig, handler in previous.items():
                signal.signal(sig, handler)


def status(directory):
    config = load_run(directory)
    result = {"url": config["url"], "definitions": config["definitions"]}
    try:
        result["brokerVersions"] = [b["version"] for b in Camunda(config["url"]).request("GET", "/topology")["brokers"]]
    except (RuntimeError, OSError) as error:
        result["camundaError"] = str(error)
    path = directory / "workers.json"
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    recent = time.time() - state.get("updated", 0) < 5 and bool(state.get("supervisor"))
    result["supervisor"] = state["supervisor"] if recent else None
    result["runningWorkerPids"] = state["workers"] if recent else {}
    sys.path.insert(0, str(B))
    from database_cli import inspect_database
    try:
        result["database"] = inspect_database(directory / "brfn-demo.sqlite")
    except (ValueError, OSError, sqlite3.Error) as error:
        result["databaseError"] = str(error)
    print(json.dumps(result, indent=2))
    database = result.get("database", {})
    return int(result.get("brokerVersions") != ["8.10.9"] or set(result["runningWorkerPids"]) != {"A", "B"}
               or not database or bool(database["integrityErrors"] or database["foreignKeyErrors"]))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "workers", "status", "reply", "test"):
        sub = commands.add_parser(name)
        if name != "test":
            sub.add_argument("--run-dir", type=Path, default=DEFAULT_RUN)
        if name == "prepare":
            sub.add_argument("--url", help=f"Camunda REST address (default {DEFAULT_URL})")
        if name == "reply":
            sub.add_argument("report")
            sub.add_argument("--request-id")
            sub.add_argument("--response-id")
    args = parser.parse_args(argv)
    if args.command == "test":
        env = {**os.environ, "PYTHONPATH": os.pathsep.join(map(str, (DEMO, A, B)))}
        for folder in (A, B, B / "tests", DEMO / "scripts"):
            subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", folder, "-p", "test_*.py"],
                           cwd=DEMO, env=env, check=True)
        return 0
    directory = args.run_dir.resolve()
    if args.command == "prepare":
        prepare(directory, args.url)
    elif args.command == "workers":
        run_workers(directory)
    elif args.command == "status":
        return status(directory)
    elif args.command == "reply":
        command = [sys.executable, A / "publish_demo_reply.py"]
        for field in ("request_id", "response_id"):
            if getattr(args, field):
                command.extend(["--" + field.replace("_", "-"), getattr(args, field)])
        subprocess.run([*command, "--", args.report], cwd=DEMO, env=worker_env(directory, load_run(directory)), check=True)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, RuntimeError, sqlite3.Error, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
