#!/usr/bin/env python3
"""Print the MAYAChain source lines quoted in REPORT.md Appendix C.

Downloads each file from the public GitLab repository at the reviewed
commit and prints the cited line ranges with their line numbers, so the
excerpts in the report can be checked against the original.
"""

import hashlib
import os
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CACHE_DIR, EVIDENCE_DIR, GITLAB, USER_AGENT, header  # noqa: E402

PROJECT = "mayachain/mayanode"
COMMIT = "3e272e957ce656133bf38946affdfa8ec2ff84d0"  # branch mainnet, v1.135.5

SLASHER = "x/mayachain/manager_slasher_current.go"
HANDLER = "x/mayachain/handler_common_outbound.go"
CONSTANTS = "constants/constants_v1.go"

# (label, file, first line, last line) - must match REPORT.md Appendix C.
EXCERPTS = [
    ("C.1 constants", CONSTANTS, 29, 29),
    ("C.1 constants", CONSTANTS, 35, 35),
    ("C.2 LackSigning runs every block", SLASHER, 300, 313),
    ("C.3 only items with an empty OutHash", SLASHER, 348, 348),
    ("C.3 a new vault is needed when no outbound is linked", SLASHER, 570, 570),
    ("C.3 needsNewVault", SLASHER, 1579, 1583),
    ("C.4 a different vault is chosen", SLASHER, 635, 642),
    ("C.5 the item is re-queued on the new vault", SLASHER, 665, 667),
    ("C.5 the item is re-queued on the new vault", SLASHER, 712, 712),
    ("C.5 the old item is marked as sent", SLASHER, 721, 725),
    ("C.6 matching skips items already marked", HANDLER, 452, 454),
    ("C.6 matching requires the assigned vault", HANDLER, 474, 477),
    ("C.7 no match: security event and slash", HANDLER, 615, 627),
    ("C.8 slash above threshold halts the chain", SLASHER, 1230, 1245),
]


def raw_file(path):
    key = f"gitlab-raw|{PROJECT}|{COMMIT}|{path}"
    cache = os.path.join(CACHE_DIR, hashlib.sha256(key.encode()).hexdigest()[:32] + ".txt")
    if os.path.exists(cache) and os.environ.get("AUDIT_NO_CACHE") != "1":
        with open(cache) as f:
            return f.read()
    url = (f"{GITLAB}/projects/{urllib.parse.quote(PROJECT, safe='')}/repository/files/"
           f"{urllib.parse.quote(path, safe='')}/raw?ref={COMMIT}")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=90) as r:
        text = r.read().decode()
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(cache, "w") as f:
        f.write(text)
    return text


def main():
    header(f"07  MAYAChain source excerpts at {PROJECT}@{COMMIT[:9]}")
    files = {p: raw_file(p).split("\n") for p in {e[1] for e in EXCERPTS}}
    out = []
    for label, path, a, b in EXCERPTS:
        link = f"https://gitlab.com/{PROJECT}/-/blob/{COMMIT}/{path}#L{a}" + (f"-{b}" if b != a else "")
        out.append(f"--- {label}: {path}:{a}" + (f"-{b}" if b != a else "") + f"\n    {link}")
        for n in range(a, b + 1):
            out.append(f"{n:5d}  {files[path][n - 1]}")
        out.append("")
    text = "\n".join(out)
    print(text)
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    with open(os.path.join(EVIDENCE_DIR, "source_excerpts.txt"), "w") as f:
        f.write(text + "\n")
    print("  wrote evidence/source_excerpts.txt")


if __name__ == "__main__":
    main()
