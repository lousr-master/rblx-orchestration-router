"""Mock OpenAI-compatible provider for tests. One server, many 'providers' told apart by URL prefix:
http://127.0.0.1:PORT/<name>/v1/chat/completions
Each provider has a script (list of actions consumed in order) and a default action afterwards."""
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def ok(text=None, tokens=None, delay=0.0):
    return {"status": 200, "text": text, "tokens": tokens, "delay": delay}


def fail(status, retry_after=None, delay=0.0, body="mock failure"):
    return {"status": status, "retry_after": retry_after, "delay": delay, "body": body}


def empty():
    return {"status": 200, "text": "", "tokens": None, "delay": 0.0, "raw_empty": True}


class MockProvider:
    def __init__(self):
        self.lock = threading.Lock()
        self.scripts = {}
        self.defaults = {}
        self.calls = {}
        self.models_seen = {}
        self.auth_seen = {}
        self.in_flight = {}
        self.max_in_flight = {}
        self.total_in_flight = 0
        self.max_total_in_flight = 0
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                prefix = self.path.strip("/").split("/")[0]
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                with outer.lock:
                    outer.calls[prefix] = outer.calls.get(prefix, 0) + 1
                    outer.models_seen.setdefault(prefix, []).append(body.get("model"))
                    outer.auth_seen.setdefault(prefix, []).append(self.headers.get("Authorization"))
                    script = outer.scripts.get(prefix, [])
                    action = script.pop(0) if script else outer.defaults.get(prefix, ok())
                    outer.in_flight[prefix] = outer.in_flight.get(prefix, 0) + 1
                    outer.max_in_flight[prefix] = max(outer.max_in_flight.get(prefix, 0), outer.in_flight[prefix])
                    outer.total_in_flight += 1
                    outer.max_total_in_flight = max(outer.max_total_in_flight, outer.total_in_flight)
                try:
                    if action.get("delay"):
                        time.sleep(action["delay"])
                    if action["status"] != 200:
                        data = action.get("body", "x").encode()
                        self.send_response(action["status"])
                        if action.get("retry_after") is not None:
                            self.send_header("Retry-After", str(action["retry_after"]))
                        self.send_header("Content-Length", str(len(data)))
                        self.end_headers()
                        self.wfile.write(data)
                        return
                    text = action.get("text")
                    if text is None:
                        text = outer.echo(body, prefix)
                    if action.get("raw_empty"):
                        text = ""
                    payload = {"choices": [{"message": {"content": text}}]}
                    if action.get("tokens"):
                        payload["usage"] = {"total_tokens": action["tokens"]}
                    data = json.dumps(payload).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                finally:
                    with outer.lock:
                        outer.in_flight[prefix] -= 1
                        outer.total_in_flight -= 1

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    @staticmethod
    def _kind_for(path):
        if path.startswith("src/server/tests/"):
            return "test"
        if path.startswith("studio/"):
            return "build"
        if path == "src/shared/Config.luau" or (
            path.startswith("src/shared/Config/") and not path.endswith("/init.luau")
        ):
            return "values"
        if path.startswith("src/shared/Catalog/") and not path.endswith("/init.luau"):
            return "catalog"
        if path.startswith("src/shared/Variants/") and not path.endswith("/init.luau"):
            return "variant"
        return "core"

    @classmethod
    def echo(cls, body, prefix):
        user = [m["content"] for m in body["messages"] if m["role"] == "user"][0]
        m_tid = re.search(r"^TASK\s+([^\s:]+):", user, re.M)
        tid = m_tid.group(1) if m_tid else "t1"
        outs = re.findall(r"^- ((?:src|studio)/\S+\.luau)$", user.split("REQUIRED OUTPUTS:")[-1].split("\n\n")[0], re.M) \
            if "REQUIRED OUTPUTS:" in user else []
        if not outs:
            return f"OK from {prefix}"
        blocks = "".join(
            f"=== FILE: {p} ===\n--!strict\n--[[\nFILE: {p}\nOWNER TASK: {tid}\nKIND: {cls._kind_for(p)}\n"
            f"PURPOSE: Mock output for {tid}.\nUSES: none\nVALUES USED: none\n"
            f"HOW TO CHANGE: Edit this file.\nHOW TO ADD: none\n]]\n"
            + ("local FORCE_REBUILD = false\n" if p.startswith("studio/") else "")
            + "return {}\n=== END FILE ===\n"
            for p in outs
        )
        return blocks + f"=== SUMMARY ===\nwritten by {prefix}\n=== END SUMMARY ===\n"

    def url(self, prefix):
        return f"http://127.0.0.1:{self.port}/{prefix}/v1"

    def script(self, prefix, *actions):
        with self.lock:
            self.scripts[prefix] = list(actions)

    def default(self, prefix, action):
        with self.lock:
            self.defaults[prefix] = action

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
