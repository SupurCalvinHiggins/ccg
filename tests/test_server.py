import hashlib
import json
import threading
import time
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from ccg.build import app_version
from ccg.server import Handler, Job
from test_data import atlasti


@pytest.fixture
def server():
    Handler.job = Job()
    Handler.version = "v1"
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()
    httpd.server_close()


def post(url, body):
    with urllib.request.urlopen(urllib.request.Request(url, data=body, method="POST")) as r:
        return json.load(r)


def wait_done(base):
    for _ in range(600):
        with urllib.request.urlopen(base + "/api/status") as r:
            st = json.load(r)
        if st["state"] != "running":
            return st
        time.sleep(0.1)
    raise AssertionError("run did not finish")


def test_run_reports_hash_and_cached_skips_the_run(server):
    body = atlasti()
    digest = hashlib.sha256(body).hexdigest()
    assert post(server + "/api/run?n_perm=20&cached=", body) == {"state": "running"}
    st = wait_done(server)
    assert st["state"] == "done"
    assert st["result"]["meta"]["hash"] == digest
    assert post(server + f"/api/run?n_perm=20&cached=abc,{digest}", body) == {"state": "cached", "hash": digest}
    assert post(server + "/api/run?n_perm=20&cached=abc", body) == {"state": "running"}
    assert wait_done(server)["state"] == "done"


def test_page_carries_the_version(server):
    with urllib.request.urlopen(server + "/") as r:
        assert '<meta name="ccg-version" content="v1">' in r.read().decode()


def test_app_version_follows_files(tmp_path):
    (tmp_path / "app.js").write_text("a")
    first = app_version([tmp_path])
    assert app_version([tmp_path]) == first
    (tmp_path / "app.js").write_text("b")
    assert app_version([tmp_path]) != first
