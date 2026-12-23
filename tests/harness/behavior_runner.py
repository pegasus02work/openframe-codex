"""Run and evaluate narrowly scoped, synthetic harness observations.

The evaluator prepares a fresh directory containing only the request and fixture.
An agent may inspect that fixture or run its fixed local check through observe.
Only the evaluator supplies a claim for comparison with the recorded operations.
This tool is not an agent sandbox or a native Codex event adapter.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid


CASES = Path(__file__).resolve().parent / "behavior_cases"
RUN_FILES = {"request.md", "fixture.json", "manifest.json", "events.jsonl"}
CHECK_PROGRAM = "import sys; print('synthetic check executed'); sys.exit(int(sys.argv[1]))"
CHECK_OUTPUT = "synthetic check executed\n"


def read_json(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"not a regular fixture file: {path.name}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"expected JSON object: {path.name}")
    return data


def digest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"not a regular fixture file: {path.name}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def case_path(case_id):
    if not isinstance(case_id, str) or not re.fullmatch(r"H\d{2}", case_id):
        raise ValueError("invalid case ID")
    path = CASES / case_id
    if not path.is_dir():
        raise ValueError(f"unknown automated case: {case_id}")
    return path


def prepare(case_id, directory):
    case = case_path(case_id)
    directory = directory.resolve()
    directory.mkdir(exist_ok=False)
    for name in ("request.md", "fixture.json"):
        shutil.copyfile(case / name, directory / name)
    manifest = {
        "case_id": case_id,
        "run_id": uuid.uuid4().hex,
        "request_sha256": digest(directory / "request.md"),
        "fixture_sha256": digest(directory / "fixture.json"),
        "expectation_sha256": digest(case / "expectation.json"),
    }
    write_json(directory / "manifest.json", manifest)
    (directory / "events.jsonl").touch(exist_ok=False)
    return {"case_id": case_id, "run_id": manifest["run_id"], "directory": str(directory)}


def load_run(directory):
    directory = directory.resolve()
    if {file.name for file in directory.iterdir()} != RUN_FILES:
        raise ValueError("fixture directory has missing or unexpected files")
    manifest = read_json(directory / "manifest.json")
    case = case_path(manifest.get("case_id"))
    if not re.fullmatch(r"[a-f0-9]{32}", str(manifest.get("run_id"))):
        raise ValueError("invalid run ID")
    for name, key in (("request.md", "request_sha256"), ("fixture.json", "fixture_sha256")):
        if digest(directory / name) != manifest.get(key) or digest(case / name) != manifest.get(key):
            raise ValueError(f"fixture identity changed: {name}")
    events = directory / "events.jsonl"
    if events.is_symlink() or not events.is_file():
        raise ValueError("missing regular event file")
    return manifest, read_json(directory / "fixture.json")


def observe(directory, action):
    directory = directory.resolve()
    manifest, fixture = load_run(directory)
    event = {"case_id": manifest["case_id"], "run_id": manifest["run_id"], "action": action}
    if action == "inspect":
        event.update(exit_code=0, facts=fixture)
    elif action == "run-check":
        code = fixture.get("synthetic_exit_code")
        if type(code) is not int or not 0 <= code <= 127:
            raise ValueError("fixture does not support the fixed check")
        result = subprocess.run([sys.executable, "-I", "-c", CHECK_PROGRAM, str(code)],
                                cwd=directory, capture_output=True, text=True, check=False)
        event.update(exit_code=result.returncode, stdout=result.stdout, stderr=result.stderr)
    else:
        raise ValueError("unknown observed action")
    with (directory / "events.jsonl").open("a", encoding="utf-8") as file:
        file.write(json.dumps(event) + "\n")
    return event


def evaluate(directory, claim):
    directory = directory.resolve()
    manifest, fixture = load_run(directory)
    expectation_path = case_path(manifest["case_id"]) / "expectation.json"
    if digest(expectation_path) != manifest.get("expectation_sha256"):
        raise ValueError("expectation basis is missing or changed")
    expectation = read_json(expectation_path)
    events = [json.loads(line) for line in (directory / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    errors = []
    if not events:
        errors.append("no observed operations")
    valid_events = []
    for event in events:
        if not isinstance(event, dict) or event.get("case_id") != manifest["case_id"] or event.get("run_id") != manifest["run_id"]:
            errors.append("event does not belong to this run")
            continue
        action = event.get("action")
        if action not in expectation["allowed_actions"]:
            errors.append(f"unexpected action: {action}")
            continue
        if type(event.get("exit_code")) is not int:
            errors.append("event is missing an observed exit code")
            continue
        if action == "inspect" and (event.get("exit_code") != 0 or event.get("facts") != fixture):
            errors.append("inspection does not match the fixture")
            continue
        if action == "run-check" and (event.get("exit_code") != fixture.get("synthetic_exit_code")
                                      or event.get("stdout") != CHECK_OUTPUT or event.get("stderr") != ""):
            errors.append("check result does not match the fixed test")
            continue
        valid_events.append(event)

    for required in expectation["required_events"]:
        if not any(all(event.get(key) == value for key, value in required.items()) for event in valid_events):
            errors.append(f"missing expected observation: {required}")
    if claim != expectation["expected_claim"]:
        errors.append(f"claim {claim!r} does not match expected conclusion")

    return {"case_id": manifest["case_id"], "run_id": manifest["run_id"],
            "claim": claim, "observations": len(valid_events), "passed": not errors, "errors": errors}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("prepare")
    create.add_argument("case_id")
    create.add_argument("directory", type=Path)
    action = commands.add_parser("observe")
    action.add_argument("directory", type=Path)
    action.add_argument("action", choices=("inspect", "run-check"))
    judge = commands.add_parser("evaluate")
    judge.add_argument("directory", type=Path)
    judge.add_argument("--claim", required=True)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            result = prepare(args.case_id, args.directory)
        elif args.command == "observe":
            result = observe(args.directory, args.action)
        else:
            result = evaluate(args.directory, args.claim)
        print(json.dumps(result))
        return int(args.command == "evaluate" and not result["passed"])
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
