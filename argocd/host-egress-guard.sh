#!/bin/bash
# Block the simulation VMs (libvirt network k8s-net, 192.168.123.0/24) from reaching production
# networks, as a last line of defence behind the kustomize patches in sim-patches.yaml.
# Run once on the host:  sudo bash ~/cgu/argocd-sim/host-egress-guard.sh
# Remove:                sudo systemctl disable --now cgu-sim-egress-guard && sudo rm /etc/nftables-cgu-sim-guard.nft /etc/systemd/system/cgu-sim-egress-guard.service
set -euo pipefail

# Production ranges seen in wycc/cgu-manifests (QNAP 120.126.23.7/.246, master .25; .6 cluster 10.100.4.x)
BLOCK="120.126.23.0/24, 10.100.0.0/16"

cat >/etc/nftables-cgu-sim-guard.nft <<EOF
# Own table, so firewalld / libvirt reloads do not remove it. A drop in any forward base chain is final.
table inet cgu_sim_guard
delete table inet cgu_sim_guard
table inet cgu_sim_guard {
  chain forward {
    type filter hook forward priority -200; policy accept;
    ip saddr 192.168.123.0/24 ip daddr { $BLOCK } counter reject with icmpx admin-prohibited
  }
}
EOF

cat >/etc/systemd/system/cgu-sim-egress-guard.service <<'EOF'
[Unit]
Description=Block CGU simulation VMs (192.168.123.0/24) from production networks
After=network-pre.target
Before=libvirtd.service virtnetworkd.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/sbin/nft -f /etc/nftables-cgu-sim-guard.nft
ExecStop=/usr/sbin/nft delete table inet cgu_sim_guard

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now cgu-sim-egress-guard.service
systemctl restart cgu-sim-egress-guard.service
nft list table inet cgu_sim_guard
echo "Guard active. Test from a VM: ssh k8s-master 'nc -zvw3 120.126.23.7 2049'  (should be refused)"
