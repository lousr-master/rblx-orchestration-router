#!/usr/bin/env python3
"""Minimal stdlib MCP stdio client for Roblox Studio (mcp.bat)."""
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

ALLOWED_TOOLS = {
    "list_roblox_studios",
    "get_studio_state",
    "get_console_output",
    "search_game_tree",
    "inspect_instance",
    "start_stop_play",
    "script_read",
    "execute_luau",
}


class McpError(RuntimeError):
    pass


class RobloxMcp:
    def __init__(self, timeout=15.0, allow_write=False):
        self.timeout = timeout
        self.allow_write = allow_write
        self.proc = None
        self.q_out = queue.Queue()
        self.q_err = queue.Queue()
        self.next_id = 1

    def __enter__(self):
        bat = Path(os.environ.get("LOCALAPPDATA", "")) / "Roblox" / "mcp.bat"
        if not bat.exists():
            raise McpError(f"Roblox MCP launcher not found: {bat}")
        self.proc = subprocess.Popen(
            ["cmd.exe", "/c", str(bat)],
            cwd=str(bat.parent),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        threading.Thread(target=self._pump, args=(self.proc.stdout, self.q_out), daemon=True).start()
        threading.Thread(target=self._pump, args=(self.proc.stderr, self.q_err), daemon=True).start()
        self._rpc(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "roblox-pipeline", "version": "1.0"},
            },
            timeout=self.timeout,
        )
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return self

    def __exit__(self, *exc):
        if not self.proc:
            return
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
        except OSError:
            pass
        if self.proc.poll() is None:
            if os.name == "nt":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.proc.pid)], capture_output=True)
            else:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self.proc.kill()

    @staticmethod
    def _pump(stream, q):
        for raw in iter(stream.readline, b""):
            q.put(raw.decode("utf-8", "replace").rstrip("\r\n"))

    def _send(self, obj):
        self.proc.stdin.write((json.dumps(obj) + "\n").encode("utf-8"))
        self.proc.stdin.flush()

    def _rpc(self, method, params, timeout):
        req_id = self.next_id
        self.next_id += 1
        self._send({"jsonrpc": "2.0", "id": req_id, "method": method, "params": params})
        deadline = time.time() + timeout
        noise = []
        while time.time() < deadline:
            try:
                line = self.q_out.get(timeout=0.2)
            except queue.Empty:
                if self.proc.poll() is not None:
                    break
                continue
            s = line.lstrip()
            if s.startswith("{"):
                try:
                    msg = json.loads(s)
                    if msg.get("id") == req_id:
                        if "error" in msg:
                            raise McpError(f"MCP error on {method}: {msg['error']}")
                        return msg.get("result") or {}
                    continue
                except json.JSONDecodeError:
                    pass
            if line.strip():
                noise.append(line)
        errs = []
        while not self.q_err.empty():
            errs.append(self.q_err.get_nowait())
        raise McpError(f"Timeout/exit on {method}. stdout={noise[-5:]} stderr={errs[-10:]}")

    def call(self, name, arguments=None, timeout=60.0):
        if name not in ALLOWED_TOOLS:
            raise McpError(f"Tool '{name}' is blocked by ALLOWED_TOOLS in mcp_client.py")
        if name == "execute_luau" and not self.allow_write:
            raise McpError("execute_luau requires allow_write=True")
        res = self._rpc("tools/call", {"name": name, "arguments": arguments or {}}, timeout=timeout)
        parts = [c["text"] for c in res.get("content", []) if isinstance(c, dict) and isinstance(c.get("text"), str)]
        text = "\n".join(parts) if parts else json.dumps(res)
        return bool(res.get("isError")), text

    def set_test_mode(self, sid, enabled):
        val = "true" if enabled else "nil"
        res = self._rpc("tools/call", {"name": "execute_luau", "arguments": {
            "studio_id": sid, "datamodel_type": "Edit",
            "code": f'game:GetService("Workspace"):SetAttribute("PipelineTestMode", {val})',
        }}, timeout=15.0)
        parts = [c["text"] for c in res.get("content", []) if isinstance(c, dict) and isinstance(c.get("text"), str)]
        text = "\n".join(parts) if parts else json.dumps(res)
        return bool(res.get("isError")), text

    def get_studio_id(self, wait_s=8.0):
        deadline = time.time() + wait_s
        while time.time() < deadline:
            is_err, text = self.call("list_roblox_studios", {}, timeout=10.0)
            if not is_err:
                try:
                    studios = json.loads(text).get("studios") or []
                except ValueError:
                    studios = []
                if studios:
                    if len(studios) > 1:
                        print(f"[mcp] {len(studios)} Studios open; using {studios[0].get('name')} ({studios[0]['id']})",
                              file=sys.stderr)
                    return studios[0]["id"]
            time.sleep(0.5)
        raise McpError("No open Roblox Studio found. Enable Studio MCP and close LM Studio if it holds the connection.")