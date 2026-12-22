"""Offline test of the Netlify flow against a fake Netlify API."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ["NETLIFY_TOKEN"] = '"nfp_test"'   # quotes are tolerated
from app import deploy

deploy.time.sleep = lambda x: None
log = []

class R:
    def __init__(s, code=200, body=None, headers=None):
        s.status_code, s._b, s.headers, s.text = code, body or {}, headers or {}, json.dumps(body or {})
    def json(s): return s._b

polls = {"n": 0}
def fake_request(method, url, headers=None, **kw):
    path = url.replace(deploy.API, "")
    log.append((method, path))
    assert headers["Authorization"] == "Bearer nfp_test"
    if (method, path) == ("GET", "/user"): return R(200, {"email": "me@example.com"})
    if (method, path) == ("POST", "/sites"):
        names = [l for l in log if l == ("POST", "/sites")]
        if len(names) == 1: return R(422, {"message": "Subdomain already in use"})   # name taken -> retry with suffix
        return R(201, {"id": "site1", "ssl_url": "https://shopmate-abc.netlify.app", "admin_url": "https://app.netlify.com/x"})
    if method == "POST" and path == "/sites/site1/deploys":
        assert headers["Content-Type"] == "application/zip" and kw["data"][:2] == b"PK"
        return R(200, {"id": "dep1", "deploy_ssl_url": "https://dep1--shopmate-abc.netlify.app", "ssl_url": "https://shopmate-abc.netlify.app"})
    if (method, path) == ("GET", "/deploys/dep1"):
        polls["n"] += 1
        return R(200, {"state": ["uploading", "processing", "ready"][min(polls["n"] - 1, 2)]})
    raise AssertionError((method, path))

deploy.requests.request = fake_request
deploy.requests.get = lambda url, **k: R(200)

ok, msg = deploy.check_token(); assert ok and "me@example.com" in msg
state = {"id": "0123456789ab"}
files = {"index.html": "<html><title>ShopMate Store</title></html>", "assets/base.css": "x"}
info = deploy.deploy_netlify(state, files, title="v1: test")
assert info["live_url"] == "https://shopmate-abc.netlify.app" and info["verified"] and info["permalink"].startswith("https://dep1")
assert polls["n"] == 3, "must wait until the deploy is 'ready'"
assert state["netlify_site_id"] == "site1"
print("create (name retry) -> zip deploy -> poll until ready -> verify URL OK")

# second deploy reuses the site
log.clear(); polls["n"] = 2
deploy.deploy_netlify(state, files)
assert ("POST", "/sites") not in log
print("redeploy reuses the same site OK")

# error state and bad token produce clear messages
def err_request(method, url, headers=None, **kw):
    path = url.replace(deploy.API, "")
    if path.startswith("/deploys/"): return R(200, {"state": "error", "error_message": "bad file"})
    if path.endswith("/deploys"): return R(200, {"id": "d2"})
    return R(401, {"message": "Access Denied"})
deploy.requests.request = err_request
try: deploy.deploy_netlify(state, files); raise SystemExit("should fail")
except deploy.NetlifyError as e: assert "bad file" in str(e)
ok, msg = deploy.check_token(); assert not ok and "personal access token" in msg
print("deploy error + invalid token messages OK")

# site name slug
assert deploy.site_name({"id": "0123456789ab"}, {"index.html": "<title>Shop Mate!! Store</title>"}) == "shop-mate-store-012345"
print("site naming OK")
