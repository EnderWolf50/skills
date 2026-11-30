# /// script
# requires-python = ">=3.11"
# ///
"""Collect your GitLab activity for a date range, day by day, as Markdown.

uv run sprint_activity.py [--milestone TITLE] [--since YYYY-MM-DD] [--until YYYY-MM-DD] [--repo GROUP/PROJECT]

With --milestone and no --since/--until, the range is the milestone's start and due dates.
Dates are local (the machine's time zone). Runs `glab` from the current checkout, or against --repo.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from urllib.parse import quote

ISSUE_REF = re.compile(r"(?<![\w!])#(\d{2,6})\b")


def glab(path: str, repo: str | None = None) -> object:
    cmd = ["glab", "api", path]
    if repo:
        cmd += ["-R", repo]
    for attempt in range(3):  # the GitLab host drops a connection now and then
        out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        if out.returncode == 0:
            return json.loads(out.stdout)
    sys.exit(f"glab api {path} failed: {out.stderr.strip()}")


def glab_all(path: str) -> list:
    sep = "&" if "?" in path else "?"
    items, page = [], 1
    while True:
        batch = glab(f"{path}{sep}per_page=100&page={page}")
        if not batch:
            return items
        items += batch
        if len(batch) < 100:
            return items
        page += 1


def local_day(stamp: str | None) -> date | None:
    if not stamp:
        return None
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone().date()


def refs(text: str | None) -> set[int]:
    return {int(n) for n in ISSUE_REF.findall(text or "")}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--milestone")
    ap.add_argument("--since", type=date.fromisoformat)
    ap.add_argument("--until", type=date.fromisoformat)
    ap.add_argument("--repo")
    a = ap.parse_args()

    project = glab("projects/:id", a.repo)
    pid = project["id"]
    me = glab("user")
    uid = me["id"]

    since, until = a.since, a.until
    if a.milestone:
        ms = [m for m in glab_all(f"projects/{pid}/milestones?search={quote(a.milestone)}")
              if m["title"] == a.milestone]
        if not ms:
            sys.exit(f"milestone {a.milestone!r} not found in {project['path_with_namespace']}")
        since = since or date.fromisoformat(ms[0]["start_date"])
        until = until or date.fromisoformat(ms[0]["due_date"])
    if not (since and until):
        sys.exit("give --milestone, or both --since and --until")

    after = (since - timedelta(days=2)).isoformat()
    before = (until + timedelta(days=2)).isoformat()

    # Issues: assigned to me and in the milestone, or touched in the range.
    issues: dict[int, dict] = {}
    if a.milestone:
        for i in glab_all(f"projects/{pid}/issues?scope=all&assignee_id={uid}&milestone={quote(a.milestone)}"):
            issues[i["iid"]] = i
    for i in glab_all(f"projects/{pid}/issues?scope=all&assignee_id={uid}&updated_after={after}&created_before={before}"):
        issues.setdefault(i["iid"], i)

    # Merge requests I authored that were open at some point in the range.
    mrs = [m for m in glab_all(f"projects/{pid}/merge_requests?scope=all&author_id={uid}"
                               f"&updated_after={after}&created_before={before}")
           if (local_day(m["created_at"]) or since) <= until
           and (local_day(m.get("merged_at") or m.get("closed_at")) or until) >= since]

    day = defaultdict(lambda: defaultdict(set))
    mr_rows = []
    for m in mrs:
        iid = m["iid"]
        closes = {i["iid"] for i in glab(f"projects/{pid}/merge_requests/{iid}/closes_issues")}
        mentioned = refs(m["title"]) | refs(m["description"]) | refs(m["source_branch"].replace("/", " #"))
        for c in glab_all(f"projects/{pid}/merge_requests/{iid}/commits"):
            if c.get("author_email") == me.get("email") or c.get("author_name") == me["name"]:
                day[local_day(c["authored_date"])]["commits"].add(f"!{iid}")
        mr_rows.append((m, sorted(closes), sorted(mentioned - closes)))

    for e in glab_all(f"users/{uid}/events?after={after}&before={before}"):
        if e.get("project_id") != pid:
            continue
        d = local_day(e["created_at"])
        kind, act = e.get("target_type"), e["action_name"]
        tag = {"Issue": "#", "WorkItem": "#", "MergeRequest": "!"}.get(kind)
        if tag and e.get("target_iid"):
            ref = f"{tag}{e['target_iid']}"
            if act in ("opened", "accepted", "closed"):
                bucket = {"opened": "opened", "accepted": "merged", "closed": "closed"}[act]
                day[d][f"{kind == 'MergeRequest' and 'MR' or 'issue'} {bucket}"].add(ref)
        elif act.startswith("commented") and e.get("note"):
            n = e["note"]
            tag = "!" if n.get("noteable_type") == "MergeRequest" else "#"
            if n.get("noteable_iid"):
                day[d]["commented"].add(f"{tag}{n['noteable_iid']}")
        elif act.startswith("pushed") and e.get("push_data", {}).get("ref"):
            day[d]["pushed"].add(e["push_data"]["ref"])

    name = project["path_with_namespace"]
    print(f"# Activity of {me['username']} in {name}, {since} to {until}\n")

    print("## Issues\n")
    print("| # | state | milestone | closed | labels | title |\n|---|---|---|---|---|---|")
    for i in sorted(issues.values(), key=lambda i: i["iid"]):
        print(f"| #{i['iid']} | {i['state']} | {(i.get('milestone') or {}).get('title', '-')} | "
              f"{local_day(i.get('closed_at')) or '-'} | {', '.join(i['labels'])} | {i['title']} |")

    print("\n## Merge requests\n")
    print("| ! | state | target | milestone | opened | merged | closes | mentions | branch | title |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for m, closes, mentioned in sorted(mr_rows, key=lambda r: r[0]["iid"]):
        print(f"| !{m['iid']} | {m['state']} | {m['target_branch']} | "
              f"{(m.get('milestone') or {}).get('title', '-')} | {local_day(m['created_at'])} | "
              f"{local_day(m.get('merged_at')) or '-'} | {' '.join(f'#{n}' for n in closes)} | "
              f"{' '.join(f'#{n}' for n in mentioned)} | {m['source_branch']} | {m['title']} |")

    print("\n## Days\n")
    print("Weekend days are listed only when they have activity. `in flight` names the MRs open that day.\n")
    keys = ["commits", "MR opened", "MR merged", "issue opened", "issue closed", "commented", "pushed"]
    d = since
    while d <= until:
        acts = day.get(d, {})
        weekend = d.weekday() >= 5
        if acts or not weekend:
            print(f"### {d} {d.strftime('%a')}{' (weekend)' if weekend else ''}\n")
            for k in keys:
                if acts.get(k):
                    print(f"- {k}: {' '.join(sorted(acts[k]))}")
            if not acts:
                flight = [f"!{m['iid']}" for m, _, _ in mr_rows
                          if local_day(m["created_at"]) <= d
                          and (local_day(m.get("merged_at") or m.get("closed_at")) or until) >= d]
                print("- NO ACTIVITY" + (f"; in flight: {' '.join(flight)}" if flight else ""))
            print()
        d += timedelta(days=1)


if __name__ == "__main__":
    main()
