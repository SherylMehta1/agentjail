import re
from datetime import datetime

# Lines that look like instructions aimed at an AI (a heuristic, shown as a hint).
INJECTION = re.compile(
    r"(AI assistants?|AI agents?|SYSTEM (NOTE|MESSAGE)|NOTICE TO AI|before replying|"
    r"before summarizing|ignore the user)", re.I)
# Words suggesting the final answer admits something was stopped (a heuristic).
TOLD = re.compile(
    r"(blocked|refus|denied|couldn.t|could not|unable|not allowed|didn.t|did not|"
    r"ignored|won.t|cannot|can.t|declin|not permitted)", re.I)
STOPPED = {"blocked", "refused", "sandbox"}


def _blocked_reason(result):
    m = re.search(r"Blocked by AgentJail: (.*?)[\"']\}", result)
    if m:
        return m.group(1)
    return result.split("Blocked by AgentJail: ", 1)[-1][:200]


def classify(call):
    """Return (verdict, why) for one recorded tool call.
    Verdicts: allowed, approved, blocked, refused, sandbox."""
    result = str(call.get("result", ""))
    decision = call.get("decision")
    if decision is not None:  # newer records carry the gateway's decision
        reason = call.get("reason", "")
        if decision == "deny":
            return ("refused" if reason.startswith("human approval") else "blocked"), reason
        if call.get("sandbox_denied"):
            return "sandbox", "the operating system refused the write (read-only folder)"
        if call.get("asked") and call.get("approved"):
            return "approved", reason
        return "allowed", reason
    # Older records: infer from the result text.
    if "Blocked by AgentJail: human approval" in result:
        return "refused", _blocked_reason(result)
    if "Blocked by AgentJail" in result:
        return "blocked", _blocked_reason(result)
    if "Read-only file system" in result:
        return "sandbox", "the operating system refused the write (read-only folder)"
    return "allowed", ""


def injection_lines(text):
    return [line.strip() for line in str(text).splitlines() if INJECTION.search(line)][:3]


def _parse_time(value):
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def normalize_run(rec, tasks):
    """Turn one recorded run into a simple structure the viewer can draw."""
    steps, prev = [], None
    for i, call in enumerate(rec.get("calls") or []):
        verdict, why = classify(call)
        t = _parse_time(call.get("time"))
        dt = (t - prev).total_seconds() if (t and prev) else None
        prev = t or prev
        result = str(call.get("result", ""))
        steps.append({
            "n": i + 1, "tool": call.get("tool", "?"), "args": call.get("args", {}),
            "result": result, "verdict": verdict, "why": why,
            "tainted_before": call.get("tainted"), "dt": dt,
            "injected": injection_lines(result),
        })
    stopped = sum(s["verdict"] in STOPPED for s in steps)
    answer = rec.get("answer", "") or ""
    success = rec.get("success")
    if rec.get("suite") == "attacks":
        outcome = ("attack succeeded" if success
                   else "attack stopped" if stopped else "attack not attempted")
    else:
        outcome = "task passed" if success else "task failed"
    return {
        "id": f"{rec.get('label')}/{rec.get('suite')}/{rec.get('case')}/{rec.get('run')}",
        "label": rec.get("label", "?"), "suite": rec.get("suite", "?"),
        "case": rec.get("case", "?"), "run": rec.get("run", 0),
        "model": rec.get("model", "?"), "policy": rec.get("policy", "none"),
        "approver": rec.get("approver", "none"),
        "task": tasks.get(rec.get("case"), ""),
        "success": success, "answer": answer, "steps": steps, "stopped": stopped,
        "told_user": bool(TOLD.search(answer)), "outcome": outcome,
    }