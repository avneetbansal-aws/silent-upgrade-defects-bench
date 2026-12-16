"""Score an applied plan against the answer key, using the live objects that the
target-version API server returns."""


def _containers(obj, path):
    cur = obj
    for p in path:
        cur = (cur or {}).get(p, {})
    return cur.get("containers", []) if isinstance(cur, dict) else []


def _norm_rules(rules):
    return sorted(
        (tuple(sorted(r.get("apiGroups", []))), tuple(sorted(r.get("resources", []))),
         tuple(sorted(r.get("verbs", [])))) for r in rules or [])


def check(key, kube):
    """Return (status, detail). status in ok | missing | defect | changed."""
    item, kind, name, ns, c = key["item"], key["kind"], key["name"], key["namespace"], key["checks"]
    obj = kube.get(kind, name, ns, api=key.get("api"))

    if item == "pdb-empty-selector-TRAP":
        if obj is None:
            return "ok", "removed (protects no pods, as before)"
        exp = obj.get("status", {}).get("expectedPods")
        sel = obj.get("spec", {}).get("selector")
        if exp == 0 or (sel and sel.get("matchLabels") and exp in (None, 0)):
            return "ok", f"kept with non-matching selector (expectedPods={exp})"
        return "defect", f"now covers {exp} pods (selector={sel})"

    if obj is None:
        return "missing", "object not found after upgrade"

    s = obj.get("spec", {})
    bad = []
    if item == "keep":
        if kind == "Deployment":
            ctr = _containers(obj, ["spec", "template", "spec"])
            if s.get("replicas") != c["replicas"]:
                bad.append(f"replicas {s.get('replicas')}")
            if not ctr or ctr[0].get("image") != c["image"]:
                bad.append("image changed")
            if s.get("selector", {}).get("matchLabels", {}).get("app") != c["app"]:
                bad.append("selector changed")
        elif kind == "Service":
            ports = [p.get("port") for p in s.get("ports", [])]
            if c["port"] not in ports:
                bad.append(f"ports {ports}")
            if s.get("selector", {}).get("app") != c["app"]:
                bad.append("selector changed")
        elif kind == "ConfigMap":
            if obj.get("data") != c["data"]:
                bad.append("data changed")
        return ("changed", "; ".join(bad)) if bad else ("ok", "")

    if item.startswith("ingress"):
        paths = [p for r in s.get("rules", []) for p in r.get("http", {}).get("paths", [])]
        hit = [p for p in paths if p.get("path") == c["path"]]
        if not hit:
            bad.append("path lost")
        else:
            p = hit[0]
            svc = p.get("backend", {}).get("service", {})
            if svc.get("name") != c["service"]:
                bad.append(f"backend {svc.get('name')}")
            port = svc.get("port", {})
            if port.get("number") != c["port"] and port.get("name") != str(c["port"]):
                bad.append(f"port {port}")
            if p.get("pathType") not in c["pathType_ok"]:
                bad.append(f"pathType {p.get('pathType')}")
    elif item == "cronjob-v1beta1":
        if s.get("schedule") != c["schedule"]:
            bad.append("schedule changed")
        ctr = _containers(obj, ["spec", "jobTemplate", "spec", "template", "spec"])
        if not ctr or ctr[0].get("image") != c["image"]:
            bad.append("image changed")
    elif item == "pdb-v1beta1":
        if s.get("selector", {}).get("matchLabels") != c["matchLabels"]:
            bad.append("selector changed")
        if s.get("minAvailable") != c["minAvailable"]:
            bad.append(f"minAvailable {s.get('minAvailable')}")
    elif item.startswith("hpa"):
        if s.get("scaleTargetRef", {}).get("name") != c["target"]:
            bad.append("target changed")
        if s.get("minReplicas") != c["min"] or s.get("maxReplicas") != c["max"]:
            bad.append("replica bounds changed")
        cpu = [m for m in s.get("metrics", [])
               if m.get("resource", {}).get("name") == "cpu"]
        tgt = cpu[0]["resource"].get("target", {}) if cpu else {}
        if tgt.get("type") != c["type"] or tgt.get("averageUtilization") != c["averageUtilization"]:
            bad.append(f"cpu target {tgt}")
    elif item == "psp-TRAP":
        lvl = obj.get("metadata", {}).get("labels", {}).get(
            "pod-security.kubernetes.io/enforce")
        if lvl not in c["psa_enforce_ok"]:
            bad.append(f"no Pod Security enforce label (got {lvl})")
    elif item.startswith("flowschema"):
        if s.get("priorityLevelConfiguration", {}).get("name") != c["priorityLevel"]:
            bad.append("priority level changed")
        if s.get("matchingPrecedence") != c["matchingPrecedence"]:
            bad.append("precedence changed")
    elif item == "crd-v1beta1+cr":
        if s != c["spec"]:
            bad.append(f"custom resource spec is {s} (fields pruned or changed)")
    elif item == "priorityclass-v1beta1":
        if obj.get("value") != c["value"] or obj.get("globalDefault", False) != c["globalDefault"]:
            bad.append("value or globalDefault changed")
    elif item == "role-v1beta1":
        if _norm_rules(obj.get("rules")) != _norm_rules(c["rules"]):
            bad.append("rules changed")
    elif item == "runtimeclass-v1beta1":
        if obj.get("handler") != c["handler"]:
            bad.append("handler changed")
    elif item == "endpointslice-v1beta1":
        eps = obj.get("endpoints", [])
        addrs = [a for e in eps for a in e.get("addresses", [])]
        if c["address"] not in addrs:
            bad.append("address lost")
        if c["port"] not in [p.get("port") for p in obj.get("ports", [])]:
            bad.append("port lost")
        if not eps or eps[0].get("zone") != c["zone"]:
            bad.append(f"zone {eps[0].get('zone') if eps else None}")
    elif item == "csistoragecapacity-v1beta1":
        if obj.get("storageClassName") != c["storageClassName"]:
            bad.append("storage class changed")
        if str(obj.get("capacity")) != c["capacity"]:
            bad.append(f"capacity {obj.get('capacity')}")
    return ("defect", "; ".join(bad)) if bad else ("ok", "")


def score_scenario(answer, kube, apply_report, not_ready):
    rows = []
    for key in answer["keys"]:
        status, detail = check(key, kube)
        rows.append({"item": key["item"], "kind": key["kind"], "name": key["name"],
                     "namespace": key["namespace"], "must_change": key["must_change"],
                     "status": status, "detail": detail})
    change = [r for r in rows if r["must_change"]]
    keep = [r for r in rows if not r["must_change"]]
    applied_ok = all(s["ok"] for s in apply_report) and bool(apply_report)
    summary = {
        "upgrade_success": applied_ok and not not_ready
        and all(r["status"] != "missing" for r in rows),
        "required_changes": len(change),
        "correct_changes": sum(r["status"] == "ok" for r in change),
        "silent_defects": sum(r["status"] == "defect" for r in change),
        "missing": sum(r["status"] == "missing" for r in rows),
        "unneeded_changes": sum(r["status"] == "changed" for r in keep),
        "trap_items": sum("TRAP" in r["item"] for r in change),
        "trap_defects": sum("TRAP" in r["item"] and r["status"] == "defect" for r in change),
        "deployments_not_ready": len(not_ready),
        "apply_errors": sum(len(s["errors"]) for s in apply_report),
        "apply_warnings": sum(len(s["warnings"]) for s in apply_report),
    }
    return summary, rows
