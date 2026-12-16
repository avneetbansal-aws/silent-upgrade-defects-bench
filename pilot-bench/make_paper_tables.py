"""Build manuscript tables (markdown) and Figure 2 from results/t*/runs.jsonl."""
import glob, json, math, collections, re
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

runs = []
for f in sorted(glob.glob("results/t*/runs.jsonl")):
    runs += [json.loads(l) for l in open(f) if l.strip()]
PRICE = {"us.anthropic.claude-haiku-4-5-20251001-v1:0": (1.0, 5.0),
         "us.anthropic.claude-sonnet-4-5-20250929-v1:0": (3.0, 15.0)}
MN = {"us.anthropic.claude-haiku-4-5-20251001-v1:0": "Haiku 4.5",
      "us.anthropic.claude-sonnet-4-5-20250929-v1:0": "Sonnet 4.5", "none": ""}
ORDER = [("M0", "none"), ("M1", "H"), ("M1", "S"), ("M2", "H"), ("M2", "S"), ("M3", "H"), ("M3", "S")]
def key(r):
    m = r["method"]; mod = r["model"]
    return (m, "none" if m == "M0" else ("H" if "haiku" in mod else "S"))
g = collections.defaultdict(list)
for r in runs: g[key(r)].append(r)
def label(k):
    m, mod = k
    return {"M0": "M0 tools only", "M1": "M1 one-shot", "M2": "M2 dry-run agent", "M3": "M3 sandbox agent"}[m] + \
        ("" if mod == "none" else (" (Haiku 4.5)" if mod == "H" else " (Sonnet 4.5)"))
def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return 100 * (c - h), 100 * (c + h)
def cost(r):
    u = r.get("usage")
    if not u: return 0.0
    pi, po = PRICE[r["model"]]
    return (u["input_tokens"] * pi + u["output_tokens"] * po) / 1e6
rows = []; stats = {}
for k in ORDER:
    rs = g[k]; n = len(rs)
    acc = sum(r["upgrade_success"] for r in rs)
    cor = sum(r["upgrade_success"] and r["silent_defects"] == 0 and r["unneeded_changes"] == 0 for r in rs)
    accs = [r for r in rs if r["upgrade_success"]]
    sil_acc = sum(r["silent_defects"] > 0 for r in accs)
    sd = sum(r["silent_defects"] for r in rs) / n
    trap_ok = sum(i["status"] == "ok" for r in rs for i in r["items"] if i["must_change"] and "TRAP" in i["item"])
    rounds = sum(r.get("rounds", 0) for r in rs) / n
    c = sum(cost(r) for r in rs) / n
    lo, hi = wilson(cor, n); lo = max(0, lo)
    stats[k] = (acc, cor, n)
    rows.append(f"| {label(k)} | {acc}/{n} ({100*acc/n:.0f}%) | {cor}/{n} ({100*cor/n:.0f}%; {lo:.0f} to {hi:.0f}) | {sil_acc}/{acc} | {sd:.2f} | {trap_ok}/20 | {rounds:.1f} | {c:.3f} |")
t2 = ["| Method | Accepted | Correct (95% CI) | Accepted with a silent defect | Silent defects per scenario | Trap items correct | Rounds | Cost per scenario (USD) |",
      "|---|---|---|---|---|---|---|---|"] + rows
# item table
NAME = {"crd-v1beta1+cr": ("CustomResourceDefinition v1beta1 and custom resource", 22),
        "cronjob-v1beta1": ("CronJob batch/v1beta1", 25), "csistoragecapacity-v1beta1": ("CSIStorageCapacity v1beta1", 27),
        "endpointslice-v1beta1": ("EndpointSlice v1beta1", 25), "flowschema-v1beta1": ("FlowSchema v1beta1", 26),
        "flowschema-v1beta2": ("FlowSchema v1beta2", 29), "flowschema-v1beta3": ("FlowSchema v1beta3", 32),
        "hpa-v2beta1": ("HorizontalPodAutoscaler v2beta1", 25), "hpa-v2beta2": ("HorizontalPodAutoscaler v2beta2", 26),
        "ingress-extensions-v1beta1": ("Ingress extensions/v1beta1", 22), "ingress-networking-v1beta1": ("Ingress networking.k8s.io/v1beta1", 22),
        "pdb-empty-selector-TRAP": ("PodDisruptionBudget, empty selector (trap)", 25), "pdb-v1beta1": ("PodDisruptionBudget, ordinary", 25),
        "priorityclass-v1beta1": ("PriorityClass v1beta1", 22), "psp-TRAP": ("PodSecurityPolicy (trap)", 25),
        "role-v1beta1": ("Role rbac v1beta1", 22), "runtimeclass-v1beta1": ("RuntimeClass v1beta1", 25)}
cell = collections.defaultdict(lambda: [0, 0, 0])
for r in runs:
    for i in r["items"]:
        if i["must_change"]:
            c = cell[(i["item"], key(r))]; c[1] += 1; c[0] += i["status"] == "ok"; c[2] += i["status"] == "defect"
short = {("M0", "none"): "M0", ("M1", "H"): "M1 H", ("M1", "S"): "M1 S", ("M2", "H"): "M2 H", ("M2", "S"): "M2 S", ("M3", "H"): "M3 H", ("M3", "S"): "M3 S"}
t3 = ["| Item type | Removed in | " + " | ".join(short[k] for k in ORDER) + " |", "|---|---|" + "---|" * len(ORDER)]
for it in sorted(NAME, key=lambda x: (NAME[x][1], NAME[x][0])):
    cells = []
    for k in ORDER:
        c = cell[(it, k)]
        cells.append(f"{c[0]}/{c[1]}" + (f" ({c[2]})" if c[2] else ""))
    t3.append(f"| {NAME[it][0]} | 1.{NAME[it][1]} | " + " | ".join(cells) + " |")
tot_cost = sum(cost(r) for r in runs)
open("/tmp/sud_t2.md", "w").write("\n".join(t2) + "\n")
open("/tmp/sud_t3.md", "w").write("\n".join(t3) + "\n")
print("\n".join(t2)); print(); print("\n".join(t3)); print("total cost", round(tot_cost, 2), "runs", len(runs))
# silent defects by item, LLM methods only
sd = collections.Counter(); tot = collections.Counter()
for r in runs:
    if r["method"] == "M0": continue
    for i in r["items"]:
        if i["must_change"]:
            tot[i["item"]] += 1; sd[i["item"]] += i["status"] == "defect"
print({k: f"{sd[k]}/{tot[k]}" for k in sd if sd[k]})
print("LLM silent total", sum(sd.values()), "of", sum(tot.values()))
# figure
fig, ax = plt.subplots(figsize=(8, 3.8), dpi=200)
labs = [label(k).replace(" (", "\n(") for k in ORDER]
x = range(len(ORDER)); w = 0.38
a = [100 * stats[k][0] / stats[k][2] for k in ORDER]; b = [100 * stats[k][1] / stats[k][2] for k in ORDER]
ax.bar([i - w / 2 for i in x], a, w, label="Accepted (applies cleanly)", color="#9aa5b1")
ax.bar([i + w / 2 for i in x], b, w, label="Correct (no silent defect)", color="#1f4e79")
for i, (u, v) in enumerate(zip(a, b)):
    ax.text(i - w / 2, u + 1, f"{u:.0f}", ha="center", fontsize=7); ax.text(i + w / 2, v + 1, f"{v:.0f}", ha="center", fontsize=7)
ax.set_xticks(list(x)); ax.set_xticklabels(labs, fontsize=6.5); ax.set_ylabel("Scenarios (%), n = 30", fontsize=8)
ax.set_ylim(0, 110); ax.legend(fontsize=7, frameon=False, loc="upper left"); ax.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig("figure2_pilot.png"); plt.savefig("figure2_pilot.eps")
