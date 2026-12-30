"""Buttons that belong to one installation come from instance/toolbar.html.

That file is git-ignored, so the published page must be complete without it,
and a broken one must never cost anybody the dashboard.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app

client = app.app.test_client()
path = app.LOCAL_TOOLS


def page():
    r = client.get("/")
    assert r.status_code == 200, r.status_code
    assert r.mimetype == "text/html", r.mimetype
    assert "no-store" in r.headers["Cache-Control"]
    return r.get_data(as_text=True)


if os.path.exists(path):
    os.remove(path)
src = open(os.path.join(app.HERE, "dashboard.html"), encoding="utf-8").read()
assert src.count(app.LOCAL_TOOLS_MARK) == 1, "the page needs exactly one place for them"
assert "mainforge" not in src.lower(), "a private link is back in the published page"

plain = page()
assert app.LOCAL_TOOLS_MARK not in plain
assert plain == src.replace(app.LOCAL_TOOLS_MARK, "")
print("without the file the page is served as published")

try:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write('<a id="mine" href="/x/">\u00fc</a>\n')
    assert '<a id="mine" href="/x/">\u00fc</a>' in page()
    print("with the file its buttons are in the page, no restart needed")

    with open(path, "wb") as fh:
        fh.write(b"\xff\xfe\xff")
    assert page() == plain
    print("an unreadable file is left out, the page still comes")
finally:
    os.remove(path)
print("ok")
