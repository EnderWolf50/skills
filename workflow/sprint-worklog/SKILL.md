---
name: sprint-worklog
description: Turn a sprint's GitLab activity into a day-by-day work log for Jira. Use when asked to 整理 a sprint's 工作紀錄 or 工時, fill a work log for a date range, or list what was done each day.
---

`scripts/sprint_activity.py` gathers the raw evidence: your issues, your merge requests (with the issues each closes or mentions), and per local day your commits, opened, merged and closed items, comments and pushes. Days with nothing carry `NO ACTIVITY` and the MRs in flight that day. `<skill>` is this skill's folder; run it from the project's checkout, or pass `--repo`.

```
uv run <skill>/scripts/sprint_activity.py --milestone "Sprint 163" > <scratchpad>/activity.md
uv run <skill>/scripts/sprint_activity.py --since 2026-11-04 --until 2026-11-30 > <scratchpad>/activity.md
```

1. **Range.** Take the milestone or dates from the user. A range that runs past the milestone's due date crosses into the next sprint: say which days belong to which milestone. Done: one range, and every milestone it touches named.
2. **Gather.** Run the script and read its whole output. Done: the file covers every day of the range.
3. **Sort into tickets.** One Jira ticket per issue labelled `Type: Story`, with its MRs (the `closes` and `mentions` columns, then the branch name and title). Every bug, security fix and UAT finding goes into one **Bug fix** ticket. MRs with no issue that change tooling, agent docs, CI or dev scripts go into a separate **unsorted** list for the user to place. An Epic, and a Story label whose content reads like a bug fix, are flagged rather than placed. Backport MRs (target `release/*`) ride with their master MR. Done: every MR and issue in the output sits under one ticket or the unsorted list.
4. **Fill each day.** One row per weekday: date, tickets, what was done, citing `!MR` and `#issue`. Issues opened in bulk on one day are that day's UAT or test session. A weekday with `NO ACTIVITY` gets the work of its `in flight` MRs, marked **(※)**; a likely holiday gets **(?)** since the calendar was not checked. Weekend activity is mentioned under the table, not given a row. Done: every weekday in the range has a row, and every inferred row is marked.
5. **Hand back.** The table, then what waits on the user: the (※) and (?) days, the unsorted list, flagged Stories and Epics, and any days past the milestone. Offer a CSV for Jira import. Done: each open decision names the items it covers.
