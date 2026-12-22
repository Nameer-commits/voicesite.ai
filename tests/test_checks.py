"""Offline tests for the automatic site checks (no API key needed)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app.bot3_auditor import render_check, _balanced

SITE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>ShopMate</title><link rel="stylesheet" href="assets/base.css"><style>:root{--primary:#0f766e}</style></head>
<body><header class="navbar"><div class="container"><a class="brand" href="#/">ShopMate</a></div></header>
<main id="app"></main><button onclick="add(1)">Add</button><script src="assets/base.js"></script><script>
function add(id){store.set('cart',[id]);toast('Added')}
route({"#/":()=>`<img src="${art('Mug','x')}" alt="m"><a href="${'#/cart'}">cart</a>`},'#app');
</script></body></html>"""

assert render_check({"index.html": SITE}) == [], render_check({"index.html": SITE})   # JS template src= is not a file ref
bad = SITE.replace('id="app"', 'id="root"').replace("function add(id)", "function other(id)").replace(
    '<script src="assets/base.js"></script>', "").replace("<title>ShopMate</title>", "").replace('href="assets/base.css"', 'href="assets/base.css"')
issues = render_check({"index.html": bad})
assert any("base.js" in i for i in issues) and any("ids" in i for i in issues) and any("add" in i for i in issues), issues
assert any("cut off" in i for i in render_check({"index.html": SITE.replace("</script></body></html>", "")}))
assert any("missing.png" in i for i in render_check({"index.html": SITE.replace("<main", '<img src="missing.png"><main')}))
assert _balanced("const a={b:[1,2],c:(x)=>{return `${x}}`}}; // }") and not _balanced("function f(){ if(x){ ") and not _balanced("let s='abc")
print("site checks OK")
