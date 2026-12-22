"""Deploy a version to Netlify (optional). Without NETLIFY_TOKEN the local preview is used.

Flow: create a site once per session (named after the project) -> zip-deploy the version ->
poll until Netlify says the deploy is 'ready' -> check the public URL answers.
"""
import io
import os
import re
import secrets
import time
import zipfile

import requests

API = "https://api.netlify.com/api/v1"
NETWORK_ERRORS = (requests.ConnectionError, requests.Timeout, requests.exceptions.ChunkedEncodingError)

HINTS = {
    401: "Netlify rejected your token. Create a new personal access token at "
         "app.netlify.com/user/applications and set NETLIFY_TOKEN in .env.",
    402: "Your Netlify account has no deploy credits or needs a plan change.",
    403: "Netlify refused this request. Check the token's permissions and that the account is active.",
    404: "Netlify could not find the site (it may have been deleted). A new site will be created next time.",
    429: "Netlify rate-limited the request. Wait a minute and retry.",
}


class NetlifyError(RuntimeError):
    pass


def token() -> str | None:
    t = (os.getenv("NETLIFY_TOKEN") or "").strip().strip("\"'").strip()
    return t or None


def netlify_available() -> bool:
    return bool(token())


def _describe(resp) -> str:
    try:
        body = resp.json()
        detail = body.get("message") or body.get("error") or str(body)[:200]
    except Exception:
        detail = (resp.text or "")[:200]
    hint = HINTS.get(resp.status_code, "")
    return f"HTTP {resp.status_code}: {detail}. {hint}".strip()


def _request(method: str, path: str, ok=(200, 201), **kwargs):
    """HTTP call with retries for network drops, 429 and 5xx. Raises NetlifyError with a readable message."""
    headers = {"Authorization": f"Bearer {token()}", **kwargs.pop("headers", {})}
    last = "no response"
    for attempt in range(4):
        try:
            resp = requests.request(method, f"{API}{path}", headers=headers, timeout=(15, 120), **kwargs)
        except NETWORK_ERRORS as err:
            last = f"network problem ({type(err).__name__})"
            time.sleep(min(2 ** (attempt + 1), 10))
            continue
        if resp.status_code in ok:
            return resp
        if resp.status_code == 429 or resp.status_code >= 500:
            last = _describe(resp)
            time.sleep(min(float(resp.headers.get("retry-after", 0) or 0) or 3 * (attempt + 1), 20))
            continue
        return resp  # a definite answer (401, 404, 422...): let the caller decide
    raise NetlifyError(f"Could not reach Netlify: {last}")


def check_token() -> tuple[bool, str]:
    if not netlify_available():
        return False, "NETLIFY_TOKEN is not set, so sites are only previewed locally."
    try:
        resp = _request("GET", "/user", ok=(200,))
    except NetlifyError as err:
        return False, str(err)
    if resp.status_code != 200:
        return False, "Netlify token problem. " + _describe(resp)
    who = resp.json().get("email") or resp.json().get("full_name") or "your account"
    return True, f"Netlify token is valid ({who})."


def site_name(state: dict, files: dict[str, str]) -> str:
    m = re.search(r"<title>(.*?)</title>", files.get("index.html", ""), re.S | re.I)
    base = re.sub(r"[^a-z0-9]+", "-", (m.group(1) if m else "voicesite").lower()).strip("-")[:28] or "voicesite"
    return f"{base}-{state['id'][:6]}"


def _ensure_site(state: dict, files: dict[str, str]) -> None:
    if state.get("netlify_site_id"):
        return
    name = site_name(state, files)
    for attempt in range(3):
        payload = {"name": name} if attempt < 2 else {}  # last try: let Netlify pick a name
        resp = _request("POST", "/sites", json=payload)
        if resp.status_code in (200, 201):
            site = resp.json()
            state["netlify_site_id"] = site["id"]
            state["netlify_site_url"] = site.get("ssl_url") or site.get("url")
            state["netlify_admin_url"] = site.get("admin_url")
            return
        if resp.status_code == 422 and attempt < 2:  # name already taken
            name = f"{name[:24]}-{secrets.token_hex(2)}"
            continue
        raise NetlifyError("Could not create the Netlify site. " + _describe(resp))


def _zip(files: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in files.items():
            z.writestr(name, content)
    return buf.getvalue()


def _wait_ready(deploy_id: str, timeout: int = 120) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        resp = _request("GET", f"/deploys/{deploy_id}", ok=(200,))
        if resp.status_code != 200:
            raise NetlifyError("Could not read the deploy status. " + _describe(resp))
        d = resp.json()
        if d.get("state") == "ready":
            return
        if d.get("state") == "error":
            raise NetlifyError("Netlify reported a deploy error: " + (d.get("error_message") or "unknown error"))
        time.sleep(2)
    raise NetlifyError("Netlify is still processing the deploy after 2 minutes. Check app.netlify.com, or retry.")


def _reachable(url: str) -> bool:
    for _ in range(5):
        try:
            if requests.get(url, timeout=10).status_code == 200:
                return True
        except requests.RequestException:
            pass
        time.sleep(2)
    return False


def deploy_netlify(state: dict, files: dict[str, str], title: str = "") -> dict:
    """Deploys `files` and returns {live_url, permalink, verified, note}. Raises NetlifyError on failure."""
    _ensure_site(state, files)
    resp = _request(
        "POST",
        f"/sites/{state['netlify_site_id']}/deploys",
        data=_zip(files),
        headers={"Content-Type": "application/zip"},
        params={"title": title[:80]} if title else None,
    )
    if resp.status_code == 404:  # site was deleted on Netlify: create a fresh one and retry once
        state["netlify_site_id"] = None
        _ensure_site(state, files)
        resp = _request("POST", f"/sites/{state['netlify_site_id']}/deploys", data=_zip(files),
                        headers={"Content-Type": "application/zip"})
    if resp.status_code not in (200, 201):
        raise NetlifyError("Netlify did not accept the upload. " + _describe(resp))
    deploy = resp.json()
    _wait_ready(deploy["id"])
    live = state.get("netlify_site_url") or deploy.get("ssl_url") or deploy.get("url")
    verified = _reachable(live)
    note = "" if verified else " (Netlify says it is ready, but I could not open it from this computer yet. Try the link in a minute.)"
    return {"live_url": live, "permalink": deploy.get("deploy_ssl_url"), "verified": verified, "note": note}
