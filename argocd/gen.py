#!/usr/bin/env python3
"""Generate the Argo CD objects that deploy wycc/cgu-manifests into the simulation cluster.

Argo CD reads the GitHub repo directly and read-only; nothing here is pushed anywhere.
Everything the simulation needs on top of the repo (NFS target, storage, PVC protection) is a
kustomize patch carried by the Application itself (spec.sources[].kustomize.patches).

  python3 gen.py            -> writes out/*.yaml
  kubectl apply -f out/     -> creates the AppProject and the Applications (manual sync only)

The layers mirror example/kustomization.yaml one-to-one (verify.py checks that the union of all
sources renders the same objects as `kustomize build example`, apart from the simulation patches).
"""
import os, yaml

REPO = "https://github.com/wycc/cgu-manifests.git"
REVISION = "cgu-2.0-2026H3-Lance"           # observe the branch; pin a commit SHA to freeze it
PROJECT = "cgu-sim"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

# Simulation stand-ins for production storage. The NFS export lives on k8s-master (sim-nfs.sh).
SIM_NFS_SERVER = "192.168.123.11"
SIM_NFS_PATH = "/srv/nfs/shared"             # production: QNAP 120.126.23.7:/kflow_dev/shared
SIM_SHARED_NAMESPACE = "kf-storage"          # = QNAP_SHARED_NAMESPACE in env.ini
SIM_NFS_DEPLOYMENT = "nfs-subdir-external-provisioner"  # = QNAP_NFS_DEPLOYMENT in env.ini

# example/kustomization.yaml `images:` (global there; given to every kustomize source here)
IMAGES = [
    "gcr.io/kubebuilder/kube-rbac-proxy=quay.io/brancz/kube-rbac-proxy",
    "docker.io/cguaicadmin/ldap_backend:v2610121415",
]

def pvc_keep(name=None):
    """PVCs are created once and never pruned/deleted or updated by Argo CD (apply.sh: create-only)."""
    target = {"kind": "PersistentVolumeClaim"}
    if name:
        target["name"] = name
    return {"target": target, "patch": yaml.safe_dump({
        "apiVersion": "v1", "kind": "PersistentVolumeClaim",
        "metadata": {"name": "any", "annotations": {
            "argocd.argoproj.io/sync-options": "Prune=false,Delete=false"}}})}

def json6902(kind, name, ops, namespace=None):
    t = {"kind": kind, "name": name}
    if namespace:
        t["namespace"] = namespace
    return {"target": t, "patch": yaml.safe_dump(ops)}

# example/kustomization.yaml `patches:` (authservice PVC on NFS, RWX)
AUTHSERVICE_PVC = json6902("PersistentVolumeClaim", "authservice-pvc", [
    {"op": "replace", "path": "/spec/accessModes", "value": ["ReadWriteMany"]},
    {"op": "add", "path": "/spec/storageClassName", "value": "nfs-client"},
])   # no namespace in the target: inside the base, patches run before its `namespace:` transformer

# Simulation patches: what apply.sh does with sed from env.ini, but pointed at the sim NFS server
# instead of the production QNAP. Filled in from the audit (see README.md, section "Production references").
SIM_PATCHES = {}   # source path -> [patch, ...]; set below

def src(path, patches=()):
    s = {"repoURL": REPO, "targetRevision": REVISION, "path": path,
         "kustomize": {"images": IMAGES}}
    p = list(patches) + SIM_PATCHES.get(path, [])
    if p:
        s["kustomize"]["patches"] = p
    return s

LAYERS = [
    # (wave, name, [sources], extra) ; order inside a layer = order in example/kustomization.yaml
    (0, "cert-manager", [
        "common/cert-manager/cert-manager/base",
        "common/cert-manager/kubeflow-issuer/base",
    ], {}),
    (1, "istio", [
        "common/istio-1-17/istio-crds/base",
        "common/istio-1-17/istio-namespace/base",
        "common/istio-1-17/istio-install/base",
        "common/istio-1-17/cluster-local-gateway/base",
    ], {"ignoreDifferences": [
        {"group": "admissionregistration.k8s.io", "kind": "ValidatingWebhookConfiguration",
         "jqPathExpressions": [".webhooks[]?.failurePolicy"]},
    ]}),
    (2, "auth", [
        ("common/oidc-client/oidc-authservice/base", [AUTHSERVICE_PVC, pvc_keep()]),
        "common/dex/overlays/ldap",
        ("common/dex/overlays/ldap-backend", [pvc_keep()]),
        "common/dex/overlays/ldap-server",
        "common/dex/overlays/pod-killer",
    ], {"ignoreDifferences": [{"kind": "PersistentVolumeClaim", "jsonPointers": ["/spec"]}]}),
    (3, "knative", [
        "common/knative/knative-serving/overlays/gateways",
        "common/knative/knative-eventing/base",
    ], {"ignoreDifferences": [
        {"group": "admissionregistration.k8s.io", "kind": "ValidatingWebhookConfiguration",
         "jqPathExpressions": [".webhooks[]?.rules"]},
        {"group": "admissionregistration.k8s.io", "kind": "MutatingWebhookConfiguration",
         "jqPathExpressions": [".webhooks[]?.rules"]},
    ]}),
    (4, "kubeflow-common", [
        "common/kubeflow-namespace/base",
        "common/kubeflow-roles/base",
        "common/istio-1-17/kubeflow-istio-resources/base",
    ], {}),
    (5, "kubeflow-apps", [
        ("apps/katib/upstream/installs/katib-with-kubeflow", [pvc_keep()]),
        "apps/centraldashboard/upstream/overlays/kserve",
        "apps/admission-webhook/upstream/overlays/cert-manager",
        "apps/jupyter/jupyter-web-app/upstream/overlays/istio",
        "apps/jupyter/notebook-controller/upstream/overlays/kubeflow",
        "apps/profiles/upstream/overlays/kubeflow",
        "apps/pvcviewer-controller/upstream/base",
        "apps/volumes-web-app/upstream/overlays/istio",
        "apps/tensorboard/tensorboard-controller/upstream/overlays/kubeflow",
        "apps/tensorboard/tensorboards-web-app/upstream/overlays/istio",
        "apps/training-operator/upstream/overlays/kubeflow",
    ], {"ignoreDifferences": [
        {"kind": "PersistentVolumeClaim", "jsonPointers": ["/spec"]},
        # create-only in apply.sh: the dashboard announcements are edited on the cluster
        {"kind": "ConfigMap", "name": "kubeflow-announcements", "jsonPointers": ["/data"]},
    ]}),
    (6, "user-kserve", [
        "common/user-namespace/base",
        "contrib/kserve/kserve",
        "contrib/kserve/models-web-app/overlays/kubeflow",
    ], {}),
    (7, "cgu", [
        "cgu/monitor",
        "cgu/qnap-controller",
        "cgu/daemonset_watcher",
        "cgu/notebook-external-access-controller",
    ], {"ignoreDifferences": [
        # apply.sh writes the QNAP credentials into this ConfigMap after deploying; keep cluster values
        {"kind": "ConfigMap", "name": "qnap-config", "jsonPointers": ["/data"]},
    ]}),
    (8, "cgu-storage", [
        "cgu/groupshare",
        "cgu/namespace_share",
    ], {}),
]

def read(p):
    with open(os.path.join(HERE, p)) as f:
        return f.read()

# Destination namespace = where objects without metadata.namespace go (apply.sh: kubectl's "default"),
# and, with CreateNamespace=true, a namespace the repo uses but never defines (cgu, kf-storage).
DEST_NS = {"user-kserve": "default", "cgu": "cgu", "cgu-storage": SIM_SHARED_NAMESPACE}

def application(wave, name, sources, extra, dest_ns=None):
    dest_ns = dest_ns or DEST_NS.get(name, "kubeflow")
    app = {
        "apiVersion": "argoproj.io/v1alpha1", "kind": "Application",
        "metadata": {"name": f"cgu-{wave:02d}-{name}", "namespace": "argocd",
                     "labels": {"app.kubernetes.io/part-of": "cgu-kubeflow"},
                     "annotations": {"argocd.argoproj.io/sync-wave": str(wave)}},
        "spec": {
            "project": PROJECT,
            "destination": {"server": "https://kubernetes.default.svc", "namespace": dest_ns},
            "sources": sources,
            # Manual sync only (observation phase): no `automated`, so Argo CD never changes the
            # cluster by itself. No resources-finalizer: deleting an Application leaves its resources.
            "syncPolicy": {
                "syncOptions": ["ServerSideApply=true", "SkipDryRunOnMissingResource=true",
                                "RespectIgnoreDifferences=true", "CreateNamespace=true"],
                "retry": {"limit": 10, "backoff": {"duration": "10s", "factor": 2, "maxDuration": "3m"}},
            },
        },
    }
    app["spec"].update(extra)
    return app

def main():
    global SIM_PATCHES
    SIM_PATCHES = yaml.safe_load(read("sim-patches.yaml")) or {}
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        os.remove(os.path.join(OUT, f))

    project = {
        "apiVersion": "argoproj.io/v1alpha1", "kind": "AppProject",
        "metadata": {"name": PROJECT, "namespace": "argocd"},
        "spec": {
            "description": "CGU Kubeflow (wycc/cgu-manifests) on the simulation cluster",
            "sourceRepos": [REPO, "https://nvidia.github.io/k8s-device-plugin",
                            "https://kubernetes-sigs.github.io/nfs-subdir-external-provisioner/"],
            "destinations": [{"server": "https://kubernetes.default.svc", "namespace": "*"}],
            "clusterResourceWhitelist": [{"group": "*", "kind": "*"}],
        },
    }
    docs = [("00-project.yaml", project)]

    # wave -1: simulation storage (stand-in for the QNAP nfs-subdir-external-provisioner in kf-storage)
    sim = application(-1, "x", [], {}, dest_ns=SIM_SHARED_NAMESPACE)
    sim["metadata"]["name"] = "cgu-sim-storage"
    sim["spec"].pop("sources")
    sim["spec"]["source"] = {
        "repoURL": "https://kubernetes-sigs.github.io/nfs-subdir-external-provisioner/",
        "chart": "nfs-subdir-external-provisioner", "targetRevision": "4.0.18",
        "helm": {"releaseName": SIM_NFS_DEPLOYMENT, "valuesObject": {
            "nfs": {"server": SIM_NFS_SERVER, "path": SIM_NFS_PATH},
            "storageClass": {"name": "nfs-client", "defaultClass": True, "archiveOnDelete": False},
        }}}
    docs.append(("sim-storage.yaml", sim))

    for wave, name, sources, extra in LAYERS:
        srcs = [src(*s) if isinstance(s, tuple) else src(s) for s in sources]
        docs.append((f"{wave:02d}-{name}.yaml", application(wave, name, srcs, extra)))

    # wave 9: NVIDIA device plugin, as apply.sh's `helm upgrade -i nvdp` (0.15.1, MPS x3)
    nvdp = application(9, "nvidia-device-plugin", [], {}, dest_ns="nvidia-device-plugin")
    nvdp["spec"].pop("sources")
    nvdp["spec"]["source"] = {
        "repoURL": "https://nvidia.github.io/k8s-device-plugin", "chart": "nvidia-device-plugin",
        "targetRevision": "0.15.1",
        "helm": {"releaseName": "nvdp", "valuesObject": {
            "compatWithCPUManager": True, "gfd": {"enabled": True},
            "config": {"map": {"default": read("../mps.config"), "nomps": read("../nomps.config")}},
        }}}
    docs.append(("09-nvidia-device-plugin.yaml", nvdp))

    for fname, d in docs:
        with open(os.path.join(OUT, fname), "w") as f:
            yaml.safe_dump(d, f, sort_keys=False, width=1000)
    print(f"wrote {len(docs)} files to {OUT}")

if __name__ == "__main__":
    main()
