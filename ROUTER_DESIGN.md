# Router design

Status: first version, tested only against a local mock server (no real providers, no LM Studio).

## Purpose
`orchestrate.py` used to send each task to one fixed model. The router lets a task name a **pool**
(an ordered list of model entries) instead. It picks an entry that is currently usable, respects
free-tier limits, backs off failing entries, falls back to the next entry, and lets independent
tasks run in parallel without exceeding limits. Stdlib only, Python 3.9+.

## Concepts
- **Entry**: one item under `models` in `pipeline.config.json` (provider endpoint + model id + one key
  + optional limits). Same format as before; old configs still work.
- **Pool**: a named, ordered list of entries under `pools`. Order is priority.
- **Target**: what a task's `model` (or `pool`) field names. A pool name routes with fallback. An entry
  name is *pinned*: that entry only, no fallback (the old behaviour).
- **Role example**: `coder-strong` (cloud models), `worker-local` (Qwen), later `reporter` is separate
  (studio_run.py).

## Config additions (all optional)
```json
"router": { "max_parallel": 3, "max_wait_s": 120 },
"pools": {
  "coder-strong": {
    "entries": ["gemini", "groq", "openrouter"],
    "strategy": "priority",
    "escalate_on_check_fail": false,
    "max_attempts": 3
  },
  "worker-local": { "entries": ["local"] }
},
"models": {
  "gemini": {
    "base_url": "...", "model": "...", "api_key_env": "GEMINI_API_KEY",
    "limits": { "rpm": 10, "rpd": 250, "tpm": 250000, "tpd": null },
    "max_in_flight": 4
  }
}
```
- `limits`: requests/min, requests/day, tokens/min, tokens/day. Copy them by hand from each provider's
  own limits page; the numbers above are examples only. Leave out any you do not know.
- `max_in_flight`: simultaneous requests to that entry. Defaults: 1 for localhost endpoints, 4 otherwise.
- `strategy`: `priority` (first usable entry in order, default) or `spread` (usable entry with the most
  headroom against its known limits).
- `escalate_on_check_fail`: when a worker's file fails StyLua/Selene, the retry goes to the next entry in
  the pool (a stronger one, if you order the pool that way) instead of the same one.
- `max_wait_s`: how long one request may wait in total for cooldowns/limits to clear before giving up.

## Selecting an entry (per request)
1. Resolve the target to an ordered entry list (rotated after the previous entry when escalating).
2. An entry is usable if it has a real model name and its key variable is set, is not cooling down,
   has a free in-flight slot, and is under every known limit counting this request's estimated tokens
   (prompt chars / 4 plus the entry's `max_tokens`, or 1500).
3. Pick by strategy, reserve a request slot (counted immediately so parallel tasks cannot overshoot),
   call the endpoint.
4. If nothing is usable: if some entry is only busy, wait for it (no time limit); otherwise wait for
   the soonest cooldown/limit to clear if the total wait stays within `max_wait_s`; else fail with a
   per-entry explanation.

## Failures and cooldowns
| Failure | Meaning | Action |
|---|---|---|
| HTTP 429 | rate limited | cooldown from `Retry-After` if sent, else 90s, 5m, 30m, 2h, 24h on repeats |
| 5xx, timeout, connection error, empty/invalid reply | provider or network trouble | cooldown 20s, 1m, 5m, 30m, 2h on repeats |
| 401, 402, 403, 404 | bad key, payment needed, no access, wrong model id | cooldown 24h (config problem; message is logged) |
| other 4xx (e.g. 400, 413) | this request does not fit this entry | no cooldown; entry skipped for this request only |
A success resets the repeat counter. The counter also resets if the last failure was over an hour ago.

## State
`reports/router_state.json` keeps the last 24h of request/token events, cooldowns and the last error
per entry, so daily limits survive restarts. `python orchestrate.py --router-status` prints it.

## Parallel scheduling
Tasks whose `depends_on` are satisfied run concurrently up to `max_parallel` (CLI `--parallel N`;
`1` = sequential). The router's limits and in-flight caps are what stop parallel runs from burning
quota; the local model has in-flight 1 so LM Studio gets one request at a time. Tasks may not share
output paths (checked at start). A failed task skips everything that depends on it, transitively.

## Not included yet
- Several keys per entry, learning limits from provider headers, streaming, catalog updates.
- Provider-specific quirks (some `:free` models and Gemini's OpenAI-compatible mode may need tweaks).
- Claude reviewer inside the loop, the MCP/studio hand-off wiring, startup automation (next steps).

## Compatibility
Old configs and tasks run unchanged. Behaviour changes: HTTP retries now happen through cooldowns and
fallback instead of a fixed 8/16/32s sleep; independent tasks run in parallel by default; a task
skipped because of a failed dependency now also skips tasks that depend on it.
