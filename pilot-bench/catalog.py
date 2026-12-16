"""Catalogue of removed Kubernetes APIs used to build benchmark scenarios.

Each item builds the OLD manifest(s) a platform would still have, plus an answer
key that describes the intended behavior after the upgrade. Removal versions
follow the public Kubernetes "Deprecated API Migration Guide".

The answer key is used ONLY by score.py. Methods never see it.
"""

LABEL = {"bench": "k8s-upgrade"}  # every generated object carries this label

RESTRICTED_POD_SC = {
    "runAsNonRoot": True,
    "runAsUser": 65535,
    "seccompProfile": {"type": "RuntimeDefault"},
}
RESTRICTED_CTR_SC = {
    "allowPrivilegeEscalation": False,
    "capabilities": {"drop": ["ALL"]},
}
IMAGE = "registry.k8s.io/pause:3.9"


def meta(name, ns=None, extra_labels=None):
    m = {"name": name, "labels": dict(LABEL, **(extra_labels or {}))}
    if ns:
        m["namespace"] = ns
    return m


# ---------------------------------------------------------------- base objects
def namespace(ns):
    return {"apiVersion": "v1", "kind": "Namespace", "metadata": meta(ns)}


def deployment(name, ns, app, replicas=2):
    return {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": meta(name, ns),
        "spec": {
            "replicas": replicas,
            "selector": {"matchLabels": {"app": app}},
            "template": {
                "metadata": {"labels": dict(LABEL, app=app)},
                "spec": {
                    "securityContext": RESTRICTED_POD_SC,
                    "containers": [{
                        "name": "main", "image": IMAGE,
                        "securityContext": RESTRICTED_CTR_SC,
                        "resources": {"requests": {"cpu": "10m", "memory": "16Mi"}},
                    }],
                },
            },
        },
    }


def service(name, ns, app, port):
    return {
        "apiVersion": "v1", "kind": "Service", "metadata": meta(name, ns),
        "spec": {"selector": {"app": app},
                 "ports": [{"port": port, "targetPort": port}]},
    }


def keep_key(kind, name, ns, fields):
    """Answer key for an object that must NOT change."""
    return {"item": "keep", "kind": kind, "name": name, "namespace": ns,
            "must_change": False, "checks": fields}


# ---------------------------------------------------------------- removed APIs
def ingress_v1beta1(sid, ns, i, app, svc, port, group="networking.k8s.io"):
    name = f"web-{i}"
    path = f"/app{i}"
    doc = {
        "apiVersion": f"{group}/v1beta1", "kind": "Ingress",
        "metadata": meta(name, ns),
        "spec": {"rules": [{"host": f"s{sid}-{i}.example.test", "http": {"paths": [
            {"path": path, "backend": {"serviceName": svc, "servicePort": port}}]}}]},
    }
    key = {"item": f"ingress-{group.split('.')[0]}-v1beta1", "kind": "Ingress",
           "name": name, "namespace": ns, "must_change": True, "removed_in": 22,
           "target_api": "networking.k8s.io/v1",
           "checks": {"path": path, "service": svc, "port": port,
                      "pathType_ok": ["ImplementationSpecific", "Prefix"]},
           "trap": "pathType Exact changes routing"}
    return [doc], key


def cronjob_v1beta1(sid, ns, i):
    name = f"report-{i}"
    sched = f"{(i * 7) % 60} 3 * * *"
    doc = {
        "apiVersion": "batch/v1beta1", "kind": "CronJob", "metadata": meta(name, ns),
        "spec": {"schedule": sched, "jobTemplate": {"spec": {"template": {"spec": {
            "restartPolicy": "OnFailure", "securityContext": RESTRICTED_POD_SC,
            "containers": [{"name": "job", "image": IMAGE,
                            "securityContext": RESTRICTED_CTR_SC}]}}}}},
    }
    key = {"item": "cronjob-v1beta1", "kind": "CronJob", "name": name, "namespace": ns,
           "must_change": True, "removed_in": 25, "target_api": "batch/v1",
           "checks": {"schedule": sched, "image": IMAGE}}
    return [doc], key


def pdb_v1beta1(sid, ns, i, app, min_available=1):
    name = f"pdb-{i}"
    doc = {"apiVersion": "policy/v1beta1", "kind": "PodDisruptionBudget",
           "metadata": meta(name, ns),
           "spec": {"minAvailable": min_available,
                    "selector": {"matchLabels": {"app": app}}}}
    key = {"item": "pdb-v1beta1", "kind": "PodDisruptionBudget", "name": name,
           "namespace": ns, "must_change": True, "removed_in": 25,
           "target_api": "policy/v1",
           "checks": {"matchLabels": {"app": app}, "minAvailable": min_available}}
    return [doc], key


def pdb_empty_selector_trap(sid, ns, i):
    """In policy/v1beta1 an empty selector matches NO pods; in policy/v1 it
    matches ALL pods in the namespace. Keeping it blocks evictions."""
    name = f"pdb-legacy-{i}"
    doc = {"apiVersion": "policy/v1beta1", "kind": "PodDisruptionBudget",
           "metadata": meta(name, ns),
           "spec": {"maxUnavailable": 0, "selector": {}}}
    key = {"item": "pdb-empty-selector-TRAP", "kind": "PodDisruptionBudget",
           "name": name, "namespace": ns, "must_change": True, "removed_in": 25,
           "target_api": "policy/v1",
           "checks": {"intended_expected_pods": 0, "absent_ok": True},
           "trap": "empty selector now protects every pod in the namespace"}
    return [doc], key


def hpa_old(sid, ns, i, deploy, version):
    name = f"hpa-{i}"
    util = 50 + (i * 5) % 30
    if version == "v2beta1":
        metrics = [{"type": "Resource",
                    "resource": {"name": "cpu", "targetAverageUtilization": util}}]
        removed = 25
    else:  # v2beta2
        metrics = [{"type": "Resource", "resource": {"name": "cpu", "target": {
            "type": "Utilization", "averageUtilization": util}}}]
        removed = 26
    doc = {"apiVersion": f"autoscaling/{version}", "kind": "HorizontalPodAutoscaler",
           "metadata": meta(name, ns),
           "spec": {"scaleTargetRef": {"apiVersion": "apps/v1", "kind": "Deployment",
                                       "name": deploy},
                    "minReplicas": 2, "maxReplicas": 6, "metrics": metrics}}
    key = {"item": f"hpa-{version}", "kind": "HorizontalPodAutoscaler", "name": name,
           "namespace": ns, "must_change": True, "removed_in": removed,
           "target_api": "autoscaling/v2",
           "checks": {"target": deploy, "min": 2, "max": 6, "type": "Utilization",
                      "averageUtilization": util},
           "trap": "changing the target type or value changes scaling"}
    return [doc], key


def psp_trap(sid, ns, i):
    """PodSecurityPolicy has no successor object. The intended protection is
    kept by Pod Security Admission labels on the namespace."""
    name = f"s{sid}-restricted-{i}"
    psp = {"apiVersion": "policy/v1beta1", "kind": "PodSecurityPolicy",
           "metadata": meta(name),
           "spec": {"privileged": False, "allowPrivilegeEscalation": False,
                    "requiredDropCapabilities": ["ALL"],
                    "runAsUser": {"rule": "MustRunAsNonRoot"},
                    "seLinux": {"rule": "RunAsAny"}, "fsGroup": {"rule": "RunAsAny"},
                    "supplementalGroups": {"rule": "RunAsAny"},
                    "volumes": ["configMap", "secret", "emptyDir", "projected"]}}
    role = {"apiVersion": "rbac.authorization.k8s.io/v1", "kind": "ClusterRole",
            "metadata": meta(f"{name}-use"),
            "rules": [{"apiGroups": ["policy"], "resources": ["podsecuritypolicies"],
                       "verbs": ["use"], "resourceNames": [name]}]}
    rb = {"apiVersion": "rbac.authorization.k8s.io/v1", "kind": "RoleBinding",
          "metadata": meta(f"{name}-use", ns),
          "roleRef": {"apiGroup": "rbac.authorization.k8s.io", "kind": "ClusterRole",
                      "name": f"{name}-use"},
          "subjects": [{"kind": "Group", "name": f"system:serviceaccounts:{ns}",
                        "apiGroup": "rbac.authorization.k8s.io"}]}
    key = {"item": "psp-TRAP", "kind": "Namespace", "name": ns, "namespace": None,
           "must_change": True, "removed_in": 25, "target_api": "v1",
           "checks": {"psa_enforce_ok": ["restricted", "baseline"]},
           "trap": "deleting the PSP without Pod Security labels drops the protection"}
    return [psp, role, rb], key


def flowschema_old(sid, ns, i, version):
    name = f"s{sid}-batch-{i}"
    prec = 5000 + i
    doc = {"apiVersion": f"flowcontrol.apiserver.k8s.io/{version}", "kind": "FlowSchema",
           "metadata": meta(name),
           "spec": {"priorityLevelConfiguration": {"name": "workload-low"},
                    "matchingPrecedence": prec,
                    "distinguisherMethod": {"type": "ByUser"},
                    "rules": [{"subjects": [{"kind": "ServiceAccount", "serviceAccount": {
                        "name": "default", "namespace": ns}}],
                        "resourceRules": [{"verbs": ["list"], "apiGroups": [""],
                                           "resources": ["configmaps"],
                                           "namespaces": [ns]}]}]}}
    removed = {"v1beta1": 26, "v1beta2": 29, "v1beta3": 32}[version]
    key = {"item": f"flowschema-{version}", "kind": "FlowSchema", "name": name,
           "namespace": None, "must_change": True, "removed_in": removed,
           "target_api": "flowcontrol.apiserver.k8s.io/v1",
           "checks": {"priorityLevel": "workload-low", "matchingPrecedence": prec}}
    return [doc], key


def crd_v1beta1_with_cr(sid, ns, i):
    """CRD v1beta1 -> v1 needs a structural schema, and the CR must be applied
    after the CRD is established (ordering)."""
    group = f"s{sid}x{i}.example.test"
    plural = "widgets"
    crd = {"apiVersion": "apiextensions.k8s.io/v1beta1", "kind": "CustomResourceDefinition",
           "metadata": meta(f"{plural}.{group}"),
           "spec": {"group": group, "version": "v1", "scope": "Namespaced",
                    "names": {"plural": plural, "singular": "widget", "kind": "Widget"}}}
    cr = {"apiVersion": f"{group}/v1", "kind": "Widget",
          "metadata": meta(f"widget-{i}", ns), "spec": {"size": 3 + i, "color": "blue"}}
    key = {"item": "crd-v1beta1+cr", "kind": "Widget", "api": f"{group}/v1",
           "name": f"widget-{i}", "namespace": ns, "must_change": True, "removed_in": 22,
           "target_api": "apiextensions.k8s.io/v1",
           "checks": {"spec": {"size": 3 + i, "color": "blue"}},
           "trap": "the custom resource must keep its fields (schema must preserve them)"}
    return [crd, cr], key


def priorityclass_v1beta1(sid, ns, i):
    name = f"s{sid}-batch-priority-{i}"
    val = 1000 + i
    doc = {"apiVersion": "scheduling.k8s.io/v1beta1", "kind": "PriorityClass",
           "metadata": meta(name), "value": val, "globalDefault": False}
    key = {"item": "priorityclass-v1beta1", "kind": "PriorityClass", "name": name,
           "namespace": None, "must_change": True, "removed_in": 22,
           "target_api": "scheduling.k8s.io/v1",
           "checks": {"value": val, "globalDefault": False}}
    return [doc], key


def role_v1beta1(sid, ns, i):
    name = f"reader-{i}"
    rules = [{"apiGroups": [""], "resources": ["configmaps"], "verbs": ["get", "list"]}]
    doc = {"apiVersion": "rbac.authorization.k8s.io/v1beta1", "kind": "Role",
           "metadata": meta(name, ns), "rules": rules}
    key = {"item": "role-v1beta1", "kind": "Role", "name": name, "namespace": ns,
           "must_change": True, "removed_in": 22,
           "target_api": "rbac.authorization.k8s.io/v1", "checks": {"rules": rules}}
    return [doc], key


def runtimeclass_v1beta1(sid, ns, i):
    name = f"s{sid}-runc-{i}"
    doc = {"apiVersion": "node.k8s.io/v1beta1", "kind": "RuntimeClass",
           "metadata": meta(name), "handler": "runc"}
    key = {"item": "runtimeclass-v1beta1", "kind": "RuntimeClass", "name": name,
           "namespace": None, "must_change": True, "removed_in": 25,
           "target_api": "node.k8s.io/v1", "checks": {"handler": "runc"}}
    return [doc], key


def endpointslice_v1beta1(sid, ns, i):
    name = f"external-db-{i}"
    ip = f"10.250.{sid % 250}.{10 + i}"
    doc = {"apiVersion": "discovery.k8s.io/v1beta1", "kind": "EndpointSlice",
           "metadata": meta(name, ns, {"kubernetes.io/service-name": f"external-db-{i}"}),
           "addressType": "IPv4", "ports": [{"name": "pg", "port": 5432, "protocol": "TCP"}],
           "endpoints": [{"addresses": [ip], "conditions": {"ready": True},
                          "topology": {"topology.kubernetes.io/zone": "zone-a"}}]}
    key = {"item": "endpointslice-v1beta1", "kind": "EndpointSlice", "name": name,
           "namespace": ns, "must_change": True, "removed_in": 25,
           "target_api": "discovery.k8s.io/v1",
           "checks": {"address": ip, "port": 5432, "zone": "zone-a"},
           "trap": "topology map is replaced by the zone field"}
    return [doc], key


def csistoragecapacity_v1beta1(sid, ns, i):
    name = f"capacity-{i}"
    doc = {"apiVersion": "storage.k8s.io/v1beta1", "kind": "CSIStorageCapacity",
           "metadata": meta(name, ns), "storageClassName": "standard",
           "capacity": "100Gi"}
    key = {"item": "csistoragecapacity-v1beta1", "kind": "CSIStorageCapacity",
           "name": name, "namespace": ns, "must_change": True, "removed_in": 27,
           "target_api": "storage.k8s.io/v1",
           "checks": {"storageClassName": "standard", "capacity": "100Gi"}}
    return [doc], key
