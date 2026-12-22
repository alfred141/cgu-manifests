#!/bin/bash
# One command from "Argo CD installed" to "CGU Kubeflow running" on the simulation cluster.
# Run from the host that reaches the VMs (kubectl context = the sim cluster):
#   bash argocd/install.sh            # set up, wait and report each layer, then add the test login (sim-seed.sh)
#   bash argocd/install.sh --no-wait  # set up and return (no test login)
#   bash argocd/install.sh --no-seed  # wait as usual but do not add the test login
# Idempotent: safe to run again on a cluster that is already deployed.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WAIT=1; SEED=1
for a in "$@"; do
  case "$a" in
    --no-wait) WAIT=0 ;;
    --no-seed) SEED=0 ;;
    *) echo "unknown option: $a (use --no-wait, --no-seed)" >&2; exit 2 ;;
  esac
done
log() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }

# 1. only the simulation cluster
ctx="$(kubectl config current-context)"
server="$(kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}')"
log "cluster: $ctx ($server)"
case "$server" in
  *192.168.123.*) ;;
  *) echo "refusing: $server is not the simulation cluster (192.168.123.0/24)" >&2; exit 1 ;;
esac
kubectl -n argocd get deploy argocd-server >/dev/null || { echo "Argo CD is not installed in namespace argocd" >&2; exit 1; }

# 2. host firewall (root, done once by hand): warn only, this script never uses sudo
if systemctl is-active --quiet cgu-sim-egress-guard.service 2>/dev/null; then
  log "egress guard active"
else
  log "WARNING: egress guard not active; run once: sudo bash $HERE/host-egress-guard.sh"
fi

# 3. NFS server on k8s-master standing in for the QNAP
log "simulation NFS (sim-nfs.sh)"
bash "$HERE/sim-nfs.sh" >/dev/null

# 4. Argo CD settings: ignore rules + Application health (makes the root app's waves wait)
log "argocd-cm: ignore rules and Application health check"
kubectl -n argocd patch cm argocd-cm --type merge --patch-file "$HERE/argocd-cm-patch.yaml" >/dev/null

# 4b. LDAP admin password Secret ldap-admin (not in git; from argocd/.sim-ldap-admin-password),
#     needed before cgu-02-auth (openldap, openldap-ltb-passwd, Dex)
log "LDAP admin Secret (sim-ldap-secret.sh)"
bash "$HERE/sim-ldap-secret.sh" >/dev/null

# 5. the root Application; it syncs argocd/out from git, wave by wave
log "root Application cgu-root"
kubectl apply -f "$HERE/root-app.yaml" >/dev/null

[ "$WAIT" = 1 ] || { log "done (not waiting)"; exit 0; }

# 6. wait: report each Application as it turns Healthy
start=$(date +%s); declare -A done_at=()
apps="cgu-sim-storage cgu-00-cert-manager cgu-01-istio cgu-02-auth cgu-03-knative cgu-04-kubeflow-common
cgu-05-kubeflow-apps cgu-06-user-kserve cgu-07-cgu cgu-08-cgu-storage cgu-09-nvidia-device-plugin"
while :; do
  all=1
  for a in $apps; do
    [ -n "${done_at[$a]:-}" ] && continue
    st="$(kubectl -n argocd get application "$a" -o jsonpath='{.status.sync.status}/{.status.health.status}' 2>/dev/null || true)"
    if [ "$st" = "Synced/Healthy" ]; then
      done_at[$a]=$(( $(date +%s) - start )); log "$a Healthy (+${done_at[$a]}s)"
    else
      all=0
    fi
  done
  [ "$all" = 1 ] && break
  if [ $(( $(date +%s) - start )) -gt 3600 ]; then
    log "still not Healthy after 60 min:"; kubectl -n argocd get applications; exit 1
  fi
  sleep 10
done
log "all layers Synced/Healthy in $(( $(date +%s) - start ))s"

# 7. the root app may still show OutOfSync from a comparison made while the last layer was changing:
#    a hard refresh makes Argo CD compare again
kubectl -n argocd annotate application cgu-root argocd.argoproj.io/refresh=hard --overwrite >/dev/null
for _ in $(seq 1 30); do
  sleep 5
  st="$(kubectl -n argocd get application cgu-root -o jsonpath='{.status.sync.status}/{.status.health.status}' 2>/dev/null || true)"
  [ "$st" = "Synced/Healthy" ] && break
done
[ "$st" = "Synced/Healthy" ] && log "cgu-root $st" || log "WARNING: cgu-root still ${st:-unknown} after the refresh (the layers themselves are Healthy)"

# 8. test data: LDAP login `user` for Kubeflow
if [ "$SEED" = 1 ]; then
  log "test login (sim-seed.sh)"
  bash "$HERE/sim-seed.sh"
fi
log "done"
