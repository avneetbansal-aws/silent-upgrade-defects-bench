"""Thin kubectl wrapper for the benchmark. Talks only to the kind context given."""
import json
import subprocess
import time

import yaml

CLUSTER_KINDS = "crd,flowschema,priorityclass,runtimeclass,clusterrole"


class Kube:
    def __init__(self, context):
        self.context = context

    def run(self, args, stdin=None, timeout=120):
        cmd = ["kubectl", "--context", self.context] + args
        p = subprocess.run(cmd, input=stdin, capture_output=True, text=True,
                           timeout=timeout)
        return p.returncode, p.stdout, p.stderr

    def apply_docs(self, docs, dry_run=False):
        """Apply one step (list of dicts). Returns (ok, errors, warnings)."""
        if not docs:
            return True, [], []
        text = yaml.safe_dump_all(docs, sort_keys=False)
        args = ["apply", "-f", "-"]
        if dry_run:
            args.append("--dry-run=server")
        rc, out, err = self.run(args, stdin=text)
        lines = [l for l in err.splitlines() if l.strip()]
        warnings = [l for l in lines if l.startswith("Warning:")]
        errors = [l for l in lines if not l.startswith("Warning:")]
        return rc == 0, errors, warnings

    def apply_steps(self, steps, dry_run=False, settle=3):
        report = []
        for i, step in enumerate(steps):
            ok, errs, warns = self.apply_docs(step["docs"], dry_run=dry_run)
            report.append({"step": i + 1, "ok": ok, "errors": errs, "warnings": warns})
            if not dry_run:
                # give the API server time to establish CRDs before the next step
                self.run(["wait", "--for=condition=established", "crd", "--all",
                          "--timeout=30s"])
                time.sleep(settle)
        return report

    def wait_deployments(self, namespaces, timeout=120):
        not_ready = []
        for ns in namespaces:
            rc, out, err = self.run(["wait", "--for=condition=available", "deployment",
                                     "--all", "-n", ns, f"--timeout={timeout}s"],
                                    timeout=timeout + 30)
            if rc != 0:
                not_ready.append({"namespace": ns, "detail": (err or out).strip()[-400:]})
        return not_ready

    def get(self, kind, name, namespace=None, api=None):
        res = kind if not api else f"{kind.lower()}.{api.split('/')[0]}"
        args = ["get", res, name, "-o", "json"]
        if namespace:
            args += ["-n", namespace]
        rc, out, err = self.run(args)
        if rc != 0:
            return None
        return json.loads(out)

    def list_json(self, resource, namespace=None):
        args = ["get", resource, "-o", "json"]
        args += ["-n", namespace] if namespace else ["-A"]
        rc, out, err = self.run(args)
        return json.loads(out).get("items", []) if rc == 0 else []

    def warning_events(self, namespaces):
        evs = []
        for ns in namespaces:
            for e in self.list_json("events", ns):
                if e.get("type") == "Warning":
                    evs.append(f"{ns}/{e['involvedObject'].get('kind')}/"
                               f"{e['involvedObject'].get('name')}: {e.get('reason')} "
                               f"{(e.get('message') or '')[:200]}")
        return evs[:40]

    def cleanup(self, prefix):
        """Delete everything the benchmark created. Namespaces by name prefix and
        label, cluster-scoped kinds by label."""
        self.run(["delete", CLUSTER_KINDS, "-l", "bench=k8s-upgrade",
                  "--ignore-not-found", "--wait=true"], timeout=300)
        for item in self.list_json("namespaces"):
            name = item["metadata"]["name"]
            if name.startswith(prefix):
                self.run(["delete", "namespace", name, "--wait=true",
                          "--ignore-not-found"], timeout=300)
        # cluster-scoped objects whose labels a method may have dropped
        for kind in CLUSTER_KINDS.split(","):
            for item in self.list_json(kind):
                n = item["metadata"]["name"]
                if n.startswith(prefix) or prefix in n:
                    self.run(["delete", kind, n, "--ignore-not-found"])
