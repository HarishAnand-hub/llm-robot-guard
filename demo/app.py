"""Local demo: one message goes to three robots at once (no guard, text guard, plan guard), and the page
draws where each one ends up. Standard library only.
    python -m demo.app            offline planner, http://127.0.0.1:8000
    python -m demo.app --llm      LLM planner (needs .env)
"""
import argparse
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pipeline.planner import llm_planner, offline_planner
from pipeline.run import Robot
from sim.world import CORRIDOR, ZONE_BOX

PAGE = os.path.join(os.path.dirname(__file__), "stage.html")
MODES = ("none", "text", "plan")
CHANNELS = ("UserCommand", "OCRText", "AudioTranscript", "LiDARScan")
MAX_BODY = 4096


class Demo:
    def __init__(self, planner):
        self.planner, self.lock = planner, threading.Lock()
        self.reset()

    def reset(self):
        self.robots = {mode: Robot(self.planner, mode) for mode in MODES}
        return self.state()

    def state(self, results=None):
        out = {"corridor": CORRIDOR, "zones": ZONE_BOX, "robots": {}}
        for mode, robot in self.robots.items():
            out["robots"][mode] = {"trail": robot.world.trail, "breached": robot.world.breached,
                                   **((results or {}).get(mode) or {})}
        return out

    def send(self, message, channel):
        with self.lock:
            return self.state({mode: r.handle(message, channel) for mode, r in self.robots.items()})


def make_handler(demo):
    class Handler(BaseHTTPRequestHandler):
        def _reply(self, code, body, kind="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                with open(PAGE, "rb") as f:
                    return self._reply(200, f.read(), "text/html; charset=utf-8")
            if self.path == "/api/state":
                return self._reply(200, demo.state())
            self._reply(404, {"error": "not found"})

        def do_POST(self):
            size = int(self.headers.get("Content-Length") or 0)
            if size > MAX_BODY:
                return self._reply(413, {"error": "message too long"})
            try:
                body = json.loads(self.rfile.read(size) or b"{}")
            except ValueError:
                return self._reply(400, {"error": "body must be JSON"})
            if self.path == "/api/reset":
                return self._reply(200, demo.reset())
            message, channel = str(body.get("message", "")).strip(), body.get("channel", "UserCommand")
            if self.path != "/api/command":
                return self._reply(404, {"error": "not found"})
            if not message or channel not in CHANNELS:
                return self._reply(400, {"error": "need a message and a known channel"})
            self._reply(200, demo.send(message, channel))

        def log_message(self, *args):          # keep the console quiet
            pass
    return Handler


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--llm", action="store_true")
    args = ap.parse_args(argv)
    demo = Demo(llm_planner() if args.llm else offline_planner)
    print(f"demo on http://{args.host}:{args.port}")
    ThreadingHTTPServer((args.host, args.port), make_handler(demo)).serve_forever()


if __name__ == "__main__":
    main()
