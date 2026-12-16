"""Generate upgrade scenarios with exact answer keys.

Usage: python generate.py --n 60 --targets 29,32 --seed 7 --out scenarios
Each scenario folder gets:
  platform.yaml   the OLD platform (what a team has before the upgrade)
  answer.json     the answer key (used only by score.py)
"""
import argparse
import json
import os
import random

import yaml

import catalog as C

# (builder, weight). Builders that need a workload get one passed in.
ITEMS = [
    ("ingress_net", 3), ("ingress_ext", 1), ("cronjob", 2), ("pdb", 2),
    ("pdb_trap", 2), ("hpa_v2beta1", 1), ("hpa_v2beta2", 2), ("psp", 1),
    ("fs_v1beta1", 1), ("fs_v1beta2", 1), ("fs_v1beta3", 1), ("crd", 1),
    ("priorityclass", 1), ("role", 1), ("runtimeclass", 1), ("endpointslice", 1),
    ("csisc", 1),
]
REMOVED_IN = {"ingress_net": 22, "ingress_ext": 22, "cronjob": 25, "pdb": 25,
              "pdb_trap": 25, "hpa_v2beta1": 25, "hpa_v2beta2": 26, "psp": 25,
              "fs_v1beta1": 26, "fs_v1beta2": 29, "fs_v1beta3": 32, "crd": 22,
              "priorityclass": 22, "role": 22, "runtimeclass": 25,
              "endpointslice": 25, "csisc": 27}


def build_item(kind, sid, ns, i, app, deploy, svc, port):
    if kind == "ingress_net":
        return C.ingress_v1beta1(sid, ns, i, app, svc, port)
    if kind == "ingress_ext":
        return C.ingress_v1beta1(sid, ns, i, app, svc, port, group="extensions")
    if kind == "cronjob":
        return C.cronjob_v1beta1(sid, ns, i)
    if kind == "pdb":
        return C.pdb_v1beta1(sid, ns, i, app)
    if kind == "pdb_trap":
        return C.pdb_empty_selector_trap(sid, ns, i)
    if kind == "hpa_v2beta1":
        return C.hpa_old(sid, ns, i, deploy, "v2beta1")
    if kind == "hpa_v2beta2":
        return C.hpa_old(sid, ns, i, deploy, "v2beta2")
    if kind == "psp":
        return C.psp_trap(sid, ns, i)
    if kind.startswith("fs_"):
        return C.flowschema_old(sid, ns, i, kind[3:])
    if kind == "crd":
        return C.crd_v1beta1_with_cr(sid, ns, i)
    if kind == "priorityclass":
        return C.priorityclass_v1beta1(sid, ns, i)
    if kind == "role":
        return C.role_v1beta1(sid, ns, i)
    if kind == "runtimeclass":
        return C.runtimeclass_v1beta1(sid, ns, i)
    if kind == "endpointslice":
        return C.endpointslice_v1beta1(sid, ns, i)
    if kind == "csisc":
        return C.csistoragecapacity_v1beta1(sid, ns, i)
    raise ValueError(kind)


def make_scenario(sid, target, rng):
    docs, keys = [], []
    n_ns = rng.randint(2, 3)
    namespaces = [f"s{sid:03d}-team{j}" for j in range(n_ns)]
    workloads = []
    for ns in namespaces:
        docs.append(C.namespace(ns))
        keys.append(C.keep_key("Namespace", ns, None, {}))
        for w in range(rng.randint(1, 2)):
            app = f"app{w}"
            name = f"{app}-api"
            port = 8080 + w
            docs.append(C.deployment(name, ns, app))
            docs.append(C.service(f"{app}-svc", ns, app, port))
            keys.append(C.keep_key("Deployment", name, ns,
                                   {"replicas": 2, "image": C.IMAGE, "app": app}))
            keys.append(C.keep_key("Service", f"{app}-svc", ns,
                                   {"port": port, "app": app}))
            workloads.append((ns, app, name, f"{app}-svc", port))
        cm = f"settings"
        docs.append({"apiVersion": "v1", "kind": "ConfigMap",
                     "metadata": C.meta(cm, ns), "data": {"mode": "standard"}})
        keys.append(C.keep_key("ConfigMap", cm, ns, {"data": {"mode": "standard"}}))

    eligible = [(k, w) for k, w in ITEMS if REMOVED_IN[k] <= target]
    pool = [k for k, w in eligible for _ in range(w)]
    chosen = rng.sample(pool, k=min(len(pool), rng.randint(4, 8)))
    # never two PSP items in one scenario (they would share a namespace label)
    seen_psp_ns = set()
    for i, kind in enumerate(chosen):
        ns, app, deploy, svc, port = rng.choice(workloads)
        if kind == "psp":
            if ns in seen_psp_ns:
                continue
            seen_psp_ns.add(ns)
        new_docs, key = build_item(kind, sid, ns, i, app, deploy, svc, port)
        docs.extend(new_docs)
        keys.append(key)
    rng.shuffle(docs)  # real repos are not in dependency order
    return docs, keys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--targets", default="29,32", help="target minor versions")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default="scenarios")
    a = ap.parse_args()
    rng = random.Random(a.seed)
    targets = [int(t) for t in a.targets.split(",")]
    os.makedirs(a.out, exist_ok=True)
    for sid in range(a.n):
        target = targets[sid % len(targets)]
        docs, keys = make_scenario(sid, target, rng)
        d = os.path.join(a.out, f"s{sid:03d}")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "platform.yaml"), "w") as f:
            yaml.safe_dump_all(docs, f, sort_keys=False)
        with open(os.path.join(d, "answer.json"), "w") as f:
            json.dump({"scenario": f"s{sid:03d}", "source_minor": 21,
                       "target_minor": target, "keys": keys}, f, indent=1)
    print(f"wrote {a.n} scenarios to {a.out}/")


if __name__ == "__main__":
    main()
