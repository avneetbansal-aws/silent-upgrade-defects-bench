"""Run upgrade methods on generated scenarios against kind clusters of the
target versions, then score the applied result.

Example:
  python run.py --scenarios scenarios --methods M0,M1,M2,M3 \
      --models us.amazon.nova-2-lite-v1:0,us.anthropic.claude-sonnet-4-5-20250929-v1:0 \
      --seeds 1 --limit 5
Results: results/runs.jsonl (one line per run), results/plans/<run>.yaml
Resumable: runs already in runs.jsonl are skipped.
"""
import argparse
import json
import os
import time
import traceback

import yaml

from kube import Kube
from methods import METHODS
from score import score_scenario

def context_for(target):
    return f"kind-k1{target}"



def done_ids(path):
    if not os.path.exists(path):
        return set()
    return {json.loads(l)["run_id"] for l in open(path) if l.strip()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenarios", default="scenarios")
    ap.add_argument("--methods", default="M0,M1,M2,M3")
    ap.add_argument("--models", default="us.amazon.nova-2-lite-v1:0")
    ap.add_argument("--seeds", type=int, default=1, help="repeats for LLM methods")
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--limit", type=int, default=0, help="first N scenarios only")
    ap.add_argument("--region", default="us-west-2")
    ap.add_argument("--profile", default=None, help="AWS profile name")
    ap.add_argument("--only-target", type=int, default=0, help="run only scenarios for this target minor")
    ap.add_argument("--out", default="results")
    a = ap.parse_args()

    os.makedirs(os.path.join(a.out, "plans"), exist_ok=True)
    runs_path = os.path.join(a.out, "runs.jsonl")
    skip = done_ids(runs_path)
    scen = sorted(d for d in os.listdir(a.scenarios) if d.startswith("s"))
    if a.limit:
        scen = scen[: a.limit]

    from llm import LLM  # imported here so M0-only runs need no AWS setup

    for sid in scen:
        sdir = os.path.join(a.scenarios, sid)
        answer = json.load(open(os.path.join(sdir, "answer.json")))
        platform_yaml = open(os.path.join(sdir, "platform.yaml")).read()
        docs = [d for d in yaml.safe_load_all(platform_yaml) if d]
        target = answer["target_minor"]
        if a.only_target and target != a.only_target:
            continue
        kube = Kube(context_for(target))
        prefix = f"{sid}-"
        for m in a.methods.split(","):
            models = ["none"] if m == "M0" else a.models.split(",")
            seeds = [0] if m == "M0" else range(a.seeds)
            for model in models:
                for seed in seeds:
                    run_id = f"{sid}|{m}|{model}|{seed}"
                    if run_id in skip:
                        continue
                    t0 = time.time()
                    rec = {"run_id": run_id, "scenario": sid, "method": m,
                           "model": model, "seed": seed, "target_minor": target}
                    try:
                        llm = None if m == "M0" else LLM(model, a.region, a.profile)
                        kube.cleanup(prefix)
                        plan = METHODS[m](docs=docs, target_minor=target, llm=llm,
                                          platform_yaml=platform_yaml, kube=kube,
                                          prefix=prefix, rounds=a.rounds)
                        kube.cleanup(prefix)
                        apply_rep = kube.apply_steps(plan["steps"])
                        nss = sorted({d["metadata"]["name"] for st in plan["steps"]
                                      for d in st["docs"] if d.get("kind") == "Namespace"})
                        not_ready = kube.wait_deployments(nss, timeout=90)
                        summary, rows = score_scenario(answer, kube, apply_rep, not_ready)
                        rec.update(summary)
                        rec.update({"rounds": plan.get("rounds", 0),
                                    "steps": len(plan["steps"]),
                                    "seconds": round(time.time() - t0, 1),
                                    "usage": llm.usage() if llm else None,
                                    "items": rows, "apply": apply_rep})
                        with open(os.path.join(a.out, "plans",
                                               run_id.replace("|", "__").replace(":", "_")
                                               + ".yaml"), "w") as f:
                            yaml.safe_dump({"plan": plan["steps"],
                                            "notes": plan.get("notes"),
                                            "feedback": plan.get("feedback")}, f,
                                           sort_keys=False)
                    except Exception as e:
                        rec.update({"error": f"{type(e).__name__}: {e}",
                                    "trace": traceback.format_exc()[-1500:],
                                    "seconds": round(time.time() - t0, 1)})
                    finally:
                        kube.cleanup(prefix)
                    with open(runs_path, "a") as f:
                        f.write(json.dumps(rec) + "\n")
                    print(f"{run_id}: success={rec.get('upgrade_success')} "
                          f"defects={rec.get('silent_defects')} "
                          f"missing={rec.get('missing')} "
                          f"unneeded={rec.get('unneeded_changes')} "
                          f"{rec.get('error', '')}", flush=True)


if __name__ == "__main__":
    main()
