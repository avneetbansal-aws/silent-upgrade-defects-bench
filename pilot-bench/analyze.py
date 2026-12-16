"""Aggregate results/t*/runs.jsonl into tables (markdown)."""
import glob
import json
from collections import defaultdict

PRICE = {  # USD per million tokens (input, output), public list prices
    "us.anthropic.claude-haiku-4-5-20251001-v1:0": (1.0, 5.0),
    "us.anthropic.claude-sonnet-4-5-20250929-v1:0": (3.0, 15.0),
}
NAME = {"us.anthropic.claude-haiku-4-5-20251001-v1:0": "Haiku 4.5",
        "us.anthropic.claude-sonnet-4-5-20250929-v1:0": "Sonnet 4.5", "none": "-"}
MNAME = {"M0": "M0 tools only", "M1": "M1 one-shot", "M2": "M2 dry-run agent",
         "M3": "M3 sandbox agent"}

runs = []
for f in sorted(glob.glob("results/t*/runs.jsonl")):
    runs += [json.loads(l) for l in open(f) if l.strip()]


def cost(r):
    u = r.get("usage")
    if not u:
        return 0.0
    pi, po = PRICE[r["model"]]
    return (u["input_tokens"] * pi + u["output_tokens"] * po) / 1e6


groups = defaultdict(list)
for r in runs:
    groups[(r["method"], r["model"])].append(r)

print(f"Total runs: {len(runs)}; scenarios: {len({r['scenario'] for r in runs})}\n")
print("| Method | Model | Runs | Upgrade success | Required changes made | Silent defects / scenario | Scenarios with a silent defect | Trap items kept as defects | Unneeded changes / scenario | Rounds | Cost / scenario (USD) | Format or run errors |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|")
for (m, model), rs in sorted(groups.items()):
    ok = [r for r in rs if "error" not in r]
    n = len(ok)
    if not n:
        print(f"| {MNAME[m]} | {NAME[model]} | {len(rs)} | no valid runs | | | | | | | | {len(rs)} |")
        continue
    succ = sum(r["upgrade_success"] and r["silent_defects"] == 0 and r["unneeded_changes"] == 0 for r in ok)
    req = sum(r["required_changes"] for r in ok)
    cor = sum(r["correct_changes"] for r in ok)
    dfc = sum(r["silent_defects"] for r in ok)
    withd = sum(r["silent_defects"] > 0 for r in ok)
    tr = sum(r["trap_items"] for r in ok)
    trd = sum(r["trap_defects"] for r in ok)
    un = sum(r["unneeded_changes"] for r in ok)
    rounds = sum(r.get("rounds", 0) for r in ok) / n
    c = sum(cost(r) for r in ok) / n
    print(f"| {MNAME[m]} | {NAME[model]} | {n} | {succ}/{n} ({100*succ/n:.0f}%) | {cor}/{req} ({100*cor/req:.0f}%) | {dfc/n:.2f} | {withd}/{n} | {trd}/{tr} | {un/n:.2f} | {rounds:.1f} | {c:.3f} | {len(rs)-n} |")

# per item type
print("\nPer item type (correct / present), by method and model\n")
items = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))
for r in runs:
    if "error" in r:
        continue
    for it in r["items"]:
        if not it["must_change"]:
            continue
        cell = items[it["item"]][(r["method"], NAME[r["model"]])]
        cell[1] += 1
        cell[0] += it["status"] == "ok"
        cell[2] += it["status"] == "defect"
cols = sorted({k for v in items.values() for k in v})
print("| Item | " + " | ".join(f"{MNAME[m].split()[0]} {mo}" for m, mo in cols) + " |")
print("|---|" + "---|" * len(cols))
for it in sorted(items):
    row = []
    for c in cols:
        v = items[it].get(c)
        row.append(f"{v[0]}/{v[1]}" + (f" ({v[2]} silent)" if v[2] else "") if v else "")
    print(f"| {it} | " + " | ".join(row) + " |")

print("\nTotal model cost (USD): %.2f" % sum(cost(r) for r in runs))
