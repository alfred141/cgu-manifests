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

| 文件 | 內容 |
|---|---|
| [cgu/monitor](../cgu/monitor/README.md) | 節點與 Notebook 資源監控（prom-app）：指標清單、部署、已知問題 |
| [cgu/qnap-controller](../cgu/qnap-controller/README.md) | 把 `qnap-config` 複製成各使用者 namespace 的 Secret `qnap`（閉源映像） |
| [cgu/daemonset_watcher](../cgu/daemonset_watcher/README.md) | pullimage：預先在各節點拉 Notebook 映像檔（閉源映像） |
| [cgu/notebook-external-access-controller](../cgu/notebook-external-access-controller/README.md) | Notebook 對外存取的 controller 與 webhook（閉源映像），含 `check-runtime.sh` / `cleanup-runtime.sh` 說明 |

---

## Kubeflow 上游文件

以下內容來自 [kubeflow/manifests](https://github.com/kubeflow/manifests)，CGU 只加了過時註記，並刪除了完全過時的檔案（見表格下方）。
這個 repo 以 Kubeflow 1.8 為基礎，上游原本的 README 改名為 [README_orig.md](../README_orig.md)。

| 文件 | 內容 | 現況 |
|---|---|---|
| [README_orig.md](../README_orig.md) | Kubeflow Manifests 原本的說明：元件版本、安裝方式 | 可參考，元件版本以此為準 |
| [KustomizeBestPractices.md](KustomizeBestPractices.md) | 撰寫 Kubeflow kustomize 套件的建議 | 可參考；提到 kfctl 和「改用 kustomize v4」的段落已過時（目前用 kustomize v5） |
| `image_lists/` | `hack/extract_images.sh` 輸出映像檔清單的位置 | 目前是空的；目錄保留給腳本使用 |
| [proposals/](../proposals) | Kubeflow Manifests WG 的設計提案 | 可參考 |

2026-12-22 刪除了已過時、也沒有任何地方引用的上游文件：`docs/dex-auth/`（Istio 1.6 已移除的 `ClusterRbacConfig` 範例和圖片）、
`docs/ObsoleteKfctl.md`（kfctl 時代的目錄說明）、`docs/TestFramework.md`（2019 年的測試構想）。需要時可從 git 歷史找回。

---

## 待處理事項

整理 repo 時發現、需要負責的人決定或配合的事：

| 項目 | 說明 | 建議 |
|---|---|---|
| ⚠ LDAP 密碼仍在 git 歷史和 `ldap_backend` 映像檔中 | 已從目前的檔案移除（步驟 3、4 已完成，見下方）：`ldap-helm.yaml` 的 Secret 和複寫 `credentials=`、Dex 的 `bindPW` 都改從叢集上的 Secret `ldap-admin` 讀取。但舊的 commit 看得到原本的密碼，`ldap` namespace 的 backend 映像檔（`ldap_backend`）也把它寫死在程式裡 | 見下方「LDAP 密碼的處理步驟」的 1、2、5，需要在正式 LDAP 上操作，要由負責人執行；換密碼前 backend 要先改成從環境變數讀 |
| ⚠ QNAP 密碼仍在 git 歷史中 | 已從目前的檔案移除，但舊的 commit 和上游 `wycc/cgu-manifests` 的分支看得到 | 到三台 QNAP 更換 `qnapuser` 密碼，再更新 GitHub Environments 的 `QNAP_PASSWORD`（[argocd/README.md 第 11.1 節](../argocd/README.md#111-github-environments正式叢集的-envinicgu-deployyml-用)） |

**LDAP 密碼的處理步驟**（同一組密碼出現在 4 種地方，要一起改，否則複寫或登入會斷）

1. 在正式 LDAP 上改密碼：`cn=admin,dc=example,dc=org`（資料）和 `cn=admin,cn=config`（設定）各用 `ldapmodify` 改一次。
   只改 Secret 沒有用：bitnami openldap 只在第一次初始化時讀 `LDAP_ADMIN_PASSWORD`。
2. 三台 openldap 之間的複寫設定 `olcSyncRepl ... credentials=` 也要用 `ldapmodify` 改成新密碼。
3. ✅（repo 端已完成）密碼放在叢集上的 Secret `ldap-admin`，git 裡沒有密碼：
   - `default/ldap-admin`（`LDAP_ADMIN_PASSWORD`、`LDAP_CONFIG_ADMIN_PASSWORD`）給 openldap 和 `openldap-ltb-passwd`；
     `auth/ldap-admin`（`LDAP_ADMIN_PASSWORD`）給 Dex。
   - 正式環境由 `apply.sh` 在套用前從 env.ini 的 `LDAP_ADMIN_PASSWORD`（GitHub Environment 的 Secret）寫入，沒有設定就停止；
     模擬環境由 `argocd/sim-ldap-secret.sh` 從 `argocd/.sim-ldap-admin-password`（不進 git）寫入。
   - `ldap-helm.yaml` 刪掉了 Secret `openldap`、`openldap-ltb-passwd`；複寫設定的 `credentials=` 改成 `"${LDAP_ADMIN_PASSWORD}"` /
     `"${LDAP_CONFIG_ADMIN_PASSWORD}"` 佔位字串，由 initContainer `render-replication-ldif` 在 pod 啟動時從 Secret 填入
     （寫在記憶體 emptyDir，不放 ConfigMap）。bitnami 只在第一次初始化（空的 PVC）時套用這些 LDIF。
4. ✅（repo 端已完成）Dex 的 `bindPW: $LDAP_BIND_PW`，環境變數 `LDAP_BIND_PW` 來自 `auth/ldap-admin`
   （`common/dex/overlays/ldap/deployment-bind-pw.yaml`）。Dex 的 `$VAR` 展開要先在模擬環境確認登入正常。
   Dex 是把值不經跳脫地填進 connector 的 JSON，所以密碼**不能含 `"`、`\` 或控制字元**（步驟 1 選新密碼時也一樣）；
   `apply.sh` 和 `sim-ldap-secret.sh` 會拒絕這種值。
5. 其他用到 LDAP 管理員密碼的地方一起換掉，最後在每台 openldap 上確認可以登入、複寫正常。
   `openldap-ltb-passwd` 已改讀 `ldap-admin`；`ldap` namespace 的 backend（`ldap_backend` 映像檔）把密碼寫死在程式裡，
   **要先改程式（從環境變數讀，搭配 `secretKeyRef`）並重建映像檔**，才能執行步驟 1、2。

**切換順序（正式環境）**

0. 目前正式環境是在各台 master 上手動執行 `./apply.sh`（`cgu-deploy` 還不能跑，見
   [argocd/README.md 第 11.1 節](../argocd/README.md#111-github-environments正式叢集的-envinicgu-deployyml-用)）。
   每台 master 的 `env.ini` 先加上 `LDAP_ADMIN_PASSWORD='<正式 LDAP 目前的密碼>'`（單引號），目前的 `env.ini`、
   `env.ini.25/.4/.6` 都沒有這一行，沒加的話 `apply.sh` 會直接停止（不會改到任何東西）。
1. 在每個 GitHub Environment 新增 Secret `LDAP_ADMIN_PASSWORD`，值是**正式 LDAP 目前的密碼**。填錯不會改到 LDAP 本身，
   但 Dex 登入、ltb 會失敗，新的 PVC 初始化出來的 replica 也無法和其他台複寫。所以 `apply.sh` 會先和叢集上的
   `ldap-admin`（或舊的 `openldap`）比對，不同就停止；只有在 LDAP 本身已改密碼（處理步驟 1、2）後才設定
   `LDAP_ADMIN_PASSWORD_ROTATE=1` 執行。
2. 合併後執行 `apply.sh`（手動，或 11.1 的步驟 0、3 完成後用 `cgu-deploy` 的 `apply` 模式）：`apply.sh` 先寫 Secret 再套用，openldap 會逐台重啟（資料保留），
   ltb 和 Dex 也會重啟。舊的 Secret `openldap`、`openldap-ltb-passwd` 不會被刪除（沒有 prune），確認沒人使用後再手動刪。
3. Secret 不存在時，pod 會停在 CreateContainerConfigError，不會用錯的密碼初始化。

**切換順序（模擬環境）**：Argo CD 從遠端分支同步，所以**推送前**先在主機執行 `bash argocd/sim-ldap-secret.sh`
（從現有的 `default/openldap` 建立 `ldap-admin`，並存成 `argocd/.sim-ldap-admin-password`），推送並等 `cgu-02-auth`
同步後再執行一次，拿掉舊 Secret 的追蹤標籤。詳見 [argocd/README.md 第 7 節](../argocd/README.md#7-部署一個指令)。

### 已處理（2026-12-22）

| 項目 | 處理方式 |
|---|---|
| `cgu-monitor` 基礎映像 | `cgu/monitor/Dockerfile` 改用 `python:3.12-slim`；用 podman 建置後對模擬叢集執行，指標輸出正常。push 後 `images.yml` 會自動建置到 ghcr.io 並部署到模擬環境 |
| 文件裡寫死個人目錄 | 測試指令改成 `cd "$AI_LDAP_ADMIN/..."`（AI_LDAP_admin repo 的 clone 位置）；`migration-to-23-6.md` 是當時的紀錄，路徑保留原樣並加註說明 |
| 用途不明的大檔 | 刪除根目錄的 `remove.yal` 和 `prom.yaml`：repo 裡沒有任何腳本或 kustomization 引用它們，`cgu/monitor/prom.yaml` 才是實際部署的版本。需要時可從 git 歷史找回 |
| 缺少說明文件 | 補上 `cgu/monitor`、`cgu/qnap-controller`、`cgu/daemonset_watcher`、`cgu/notebook-external-access-controller` 的 README |
