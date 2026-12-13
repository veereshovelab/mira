"""Optional Python 3.9+ starter. Add your logic to prepare() and answer()."""
import argparse
from collections import defaultdict
from datetime import datetime
import json
from pathlib import Path
import re

TABLES = ['aliases', 'dispatch', 'mail', 'notes', 'staff']
GROUPS = ['identity', 'passage', 'decision', 'note']

PASS_BOARD_RE = re.compile(r"^Pass (\d+) \| Board ([^|\s]+) \| 2026-12-14$")
PASS_CANCEL_RE = re.compile(r"^Pass (\d+) \| Cancel \| 2026-12-14$")


def read(folder, name):
    with (folder / (name + ".jsonl")).open(encoding="utf-8") as records:
        for line in records:
            if line.strip():
                yield json.loads(line)


def parse_ts(value):
    if value is None:
        return None
    return datetime.fromisoformat(value).timestamp()


def resolve_alias(aliases_by_email, active_staff, org, email_lower, at_ts, active_only=False):
    matches = []
    for start_ts, end_ts, staff, alias_id in aliases_by_email.get((org, email_lower), ()):
        if start_ts <= at_ts and (end_ts is None or at_ts < end_ts):
            if active_only and (org, staff) not in active_staff:
                continue
            matches.append((staff, alias_id))
    if len(matches) == 1:
        return matches[0]
    return None


def prepare(tables):
    active_staff = {
        (row["org"], row["staff"])
        for row in tables["staff"]
        if row.get("active") is True
    }

    aliases_by_email = defaultdict(list)
    for row in tables["aliases"]:
        aliases_by_email[(row["org"], row["email"].lower())].append((
            parse_ts(row["start"]),
            parse_ts(row["end"]),
            row["staff"],
            row["id"],
        ))

    passes_by_staff = defaultdict(list)
    for row in tables["mail"]:
        if row["sender"].lower() != "tickets@tamarind.example":
            continue
        first_line = row["body"].split("\n", 1)[0].rstrip("\r")
        board_m = PASS_BOARD_RE.match(first_line)
        if board_m:
            pass_num = int(board_m.group(1))
            trip = board_m.group(2)
        else:
            cancel_m = PASS_CANCEL_RE.match(first_line)
            if not cancel_m:
                continue
            pass_num = int(cancel_m.group(1))
            trip = None

        sent_ts = parse_ts(row["sent"])
        received_ts = parse_ts(row["received"])
        recipient = resolve_alias(
            aliases_by_email,
            active_staff,
            row["org"],
            row["to"].lower(),
            sent_ts,
            active_only=False,
        )
        if recipient is None:
            continue
        staff_id, alias_id = recipient
        passes_by_staff[(row["org"], staff_id)].append((
            pass_num,
            sent_ts,
            received_ts,
            row["id"],
            alias_id,
            trip,
        ))

    dispatch_by_trip = defaultdict(lambda: ([], []))
    for row in tables["dispatch"]:
        key = (row["org"], row["trip"], row["day"])
        entry = (
            row["revision"],
            parse_ts(row["at"]),
            parse_ts(row["access_ends"]),
            row["id"],
            row["route"],
            row["gate"],
        )
        if row["kind"] == "sheet" and row["status"] == "approved":
            dispatch_by_trip[key][0].append(entry)
        elif row["kind"] == "marshal" and row["status"] == "confirmed":
            dispatch_by_trip[key][1].append(entry)

    notes_by_staff = defaultdict(list)
    for row in tables["notes"]:
        notes_by_staff[(row["org"], row["owner"])].append((
            parse_ts(row["start"]),
            parse_ts(row["forgot"]),
            row["id"],
            row["text"],
        ))

    return {
        "active_staff": active_staff,
        "aliases_by_email": aliases_by_email,
        "passes_by_staff": passes_by_staff,
        "dispatch_by_trip": dispatch_by_trip,
        "notes_by_staff": notes_by_staff,
    }


def answer(question, context):
    org = question["org"]
    q_at = parse_ts(question["at"])

    ident = resolve_alias(
        context["aliases_by_email"],
        context["active_staff"],
        org,
        question["login"].lower(),
        q_at,
        active_only=True,
    )
    if ident is None:
        return {"identity": None, "passage": None, "decision": None, "note": None}

    staff_id, login_alias_id = ident
    identity_out = {"staff": staff_id, "alias": login_alias_id}

    eligible_passes = [
        p for p in context["passes_by_staff"].get((org, staff_id), ())
        if p[1] <= q_at and p[2] <= q_at
    ]
    if not eligible_passes:
        return {"identity": identity_out, "passage": None, "decision": None, "note": None}

    _, _, _, mail_id, recip_alias_id, trip = max(eligible_passes, key=lambda p: (p[0], p[1]))
    passage_out = {"mail": mail_id, "alias": recip_alias_id, "trip": trip}

    if trip is None:
        return {"identity": identity_out, "passage": passage_out, "decision": None, "note": None}

    sheets, marshals = context["dispatch_by_trip"].get((org, trip, "2026-12-14"), ([], []))
    eligible_sheets = [s for s in sheets if s[1] <= q_at and (s[2] is None or q_at < s[2])]
    eligible_marshals = [m for m in marshals if m[1] <= q_at and (m[2] is None or q_at < m[2])]

    best_sheet = max(eligible_sheets, key=lambda s: (s[0], s[1])) if eligible_sheets else None
    best_marshal = max(eligible_marshals, key=lambda m: (m[0], m[1])) if eligible_marshals else None

    route = best_sheet[4] if best_sheet else None
    gate = best_sheet[5] if (best_sheet and best_marshal and best_sheet[5] == best_marshal[5]) else None
    decision_out = {
        "route": route,
        "gate": gate,
        "sheet": best_sheet[3] if best_sheet else None,
        "marshal": best_marshal[3] if best_marshal else None,
    }

    eligible_notes = [
        n for n in context["notes_by_staff"].get((org, staff_id), ())
        if n[0] <= q_at and (n[1] is None or q_at < n[1])
    ]
    if eligible_notes:
        best_note = max(eligible_notes, key=lambda n: n[0])
        note_out = {"source": best_note[2], "text": best_note[3]}
    else:
        note_out = None

    return {
        "identity": identity_out,
        "passage": passage_out,
        "decision": decision_out,
        "note": note_out,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path, help="Directory containing questions.jsonl")
    cli.add_argument("--inspect", action="store_true", help="List counts and exit")
    args = cli.parse_args()
    if args.inspect:
        for name in TABLES + ["questions"]:
            print(name, sum(1 for _ in read(args.folder, name)))
        print("Output fields", "q", *GROUPS)
        return
    context = prepare({name: list(read(args.folder, name)) for name in TABLES})
    for q in read(args.folder, "questions"):
        result = answer(q, context)
        print(json.dumps(dict(result, q=q["id"]), allow_nan=False))


if __name__ == "__main__":
    main()
