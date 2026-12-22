# 文件索引

這份索引分成兩部分：CGU 自己寫的文件，以及 Kubeflow 上游原本就有的文件。
所有文件都留在原本的位置，這裡只整理連結，避免之後和 Kubeflow 上游合併時產生衝突。

---

## CGU 文件

### 部署與 CI/CD

| 文件 | 內容 |
|---|---|
| [argocd/README.md](../argocd/README.md) | Argo CD 10 層部署、模擬環境、CI/CD（GitHub Actions + Argo CD 自動同步），以及整個 repo 的目錄總覽 |
| [env.ini.example](../env.ini.example) | `apply.sh` 用的叢集設定範本。正式值放在 GitHub Environments `cgu-25` / `cgu-4` / `cgu-6`，不進 git |

### GroupShare 與 NamespaceShare（群組／namespace 共享 NFS 資料夾）

給使用者：

| 文件 | 內容 |
|---|---|
| [使用說明書](../cgu/groupshare/groupshare_namespaceshare_user_guide.md) | 兩種共享資料夾的差異、Notebook 內的路徑、常見問題 |
| [掛載路徑指南](../cgu/groupshare/docs/groupshare-mount-guide.md) | `/mnt/groups/<群組>` 的掛載規則 |

給維運與開發：

| 文件 | 內容 |
|---|---|
| [GroupShare README](../cgu/groupshare/README.md) | 功能目標、元件架構、部署方式 |
| [NamespaceShare README](../cgu/namespace_share/README.md) | 同一 Profile namespace 內 Notebook 共用資料夾的設計與部署 |
| [端到端工作流](../cgu/groupshare/docs/workflow3.md) | 從 Account Manager 操作到 Notebook 掛載成功的完整資料流，新接手的人建議先讀 |
| [維運與部署 Workflow](../cgu/groupshare/docs/workflow.md) | 三層架構、日常維運步驟 |
| [Profile Annotation 規範](../cgu/groupshare/docs/profile-annotation-spec.md) | `group`、`manager-group` 等 annotation 的格式 |
| [憑證自動續期與年度維護](../cgu/groupshare/docs/certificate-maintenance.md) | webhook 憑證續期機制與每年要做的檢查 |
| [測試與驗證](../cgu/groupshare/docs/test-cases.md) | 自動化測試與手動驗證步驟 |

紀錄（歷史參考）：

| 文件 | 內容 |
|---|---|
| [部署修正交接 2026-10-12](../cgu/groupshare/docs/deploy-handoff-20261012.md) | GroupShare 整合進 `apply.sh` 的修改內容與在 .6 執行的注意事項 |
| [移轉到 120.126.23.6 紀錄](../cgu/groupshare/docs/migration-to-23-6.md) | 從 .25 移轉到 .6 的過程與驗證結果（2026-06） |
| [修正進度報告（二）](../cgu/groupshare/docs/workflow2.md) | `manager` 與 `manager-group` 語意修正（2026-03） |

### 其他 CGU 元件

這些元件目前沒有獨立文件，用途說明在 [argocd/README.md 的目錄總覽](../argocd/README.md#專案目錄總覽)：

| 目錄 | 用途 |
|---|---|
| `cgu/monitor/` | 節點資源監控（prom-app），映像檔由 CI 建置 |
| `cgu/qnap-controller/` | 把 `qnap-config` 複製成各使用者 namespace 的 Secret |
| `cgu/daemonset_watcher/` | pullimage：預先在各節點拉映像檔 |
| `cgu/notebook-external-access-controller/` | Notebook 對外存取（含 webhook） |

---

## Kubeflow 上游文件

以下內容與 [kubeflow/manifests](https://github.com/kubeflow/manifests) 相同，CGU 沒有修改。
這個 repo 以 Kubeflow 1.8 為基礎，上游原本的 README 改名為 [README_orig.md](../README_orig.md)。

| 文件 | 內容 | 現況 |
|---|---|---|
| [README_orig.md](../README_orig.md) | Kubeflow Manifests 原本的說明：元件版本、安裝方式 | 可參考，元件版本以此為準 |
| [KustomizeBestPractices.md](KustomizeBestPractices.md) | 撰寫 Kubeflow kustomize 套件的建議 | 可參考 |
| [dex-auth/examples/](dex-auth/examples/README.md) | 以 Dex + Istio 設定 RBAC 的範例 | ⚠ 過時：使用 Istio 1.6 已移除的 `ClusterRbacConfig`，不適用於目前的 Istio 1.17 |
| [ObsoleteKfctl.md](ObsoleteKfctl.md) | kfctl 時代（Kubeflow 1.0）的目錄組織方式 | ⚠ 過時，僅供歷史參考 |
| [TestFramework.md](TestFramework.md) | 2019 年的測試框架構想 | ⚠ 過時，僅供歷史參考 |
| `image_lists/` | `hack/extract_images.sh` 輸出映像檔清單的位置 | 目前是空的 |
| [proposals/](../proposals) | Kubeflow Manifests WG 的設計提案 | 可參考 |

---

## 待處理事項

整理 repo 時發現、需要負責的人決定或配合的事：

| 項目 | 說明 | 建議 |
|---|---|---|
| ⚠ LDAP 密碼以明文存在公開 repo | `common/dex/overlays/ldap-server/ldap-helm.yaml` 的 `LDAP_ADMIN_PASSWORD`、`LDAP_CONFIG_ADMIN_PASSWORD`，以及 `common/dex/overlays/ldap/config-map.yaml` 的 `bindPW` | 更換 LDAP 密碼；改成由叢集上的 Secret 提供（像 `qnap-config` 一樣由 `apply.sh` 寫入），git 只留空值 |
| ⚠ QNAP 密碼仍在 git 歷史中 | 已從目前的檔案移除，但舊的 commit 和上游 `wycc/cgu-manifests` 的分支看得到 | 到三台 QNAP 更換 `qnapuser` 密碼，再更新 GitHub Environments 的 `QNAP_PASSWORD` |
| `cgu-monitor` 基礎映像 | `cgu/monitor/Dockerfile` 使用 `python:3.9-slim`，Python 3.9 已於 2025-10 停止支援 | 升級到 `python:3.12-slim`；改了之後 `images.yml` 會自動建置並部署到模擬環境 |
| 文件裡寫死個人目錄 | `cgu/groupshare/README.md`、`docs/certificate-maintenance.md` 的測試指令用 `/home/mark/work/AI_Centre_Admin/...` | 改寫成「AI_LDAP_admin repo 的 `groupshare/` 目錄」 |
| 用途不明的大檔 | 根目錄的 `remove.yal`（6.8 MB 的 render 快照）與 `prom.yaml`（和 `cgu/monitor/prom.yaml` 只差 `release` 標籤） | 確認沒人在用後刪除 |
| 缺少說明文件 | `cgu/monitor`、`cgu/qnap-controller`、`cgu/daemonset_watcher`、`cgu/notebook-external-access-controller` | 各補一份 README |
