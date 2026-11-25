#!/usr/bin/env python3
"""
Model router for the pipeline (stdlib only, Python 3.9+). See ROUTER_DESIGN.md.

A task names a pool (ordered list of model entries) or a single entry. The router picks a usable
entry, tracks free-tier limits and cooldowns, falls back to the next entry on failure, and is safe
to call from several threads at once.
"""
import json
import os
import re
import socket
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from email.utils import parsedate_to_datetime
from http.client import HTTPException
from pathlib import Path
from urllib.parse import urlparse
from datetime import datetime, timedelta, timezone
try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
except ImportError:
    ZoneInfo = None
    ZoneInfoNotFoundError = Exception

THINK_RE = re.compile(r"<think>.*?</think>", re.S)
MINUTE, DAY = 60, 86400
LADDER_RATE = [90, 300, 1800, 7200, DAY]
LADDER_SERVER = [20, 60, 300, 1800, 7200]
BUSY = -1.0
BUSY_POLL = 0.05
STREAK_RESET_S = 3600
DEFAULT_OUT_TOKENS = 1500

def _pacific_zi():
    if ZoneInfo is not None:
        try:
            return ZoneInfo("America/Los_Angeles")
        except (ZoneInfoNotFoundError, OSError):
            pass
    return None


_PACIFIC_ZI = _pacific_zi()


def _us_pacific_dst_bounds(year):
    mar1 = datetime(year, 3, 1, tzinfo=timezone.utc)
    nov1 = datetime(year, 11, 1, tzinfo=timezone.utc)
    return (
        datetime(year, 3, 8 + (6 - mar1.weekday()) % 7, 10, 0, tzinfo=timezone.utc),
        datetime(year, 11, 1 + (6 - nov1.weekday()) % 7, 9, 0, tzinfo=timezone.utc),
    )


def pacific_window_bounds(now):
    """Return (last_midnight_ts, next_midnight_ts) in America/Los_Angeles."""
    utc_dt = datetime.fromtimestamp(now, tz=timezone.utc)
    if _PACIFIC_ZI is not None:
        d = utc_dt.astimezone(_PACIFIC_ZI).date()
        nd = d + timedelta(days=1)
        return (
            datetime(d.year, d.month, d.day, tzinfo=_PACIFIC_ZI).timestamp(),
            datetime(nd.year, nd.month, nd.day, tzinfo=_PACIFIC_ZI).timestamp(),
        )
    dst_start, dst_end = _us_pacific_dst_bounds(utc_dt.year)
    off = -7 if (dst_start <= utc_dt < dst_end) else -8
    d = (utc_dt + timedelta(hours=off)).date()
    nd = d + timedelta(days=1)

    def mid_ts(day):
        s, e = _us_pacific_dst_bounds(day.year)
        cand = datetime(day.year, day.month, day.day, 8, 0, tzinfo=timezone.utc)
        o = -7 if (s <= cand < e) else -8
        return (datetime(day.year, day.month, day.day, 0, 0, tzinfo=timezone.utc) - timedelta(hours=o)).timestamp()

    return mid_ts(d), mid_ts(nd)

class RouterError(RuntimeError):
    pass


class Exhausted(RouterError):
    def __init__(self, message, min_wait_s=None):
        super().__init__(message)
        self.min_wait_s = min_wait_s


class HttpFailure(Exception):
    """kind: rate | server | network | auth | notfound | request"""

    def __init__(self, kind, message, status=None, retry_after=None):
        super().__init__(message)
        self.kind = kind
        self.status = status
        self.retry_after = retry_after


class Result:
    def __init__(self, text, entry_key, model, tokens, notes, latency_s=0.0):
        self.text = text
        self.entry_key = entry_key
        self.model = model
        self.tokens = tokens
        self.notes = notes
        self.latency_s = latency_s


def parse_retry_after(value):
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        return max(0.0, parsedate_to_datetime(value).timestamp() - time.time())
    except Exception:
        return None


class Entry:
    def __init__(self, key, cfg):
        self.key = key
        self.cfg = cfg
        try:
            self.base_url = cfg["base_url"]
            self.model = str(cfg["model"])
        except KeyError as e:
            raise RouterError(f"Model entry '{key}' is missing {e}")
        self.api_key_env = cfg.get("api_key_env", "")
        self.reset = cfg.get("reset", "")
        if self.reset not in ("", "pacific_midnight"):
            raise RouterError(f"Model entry '{key}' has unknown reset '{self.reset}'")
        self.temperature = cfg.get("temperature", 0.2)
        self.max_tokens = cfg.get("max_tokens")
        lim = cfg.get("limits") or {}
        self.limits = {k: lim.get(k) for k in ("rpm", "rpd", "tpm", "tpd")}
        host = urlparse(self.base_url).hostname or ""
        local = host in ("localhost", "127.0.0.1", "::1", "0.0.0.0")
        self.max_in_flight = int(cfg.get("max_in_flight", 1 if local else 4))
        self.error_events = []  # [timestamp, label] over last 24h
        self.events = []  # [timestamp, tokens], oldest first
        self.cooldown_until = 0.0
        self.fail_streak = 0
        self.last_fail = 0.0
        self.last_error = ""
        self.in_flight = 0
        self.static_reason = None
        if self.model.startswith("EDIT-ME"):
            self.static_reason = "placeholder model name (EDIT-ME) in pipeline.config.json"
        elif self.api_key_env and not os.environ.get(self.api_key_env):
            self.static_reason = f"environment variable {self.api_key_env} is not set (put it in .env)"

    def api_key(self):
        return os.environ.get(self.api_key_env, "") if self.api_key_env else "not-needed"


def http_chat(entry, messages, timeout):
    url = entry.base_url.rstrip("/") + "/chat/completions"
    payload = {"model": entry.model, "messages": messages, "temperature": entry.temperature}
    if entry.max_tokens:
        payload["max_tokens"] = entry.max_tokens
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {entry.api_key()}",
                 "User-Agent": "roblox-pipeline/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.load(resp)
    except urllib.error.HTTPError as e:
        detail = e.read()[:300].decode("utf-8", "replace")
        retry_after = parse_retry_after(e.headers.get("Retry-After") if e.headers else None)
        s = e.code
        if s == 429:
            kind = "rate"
        elif s in (401, 402, 403):
            kind = "auth"
        elif s == 404:
            kind = "notfound"
        elif s >= 500 or s == 408:
            kind = "server"
        else:
            kind = "request"
        raise HttpFailure(kind, f"HTTP {s}: {detail}", s, retry_after)
    except json.JSONDecodeError as e:
        raise HttpFailure("server", f"invalid JSON reply: {e}")
    except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, HTTPException, OSError) as e:
        raise HttpFailure("network", f"{type(e).__name__}: {e}")
    try:
        choice = body["choices"][0]
        msg = choice["message"]
        text = msg.get("content") or ""
        finish_reason = choice.get("finish_reason")
        reasoning = msg.get("reasoning_content") or ""
    except (KeyError, IndexError, TypeError, AttributeError):
        raise HttpFailure("server", "unexpected reply shape")
    text = THINK_RE.sub("", text).strip()
    if not text:
        if finish_reason == "length" or reasoning:
            raise HttpFailure("server", f"truncated during reasoning (finish_reason={finish_reason}; raise max_tokens)")
        raise HttpFailure("server", "empty reply")
    usage = body.get("usage") or {}
    tokens = usage.get("total_tokens") or ((usage.get("prompt_tokens") or 0) + (usage.get("completion_tokens") or 0)) or None
    return text, tokens


class Router:
    def __init__(self, cfg, state_path=None, clock=time.time, sleep=time.sleep, log=None, on_failure=None):
        self.clock = clock
        self.sleep = sleep
        self.log = log or (lambda m: None)
        self.on_failure = on_failure
        self.lock = threading.RLock()
        rcfg = cfg.get("router", {})
        self.max_wait_s = rcfg.get("max_wait_s", 120)
        self.entries = {}
        for k, c in cfg.get("models", {}).items():
            if isinstance(c, dict):
                self.entries[k] = Entry(k, c)
        self.pools = {k: v for k, v in cfg.get("pools", {}).items() if isinstance(v, dict)}
        for pname, p in self.pools.items():
            if pname in self.entries:
                raise RouterError(f"'{pname}' is used as both a model entry and a pool name")
            ents = p.get("entries")
            if not ents or not isinstance(ents, list):
                raise RouterError(f"Pool '{pname}' needs a non-empty 'entries' list")
            for k in ents:
                if k not in self.entries:
                    raise RouterError(f"Pool '{pname}' lists unknown model entry '{k}'")
        self.state_path = Path(state_path) if state_path else None
        self._load()

    def resolve(self, name):
        """Return (ordered entry keys, pool config or None). None means pinned to one entry."""
        if name in self.pools:
            return list(self.pools[name]["entries"]), self.pools[name]
        if name in self.entries:
            return [name], None
        raise RouterError(f"Unknown model or pool '{name}'")

    def entry_cfg(self, key):
        return self.entries[key].cfg

    def _prune(self, e, now):
        cut = now - (DAY + 3600)
        while e.events and e.events[0][0] <= cut:
            e.events.pop(0)
        while e.error_events and e.error_events[0][0] <= cut:
            e.error_events.pop(0)

    def _window_bounds(self, e, axis, now):
        if axis == "rpd" and e.reset == "pacific_midnight":
            return pacific_window_bounds(now)
        w = MINUTE if axis.endswith("m") else DAY
        return now - w, None

    def _check(self, e, now, est):
        """None if usable, else (reason, seconds until it may be usable | None if never | BUSY)."""
        if e.static_reason:
            return (e.static_reason, None)
        if now < e.cooldown_until:
            left = e.cooldown_until - now
            return (f"cooling down {int(left) + 1}s ({e.last_error})", left)
        if e.in_flight >= e.max_in_flight:
            return ("busy (all in-flight slots used)", BUSY)
        self._prune(e, now)
        for axis, w in (("rpm", MINUTE), ("rpd", DAY)):
            limit = e.limits[axis]
            if limit is None:
                continue
            start, reset_at = self._window_bounds(e, axis, now)
            evs = [x for x in e.events if x[0] > start]
            if len(evs) >= limit:
                wait = max(reset_at - now, 0.01) if reset_at is not None else max(evs[len(evs) - limit][0] + w - now, 0.01)
                return (f"{axis} limit {limit} reached", wait)
        for axis, w in (("tpm", MINUTE), ("tpd", DAY)):
            limit = e.limits[axis]
            if limit is None:
                continue
            if est > limit:
                return (f"request (~{est} tokens) is larger than the {axis} limit {limit}", None)
            evs = [x for x in e.events if x[0] > now - w]
            used = sum(x[1] for x in evs)
            if used + est > limit:
                freed, wait = 0, None
                for x in evs:
                    freed += x[1]
                    if used - freed + est <= limit:
                        wait = max(x[0] + w - now, 0.01)
                        break
                return (f"{axis} limit {limit} reached", wait)
        return None

    def _headroom(self, e, now):
        fr = []
        for axis, _w in (("rpm", MINUTE), ("rpd", DAY), ("tpm", MINUTE), ("tpd", DAY)):
            limit = e.limits[axis]
            if limit:
                start, _ = self._window_bounds(e, axis, now)
                evs = [x for x in e.events if x[0] > start]
                used = len(evs) if axis.startswith("r") else sum(x[1] for x in evs)
                fr.append(1 - used / limit)
        return min(fr) if fr else 1.0

    def _pick(self, avail, pool, now):
        if (pool or {}).get("strategy") == "spread" and len(avail) > 1:
            return max(avail, key=lambda e: self._headroom(e, now))
        return avail[0]

    @staticmethod
    def estimate_tokens(messages, out_tokens):
        prompt = sum(len(m.get("content", "")) for m in messages) // 4 + 8 * len(messages)
        return prompt + (out_tokens or DEFAULT_OUT_TOKENS)

    def complete(self, target, messages, timeout=600, start_after=None):
        keys, pool = self.resolve(target)
        if start_after in keys:
            i = keys.index(start_after)
            keys = keys[i + 1:] + keys[:i + 1]
        est_by_key = {k: self.estimate_tokens(messages, self.entries[k].max_tokens) for k in keys}
        rejected, notes, waited = set(), [], 0.0
        while True:
            ticket, busy, waits, reasons = None, False, [], {}
            with self.lock:
                now = self.clock()
                avail = []
                for k in keys:
                    if k in rejected:
                        reasons[k] = ("this request was rejected by it", None)
                        continue
                    r = self._check(self.entries[k], now, est_by_key[k])
                    if r is None:
                        avail.append(self.entries[k])
                        continue
                    reasons[k] = r
                    if r[1] == BUSY:
                        busy = True
                    elif r[1] is not None:
                        waits.append(r[1])
                if avail:
                    e = self._pick(avail, pool, now)
                    ev = [now, est_by_key[e.key]]
                    e.events.append(ev)
                    e.in_flight += 1
                    ticket = (e, ev)
            if ticket is None:
                if busy:
                    self.sleep(BUSY_POLL)
                    continue
                if not waits or waited + min(waits) > self.max_wait_s:
                    min_wait = min(waits) if waits else None
                    raise Exhausted(self._explain(target, keys, reasons, notes), min_wait_s=min_wait)
                w = min(waits) + 0.05
                self.log(f"[router] '{target}': nothing usable, waiting {w:.0f}s")
                self.sleep(w)
                waited += w
                continue
            e, ev = ticket
            t0 = self.clock()
            try:
                text, tokens = http_chat(e, messages, timeout)
            except HttpFailure as f:
                self._on_failure(e, ev, f)
                notes.append(f"{e.key} failed ({f})")
                if f.kind == "request":
                    rejected.add(e.key)
                continue
            except BaseException:
                with self.lock:
                    e.in_flight = max(0, e.in_flight - 1)
                raise
            latency_s = max(0.0, self.clock() - t0)
            self._on_success(e, ev, tokens)
            return Result(text, e.key, e.model, tokens, notes, latency_s=latency_s)

    def _explain(self, target, keys, reasons, notes):
        lines = [f"No usable model for '{target}':"]
        for k in keys:
            r = reasons.get(k)
            lines.append(f"- {k}: {r[0] if r else 'unknown'}")
        if notes:
            lines.append("Failures during this request: " + "; ".join(notes))
        return "\n".join(lines)

    def _on_failure(self, e, ev, f):
        label = "timeout" if "timed out" in str(f).lower() else (f"HTTP {f.status}" if f.status else f.kind)
        with self.lock:
            now = self.clock()
            e.in_flight = max(0, e.in_flight - 1)
            if f.kind == "network":
                if ev in e.events:
                    e.events.remove(ev)  # never reached the provider
            else:
                ev[1] = 0
            if f.kind == "request":
                e.last_error = str(f)[:160]
                self.log(f"[router] {e.key}: skipped for this request ({str(f)[:120]})")
                self._save()
            else:
                if now - e.last_fail > STREAK_RESET_S:
                    e.fail_streak = 0
                e.last_fail = now
                e.last_error = str(f)[:160]
                e.error_events.append([now, label])
                if f.kind in ("auth", "notfound"):
                    dur = DAY
                else:
                    ladder = LADDER_RATE if f.kind == "rate" else LADDER_SERVER
                    dur = ladder[min(e.fail_streak, len(ladder) - 1)]
                    if f.kind == "rate" and f.retry_after is not None:
                        dur = min(max(f.retry_after, 1.0), DAY)
                e.fail_streak += 1
                e.cooldown_until = now + dur
                self.log(f"[router] {e.key}: {f} -> unavailable for {int(dur)}s")
                self._save()
        if self.on_failure:
            try:
                self.on_failure(e.key, e.model, label)
            except Exception:
                pass

    def _on_success(self, e, ev, tokens):
        with self.lock:
            e.in_flight = max(0, e.in_flight - 1)
            if tokens:
                ev[1] = tokens
            e.fail_streak = 0
            e.last_error = ""
            self._save()

    def _save(self):
        if not self.state_path:
            return
        with self.lock:
            now = self.clock()
            data = {"saved_at": now, "entries": {}}
            for k, e in self.entries.items():
                self._prune(e, now)
                data["entries"][k] = {"events": e.events, "cooldown_until": e.cooldown_until,
                                      "fail_streak": e.fail_streak, "last_fail": e.last_fail,
                                      "last_error": e.last_error,
                                      "error_events": e.error_events}
            try:
                self.state_path.parent.mkdir(parents=True, exist_ok=True)
                tmp = self.state_path.with_suffix(".tmp")
                tmp.write_text(json.dumps(data), encoding="utf-8")
                os.replace(tmp, self.state_path)
            except OSError:
                pass

    def _load(self):
        if not self.state_path or not self.state_path.exists():
            return
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        now = self.clock()
        for k, s in (data.get("entries") or {}).items():
            e = self.entries.get(k)
            if not e or not isinstance(s, dict):
                continue
            e.error_events = [x for x in s.get("error_events", []) if isinstance(x, list) and len(x) == 2]
            e.events = [x for x in s.get("events", []) if isinstance(x, list) and len(x) == 2]
            e.cooldown_until = float(s.get("cooldown_until", 0.0))
            e.fail_streak = int(s.get("fail_streak", 0))
            e.last_fail = float(s.get("last_fail", 0.0))
            e.last_error = str(s.get("last_error", ""))
            self._prune(e, now)

    def format_status(self, active_only=False):
        rows = [("entry", "model", "state", "req/min", "req/day", "tok/min", "tok/day", "in-flight", "24h-errors")]
        with self.lock:
            now = self.clock()
            for k, e in self.entries.items():
                self._prune(e, now)
                is_cool = now < e.cooldown_until
                if active_only and not (e.events or e.error_events or is_cool or e.in_flight > 0):
                    continue
                if e.static_reason:
                    state = "UNUSABLE: " + e.static_reason
                elif is_cool:
                    state = f"cooling down {int(e.cooldown_until - now) + 1}s"
                else:
                    state = "ready"

                def used(axis, w):
                    start, _ = self._window_bounds(e, axis, now)
                    evs = [x for x in e.events if x[0] > start]
                    n = len(evs) if axis.startswith("r") else sum(x[1] for x in evs)
                    return f"{n}/{e.limits[axis] if e.limits[axis] is not None else '-'}"

                if e.error_events:
                    counts = Counter(x[1] for x in e.error_events)
                    recent = sum(1 for x in e.error_events if x[0] > now - 900)
                    summary = ", ".join(f"{lbl}x{cnt}" for lbl, cnt in counts.most_common(3))
                    errs = f"SPIKE: {summary}" if recent >= 2 else summary
                else:
                    errs = "-"

                rows.append((k, e.model[:28], state, used("rpm", MINUTE), used("rpd", DAY),
                             used("tpm", MINUTE), used("tpd", DAY), f"{e.in_flight}/{e.max_in_flight}", errs))
        if active_only and len(rows) == 1:
            return "No active, cooling, or errored entries in the last 24h. Pass --all for full list."
        widths = [max(len(str(r[i])) for r in rows) for i in range(len(rows[0]))]
        return "\n".join("  ".join(str(c).ljust(widths[i]) for i, c in enumerate(r)).rstrip() for r in rows)