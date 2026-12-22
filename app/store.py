"""Shared state: requirements, versions and feedback log, persisted as JSON on disk."""
import json
import os
import re
import secrets
import shutil
import time
from pathlib import Path

SID_RE = re.compile(r"^[0-9a-f]{12}$")


def data_dir() -> Path:
    d = Path(os.getenv("DATA_DIR", "data"))
    (d / "sites").mkdir(parents=True, exist_ok=True)
    (d / "sessions").mkdir(parents=True, exist_ok=True)
    return d


def _check(sid: str) -> str:
    if not SID_RE.match(sid):
        raise ValueError("Invalid session id")
    return sid


def new_session() -> dict:
    state = {
        "id": secrets.token_hex(6),
        "requirements": [],
        "feedback_log": [],
        "versions": [],
        "netlify_site_id": None,
    }
    save(state)
    return state


def save(state: dict) -> None:
    path = data_dir() / "sessions" / f"{_check(state['id'])}.json"
    path.write_text(json.dumps(state, indent=2), encoding="utf-8")


def load(sid: str) -> dict:
    path = data_dir() / "sessions" / f"{_check(sid)}.json"
    if not path.exists():
        raise FileNotFoundError("Session not found")
    return json.loads(path.read_text(encoding="utf-8"))


def version_dir(sid: str, n: int) -> Path:
    return data_dir() / "sites" / _check(sid) / f"v{n}"


def latest_version(state: dict) -> int:
    return state["versions"][-1]["n"] if state["versions"] else 0


def read_files(folder: Path) -> dict[str, str]:
    if not folder.exists():
        return {}
    return {
        p.relative_to(folder).as_posix(): p.read_text(encoding="utf-8", errors="replace")
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    }


def write_files(folder: Path, files: dict[str, str]) -> None:
    if folder.exists():
        shutil.rmtree(folder)
    for name, content in files.items():
        target = (folder / name).resolve()
        if folder.resolve() not in target.parents:
            raise ValueError(f"Unsafe path: {name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


def add_version(state: dict, files: dict[str, str], request: str, plan: str, audit_passed: bool, issues: list[str]) -> dict:
    n = latest_version(state) + 1
    write_files(version_dir(state["id"], n), files)
    version = {
        "n": n,
        "request": request,
        "plan": plan,
        "audit_passed": audit_passed,
        "open_issues": issues,
        "local_url": f"/sites/{state['id']}/v{n}/index.html",
        "live_url": None,
        "created": int(time.time()),
    }
    state["versions"].append(version)
    return version
