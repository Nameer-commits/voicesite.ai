"""Orchestrator: requirements -> plan <-> audit -> code <-> audit -> deploy.

`run_build` is a generator that yields progress events so the UI can show the
builder and auditor talking to each other in real time.
"""
import os
from typing import Iterator

from . import assets
from . import bot2_builder as builder
from . import bot3_auditor as auditor
from . import deploy, store


def _log(bot: str, text: str) -> dict:
    return {"type": "log", "bot": bot, "text": text}


def _audit_event(stage: str, attempt: int, verdict: dict) -> dict:
    return {"type": "audit", "stage": stage, "attempt": attempt, **verdict}


def _loop(stage: str, max_retries: int, produce, check) -> Iterator[dict]:
    """Generic produce -> audit -> revise loop. The final `result` event carries the outcome."""
    issues: list[str] = []
    output, verdict = None, {"approved": False, "issues": [], "checks": []}
    last_err = None
    for attempt in range(1, max_retries + 1):
        yield _log("builder", f"{'Drafting the plan' if stage == 'plan' else 'Writing the code'} "
                              f"(attempt {attempt}/{max_retries})...")
        try:
            output = produce(issues, output)
        except builder.EditError as err:
            last_err = err
            issues = [str(err)]
            yield _log("builder", "My patch did not match the existing code. Retrying with exact text.")
            continue
        for note in builder.take_notes():
            yield _log("builder", note)
        yield _log("auditor", f"Reviewing the {stage}...")
        verdict = check(output)
        yield _audit_event(stage, attempt, verdict)
        if verdict["approved"]:
            break
        issues = verdict["issues"]
        if attempt < max_retries:
            yield _log("builder", f"Revising the {stage} to fix {len(issues)} issue(s).")
    if output is None and last_err:
        raise last_err
    yield {"type": "_result", "output": output, "verdict": verdict}


def run_build(state: dict, request: str) -> Iterator[dict]:
    max_retries = max(1, int(os.getenv("MAX_RETRIES", "3")))
    sid = state["id"]
    prev_n = store.latest_version(state)
    existing = assets.strip_base(store.read_files(store.version_dir(sid, prev_n))) if prev_n else {}

    yield _log("system", "Request received." if not prev_n else "Feedback received. Updating the site.")
    state["feedback_log"].append(request)

    # 1) The auditor turns the request into a checklist (its source of truth).
    requirements = auditor.update_requirements(state["requirements"], request, bool(existing))
    state["requirements"] = requirements
    store.save(state)
    yield {"type": "requirements", "items": requirements}

    # 2) Plan stage.
    plan_result = {}
    for e in _loop(
        "plan",
        max_retries,
        produce=lambda issues, _prev: builder.make_plan(requirements, request, existing, issues),
        check=lambda plan: auditor.audit_plan(requirements, plan),
    ):
        if e["type"] == "_result":
            plan_result = e
        else:
            yield e
    plan = plan_result["output"]

    # 3) Code stage. Each retry edits the previous draft instead of starting over.
    code_result = {}
    for e in _loop(
        "code",
        max_retries,
        produce=lambda issues, prev: builder.build_site(requirements, plan, request, prev or existing, issues),
        check=lambda files: auditor.audit_code(requirements, files, auditor.render_check(files)),
    ):
        if e["type"] == "_result":
            code_result = e
        else:
            yield e
    files = code_result["output"]
    verdict = code_result["verdict"]

    # 4) Save the version (with the design kit). The preview is shown right away; hosting follows.
    full_files = assets.with_base(files)
    version = store.add_version(state, full_files, request, plan, verdict["approved"], verdict["issues"])
    store.save(state)
    if not verdict["approved"]:
        yield _log("system", "The auditor still has open issues after the retry limit. Shipping the best version so far.")
    yield {"type": "done", "version": dict(version)}

    # 5) Optional hosting on Netlify (waits until the site is really live).
    if deploy.netlify_available():
        yield _log("system", "Publishing to Netlify. This takes about 10 to 40 seconds...")
        try:
            info = deploy.deploy_netlify(state, full_files, title=f"v{version['n']}: {request}")
            version["live_url"], version["permalink"] = info["live_url"], info["permalink"]
            store.save(state)
            yield _log("system", f"Live on Netlify: {info['live_url']}{info['note']}")
            yield {"type": "deployed", "version": dict(version)}
        except Exception as exc:  # a failed deploy must not lose the build
            store.save(state)
            yield _log("system", f"Netlify publish failed: {exc} The local preview still works; "
                                 "use the Publish button to retry.")


def publish(state: dict, n: int) -> dict:
    """Deploy (or redeploy) version n to Netlify. Raises on failure."""
    version = next((v for v in state["versions"] if v["n"] == n), None)
    files = store.read_files(store.version_dir(state["id"], n))
    if not version or not files:
        raise FileNotFoundError(f"Version {n} not found")
    if not deploy.netlify_available():
        raise deploy.NetlifyError("NETLIFY_TOKEN is not set in .env.")
    info = deploy.deploy_netlify(state, assets.with_base(files), title=f"v{n}: {version['request']}")
    version["live_url"], version["permalink"] = info["live_url"], info["permalink"]
    version["deploy_note"] = info["note"]
    store.save(state)
    return version


def rollback(state: dict, n: int) -> dict:
    files = store.read_files(store.version_dir(state["id"], n))
    if not files:
        raise FileNotFoundError(f"Version {n} not found")
    version = store.add_version(state, files, f"Restored version {n}", "", True, [])
    store.save(state)
    if deploy.netlify_available():
        try:
            publish(state, version["n"])
        except Exception:
            pass  # the UI offers a Publish button to retry
    return next(v for v in state["versions"] if v["n"] == version["n"])
