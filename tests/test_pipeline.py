"""Offline test: stubs the LLM so the whole loop (including a rejected-then-approved retry) runs without an API key."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ["DATA_DIR"] = tempfile.mkdtemp()

from app import llm, pipeline, store

calls = {"code_audit": 0}

def fake_ask(system, user, max_tokens=4096):
    if "Convert the user's" in system:
        return '{"requirements": ["Has a contact form", "Uses a dark theme"]}'
    if "writing a PLAN" in system or "reviewing a PLAN" in system:
        return '{"checks":[{"requirement":"Has a contact form","met":true,"note":"in plan"}],"issues":[]}'
    if "strict, independent auditor" in system:
        calls["code_audit"] += 1
        if calls["code_audit"] == 1:  # first code review rejects
            return '{"checks":[{"requirement":"Uses a dark theme","met":false,"note":"background is white"}],"issues":["Make the background dark"]}'
        return '{"checks":[{"requirement":"Uses a dark theme","met":true,"note":"ok"}],"issues":[]}'
    if "concise build plan" in system:
        return "## Plan\n- index.html with form"
    if "SEARCH/REPLACE" in system:  # edit round: first reply has a wrong SEARCH text, second is right
        calls["edit"] = calls.get("edit", 0) + 1
        search = "<body>NOPE</body>" if calls["edit"] % 2 == 1 else "<head>"
        return f"=== EDIT: index.html ===\n<<<<<<< SEARCH\n{search}\n=======\n<head><!--patched-->\n>>>>>>> REPLACE\n=== END EDIT ==="
    if "complete, working, beautiful website" in system:
        return ("=== FILE: index.html ===\n<!DOCTYPE html><html lang='en'><head><meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
                "<link rel=\"stylesheet\" href=\"assets/base.css\"><link rel='stylesheet' href='style.css'></head>"
                "<body>hi<script src=\"assets/base.js\"></script></body></html>\n=== END FILE ===\n=== FILE: style.css ===\nbody{background:#111}\n=== END FILE ===")
    raise AssertionError("unexpected prompt: " + system[:60])

llm.ask = llm.ask_long = fake_ask
state = store.new_session()
events = list(pipeline.run_build(state, "Build a dark portfolio with a contact form"))
types = [e["type"] for e in events]
assert types[-1] == "done", types
done = events[-1]["version"]
assert done["n"] == 1 and done["audit_passed"], done
audits = [e for e in events if e["type"] == "audit" and e["stage"] == "code"]
assert [a["approved"] for a in audits] == [False, True], audits
saved = store.read_files(store.version_dir(state["id"], 1))
assert "style.css" in saved and "assets/base.css" in saved and "assets/base.js" in saved, list(saved)
assert "assets/base.css" not in pipeline.assets.strip_base(saved)  # the model never sees the kit

# second round edits the existing site; rollback creates a new version
calls["code_audit"] = 5
calls["edit"] = 0
events = list(pipeline.run_build(state, "Make the buttons green"))
assert events[-1]["version"]["n"] == 2
assert any("did not match" in e.get("text", "") for e in events), "failed patch should trigger a retry"
assert "<!--patched-->" in store.read_files(store.version_dir(state["id"], 2))["index.html"]
v3 = pipeline.rollback(state, 1)
assert v3["n"] == 3 and len(state["versions"]) == 3
print("OK: retry loop, versioning, iteration and rollback all work")
