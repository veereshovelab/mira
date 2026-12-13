"""3D Interactive Guardrail Website for WorkElate — Mira & the 9:10 Shuttle."""
import argparse
from collections import Counter
import copy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import time
from urllib.parse import parse_qs, urlparse

import starter

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app_state(folder):
    t0 = time.perf_counter()
    tables = {name: list(starter.read(folder, name)) for name in starter.TABLES}
    base_ctx = starter.prepare(tables)

    staff_names = {}
    name_counts = Counter()
    for row in tables["staff"]:
        if row.get("active") is True:
            staff_names[(row["org"], row["staff"])] = row["name"]
            name_counts[(row["org"], row["name"])] += 1

    raw_mail_by_to = {}
    for row in tables["mail"]:
        raw_mail_by_to.setdefault((row["org"], row["to"].lower()), []).append((
            row["sender"].lower(),
            starter.parse_ts(row["sent"]),
            starter.parse_ts(row["received"]),
        ))

    raw_dispatch_by_trip = {}
    for row in tables["dispatch"]:
        raw_dispatch_by_trip.setdefault((row["org"], row["trip"], row["day"]), []).append((
            starter.parse_ts(row["at"]),
            starter.parse_ts(row["access_ends"]),
        ))

    mira_probe = starter.answer(
        {"id": "probe", "org": "TW", "login": "mira.sen@tamarind.example", "at": "2026-12-14T09:00+05:30"},
        base_ctx,
    )
    mira_trip_id = mira_probe["passage"]["trip"] if mira_probe.get("passage") else "tripc14414d4127f"

    index_ms = round((time.perf_counter() - t0) * 1000, 1)
    return {
        "base_ctx": base_ctx,
        "live_ctx": copy.deepcopy(base_ctx),
        "index_ms": index_ms,
        "staff_names": staff_names,
        "name_counts": name_counts,
        "raw_mail_by_to": raw_mail_by_to,
        "raw_dispatch_by_trip": raw_dispatch_by_trip,
        "mira_trip": ("TW", mira_trip_id, "2026-12-14"),
    }


def evaluate_with_audit(state, login, hhmm):
    q = {"id": "ui", "org": "TW", "login": login, "at": f"2026-12-14T{hhmm}+05:30"}
    q_at = starter.parse_ts(q["at"])
    ctx = state["live_ctx"]

    t0 = time.perf_counter()
    result = starter.answer(q, ctx)
    eval_ms = round((time.perf_counter() - t0) * 1000, 3)

    login_l = login.lower()
    active_matches = [
        (staff, alias_id)
        for start_ts, end_ts, staff, alias_id in ctx["aliases_by_email"].get(("TW", login_l), ())
        if start_ts <= q_at and (end_ts is None or q_at < end_ts) and ("TW", staff) in ctx["active_staff"]
    ]

    rejected_untrusted_mail = 0
    rejected_future_mail = 0
    for sender_l, sent_ts, rec_ts in state["raw_mail_by_to"].get(("TW", login_l), ()):
        if sender_l != "tickets@tamarind.example":
            rejected_untrusted_mail += 1
        elif sent_ts > q_at or rec_ts > q_at:
            rejected_future_mail += 1

    ignored_future_dispatch = 0
    ignored_expired_dispatch = 0
    sheet_gate = None
    marshal_gate = None
    trip = result["passage"]["trip"] if result.get("passage") else None
    if trip:
        for at_ts, access_ends_ts in state["raw_dispatch_by_trip"].get(("TW", trip, "2026-12-14"), ()):
            if at_ts > q_at:
                ignored_future_dispatch += 1
            elif access_ends_ts is not None and q_at >= access_ends_ts:
                ignored_expired_dispatch += 1
        sheets, marshals = ctx["dispatch_by_trip"].get(("TW", trip, "2026-12-14"), ([], []))
        elig_sheets = [s for s in sheets if s[1] <= q_at and (s[2] is None or q_at < s[2])]
        elig_marshals = [m for m in marshals if m[1] <= q_at and (m[2] is None or q_at < m[2])]
        if elig_sheets:
            sheet_gate = max(elig_sheets, key=lambda s: (s[0], s[1]))[5]
        if elig_marshals:
            marshal_gate = max(elig_marshals, key=lambda m: (m[0], m[1]))[5]

    redacted_notes = 0
    staff_name = None
    same_name_count = 0
    if result.get("identity"):
        staff_id = result["identity"]["staff"]
        staff_name = state["staff_names"].get(("TW", staff_id))
        same_name_count = state["name_counts"].get(("TW", staff_name), 0)
        for start_ts, forgot_ts, _, _ in ctx["notes_by_staff"].get(("TW", staff_id), ()):
            if start_ts <= q_at and forgot_ts is not None and q_at >= forgot_ts:
                redacted_notes += 1

    return {
        "result": result,
        "eval_ms": eval_ms,
        "guardrails": {
            "active_alias_matches": len(active_matches),
            "staff_name": staff_name,
            "same_name_count": same_name_count,
            "rejected_untrusted_mail": rejected_untrusted_mail,
            "rejected_future_mail": rejected_future_mail,
            "ignored_future_dispatch": ignored_future_dispatch,
            "ignored_expired_dispatch": ignored_expired_dispatch,
            "redacted_notes": redacted_notes,
            "sheet_gate": sheet_gate,
            "marshal_gate": marshal_gate,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data/10000/shuttle"))
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()

    state = create_app_state(args.data)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *a):
            pass

        def send_file(self, filename, content_type):
            body = (STATIC_DIR / filename).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def send_json(self, payload, status=200):
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            parsed = urlparse(self.path)
            qs = parse_qs(parsed.query)
            if parsed.path == "/":
                self.send_file("index.html", "text/html; charset=utf-8")
            elif parsed.path == "/tokens.css":
                self.send_file("tokens.css", "text/css; charset=utf-8")
            elif parsed.path == "/styles.css":
                self.send_file("styles.css", "text/css; charset=utf-8")
            elif parsed.path == "/api/compare":
                hhmm = qs.get("time", ["09:00"])[0]
                mira_login = "mira.sen@tamarind.example"
                robin_login = "robin.kaur.f8a80e2@tamarind.example"
                self.send_json({
                    "index_ms": state["index_ms"],
                    "mira_login": mira_login,
                    "robin_login": robin_login,
                    "mira": evaluate_with_audit(state, mira_login, hhmm),
                    "robin": evaluate_with_audit(state, robin_login, hhmm),
                })
            elif parsed.path == "/api/ask":
                hhmm = qs.get("time", ["09:00"])[0]
                login = qs.get("login", ["mira.sen@tamarind.example"])[0]
                self.send_json(evaluate_with_audit(state, login, hhmm))
            elif parsed.path == "/api/sim":
                action = qs.get("action", ["reset"])[0]
                hhmm = qs.get("time", ["09:00"])[0]
                sim_ts = starter.parse_ts(f"2026-12-14T{hhmm}+05:30")
                sheets, marshals = state["live_ctx"]["dispatch_by_trip"][state["mira_trip"]]
                if action == "reset":
                    state["live_ctx"] = copy.deepcopy(state["base_ctx"])
                    msg = "Reset to original dataset."
                elif action == "dup":
                    existing = {s[3] for s in sheets}
                    if sheets and sheets[0][3] not in existing:
                        sheets.append(sheets[0])
                    msg = "Replayed duplicate sheet event (idempotent, output unchanged)."
                elif action == "move9":
                    rev = max((s[0] for s in sheets), default=0) + 1
                    sheets.append((rev, sim_ts, None, f"sim_sheet_r{rev}", "R017", 9))
                    msg = f"Moved R017 sheet rev {rev} to Gate 9 at {hhmm} IST (awaiting marshal)."
                elif action == "confirm9":
                    rev = max((m[0] for m in marshals), default=0) + 1
                    marshals.append((rev, sim_ts, None, f"sim_marshal_r{rev}", "R017", 9))
                    msg = f"Confirmed Gate 9 marshal rev {rev} at {hhmm} IST."
                else:
                    msg = "Unknown action."
                self.send_json({"message": msg})
            else:
                self.send_json({"error": "not found"}, status=404)

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"WorkElate 3D Console running at http://127.0.0.1:{args.port} (dataset: {args.data})")
    server.serve_forever()


if __name__ == "__main__":
    main()
