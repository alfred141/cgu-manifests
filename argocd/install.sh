#!/bin/bash
# One command from "Argo CD installed" to "CGU Kubeflow running" on the simulation cluster.
# Run from the host that reaches the VMs (kubectl context = the sim cluster):
#   bash argocd/install.sh            # set up, then wait and report each layer
#   bash argocd/install.sh --no-wait  # set up and return
# Idempotent: safe to run again on a cluster that is already deployed.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WAIT=1; [ "${1:-}" = "--no-wait" ] && WAIT=0
log() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }

ctx="$(kubectl config current-context)"
server="$(kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}')"
log "cluster: $ctx ($server)"
case "$server" in
  *192.168.123.*) ;;
  *) echo "refusing: $server is not the simulation cluster (192.168.123.0/24)" >&2; exit 1 ;;
esac
kubectl -n argocd get deploy argocd-server >/dev/null || { echo "Argo CD is not installed in namespace argocd" >&2; exit 1; }

# 1. host firewall (root, done once by hand): warn only, this script never uses sudo
if systemctl is-active --quiet cgu-sim-egress-guard.service 2>/dev/null; then
  log "egress guard active"
else
  log "WARNING: egress guard not active; run once: sudo bash $HERE/host-egress-guard.sh"
fi

# 2. NFS server on k8s-master standing in for the QNAP
log "simulation NFS (sim-nfs.sh)"
bash "$HERE/sim-nfs.sh" >/dev/null

# 3. Argo CD settings: ignore rules + Application health (makes the root app's waves wait)
log "argocd-cm: ignore rules and Application health check"
kubectl -n argocd patch cm argocd-cm --type merge --patch-file "$HERE/argocd-cm-patch.yaml" >/dev/null

# 4. the root Application; it syncs argocd/out from git, wave by wave
log "root Application cgu-root"
kubectl apply -f "$HERE/root-app.yaml" >/dev/null

[ "$WAIT" = 1 ] || { log "done (not waiting)"; exit 0; }

# 5. wait: report each Application as it turns Healthy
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
