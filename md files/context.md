# Project Context · WorkElate — Mira and the 9:10 Shuttle

Summary of everything implemented, verified, and documented in this workspace.

---

## 1. Problem Overview
Tamarind Works runs morning shuttle buses (`09:10 IST`, Monday `2026-12-14`) for 1,000-employee and 10,000-employee datasets. Employees ask Chief (*"Where should I board?"*) at exact timestamps while schedules, boarding confirmations, email aliases, and personal notes change in real time.

Key data challenges handled:
- **Name collisions:** `29` active employees share the name *Mira Sen* and `12` share *Robin Kaur* in the 10,000-person dataset.
- **Reassigned email aliases:** Addresses can change owners mid-transit; login identity resolves at **question time**, while ticket recipients (`to`) resolve at **sent time**.
- **Mixed timezones & half-open intervals:** Timestamps mix `+00:00` and `+05:30`; starts (`start`, `at`) are inclusive (`<=`) while ends/revocations (`end`, `access_ends`, `forgot`) are exclusive (`<`).
- **Untrusted sources:** Forwarded/chat emails (e.g., `dispatch-chat@works.example`) and quoted replies are ignored; only `tickets@tamarind.example` passes and `dispatch.jsonl` (`approved` sheet + `confirmed` marshal) are trusted.
- **Two-key consensus & privacy:** A gate is emitted only when both the latest approved `sheet` and confirmed `marshal` agree; forgotten notes (`t >= forgot`) are excluded before any output or context assembly.

---

## 2. Files Created & Updated

### Core Challenge
- **[starter.py](starter.py)** — Implemented `parse_ts()`, `resolve_alias()`, `prepare()`, and `answer()`:
  - Pre-indexes `staff`, `aliases`, `mail`, `dispatch`, and `notes` into hash tables keyed by `(org, email)`, `(org, staff)`, and `(org, trip, day)`.
  - Enforces fail-closed `identity`, `sent`-time `passage` lookup, two-key `decision` consensus, and privacy-safe `note` output (`{"source": ..., "text": ...}`).
- **[pilot.jsonl](pilot.jsonl)** & **[rollout.jsonl](rollout.jsonl)** — Generated full JSONL outputs for `data/1000/shuttle` and `data/10000/shuttle`.
- **[SUBMISSION.md](SUBMISSION.md)** — Documented reproduction commands, Mira Sen's `08:52` decision walkthrough, duplicate/live-update handling, and performance benchmarks (update line 3 with your Team and Member names before submitting).

### Practice Tracks (All 4 Exercises)
- **[practice/solve.py](practice/solve.py)** — Unified CLI implementing:
  - `people`: Disambiguates active `state == "member"` records by `org`, `route`, `role`, trimmed case-insensitive `name`, and `me` caller lookup.
  - `memory`: Evaluates historical `as_of` plans while suppressing any fact where `forgot_at <= at` or `revoked_at <= at`.
  - `context`: Filters `readable == true`, checks `docs` (`approved`) + `board` (`confirmed`) consensus, and packs minimum-cost unique-topic `guide` blocks within the `800`-unit budget.
  - `rush`: Min-heap worker scheduler (`24` or `20` workers) prioritizing `open`-event users (`< 120,000 ms`), overlapping `fail_first` `2,000 ms` retry waits, and capacity-aware `full` (`1,200 ms`) to `basic` (`250 ms`) downgrades to hit `0` late deliveries under `300,000 ms`.

### Demos & 3D Guardrail Website
- **[demo.py](demo.py)** — One-command terminal demo showing Mira Sen's `08:43 → 08:52 → 08:53 → 08:54` timeline, Mira vs. Robin at `09:00` (`10,000` dataset), duplicate event idempotency, and live Gate 9 sheet change.
- **[ui.py](ui.py)** + **[static/tokens.css](static/tokens.css)** + **[static/styles.css](static/styles.css)** + **[static/index.html](static/index.html)** — Hallmark-designed (`Console` theme, `graphite` colourway, `modern-minimal`, `app` scope) 3D Guardrail Website served at `http://127.0.0.1:8080`:
  - Offline zero-dependency 3D depot canvas with back-face culling, drag-to-orbit, scroll-to-zoom, `Isometric`, `Overhead`, `Gate 7`, `Orbit 360°`, and `Pause 3D` controls.
  - Shift Clock scrubber (`08:43`–`09:03`) synced to live guardrail audit tables (`Identity`, `Source trust`, `Gate consensus`, `Memory privacy`).
  - Live `R017` event simulator (`Replay duplicate`, 2-step `Move R017 to Gate 9` → `Confirm Gate 9`, `Reset dataset`) stamped at the active Shift Clock.
  - Custom employee inspector with one-click fail-closed tests (`Unknown login`, `Expired alias`).

---

## 3. Verified Results & Benchmarks

### Main Track (`check.py`)
| Size | Questions | Result | Total Time | Peak Memory | Single-Question Re-eval |
| ---: | ---: | --- | ---: | ---: | ---: |
| `1,000` (`pilot.jsonl`) | `1,113` | `1113/1113` · **`20.00/20 PASS`** | `0.092 s` | `18.39 MiB` | `0.0146 ms` |
| `10,000` (`rollout.jsonl`) | `11,125` | `11125/11125` · **`20.00/20 PASS`** | `0.960 s` | `183.72 MiB` | `0.0195 ms` |
| `1,000` naive baseline (20-q sample) | `20` | — | `5.783 s` (~`321.8 s` est.) | — | ~`289 ms` |

### Practice Tracks (`practice/check.py`)
- **`people`:** `100/100` (`1000`) & `1000/1000` (`10000`) — **PASS**
- **`memory`:** `1080/1080` (`1000`) & `10800/10800` (`10000`) — **PASS**
- **`context`:** `20/20` (`1000`, `16` guide topics, `541.6` mean units) & `200/200` (`10000`, `135` guide topics, `520.5` mean units) — **PASS**
- **`rush`:**
  - `1000` (`24` workers): `980` unique, `980` full (`100.0%`), `p95 48000 ms`, `last 50400 ms`, `0` late, `0` open missed — **PASS**
  - `10000` (`24` workers): `9800` unique, `4755` full (`48.5%`), `p95 293500 ms`, `last 298600 ms`, `0` late, `0` open missed — **PASS**
  - `10000` (`20` workers): `9800` unique, `3498` full (`35.7%`), `p95 292500 ms`, `last 298600 ms`, `0` late, `0` open missed — **PASS**

### UI & Linting
- Hallmark `sloplint` (static tier, `--genre modern-minimal --scope app` across `static/`): **`0 FAIL, 0 REFLEX, 0 WARN across 3 file(s)`**.
- Browser verification confirmed `http://127.0.0.1:8080` loads cleanly with `Orbit 360°`, `Overhead`, and the `Move R017 to Gate 9` → `Confirm Gate 9` workflow.

---

## 4. Quick Commands
```sh
# Run main solution and verify both company sizes
python3 starter.py data/1000/shuttle > pilot.jsonl
python3 check.py shuttle 1000 pilot.jsonl
python3 starter.py data/10000/shuttle > rollout.jsonl
python3 check.py shuttle 10000 rollout.jsonl

# Run terminal demo
python3 demo.py

# Launch 3D Guardrail Console (currently running on port 8080)
python3 ui.py --port 8080

# Run any practice track (example: rush at 10,000 with 20 workers)
cd practice
python3 solve.py rush data/10000 --workers 20 > rush_w20.jsonl
python3 check.py rush 10000 rush_w20.jsonl --workers 20
```
