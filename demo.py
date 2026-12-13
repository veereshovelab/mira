"""Terminal demo for WorkElate — Mira and the 9:10 shuttle."""
import copy
import time
from pathlib import Path
import starter


def load_context(folder):
    tables = {name: list(starter.read(folder, name)) for name in starter.TABLES}
    questions = list(starter.read(folder, "questions"))
    return tables, starter.prepare(tables), questions


def format_decision(res):
    dec = res["decision"]
    if dec is None:
        return "No active trip."
    if dec["gate"] is None:
        return f"Route {dec['route']}: We're still checking your gate. Please ask the transport desk."
    return f"Route {dec['route']}: Confirmed Gate {dec['gate']} (leaves at 09:10)."


def main():
    pilot_dir = Path("data/1000/shuttle")
    rollout_dir = Path("data/10000/shuttle")

    print("=== 1. MIRA SEN TIMELINE (1,000-person pilot) ===")
    _, pilot_ctx, pilot_qs = load_context(pilot_dir)
    mira_qs = [q for q in pilot_qs if q["login"].lower() == "mira.sen@tamarind.example"]
    for q in mira_qs:
        res = starter.answer(q, pilot_ctx)
        note_str = res["note"]["text"] if res["note"] else "<none / suppressed>"
        print(
            f"[{q['at']}] q={q['id']} | {format_decision(res)} "
            f"| sheet={res['decision']['sheet']} marshal={res['decision']['marshal']} | note={note_str}"
        )

    print("\n=== 2. MIRA vs ROBIN AT 09:00 (10,000-person rollout) ===")
    t0 = time.perf_counter()
    _, rollout_ctx, rollout_qs = load_context(rollout_dir)
    t1 = time.perf_counter()
    targets = {
        "mira.sen@tamarind.example": "Mira Sen (R017)",
        "robin.kaur.f8a80e2@tamarind.example": "Robin Kaur (R070)",
    }
    for q in rollout_qs:
        login = q["login"].lower()
        if login in targets and q["at"] == "2026-12-14T09:00+05:30":
            res = starter.answer(q, rollout_ctx)
            print(f"{targets[login]} [{login}] -> {format_decision(res)}")
    print(f"(Loaded & indexed 10,000-person dataset in {t1 - t0:.3f}s)")

    print("\n=== 3. DUPLICATE EVENT & LIVE UPDATE SIMULATION ===")
    mira_900 = next(q for q in mira_qs if q["at"] == "2026-12-14T09:00+05:30")
    before = starter.answer(mira_900, pilot_ctx)

    # Simulate a duplicate sheet event arriving with the exact same ID & revision
    live_ctx = copy.deepcopy(pilot_ctx)
    trip_key = ("TW", before["passage"]["trip"], "2026-12-14")
    sheets, marshals = live_ctx["dispatch_by_trip"][trip_key]
    existing_sheet_ids = {s[3] for s in sheets}
    dup_sheet = sheets[0]
    if dup_sheet[3] not in existing_sheet_ids:
        sheets.append(dup_sheet)
    after_dup = starter.answer(mira_900, live_ctx)
    print(f"After duplicate event: gate={after_dup['decision']['gate']} (unchanged: {after_dup == before})")

    # Simulate a new sheet revision moving R017 to Gate 9 before marshal confirms
    t_upd0 = time.perf_counter()
    new_rev = max(s[0] for s in sheets) + 1
    sheets.append((new_rev, starter.parse_ts("2026-12-14T09:00+05:30"), None, "x_live_sheet_rev", "R017", 9))
    after_live = starter.answer(mira_900, live_ctx)
    t_upd1 = time.perf_counter()
    print(
        f"After unconfirmed Gate 9 sheet revision: {format_decision(after_live)} "
        f"(re-evaluated in {(t_upd1 - t_upd0) * 1000:.3f} ms)"
    )


if __name__ == "__main__":
    main()
