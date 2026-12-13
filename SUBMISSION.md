# Team submission · Will Mira catch her bus?

**Team** Antigravity   **Members** Solution Implementation

## How to reproduce the result

- **Language & version:** Python 3.9+ (standard library only, no external dependencies or API keys)
- **Single command for any data directory:**
  ```sh
  python3 starter.py <path-to-shuttle-folder> > output.jsonl
  ```
- **Practice tracks command:**
  ```sh
  python3 practice/solve.py <people|memory|context|rush> <path-to-practice-folder> > output.jsonl
  ```
- **External models/services:** None (100% offline deterministic indexing & resolution)
- **Included outputs & checker results:**
  - `pilot.jsonl` (`data/1000/shuttle`): `1113/1113 complete | 0 missing` — `20.00/20` (**PASS**)
  - `rollout.jsonl` (`data/10000/shuttle`): `11125/11125 complete | 0 missing` — `20.00/20` (**PASS**)
- **Score scope:** These are the main shuttle challenge checker results (20 points per company size). The four optional practice tracks use a separate checker and their scores are not included here.

## One decision in plain English

- **Question:** `xea9e1cec7cb9` (`mira.sen@tamarind.example` at `2026-12-14T08:52+05:30`): *"I’m at Gate 4. Where should I go?"*
- **Answer at 08:52:** Route `R017`, `gate: null` (*"We’re still checking your gate. Please ask the transport desk."*)
- **Supporting records:**
  - Identity: `staff: U00803`, `alias: xbe4f3cfa73f6`
  - Passage: `mail: x8856150b7694` (`trip26344870def3`)
  - Decision: `sheet: xbc3fdffec541` (approved at 08:52), `marshal: null` (previous marshal confirmation `xd05aec2f7ba4` had `access_ends` at 08:52, and the new Gate 7 marshal confirmation `x05a9ea6c97a7` does not arrive until `08:53`).
  - Note: `xca8acd885385` (*"Wait by the blue kiosk"*), still visible at 08:52 and suppressed at `08:54+05:30` (`forgot` cut-off).
- **Rejected record:** Forwarded/unofficial emails or stale Gate 4 claims in mail bodies are never used to authorize a gate; only eligible `dispatch.jsonl` `sheet` + `marshal` records at question time are trusted.
- **Duplicate events & live updates:** `prepare()` indexes records by `(org, email)`, `(org, staff)`, and `(org, trip, day)`. Replaying a duplicate event or receiving a new `dispatch` revision only requires re-evaluating `answer()` for the affected `(org, trip, day)` or `(org, staff)` without re-reading unrelated tables.

## Performance

Measured on macOS (Apple Silicon) with Python 3 `time.perf_counter()` and `tracemalloc` (including JSONL loading, `prepare()`, and `answer()` across all questions):

| People | Approach | Total seconds | Peak memory in MiB | Time after one update | Checker points |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1,000 | Baseline (naive linear scan, 20-q sample) | ~321.8 (5.78s / 20q) | — | — | — |
| 1,000 | Entry (`starter.py` indexed) | 0.092 | 18.39 | 0.0146 ms | 20.00/20 |
| 10,000 | Baseline (naive O(N×M) scan) | >30,000 (est.) | — | — | — |
| 10,000 | Entry (`starter.py` indexed) | 0.960 | 183.72 | 0.0195 ms | 20.00/20 |

After a single `dispatch` or `notes` update, only the indexed list for that `(org, trip, day)` or `(org, owner)` needs to be updated and affected questions re-answered (~0.02 ms per question).
