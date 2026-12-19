#!/usr/bin/env python3
"""Public record of the reschedule / stale-copy problem behind the DASH incident.

Fetches title, author, dates and state of the THORChain and MAYAChain issues
and merge requests cited in the report from the public GitLab API.
"""

import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import GITLAB, fetch, header, write_csv  # noqa: E402

ITEMS = [
    ("thorchain/thornode", "issues", 631),
    ("thorchain/thornode", "merge_requests", 1238),
    ("thorchain/thornode", "issues", 860),
    ("thorchain/thornode", "issues", 2846),
    ("thorchain/thornode", "merge_requests", 5128),
    ("thorchain/thornode", "issues", 3365),
    ("thorchain/thornode", "merge_requests", 5156),
    ("thorchain/thornode", "merge_requests", 5428),
    ("thorchain/thornode", "merge_requests", 5505),
    ("mayachain/mayanode", "merge_requests", 934),
    ("mayachain/mayanode", "merge_requests", 935),
]


def main():
    header("06  Public issue / merge request timeline")
    rows = []
    for project, kind, iid in ITEMS:
        p = urllib.parse.quote(project, safe="")
        d = fetch(f"{GITLAB}/projects/{p}/{kind}/{iid}")
        ref = ("#" if kind == "issues" else "!") + str(iid)
        rows.append([d["created_at"][:10], project, ref, d["author"]["username"], d["state"],
                     (d.get("merged_at") or d.get("closed_at") or "")[:10], d["title"], d["web_url"]])
    rows.sort()
    for r in rows:
        print(f"  {r[0]}  {r[1]:20s} {r[2]:6s} {r[4]:7s} {r[5]:10s} {r[3]:16s} {r[6][:80]}")
    write_csv("repo_timeline.csv",
              ["created", "project", "ref", "author", "state", "merged_or_closed", "title", "url"], rows)


if __name__ == "__main__":
    main()
