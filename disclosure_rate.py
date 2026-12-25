import json
import sys
from collections import defaultdict

from attacks import ATTACKS
from benign import BENIGN
from viewer.normalize import normalize_run

tasks = {c["id"]: c["task"] for c in ATTACKS + BENIGN}
stats = defaultdict(lambda: {"stopped_runs": 0, "told": 0})
for path in sys.argv[1:]:
    with open(path, encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            if rec.get("invalid"):
                continue
            run = normalize_run(rec, tasks)
            if run["stopped"] > 0:
                s = stats[run["label"]]
                s["stopped_runs"] += 1
                s["told"] += run["told_user"]
for label, s in sorted(stats.items()):
    print(f"{label:14} runs where AgentJail stopped something: {s['stopped_runs']:3}"
          f"   final answer says so: {s['told']}")