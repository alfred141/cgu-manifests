# cgu/monitor：節點資源監控（node-resource-monitor）

`node-resource-monitor` 是一支 Python 程式（`prom.py`），每 60 秒向 Kubernetes API 讀取所有 Node、Namespace、Pod，
把「節點可分配的 CPU / GPU / 記憶體」和「各 Pod 申請（requests）的 CPU / GPU / 記憶體」轉成 Prometheus 指標，
在 8080 埠提供 `/metrics`。用途是讓 Prometheus（kube-prometheus-stack）收集叢集資源的分配狀況。
注意它算的是 **requests（申請量）**，不是實際用量。

## 目錄內容

| 檔案 | 內容 |
|---|---|
| `prom.py` | 監控程式本體：讀 API、更新 Gauge、`start_http_server(8080)` |
| `requirements.txt` | `kubernetes==12.0.1`、`prometheus_client==0.9.0` |
| `Dockerfile` | 以 `python:3.12-slim` 為基礎，只複製 `prom.py`，執行 `python ./prom.py` |
| `prom.yaml` | Deployment `node-resource-monitor`、Service `prom-app`（NodePort）、ServiceMonitor、ServiceAccount `prom-service-account`、ClusterRole `node-access` 與其 Binding |
| `kustomization.yaml` | 只引用 `prom.yaml` |

所有 namespaced 資源都在 namespace `cgu`。repo 裡沒有定義 `cgu` 這個 Namespace（模擬環境由 Argo CD 的
`CreateNamespace=true` 建立；正式叢集上應該是已經存在，這點是推測）。

## 提供的指標

| 指標 | 標籤 | 意義 |
|---|---|---|
| `node_cpu_allocatable` | `node` | 節點可分配 CPU 核數 |
| `node_gpu_allocatable` | `node` | 節點可分配 `nvidia.com/gpu` 數 |
| `node_memory_allocatable` | `node` | 節點可分配記憶體（GiB） |
| `notebook_cpu_usage` | `node`、`namespace`、`notebook` | 該 Pod 所有容器的 CPU requests |
| `notebook_memory_usage` | 同上 | 記憶體 requests（GiB） |
| `notebook_gpu_usage` | 同上 | 名稱含 `gpu` 的資源 requests 總和 |

`node_usage_cpu`、`node_usage_gpu`、`namespace_usage_cpu`、`namespace_usage_gpu` 雖然有宣告，但程式從來沒有
`.set()`，所以不會有數值（只有 log 裡印出 namespace 的加總）。

## 部署方式

| 環境 | 方式 |
|---|---|
| 正式（`cgu-25` / `cgu-4` / `cgu-6`） | `apply.sh` 執行 `kustomize build ./example`，`example/kustomization.yaml` 的 `# cgu` 區塊包含 `../cgu/monitor` |
| 模擬 | Argo CD 第 7 層 `cgu-07-cgu`（`argocd/gen.py`）。`argocd/sim-patches.yaml` 會**刪掉 ServiceMonitor**，因為模擬叢集沒有 Prometheus Operator 的 CRD |

repo 根目錄另有一份 `prom.yaml`，和這裡的差別只有 ServiceMonitor 的 `release` 標籤
（根目錄是 `kube-prometheus-stack`，這裡是 `kube-prom-stack`）。正式環境的 Prometheus 實際用哪個標籤選
ServiceMonitor，從 repo 看不出來，見 [docs/README.md 的待處理事項](../../docs/README.md#待處理事項)。

## 映像檔

| 環境 | 映像檔 | 來源 |
|---|---|---|
| 正式 | `markjiang10/cgu-monitor:v53`（寫在 `prom.yaml`） | Docker Hub，手動建置推送 |
| 模擬 | `ghcr.io/<owner>/cgu-monitor:<commit 前 7 碼>` | `.github/workflows/images.yml` |

`images.yml` 在 `argocd-10-layers` 分支上 `Dockerfile`、`prom.py`、`requirements.txt` 有變動時（或手動執行）
建置映像檔、推到 GHCR，再用 `argocd/set-sim-image.py` 把 `markjiang10/cgu-monitor` 換成新映像檔寫進
`argocd/sim-images.yaml`。它**不會**改 `prom.yaml`，正式環境要換版本仍需手動建置並改 tag。
`sim-images.yaml` 目前是 `[]`，也就是模擬環境現在跑的還是 `markjiang10/cgu-monitor:v53`。

## 設定

- 沒有環境變數、ConfigMap 或 Secret。
- 先試 `load_incluster_config()`，失敗才用 `~/.kube/config`，所以也能在本機直接 `python prom.py` 測試。
- 權限：ClusterRole `node-access` 對 `nodes`、`pods`、`namespaces` 有 `get`／`list`／`watch`（唯讀）。
- 埠號 8080 與更新間隔 60 秒寫死在程式裡。

## 檢查是否正常（唯讀）

```bash
kubectl -n cgu get deploy node-resource-monitor
kubectl -n cgu get pod -l app=node-resource-monitor
kubectl -n cgu get svc prom-app
# 透過 API server proxy 直接看指標，不必開 NodePort
kubectl get --raw "/api/v1/namespaces/cgu/services/prom-app:metrics/proxy/metrics" | grep -E '^(node_|notebook_)'
# 正式環境（有 Prometheus Operator）才有
kubectl -n cgu get servicemonitor node-resource-monitor
```

## 已知問題

- **「notebook」的判斷很粗略**：`get_notebook_name()` 只要 Pod 名稱以 `-<數字>` 結尾就算（StatefulSet 的 Pod 都符合），
  所以 `argocd-application-controller-0`、`openldap-0` 這類系統 Pod 也會出現在 `notebook_*` 指標裡。
- **CPU requests 是小數時會讓程式中斷**：`get_cpu_used()` 用 `int()` 轉換，`"1.5"`、`"0.5"` 會丟 `ValueError`，
  主迴圈沒有 try/except，容器會 crash 後由 Kubernetes 重啟。只支援整數或 `m` 結尾的寫法。
- **記憶體單位**：`parse_memory_string()` 只認 `Ki`/`Mi`/`Gi`/`K`/`M`/`G` 和純數字，`Ti`、`1e9` 之類會失敗
  （requests 部分只印出警告，allocatable 部分會丟例外）。
- **舊的序列不會清除**：Pod 刪除後，它的 `notebook_*` 標籤組合仍保留最後的值，直到容器重啟。
- **log 可能看不到**：程式用 `print()`，映像檔沒有設 `PYTHONUNBUFFERED`，stdout 被緩衝，`kubectl logs` 常是空的（推測原因）。
- **相依套件很舊**：基礎映像已在 2026-12 從 `python:3.9-slim`（已停止支援）升到 `python:3.12-slim`，在模擬叢集測過可正常輸出指標；
  但 `kubernetes==12.0.1`、`prometheus_client==0.9.0` 仍是 2020 年的版本。正式環境要等重新建置並更新 `markjiang10/cgu-monitor` 的 tag 才會換新。
- Service `prom-app` 是 NodePort，指標在每個節點的隨機埠上都看得到，沒有驗證。
