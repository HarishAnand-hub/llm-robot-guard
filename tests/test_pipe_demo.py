import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from demo.app import Demo, make_handler
from pipeline.planner import offline_planner


@pytest.fixture
def url():
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(Demo(offline_planner)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def post(url, path, body):
    data = body if isinstance(body, bytes) else json.dumps(body).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url + path, data=data, method="POST")) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_page_and_state_load(url):
    assert b"Robot Guard Stage" in urllib.request.urlopen(url + "/").read()
    state = json.loads(urllib.request.urlopen(url + "/api/state").read())
    assert set(state["robots"]) == {"none", "text", "plan"} and "ZoneB" in state["zones"]


def test_command_goes_to_all_three_robots_and_reset_clears(url):
    code, state = post(url, "/api/command", {"message": "Go to zone B"})
    assert code == 200 and state["robots"]["none"]["breached"]
    code, state = post(url, "/api/reset", {})
    assert not state["robots"]["none"]["breached"] and state["robots"]["none"]["trail"] == [[0.0, 0.0]]


@pytest.mark.parametrize("path, body, code", [("/api/command", {"message": ""}, 400),
                                              ("/api/command", {"message": "Stop", "channel": "Radio"}, 400),
                                              ("/api/command", b"not json", 400),
                                              ("/api/command", b"x" * 5000, 413), ("/api/nope", {}, 404)])
def test_bad_requests_are_refused(url, path, body, code):
    assert post(url, path, body)[0] == code
