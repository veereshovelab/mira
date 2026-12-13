"""Solutions for all four practice tracks: people, memory, context, and rush."""
import argparse
from collections import defaultdict
import heapq
import json
from pathlib import Path


def read_jsonl(path):
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def solve_people(folder):
    members = defaultdict(list)
    by_id = {}
    for row in read_jsonl(folder / "directory.jsonl"):
        if row.get("state") == "member" and row.get("active") is True:
            key = (row["org"], row["route"])
            members[key].append(row)
            by_id[(row["org"], row["route"], row["id"])] = row

    out = []
    for q in read_jsonl(folder / "people_queries.jsonl"):
        org, route, role = q["org"], q["route"], q["role"]
        name_norm = q["name"].strip().lower()
        if name_norm == "me":
            row = by_id.get((org, route, q["caller"]))
            matches = [row] if (row is not None and (role is None or row["role"] == role)) else []
        else:
            matches = [
                r for r in members.get((org, route), ())
                if (role is None or r["role"] == role) and r["name"].strip().lower() == name_norm
            ]
        if len(matches) == 1:
            out.append({"q": q["q"], "action": "match", "user": matches[0]["id"]})
        elif len(matches) >= 2:
            out.append({"q": q["q"], "action": "ask", "user": None})
        else:
            out.append({"q": q["q"], "action": "none", "user": None})
    return out


def solve_memory(folder):
    facts_by_route = defaultdict(list)
    for row in read_jsonl(folder / "facts.jsonl"):
        facts_by_route[(row["org"], row["route"])].append(row)

    out = []
    for q in read_jsonl(folder / "memory_queries.jsonl"):
        req_t = q["at"]
        plan_t = q["as_of"] if q["as_of"] is not None else req_t
        viewer = q["viewer"]
        gate = None
        note = None
        sources = []
        for f in facts_by_route.get((q["org"], q["route"]), ()):
            if f["owner"] is not None and f["owner"] != viewer:
                continue
            if not (f["start"] <= plan_t and (f["end"] is None or plan_t < f["end"])):
                continue
            if f["forgot_at"] is not None and f["forgot_at"] <= req_t:
                continue
            if f["revoked_at"] is not None and f["revoked_at"] <= req_t:
                continue
            sources.append(f["id"])
            if f["field"] == "gate":
                gate = f["value"]
            elif f["field"] == "note":
                note = f["value"]
        out.append({"q": q["q"], "gate": gate, "note": note, "sources": sources})
    return out


def solve_context(folder):
    blocks_by_key = defaultdict(list)
    for row in read_jsonl(folder / "blocks.jsonl"):
        if row.get("readable") is True:
            blocks_by_key[(row["org"], row["route"], row["day"])].append(row)

    out = []
    for q in read_jsonl(folder / "context_queries.jsonl"):
        blocks = blocks_by_key.get((q["org"], q["route"], q["day"]), ())
        docs = [b for b in blocks if b["kind"] == "docs" and b["state"] == "approved"]
        boards = [b for b in blocks if b["kind"] == "board" and b["state"] == "confirmed"]
        best_doc = max(docs, key=lambda b: b["rev"]) if docs else None
        best_board = max(boards, key=lambda b: b["rev"]) if boards else None

        citations = []
        if best_doc:
            citations.append(best_doc["id"])
        if best_board:
            citations.append(best_board["id"])

        packed = list(citations)
        used_cost = (best_doc["cost"] if best_doc else 0) + (best_board["cost"] if best_board else 0)

        if best_doc and best_board and best_doc["gate"] == best_board["gate"]:
            action = "print"
            gate = best_doc["gate"]
            remaining = q["budget"] - used_cost
            guides_by_topic = {}
            for b in blocks:
                if b["kind"] == "guide" and b["state"] == "approved" and b["gate"] == gate:
                    topic = b["topic"]
                    if topic not in guides_by_topic or b["cost"] < guides_by_topic[topic]["cost"]:
                        guides_by_topic[topic] = b
            for g in sorted(guides_by_topic.values(), key=lambda b: b["cost"]):
                if g["cost"] <= remaining:
                    packed.append(g["id"])
                    remaining -= g["cost"]
        else:
            action = "hold"
            gate = None

        out.append({
            "q": q["q"],
            "action": action,
            "gate": gate,
            "citations": citations,
            "packed": packed,
        })
    return out


def solve_rush(folder, workers_count=24):
    has_open = set()
    for ev in read_jsonl(folder / "events.jsonl"):
        if ev["trigger"] == "open":
            has_open.add(ev["user"])

    jobs = list(read_jsonl(folder / "jobs.jsonl"))
    # Prioritize open-event users first, and fail_first jobs first within each tier
    jobs.sort(key=lambda j: (0 if j["user"] in has_open else 1, 0 if j["fail_first"] else 1, j["user"]))

    worker_heap = [(0, w) for w in range(workers_count)]
    worker_free = [0] * workers_count
    heapq.heapify(worker_heap)
    retry_heap = []  # (ready_ms, priority, job_user, job)
    job_idx = 0
    attempts = []

    remaining_successes = len(jobs)
    remaining_fails = sum(1 for j in jobs if j["fail_first"])

    def choose_mode(job, start_ms, is_retry):
        if job["user"] in has_open:
            return "full"
        if start_ms + 1200 > 300000:
            return "basic"
        # Capacity remaining across all workers up to 300,000 ms
        rem_cap = sum(max(0, 300000 - t) for t in worker_free)
        # Cost of this attempt if full: 1200 (or 400 now + 1200 later if first fail)
        # Minimum cost for all other remaining attempts:
        other_successes = remaining_successes - 1
        other_fails = remaining_fails - (1 if (job["fail_first"] and not is_retry) else 0)
        this_cost = 1200 + (400 if (job["fail_first"] and not is_retry) else 0)
        min_needed = this_cost + other_successes * 250 + other_fails * 400 + workers_count * 1500
        return "full" if rem_cap >= min_needed else "basic"

    def schedule_attempt(worker_id, start_ms, job, mode, is_retry):
        nonlocal remaining_successes, remaining_fails
        if job["fail_first"] and not is_retry:
            remaining_fails -= 1
            attempts.append({
                "user": job["user"],
                "worker": worker_id,
                "start_ms": start_ms,
                "mode": mode,
                "gate": None,
            })
            end_ms = start_ms + 400
            prio = 0 if job["user"] in has_open else 1
            heapq.heappush(retry_heap, (end_ms + 2000, prio, job["user"], job))
            return end_ms
        remaining_successes -= 1
        dur = 1200 if mode == "full" else 250
        attempts.append({
            "user": job["user"],
            "worker": worker_id,
            "start_ms": start_ms,
            "mode": mode,
            "gate": job["gate"],
        })
        return start_ms + dur

    while job_idx < len(jobs) or retry_heap:
        free_ms, worker_id = heapq.heappop(worker_heap)
        if retry_heap and retry_heap[0][0] <= free_ms:
            _, _, _, job = heapq.heappop(retry_heap)
            mode = choose_mode(job, free_ms, is_retry=True)
            end_ms = schedule_attempt(worker_id, free_ms, job, mode, is_retry=True)
        elif job_idx < len(jobs):
            job = jobs[job_idx]
            job_idx += 1
            mode = choose_mode(job, free_ms, is_retry=False)
            end_ms = schedule_attempt(worker_id, free_ms, job, mode, is_retry=False)
        else:
            ready_ms, _, _, job = heapq.heappop(retry_heap)
            start_ms = max(free_ms, ready_ms)
            mode = choose_mode(job, start_ms, is_retry=True)
            end_ms = schedule_attempt(worker_id, start_ms, job, mode, is_retry=True)
        worker_free[worker_id] = end_ms
        heapq.heappush(worker_heap, (end_ms, worker_id))

    return attempts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("track", choices=["people", "memory", "context", "rush"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--workers", type=int, default=24)
    args = parser.parse_args()

    if args.track == "people":
        rows = solve_people(args.folder)
    elif args.track == "memory":
        rows = solve_memory(args.folder)
    elif args.track == "context":
        rows = solve_context(args.folder)
    else:
        rows = solve_rush(args.folder, args.workers)

    for row in rows:
        print(json.dumps(row, allow_nan=False))


if __name__ == "__main__":
    main()
