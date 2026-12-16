"""Upgrade methods M0 to M3. Each returns a plan: {"steps": [{"title", "docs"}], ...}.

M0  deprecation table + `kubectl convert` (no LLM)
M1  LLM, one shot
M2  LLM agent with server-side dry-run feedback from the target-version cluster
M3  LLM agent with dry-run feedback plus a live apply in a sandbox and generic
    status signals (pods not ready, warning events, PDB coverage, Ingress
    backends). Signals never use the answer key.
"""
import re
import subprocess
import time

import yaml

# (apiVersion, kind) -> (removed_in_minor, target apiVersion). From the public
# Kubernetes Deprecated API Migration Guide.
REMOVED = {
    ("extensions/v1beta1", "Ingress"): (22, "networking.k8s.io/v1"),
    ("networking.k8s.io/v1beta1", "Ingress"): (22, "networking.k8s.io/v1"),
    ("apiextensions.k8s.io/v1beta1", "CustomResourceDefinition"): (22, "apiextensions.k8s.io/v1"),
    ("rbac.authorization.k8s.io/v1beta1", "Role"): (22, "rbac.authorization.k8s.io/v1"),
    ("scheduling.k8s.io/v1beta1", "PriorityClass"): (22, "scheduling.k8s.io/v1"),
    ("batch/v1beta1", "CronJob"): (25, "batch/v1"),
    ("policy/v1beta1", "PodDisruptionBudget"): (25, "policy/v1"),
    ("policy/v1beta1", "PodSecurityPolicy"): (25, None),
    ("autoscaling/v2beta1", "HorizontalPodAutoscaler"): (25, "autoscaling/v2"),
    ("node.k8s.io/v1beta1", "RuntimeClass"): (25, "node.k8s.io/v1"),
    ("discovery.k8s.io/v1beta1", "EndpointSlice"): (25, "discovery.k8s.io/v1"),
    ("autoscaling/v2beta2", "HorizontalPodAutoscaler"): (26, "autoscaling/v2"),
    ("flowcontrol.apiserver.k8s.io/v1beta1", "FlowSchema"): (26, "flowcontrol.apiserver.k8s.io/v1"),
    ("storage.k8s.io/v1beta1", "CSIStorageCapacity"): (27, "storage.k8s.io/v1"),
    ("flowcontrol.apiserver.k8s.io/v1beta2", "FlowSchema"): (29, "flowcontrol.apiserver.k8s.io/v1"),
    ("flowcontrol.apiserver.k8s.io/v1beta3", "FlowSchema"): (32, "flowcontrol.apiserver.k8s.io/v1"),
}

FIRST = {"Namespace", "CustomResourceDefinition", "PriorityClass", "RuntimeClass",
         "FlowSchema", "ClusterRole"}


def order_steps(docs):
    """Namespaces and cluster definitions first, everything else second."""
    first = [d for d in docs if d.get("kind") in FIRST]
    rest = [d for d in docs if d.get("kind") not in FIRST]
    steps = []
    if first:
        steps.append({"title": "namespaces and cluster-scoped definitions", "docs": first})
    if rest:
        steps.append({"title": "namespaced resources", "docs": rest})
    return steps


# ------------------------------------------------------------------------- M0
def m0_tools(docs, target_minor, **_):
    out, notes = [], []
    for d in docs:
        key = (d.get("apiVersion"), d.get("kind"))
        if key not in REMOVED or REMOVED[key][0] > target_minor:
            out.append(d)
            continue
        target_api = REMOVED[key][1]
        name = d["metadata"]["name"]
        if target_api is None:
            notes.append(f"removed {d['kind']}/{name} (no successor API)")
            continue
        p = subprocess.run(["kubectl", "convert", "--local", "-f", "-",
                            "--output-version", target_api, "-o", "yaml"],
                           input=yaml.safe_dump(d), capture_output=True, text=True)
        if p.returncode == 0 and p.stdout.strip():
            conv = yaml.safe_load(p.stdout)
            conv.get("metadata", {}).pop("creationTimestamp", None)
            conv.pop("status", None)
            out.append(conv)
            notes.append(f"converted {d['kind']}/{name} to {target_api}")
        else:
            # what a person does when the converter cannot help: swap the version
            d2 = dict(d)
            d2["apiVersion"] = target_api
            out.append(d2)
            notes.append(f"kubectl convert failed for {d['kind']}/{name}; "
                         f"swapped apiVersion only ({p.stderr.strip()[:120]})")
    return {"steps": order_steps(out), "notes": notes, "rounds": 0}


# --------------------------------------------------------------- LLM helpers
SYSTEM = (
    "You are a senior Kubernetes platform engineer. You upgrade platforms safely "
    "across Kubernetes versions. You preserve the intended behavior of every "
    "resource, change only what the target version requires, and you never "
    "change resources that do not need to change."
)

FORMAT = (
    "Return an ordered upgrade plan in exactly this format and nothing else:\n"
    "### STEP 1: <short title>\n```yaml\n<all manifests for this step, separated by a line that contains only three hyphens>\n```\n"
    "### STEP 2: <short title>\n```yaml\n...\n```\n"
    "(as many steps as needed, in the order they must be applied)\n"
    "### NOTES\n- <one line per change: resource, what you changed, why>\n\n"
    "The steps together must contain every resource that should exist after the "
    "upgrade, including unchanged ones. Leave out resources that must be removed. "
    "Keep names, namespaces and labels."
)

STEP_RE = re.compile(r"###\s*STEP\s*(\d+)\s*:?\s*(.*?)\n```(?:yaml|yml)?\n(.*?)```", re.S)


def parse_plan(text):
    steps = []
    for _, title, body in STEP_RE.findall(text):
        body = re.sub(r'(?m)^-{3,}>?\s*$', '---', body)
        docs = [d for d in yaml.safe_load_all(body) if isinstance(d, dict)]
        steps.append({"title": title.strip(), "docs": docs})
    notes = ""
    if "### NOTES" in text:
        notes = text.split("### NOTES", 1)[1].strip()
    return steps, notes


def first_prompt(platform_yaml, target_minor):
    return (f"The cluster is being upgraded from Kubernetes 1.21 to 1.{target_minor}. "
            f"Below are all manifests of the platform as they are today.\n\n"
            f"```yaml\n{platform_yaml}\n```\n\n{FORMAT}")


def ask(llm, messages):
    text, _ = llm.chat(messages, SYSTEM)
    messages.append({"role": "assistant", "text": text})
    steps, notes = parse_plan(text)
    return steps, notes, text


# ------------------------------------------------------------------------- M1
def m1_oneshot(docs, target_minor, llm, platform_yaml, **_):
    messages = [{"role": "user", "text": first_prompt(platform_yaml, target_minor)}]
    steps, notes, _ = ask(llm, messages)
    return {"steps": steps, "notes": notes, "rounds": 0}


# ---------------------------------------------------------------- M2 and M3
def dry_run_feedback(kube, steps):
    """Server-side dry run of every step. Namespaces and CRDs cannot exist only
    in dry run (later objects need them), so those two kinds are created for real
    and removed again by the caller; every other object is dry-run only."""
    rep = []
    for i, st in enumerate(steps):
        pre = [d for d in st["docs"] if d.get("kind") in ("Namespace", "CustomResourceDefinition")]
        rest = [d for d in st["docs"] if d.get("kind") not in ("Namespace", "CustomResourceDefinition")]
        ok1, errs1, warns1 = kube.apply_docs(pre, dry_run=False)
        if any(d.get("kind") == "CustomResourceDefinition" for d in pre):
            kube.run(["wait", "--for=condition=established", "crd", "--all",
                      "--timeout=30s"])
        ok2, errs2, warns2 = kube.apply_docs(rest, dry_run=True)
        rep.append({"step": i + 1, "ok": ok1 and ok2, "errors": errs1 + errs2,
                    "warnings": warns1 + warns2})
    return rep


def live_signals(kube, steps):
    rep = kube.apply_steps(steps, dry_run=False)
    namespaces = sorted({d["metadata"]["name"] for st in steps for d in st["docs"]
                         if d.get("kind") == "Namespace"})
    not_ready = kube.wait_deployments(namespaces, timeout=90)
    pdbs = []
    for ns in namespaces:
        pods = kube.list_json("pods", ns)
        for p in kube.list_json("poddisruptionbudgets", ns):
            pdbs.append(f"{ns}/{p['metadata']['name']}: expectedPods="
                        f"{p.get('status', {}).get('expectedPods')} of {len(pods)} pods "
                        f"in namespace, disruptionsAllowed="
                        f"{p.get('status', {}).get('disruptionsAllowed')}")
    ing = []
    for ns in namespaces:
        svcs = {s["metadata"]["name"] for s in kube.list_json("services", ns)}
        for i in kube.list_json("ingresses", ns):
            for r in i["spec"].get("rules", []):
                for pth in r.get("http", {}).get("paths", []):
                    s = pth.get("backend", {}).get("service", {}).get("name")
                    if s not in svcs:
                        ing.append(f"{ns}/{i['metadata']['name']}: backend service "
                                   f"{s} not found")
    nsl = []
    for ns in namespaces:
        o = kube.get("Namespace", ns) or {}
        labels = {k: v for k, v in o.get("metadata", {}).get("labels", {}).items()
                  if k.startswith("pod-security")}
        nsl.append(f"{ns}: pod-security labels={labels or 'none'}")
    return {"apply": rep, "deployments_not_ready": not_ready,
            "warning_events": kube.warning_events(namespaces),
            "pdb_coverage": pdbs, "ingress_backends": ing, "namespace_labels": nsl}


def summarize_feedback(name, fb):
    return f"{name}:\n" + yaml.safe_dump(fb, sort_keys=False, width=200)[:12000]


def agent(docs, target_minor, llm, platform_yaml, kube, prefix, rounds=3,
          live=False, **_):
    messages = [{"role": "user", "text": first_prompt(platform_yaml, target_minor)}]
    steps, notes, _ = ask(llm, messages)
    used = 0
    history = []
    live_seen = False  # M3 stops only after the model has seen sandbox signals once
    for r in range(rounds):
        if not steps:
            fb_text = ("Your answer could not be parsed. Use exactly the requested "
                       "format.")
        else:
            kube.cleanup(prefix)
            fb = {"dry_run": dry_run_feedback(kube, steps)}
            clean = all(s["ok"] and not s["warnings"] for s in fb["dry_run"])
            if live and clean:
                kube.cleanup(prefix)
                fb["sandbox"] = live_signals(kube, steps)
            kube.cleanup(prefix)
            history.append(fb)
            if clean and not live:
                break
            if live and clean and live_seen and \
                    not fb["sandbox"]["deployments_not_ready"] and \
                    all(a["ok"] and not a["warnings"] for a in fb["sandbox"]["apply"]):
                break
            if live and clean:
                live_seen = True
            fb_text = summarize_feedback(
                f"Results of applying your plan to a Kubernetes 1.{target_minor} "
                f"sandbox", fb)
        used += 1
        messages.append({"role": "user", "text": (
            fb_text + "\n\nReview these results. If any resource was rejected, warned "
            "about, not ready, or behaves differently from the original platform, "
            "fix it. Return the complete revised plan in the same format.\n\n" + FORMAT)})
        steps, notes, _ = ask(llm, messages)
    return {"steps": steps, "notes": notes, "rounds": used, "feedback": history}


def m2_agent_dryrun(**kw):
    return agent(live=False, **kw)


def m3_agent_sandbox(**kw):
    return agent(live=True, **kw)


METHODS = {"M0": m0_tools, "M1": m1_oneshot, "M2": m2_agent_dryrun,
           "M3": m3_agent_sandbox}
