# Argo CD: cgu-manifests in 10 layers (simulation cluster)

Argo CD (v2.12.13, on the K8s 1.26.15 VM cluster) deploys this repo as 10 Applications, plus one
for simulation storage. The layers follow the sections of `example/kustomization.yaml`. The Applications
read the manifests from branch `cgu-2.0-2026H3-Lance`, which is `REVISION` in `gen.py`. This directory
holds only the Argo CD definitions; no existing file in the repo is changed.

| File | What it is |
|---|---|
| `gen.py` | Generates `out/`: AppProject `cgu-sim` + one Application per layer (sync-wave 0–9) + `cgu-sim-storage` |
| `sim-patches.yaml` | Simulation-only kustomize patches (production NFS/QNAP → sim), carried in the Applications |
| `verify.py` | Offline check: the layers render exactly `kustomize build example` (585 objects); no production address left |
| `argocd-cm-patch.yaml` | Global ignore rules (caBundle, aggregated ClusterRoles) |
| `sim-nfs.sh` | NFS server on k8s-master, standing in for the QNAP: `192.168.123.11:/srv/nfs/shared` |
| `host-egress-guard.sh` | (root) host firewall: VMs may not reach 120.126.23.0/24 or 10.100.0.0/16 |

Change something: edit `gen.py` / `sim-patches.yaml` → `python3 gen.py && python3 verify.py` → `kubectl apply -f out/`.

## Sync policy

All Applications use **manual sync** (no `automated`): a new commit shows as OutOfSync, and nothing
changes until someone presses SYNC. There is no resources-finalizer, so deleting an Application never
deletes what it deployed.

## Production references neutralised (sim-patches.yaml)

| Object | In Git | In the sim |
|---|---|---|
| `kubeflow/qnap-config` | production QNAP IP + login (base64) | 192.168.123.11, dummy login |
| `ldap/backend-deployment` volume `groupshare-storage` | NFS 120.126.23.7:/kflow_dev/shared (rw) | 192.168.123.11:/srv/nfs/shared |
| `kf-storage/groupshare-nfs-defaults`, `namespace-share-nfs-defaults` | 120.126.23.7:/kflow_dev/shared(/_namespaces) | sim NFS |
| `kubeflow/jupyter-web-app-config` `sample_pv.yaml` (+ mounted over the image's copy) | NFS 120.126.23.246 | sim NFS |

Simulation-only changes: pod-killer Service LoadBalancer → ClusterIP; ServiceMonitor removed (no
Prometheus Operator CRD); `pullimage` scaled to 0 (as on .6). Namespaces `cgu` and `kf-storage`, which
the repo uses but never defines, are created by the Applications (`CreateNamespace=true`).

**Never run `apply.sh`, `qnap.sh`, `addqnap.py`, `preserve_live_state.py`, `bootstrap.sh nfs` or `check.sh` with the repo's
`env.ini` against the sim**: they write the production QNAP address and password into the cluster, or
mount the production NAS.

## When you want to deploy (in this order)

1. `sudo bash argocd/host-egress-guard.sh` (once)
2. SYNC `cgu-sim-storage` (StorageClass `nfs-client`, default)
3. SYNC `cgu-00` … `cgu-07` one at a time; wait for Healthy before the next
4. Before `cgu-08-cgu-storage`: `bash cgu/groupshare/scripts/bootstrap.sh secrets` (from the repo root)
   (webhook CA Secrets; only talks to the cluster)
5. SYNC `cgu-08`, then `cgu-09` (no GPUs in the sim: the plugin pods do not schedule)

## Things to know

- **The qnap-config patch must be in place before the first sync of `cgu-07`.** qnap-controller copies
  qnap-config into Secret `qnap` in every Profile namespace, and it can only *create* Secrets, never
  update them. If a `qnap` Secret ever holds production values, delete it; the controller will recreate it.
- **The namespace-share PodDefault is injected into every pod in a Profile namespace**, not only into
  Notebooks. That is why its ConfigMap must point at the sim NFS.
- **There is no external entry point to the Kubeflow UI.** `istio-ingressgateway` is ClusterIP, and only
  `apply.sh` sets the production externalIP. Use
  `kubectl -n istio-system port-forward svc/istio-ingressgateway 8080:12345` (the CGU gateway Service uses port 12345, not 80) instead.
- **Some images are closed source and not audited:** `ldap_backend`, pod-killer, and the custom
  notebook-controller and pvcviewer-controller. The egress guard is the backstop that stops them reaching production.

## Test login (sim only)

LDAP user `cn=user,ou=users,dc=example,dc=org`, mail `user@example.com`, which owns Profile
`kubeflow-user-example-com`. It was added by hand with `ldapadd`, together with `ou=Groups`, which Dex's
groupSearch needs. Log in as `user`; the password is in `.sim-user-password` (mode 600, git-ignored). The entry is not in
Git: if the openldap PVCs are deleted, add it again.
