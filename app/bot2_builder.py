"""Bot 2 - Website builder. Works in two stages: plan, then code.

First build: writes the files. Later rounds: emits small SEARCH/REPLACE patches against the
existing code, which is cheaper, faster and fits tight token limits.
"""
import os
import posixpath
import re

from . import assets, llm


class EditError(ValueError):
    """The builder's patches could not be applied to the existing code."""


PLAN_SYSTEM = """You are Bot 2, a senior web designer-developer. Write a concise build plan
(under 280 words) for the website described by the requirements.

Start with a DESIGN DIRECTION that fits the subject and audience: the mood in three words,
a palette of 5 hex colours (avoid the generic blue-on-white look), ONE Google Fonts pair
(heading + body), and the layout idea (hero style, card style). Plan it as a real business's launch-ready site. Then: sections in order,
how each interactive feature works, and the file list. A prebuilt CSS/JS kit exists (below);
plan around it instead of reinventing it.
Constraints: static site (HTML, CSS, vanilla JS), no backend.
If a website already exists, plan only the CHANGES. If auditor issues are provided, fix all of them.
Output short markdown. No code.

""" + assets.BASE_DOC

RULES = """Rules:
- Static files only: HTML, CSS, vanilla JS. No build tools or frameworks that need compiling.
- Entry point is index.html. Use the prebuilt kit below instead of rewriting resets, buttons,
  cards, forms, navigation or modals.
- DESIGN QUALITY (this separates good from generic):
  * Follow the plan's design direction. Override the kit's CSS variables in your own :root{}
    (palette + fonts) and load the Google Fonts pair with a <link>.
  * One clear visual hierarchy: a strong hero with a headline and one primary action, generous
    spacing, consistent radius and shadows. Make the first screen impressive.
  * This must pass as a real business's live site, not a demo: full header and navigation,
    3+ substantial content sections (e.g. services, process, FAQ), a closing call to action and a
    complete footer. No "demo", "sample" or "coming soon" wording. Never invent testimonials,
    awards, client names or statistics; for unknown contact details use clearly editable ones in [brackets].
  * Restrained and premium: one accent colour, consistent type scale, aligned grids.
  * Real, specific copy for this subject. Never "Lorem ipsum", "Product 1" or "Click here".
  * Visuals without remote images: considered inline SVG, CSS compositions, art(seed, "") fills.
    Do not use emoji as icons or product pictures.
  * Interactions feel alive: hover/focus/active states, toast() feedback, empty states,
    form validation messages.
  * Accessible: labels on inputs, alt text, aria-labels on icon buttons, good contrast.
- Every requirement must actually work. No dead links or TODOs. Every id and function you
  reference must exist.
- There is no backend. Simulate accounts, carts and orders with store.get/set (localStorage)
  and a JS data array. Say once, in small print at the final step (e.g. checkout), that no payment or order is sent.
- Real contact/sign-up forms use Netlify Forms (<form name="..." method="POST" data-netlify="true">
  plus a hidden input named form-name) and JS that shows a success message.
- If auditor issues are provided, fix every one of them.

""" + assets.BASE_DOC + "\n\n" + assets.SKELETON

BUILD_SYSTEM = """You are Bot 2, a senior web designer-developer. Implement the plan as a
complete, working, beautiful website.

""" + RULES + """

Output format (nothing else, no markdown fences):
=== FILE: index.html ===
<complete file content>
=== END FILE ==="""

SIZE_COMPACT = """
- SIZE LIMIT (hard): the whole reply must stay under about 4000 tokens. Output ONE file,
  index.html (inline <style> for theme variables and page-specific styles, inline <script> for
  logic), at most ~260 lines. The kit already supplies the base styling, so spend lines on
  content and features: 6 to 8 sample items, tight CSS."""

SIZE_NORMAL = """
- Keep it compact so it fits in one reply: at most 3 files (index.html, style.css, app.js),
  roughly 600 lines in total. Prefer a single-page app using route()."""

EDIT_SYSTEM = """You are Bot 2, a senior web designer-developer. Modify the EXISTING website
to satisfy the latest request. Output ONLY patches, using SEARCH/REPLACE blocks:

=== EDIT: index.html ===
<<<<<<< SEARCH
exact lines copied from the existing file (short, unique)
=======
the new lines
>>>>>>> REPLACE
=== END EDIT ===

- SEARCH text must match the existing file exactly, character for character.
- Use several small blocks rather than one huge one. Never output the whole file.
- To add a new file use: === FILE: path === ...complete content... === END FILE ===
- To delete a file output: === DELETE: path ===
- Keep the existing design direction unless the request changes it.

""" + RULES

HEADER_RE = re.compile(r"^[ \t]*(?:===|###|---)?[ \t]*FILE:[ \t]*(.+?)[ \t]*(?:===|---)?[ \t]*$", re.I | re.M)
END_RE = re.compile(r"^[ \t]*(?:===|---)?[ \t]*END FILE[ \t]*(?:===|---)?[ \t]*$", re.I | re.M)
DELETE_RE = re.compile(r"=== DELETE: (.+?) ===")
FENCE_RE = re.compile(r"^```[a-zA-Z0-9]*[ \t]*\n")
EDIT_RE = re.compile(
    r"^[ \t]*===[ \t]*EDIT:[ \t]*(.+?)[ \t]*===[ \t]*$(.*?)(?=^[ \t]*===[ \t]*(?:EDIT|FILE|DELETE):|\Z)",
    re.M | re.S | re.I,
)
BLOCK_RE = re.compile(r"<<<<<<< SEARCH\r?\n(.*?)\r?\n=======\r?\n(.*?)\r?\n?>>>>>>> REPLACE", re.S)


NOTES: list[str] = []  # messages for the UI, drained by the pipeline


def take_notes() -> list[str]:
    notes = NOTES[:]
    NOTES.clear()
    return notes


def design_hints(files: dict[str, str]) -> str:
    """Small fingerprint of the previous design so a rebuild keeps the same look."""
    html = files.get("index.html", "")
    css = "\n".join(c for n, c in files.items() if n.endswith(".css")) + "\n" + html
    hints = []
    for pattern in (r"<title>.*?</title>", r"<link[^>]*fonts[^>]*>", r"<h1[^>]*>.*?</h1>"):
        m = re.search(pattern, html, re.S | re.I)
        if m:
            hints.append(m.group(0)[:200])
    root = re.search(r":root\s*\{[^}]*\}", css, re.S)
    if root:
        hints.append(root.group(0)[:700])
    return "\n".join(hints)


def _regenerate(requirements, plan, request, existing, issues) -> dict[str, str]:
    """The existing code is too big to send alongside a patch request: rebuild compactly instead."""
    NOTES.append("The site is too big to patch within the token limit, so I'm rebuilding it compactly "
                 "with the same look and all requirements.")
    parts = [
        "Requirements:\n- " + "\n- ".join(requirements),
        f"Latest request:\n{request}",
        f"Plan:\n{plan}",
        "Keep the same look and feel as the previous version. Design hints from it:\n" + design_hints(existing),
    ]
    text = llm.ask_long(
        BUILD_SYSTEM + SIZE_COMPACT,
        "\n\n".join(parts) + _fmt_issues(issues),
        max_tokens=int(os.getenv("BUILD_MAX_TOKENS", "12000")),
    )
    changed, _ = parse_files(text)
    if "index.html" not in changed:
        raise ValueError("The compact rebuild did not produce index.html. Try again or simplify the request.")
    return changed


def compact_mode() -> bool:
    return 0 < llm.tpm_limit() < 20000


def _fmt_files(files: dict[str, str], limit: int = 60_000) -> str:
    return "\n\n".join(
        f"=== FILE: {name} ===\n{content[:limit]}\n=== END FILE ===" for name, content in files.items()
    )


def _fmt_issues(issues: list[str] | None) -> str:
    if not issues:
        return ""
    return "\n\nAuditor issues to fix:\n- " + "\n- ".join(issues)


def make_plan(requirements: list[str], request: str, existing: dict[str, str], issues: list[str] | None = None) -> str:
    existing = assets.strip_base(existing)
    parts = ["Requirements:\n- " + "\n- ".join(requirements), f"Latest request:\n{request}"]
    if existing:  # the plan only needs to know what exists, not the code itself
        parts.append("Existing files: " + ", ".join(f"{n} ({c.count(chr(10)) + 1} lines)" for n, c in existing.items()))
    return llm.ask(PLAN_SYSTEM, "\n\n".join(parts) + _fmt_issues(issues), max_tokens=1200)


def safe_path(name: str) -> str:
    path = posixpath.normpath(name.strip().replace("\\", "/")).lstrip("/")
    if path.startswith("..") or path in ("", "."):
        raise ValueError(f"Unsafe file path from builder: {name!r}")
    return path


def parse_files(text: str, allow_bare: bool = True) -> tuple[dict[str, str], list[str]]:
    """Tolerant parser: survives code fences, a missing END FILE (truncated reply), and bare HTML."""
    deleted = [safe_path(m.group(1)) for m in DELETE_RE.finditer(text)]
    headers = [m for m in HEADER_RE.finditer(text) if not m.group(1).strip().upper().startswith("END")]
    changed: dict[str, str] = {}
    for i, m in enumerate(headers):
        stop = headers[i + 1].start() if i + 1 < len(headers) else len(text)
        body = text[m.end():stop]
        end = END_RE.search(body)
        if end:
            body = body[: end.start()]
        body = FENCE_RE.sub("", body.strip("\r\n"))
        body = re.sub(r"\n```[ \t]*$", "", body).rstrip()
        if body.strip():
            changed[safe_path(m.group(1))] = body + "\n"
    if not changed and allow_bare:  # no headers at all: accept a bare HTML document as index.html
        doc = re.search(r"(<!DOCTYPE html.*|<html.*)", text, re.I | re.S)
        if doc:
            changed["index.html"] = re.sub(r"\n?```\s*$", "", doc.group(1)).strip() + "\n"
    return changed, deleted


def parse_edits(text: str) -> list[tuple[str, str, str]]:
    edits = []
    for m in EDIT_RE.finditer(text):
        for b in BLOCK_RE.finditer(m.group(2)):
            edits.append((safe_path(m.group(1)), b.group(1), b.group(2)))
    return edits


def apply_edits(files: dict[str, str], edits: list[tuple[str, str, str]]):
    files = dict(files)
    applied, failures = 0, []
    for path, search, replace in edits:
        content = files.get(path)
        if content is None:
            failures.append(f"{path}: file does not exist")
            continue
        for needle in (search, search.strip("\n"), search.strip()):
            if needle and needle in content:
                files[path] = content.replace(needle, replace.strip("\n") if needle != search else replace, 1)
                applied += 1
                break
        else:
            failures.append(f"{path}: SEARCH text not found: {search.strip()[:80]!r}")
    return files, applied, failures


def build_system(editing: bool) -> str:
    if editing:
        return EDIT_SYSTEM
    return BUILD_SYSTEM + (SIZE_COMPACT if compact_mode() else SIZE_NORMAL)


def build_site(
    requirements: list[str],
    plan: str,
    request: str,
    existing: dict[str, str],
    issues: list[str] | None = None,
) -> dict[str, str]:
    """Returns the complete file set (existing files merged with the builder's changes), without the kit."""
    existing = assets.strip_base(existing)
    parts = [
        "Requirements:\n- " + "\n- ".join(requirements),
        f"Latest request:\n{request}",
        f"Approved plan:\n{plan}",
    ]
    if existing:
        parts.append("Existing website files:\n" + _fmt_files(existing))
    try:
        text = llm.ask_long(
            build_system(bool(existing)),
            "\n\n".join(parts) + _fmt_issues(issues),
            max_tokens=int(os.getenv("BUILD_MAX_TOKENS", "12000")),
        )
    except llm.TooBig:
        if not existing:
            raise
        return _regenerate(requirements, plan, request, existing, issues)
    edits = parse_edits(text)
    changed, deleted = parse_files(text, allow_bare=not edits)
    merged = {k: v for k, v in existing.items() if k not in deleted}
    merged.update(changed)
    if edits:
        merged, applied, failures = apply_edits(merged, edits)
        if failures:
            print("[builder] some edits did not apply:", failures, flush=True)
        if not applied and not changed and not deleted:
            raise EditError(
                "None of the builder's edits matched the existing code, so nothing changed. "
                "Copy SEARCH text exactly from the current file. " + "; ".join(failures[:3])
            )
    elif not changed and not deleted:
        from . import store

        dump = store.data_dir() / "last_builder_output.txt"
        dump.write_text(text, encoding="utf-8")
        raise ValueError(f"Builder returned no files. Raw reply saved to {dump}. It started with: {text[:200]!r}")
    return merged
