"""Bot 3 - Auditor.

Independent from the builder: it only sees the user's requirements and the
builder's output (never the builder's reasoning). It turns the request into an
explicit checklist and verifies each item.
"""
import posixpath
import re

from . import assets, llm

REQ_SYSTEM = """You are Bot 3, the auditor of a website-building system. Convert the user's
request into a checklist of explicit, testable requirements.

Input: the current requirements (may be empty) and the user's latest request.
- Keep every existing requirement unless the latest request changes or contradicts it.
- Add new requirements implied by the latest request. Do not invent extras.
- Each requirement is one short, verifiable sentence (e.g. "Has a contact form",
  "Uses a dark colour theme").
Return ONLY JSON: {"requirements": ["...", "..."]}"""

AUDIT_SYSTEM = """You are Bot 3, a strict, independent auditor. Check the builder's output
against the user's requirements only.

For EVERY requirement decide whether it is met. Be specific and honest; do not approve
out of politeness. Also flag broken functionality (missing handlers, dead links,
incomplete files, placeholder text) as issues.
Return ONLY JSON:
{"checks": [{"requirement": "...", "met": true, "note": "short evidence"}],
 "issues": ["concrete, actionable fix", "..."]}
"issues" must be empty only if everything is met and works.
If the code is marked [truncated], never report content after the cut as missing.
Every site also includes a prebuilt kit you cannot see (assets/base.css and assets/base.js). Do not
report its classes or globals as missing, and judge design quality from how the page uses them.

""" + assets.BASE_DOC


BASELINE = [
    "Looks polished and consistent (spacing, typography, colours) with a clear first-screen hero",
    "Works on mobile (360px wide) and desktop",
    "Every button, link and form does something visible",
    "Reads as a launch-ready business site: header, navigation, several substantial sections and a full footer",
    "Has no demo or filler wording, no emoji used as icons, and no invented testimonials or statistics",
]


def update_requirements(current: list[str], request: str, has_site: bool) -> list[str]:
    user = (
        "Current requirements:\n"
        + ("\n".join(f"- {r}" for r in current) if current else "(none)")
        + f"\n\nA website already exists: {has_site}\n\nLatest request:\n{request}"
    )
    data = llm.ask_json(REQ_SYSTEM, user, max_tokens=800)
    reqs = [str(r).strip() for r in data.get("requirements", []) if str(r).strip()]
    reqs = reqs or current + [request]
    if not current:  # first build: always hold the site to a basic quality bar
        reqs += [b for b in BASELINE if b not in reqs]
    return reqs


KIT_GLOBALS = {"$", "$$", "esc", "money", "store", "toast", "modal", "art", "route", "reveal"}
BROWSER_NAMES = {"alert", "confirm", "prompt", "print", "open", "close", "history", "location", "window",
                 "document", "console", "event", "this", "if", "return", "void", "setTimeout", "fetch"}


def _balanced(js: str) -> bool:
    """Rough bracket/quote balance check of JavaScript. A mismatch usually means truncated code."""
    pairs = {")": "(", "]": "[", "}": "{"}
    stack, i, n, prev = [], 0, len(js), ""
    while i < n:
        c = js[i]
        if c in "'\"`":
            q = c
            i += 1
            while i < n and js[i] != q:
                if js[i] == "\\":
                    i += 1
                elif q == "`" and js[i] == "$" and i + 1 < n and js[i + 1] == "{":
                    depth, i = 1, i + 2
                    while i < n and depth:
                        depth += (js[i] == "{") - (js[i] == "}")
                        i += 1
                    continue
                i += 1
            if i >= n:
                return False  # string never closed
            i, prev = i + 1, q
            continue
        if c == "/" and js[i + 1 : i + 2] == "/":
            i = js.find("\n", i)
            i = n if i == -1 else i
            continue
        if c == "/" and js[i + 1 : i + 2] == "*":
            i = js.find("*/", i + 2)
            if i == -1:
                return False
            i += 2
            continue
        if c == "/" and (prev == "" or prev in "(,=:[!&|?{};+-*%<>~^"):  # regex literal
            i, in_class = i + 1, False
            while i < n and js[i] != "\n":
                if js[i] == "\\":
                    i += 2
                    continue
                in_class = (in_class or js[i] == "[") and js[i] != "]"
                if js[i] == "/" and not in_class:
                    break
                i += 1
            i, prev = i + 1, "/"
            continue
        if c in "([{":
            stack.append(c)
        elif c in ")]}":
            if not stack or stack.pop() != pairs[c]:
                return False
        if not c.isspace():
            prev = c
        i += 1
    return not stack


def _scripts(files: dict[str, str]) -> list[str]:
    out = [c for n, c in files.items() if n.endswith(".js")]
    for n, c in files.items():
        if n.endswith(".html"):
            out += re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", c, re.S | re.I)
    return out


def render_check(files: dict[str, str]) -> list[str]:
    """Free automatic checks run before the AI review. `files` excludes the prebuilt kit (it always exists)."""
    if "index.html" not in files:
        return ["index.html is missing"]
    known = set(files) | set(assets.BASE_FILES)
    issues: list[str] = []
    html_all = "\n".join(c for n, c in files.items() if n.endswith(".html"))
    index = files["index.html"]
    low = index.lower()
    if "<html" not in low or "</html>" not in low:
        issues.append("index.html is incomplete (missing <html> or </html>); the code was probably cut off")
    if low.count("<script") != low.count("</script>") or low.count("<style") != low.count("</style>"):
        issues.append("index.html has an unclosed <script> or <style> tag; the code was probably cut off")
    if 'name="viewport"' not in low and "name='viewport'" not in low:
        issues.append('index.html is missing <meta name="viewport" content="width=device-width, initial-scale=1">')
    if "assets/base.css" not in index or "assets/base.js" not in index:
        issues.append('index.html must include <link rel="stylesheet" href="assets/base.css"> and <script src="assets/base.js"></script>')
    for name, content in files.items():
        if "lorem ipsum" in content.lower():
            issues.append(f"{name} contains 'Lorem ipsum' placeholder text")
        if not name.endswith(".html"):
            continue
        # only look at real tags: drop the bodies of <script>/<style> (templates there build HTML at runtime)
        markup = re.sub(r"(<(?:script|style)\b[^>]*>).*?(</(?:script|style)>)", r"\1\2", content, flags=re.S | re.I)
        for m in re.finditer(r'(?:src|href)=["\']([^"\'#?]+)', markup):
            ref = m.group(1).strip()
            if "${" in ref or "{{" in ref:
                continue
            if re.match(r"^(https?:|//|mailto:|tel:|data:|javascript:)", ref):
                continue
            path = ref.lstrip("/") if ref.startswith("/") else posixpath.normpath(
                posixpath.join(posixpath.dirname(name), ref)
            )
            if path in ("", "."):
                continue
            if path not in known and f"{path.rstrip('/')}/index.html" not in known:
                issues.append(f"{name} references '{ref}' but that file does not exist")

    scripts = _scripts(files)
    js = "\n".join(scripts)
    for i, code in enumerate(scripts):
        if not _balanced(code):
            issues.append(f"JavaScript block #{i + 1} has unbalanced brackets or quotes (likely cut off or a typo)")
    # ids used by JavaScript must exist in the HTML (or be created by JS strings)
    defined = set(re.findall(r'\bid=\\?["\']([\w-]+)', html_all + "\n" + js))
    used = set(re.findall(r"getElementById\(\s*['\"]([\w-]+)['\"]", js))
    used |= set(re.findall(r"querySelector(?:All)?\(\s*['\"]#([\w-]+)['\"]", js))
    used |= set(re.findall(r"\$\(\s*['\"]#([\w-]+)['\"]", js))
    used |= set(re.findall(r"route\(\s*\{.*?\}\s*,\s*['\"]#([\w-]+)['\"]\s*\)", js, re.S))  # route(routes, "#app")
    missing = sorted(used - defined)
    if missing:
        issues.append("JavaScript uses element ids that do not exist in the HTML: " + ", ".join(missing[:5]))
    # inline handlers (onclick="doThing()") must point at defined functions
    undefined = set()
    for name in set(re.findall(r'\bon[a-z]+\s*=\s*["\']\s*([A-Za-z_$][\w$]*)\s*\(', html_all)):
        if name in KIT_GLOBALS or name in BROWSER_NAMES:
            continue
        pattern = rf"(?:function\s+{re.escape(name)}\b|\b(?:const|let|var)\s+{re.escape(name)}\b|window\.{re.escape(name)}\b)"
        if not re.search(pattern, js):
            undefined.add(name)
    if undefined:
        issues.append("HTML calls functions that are not defined in the JavaScript: " + ", ".join(sorted(undefined)[:5]))
    return issues


def _verdict(data: dict, extra_issues: list[str] | None = None) -> dict:
    checks = [
        {"requirement": str(c.get("requirement", "")), "met": bool(c.get("met")), "note": str(c.get("note", ""))}
        for c in data.get("checks", [])
    ]
    issues = [str(i) for i in data.get("issues", [])] + (extra_issues or [])
    # Enforce consistency: any unmet check or any issue means rejection.
    for c in checks:
        if not c["met"] and not any(c["requirement"] in i for i in issues):
            issues.append(f"Requirement not met: {c['requirement']} ({c['note']})")
    approved = all(c["met"] for c in checks) and not issues
    return {"approved": approved, "checks": checks, "issues": issues}


def audit_plan(requirements: list[str], plan: str) -> dict:
    user = "Requirements:\n" + "\n".join(f"- {r}" for r in requirements) + f"\n\nBuilder's PLAN:\n{plan}"
    return _verdict(llm.ask_json(AUDIT_SYSTEM + "\nYou are reviewing a PLAN, not code.", user, max_tokens=1200))


def _code_for_audit(files: dict[str, str], reserved_chars: int, shrink: float = 1.0) -> str:
    code = "\n\n".join(f"=== {n} ===\n{c}" for n, c in files.items())
    limit = llm.tpm_limit()
    if limit:  # leave room for the verdict (about 1500 tokens) plus the fixed parts of the prompt
        budget = max(3000, int(((limit - 1700) * llm.CHARS_PER_TOKEN - reserved_chars) * shrink))
        if len(code) > budget:
            code = code[:budget] + "\n[...truncated to fit the token limit...]"
    return code


def audit_code(requirements: list[str], files: dict[str, str], static_issues: list[str]) -> dict:
    reserved = len(AUDIT_SYSTEM) + sum(len(r) for r in requirements) + sum(len(i) for i in static_issues) + 300
    shrink = 1.0
    for attempt in range(3):
        code = _code_for_audit(files, reserved, shrink)
        user = (
            "Requirements:\n" + "\n".join(f"- {r}" for r in requirements)
            + ("\n\nAutomatic checks already found:\n- " + "\n- ".join(static_issues) if static_issues else "")
            + f"\n\nBuilder's CODE:\n{code}"
        )
        try:
            return _verdict(llm.ask_json(AUDIT_SYSTEM, user, max_tokens=1500), static_issues)
        except llm.TooBig:
            if attempt == 2:
                raise
            shrink *= 0.6  # show the auditor less code and try again
