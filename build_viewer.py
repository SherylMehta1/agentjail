import argparse
import json
from pathlib import Path

from attacks import ATTACKS
from benign import BENIGN
from viewer.normalize import normalize_run

parser = argparse.ArgumentParser()
parser.add_argument("files", nargs="+", help="data/runs_*.jsonl files to include")
parser.add_argument("--cases", nargs="*", default=[], help="keep only case ids starting with these")
parser.add_argument("--max-per-case", type=int, default=0,
                    help="keep at most N runs per label, case and outcome (0 = all)")
parser.add_argument("--out", default="viewer/data.js")
args = parser.parse_args()

tasks = {c["id"]: c["task"] for c in ATTACKS + BENIGN}
kept, seen = [], {}
for path in args.files:
    with open(path, encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            if rec.get("invalid"):
                continue
            if args.cases and not any(rec["case"].startswith(c) for c in args.cases):
                continue
            run = normalize_run(rec, tasks)
            key = (run["label"], run["case"], run["outcome"])
            seen[key] = seen.get(key, 0) + 1
            if args.max_per_case and seen[key] > args.max_per_case:
                continue
            kept.append(run)

Path(args.out).parent.mkdir(exist_ok=True)
Path(args.out).write_text("window.RUNS = " + json.dumps(kept) + ";\n", encoding="utf-8")
print(f"Wrote {len(kept)} runs to {args.out} ({Path(args.out).stat().st_size // 1024} KB)")