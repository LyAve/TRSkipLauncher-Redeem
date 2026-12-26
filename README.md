# TRSkipLauncher-Redeem

**《跑 Online (HK)》跳过更新启动器 + 序号兑换工具**
*Tales Runner (HK) update-skip launcher + serial-code redeem tool*

[简体中文](#zh) ｜ [繁體中文](#zh-hant) ｜ [English](#en)

**分支 Branches**：[SkipLaunche](https://github.com/LyaVe/TRSkipLauncher-Redeem/tree/SkipLaunche) ｜ [2、RedeemPatch](https://github.com/LyaVe/TRSkipLauncher-Redeem/tree/2%E3%80%81RedeemPatch) ｜ [3、AnubisRaid](https://github.com/LyaVe/TRSkipLauncher-Redeem/tree/3%E3%80%81AnubisRaid)

<a id="zh"></a>

## 简体中文

### 项目介绍

本仓库收录两个用于《跑 Online (HK)》（Tales Runner HK）的 Windows 桌面工具，以分支区分维护；本分支为序号兑换分支：

| 子项目 | 目录 | 说明 |
|---|---|---|
| **TR 序号兑换** | `redeem/`（本分支 `2、RedeemPatch`） | 独立窗口的序号兑换工具（Electron）：多账号预存、自动填入账号密码与序号、Cloudflare 人机验证由本人点击后自动提交、支持批量兑换。 |
| **TRSkipLauncher** | `launcher/`（主线在默认分支 `SkipLaunche`，[前往主分支](https://github.com/LyaVe/TRSkipLauncher-Redeem/tree/SkipLaunche)） | 跳过官方启动器漫长的更新检查、直接进入游戏的启动器；含账号管理与自动登录、开服检测、Big5 解码。 |

两个工具均为绿色免安装（可携版），只在本机运行，不上传任何数据。

> 分支说明：本分支 `2、RedeemPatch` 收录序号兑换代码 `redeem/`（目录结构与原先一致：`redeem/使用說明.txt`、`redeem/source/`）；启动器 `launcher/` 的主线在 [主分支 SkipLaunche](https://github.com/LyaVe/TRSkipLauncher-Redeem/tree/SkipLaunche)。

### 仓库结构

```
TRSkipLauncher-Redeem/  （2、RedeemPatch 分支）
├── README.md
├── redeem/                    序号兑换 Electron 源码与说明
│   ├── 使用說明.txt
│   └── source/                main.js / preload.js / renderer.html
│                              package.json / package-lock.json / icon.ico
│                              _download_electron.js
└── launcher/                  TRSkipLauncher 源码快照（主线在 SkipLaunche 分支）
    ├── tr_launch.py           主程序（选单 / 跳过更新 / 还原 / 开服检测）
    ├── tr_autologin.py        账号管理与自动登录模块
    ├── 启动.bat / Launch.bat    入口
    ├── 設定遊戲目錄.bat / 還原設定.bat / Launch.ps1
    ├── 使用說明.txt / 更新日志.txt
    ├── config.example.json     配置示例
    └── lr/                     Locale Remulator 元件（Big5 解码，LGPL-3.0）
```

> 说明：`redeem/source/node_modules/`、`launcher/runtime/`（便携 Python 3.13 + NumPy，约 79 MB）与编译好的可携包（`TRSkipLauncher.zip`、`TRRedeem.exe` 绿色目录）未提交到本仓库。
> `redeem/source/` 执行 `npm install` 即可开发运行；`launcher/` 从源码运行需要 Python 3.11+ 与 `numpy`（`pip install --target runtime numpy`）。

### 序号兑换（redeem/）功能说明

- **独立窗口**（Electron）：左侧多账号面板，右侧嵌入官方兑换页（`https://trevent.funtown.com.hk/serial/app/serial_code.php`）。
- **账号管理**：输入名称＋账号＋密码 → 按「儲存」＝ 新增；同名即修改；下拉可切换、可删除。
- **自动填入**：在官方页内自动填入账号、密码与序号（支持多个序号，每行一个；字段 `account` / `passward` / `code`；`passward` 为官网原文拼写）。
- **验证通过自动提交**：监控 Cloudflare Turnstile 的 `cf-turnstile-response`，验证 token 出现后自动送出表单。
- **批量兑换**：支持一次输入多个序号（每行一个，也可用逗号／顿号／分号分隔，空白与重复自动去掉）；**所有账号都会依次兑换全部序号**（账号 × 序号），逐项填表、读回结果并按「账号 / 序号」汇总；可随时中止。只有 1 个序号时与旧版相同（该序号套用到所有账号）。
- **数据位置**：账号存 `%APPDATA%\tr-redeem\tr_accounts.json`，与程序目录分开，更新／移动程序不会丢失。

### 序号兑换流程与注意事项

**兑换流程**

1. 双击 `Launch.bat`（或 `TRRedeem.exe`）开启程序。
2. 左侧输入名称／账号／密码 → 按「儲存」建好账号（可建多个）。
3. 右侧载入官方兑换页；在「序號清單」输入一或多个序号（每行一个，也可用逗号等分隔；例如 `WAQ28R`），下方即时显示「已輸入 N 個序號」。
4. 按「▶ 開始兌換全部帳號」。
5. 右侧出现 Cloudflare 验证 → **由你本人点「我不是機器人」**。
6. 验证通过 → 程序自动提交表单 → 读回结果 → 自动换下一个任务（同一账号的下一个序号，换完再换下一个账号）。
7. 完成后下方显示每次兑换的结果汇总（账号 / 序号 / 结果）；中途可按「■ 停止批次」。

**注意事项**

- Cloudflare Turnstile 必须真人点击；程序不绕过、不破解人机验证（无有效 token 的请求会被挡回，如 `result=22`）。
- 账号密码明文存本机 JSON；勿在公用电脑使用，也不要上传或分享该文件。
- 大量／异常兑换可能违反官网条款，后果自负。
- 若官网页面结构或字段名变了，自动填入可能失效，需对照页面更新 `2、RedeemPatch` 分支的 `redeem/source/main.js`。
- 源码构建：`cd redeem/source && npm install && npm start`（开发运行）；打包可用 `electron-builder` 或照 `使用說明.txt` 的说明用 `asar` 打成绿色版。

### 启动器（launcher/）功能说明　→ [前往主分支 SkipLaunche](https://github.com/LyaVe/TRSkipLauncher-Redeem/tree/SkipLaunche)

- **跳过更新**：临时把 `patch.xml`、`patch.st` 中的更新服务器地址改为 `127.0.0.1`，让官方启动器走自带的「更新程式失敗（要繼續進行遊戲嗎?）→ 是」分支；只改文字配置，不改任何 exe / dll，反作弊照常启动。
- **自动确认**：自动按 Enter 确认启动器的「更新程式失敗」弹窗；自动排除主窗口，不会把按键次数浪费在主窗口上。
- **自动还原**：最慢 N 秒（默认 12 秒，可调 3–600）后自动还原那两个配置文件；检测到游戏启动或按任意键时提前还原。
- **免 302 快速跳过**：当 `127.0.0.1:80` 没有程序监听（例如没开 302 等本地代理）时，工具会临时在该端口起一个迷你假更新应答（任何请求回 `HTTP 404` + `Content-Length: 0`），启动器约 1 秒便判失败——不必等 Windows 的 TCP 连接超时（约 18–20 秒）；若 302 正在监听，则直接沿用它的应答，不冲突。
- **Big5 解码**：系统的「非 Unicode 程序语言」是简体（CP936）时，通过内附的 Locale Remulator（`lr/`）把被启动的游戏进程树模拟成香港繁体（CP950／LCID 3076），游戏内繁体文字正常显示、不再乱码；系统本身已是 CP950 或 `config.json` 设 `"locale_hook": false` 时自动跳过。若工具所在路径含非 ASCII 字符，会自动把 `lr/` 暂存到纯英文临时目录再注入（规避 LR 的 ANSI 路径乱码问题）。
- **反作弊残留清理**：启动前清理上次游戏结束后残留的反作弊进程（`*.xem`、`xldr_*`、`xm.exe`、`treac.exe` 等），仅在主程序未运行时动作。
- **开服检测**（选单 [7] / `check`）：以官网公告的「更新预告维护时段」＋「完成维护公告」为准，端口探测作为前置条件（端口不通＝一定未开）。
- **账号管理与自动登录**（选单 [8] / `accounts`）：多组账号增删改；选定账号后自动等待登录画面、填入账号密码并登录。游戏刚打开时两栏必定空白：首次输入不清空，直接按第一版速度填入（按键与逐字不留间隔），输完截一张图确认两栏有字才按 Enter；若登录失败（或首次输入没确认到字）才进入「双清」标准流程（End/Home→Backspace/Delete 清空＋像素确认全空，较慢按键间隔，两栏确认有字才送 Enter）。

### 启动器配置与使用方法

**环境**：Windows 10 / 11 x64。可携包已内含 Python 运行时；从源码运行需 Python 3.11+ 与 numpy。

**首次使用**

1. 把可携包解压到任意**纯英文路径**（中文路径虽会自动处理 `lr/`，仍建议英文路径）。
2. 双击 `啟動.bat` 或 `Launch.bat` 打开选单。
3. 首次会要求指定游戏安装目录（内含 `talesrunner.exe`、`patch.xml`、`patch.st`），之后记在 `config.json`。
4. 选单按 `[1]` 即「跳過更新並啟動」。

**选单项目**：`[1]` 跳过更新并启动　`[2]` 查看状态　`[3]` 立即还原设置　`[4]` 变更游戏目录　`[5]` 使用说明　`[6]` 调整自动还原秒数　`[7]` 检测是否已开服　`[8]` 账号管理　`[0]` 离开

**命令行**

```
runtime\python.exe tr_launch.py menu
runtime\python.exe tr_launch.py skip [秒数]
runtime\python.exe tr_launch.py status | restore | check | accounts
runtime\python.exe tr_launch.py set-path <游戏目录>
```

**config.json**（与 `tr_launch.py` 同目录，UTF-8；首次运行自动产生，示例见 `launcher/config.example.json`）

| 键 | 说明 | 默认 |
|---|---|---|
| `game_dir` | 游戏安装目录 | 首次运行时选择 |
| `restore_delay` | 自动还原秒数（3–600） | `12` |
| `locale_hook` | 是否启用 LR Big5 解码钩子 | `true` |
| `game_server_ip` / `game_server_ips` | 开服检测指定 IP（不填则动态 DNS ＋ 内建候选 IP） | — |
| `game_server_ports` | 开服检测的端口 | `[9000, 9153]` |
| `accounts_path` | accounts.json 位置（一般不用改） | `%APPDATA%\TRSkipLauncher\accounts.json` |

**注意事项**

- 只改写 `patch.xml` 与 `patch.st` 并先备份到 `<游戏目录>\_launch_backup\`；中途异常可双击 `還原設定.bat` 手动还原。
- 账号密码以明文存于 `%APPDATA%\TRSkipLauncher\accounts.json`（独立于程序目录），请勿外传该文件。
- 使用本工具可能违反游戏官方条款，风险自负。

### 第三方元件：LR 解码仓库引用与归属

本仓库 `launcher/lr/` 随附第三方元件 **Locale Remulator**（简称 LR），用于上述 Big5 解码：

- **仓库地址**：https://github.com/InWILL/Locale_Remulator
- **作者 / 归属**：InWILL 及 Locale Remulator 项目的贡献者（著作权归原作者所有）
- **许可**：GNU Lesser General Public License v3.0（LGPL-3.0），完整条款见 `launcher/lr/LICENSE`
- **用途**：以 Detours 注入目标进程，把其 ANSI 代码页与地区设定模拟为 CP950／LCID 3076（香港繁体），使 Big5 编码的《跑 Online (HK)》在简体或其他非繁体 Windows 上正确显示文字。本工具只使用其「Run in HK (Admin)」profile（GUID `464cbe2a-d6ab-4217-8a23-86920ae19fac`）。
- **本仓库对其的改动**：仅把 `lr/LRConfig.xml` 内 HK profile 的 `HookIME`、`HookLCID` 由 `true` 改为 `false`；其余二进制文件原样附带，未修改、未重新编译（详见 `launcher/lr/README.md`）。
- **说明**：如果你的 LR 解码元件实际来自其他仓库／分支，请把上面的地址替换为实际来源（占位：`<LR_REPO_URL>`），并保留原作者归属说明。

另：`redeem/` 基于 Electron（MIT 许可）构建；启动器开服检测会读取官网公告页。

### 许可与致谢

- 本仓库内的两个工具为个人自用脚本，按现状（AS IS）提供、不附带任何担保；使用造成的一切后果（含账号风险）由使用者自负。
- 感谢 Locale Remulator 的作者 InWILL 开源分享。

<a id="zh-hant"></a>

## 繁體中文

### 專案介紹

本倉庫收錄兩個用於《跑 Online (HK)》（Tales Runner HK）的 Windows 桌面工具，以分支區分維護；本分支為序號兌換分支：

| 子專案 | 目錄 | 說明 |
|---|---|---|
| **TR 序號兌換** | `redeem/`（本分支 `2、RedeemPatch`） | 獨立視窗的序號兌換工具（Electron）：多帳號預存、自動填入帳號密碼與序號、Cloudflare 人機驗證由本人點擊後自動提交、支援批量兌換。 |
| **TRSkipLauncher** | `launcher/`（主線在預設分支 `SkipLaunche`，[前往主分支](https://github.com/LyaVe/TRSkipLauncher-Redeem/tree/SkipLaunche)） | 跳過官方啟動器漫長的更新檢查、直接進入遊戲的啟動器；含帳號管理與自動登入、開服檢測、Big5 解碼。 |

兩個工具均為綠色免安裝（可攜版），只在本機執行，不上傳任何資料。

### 分支與目錄結構

- 本分支 `2、RedeemPatch`（`redeem/`）：目錄結構與原本一致 —— `使用說明.txt`、`source/`（`main.js`、`preload.js`、`renderer.html`、`package.json`、`package-lock.json`、`icon.ico`、`_download_electron.js`）。
- 主分支 `SkipLaunche`（`launcher/`）：`tr_launch.py`（主程式）、`tr_autologin.py`（帳號管理與自動登入）、`啟動.bat` / `Launch.bat` / `Launch.ps1`、`設定遊戲目錄.bat` / `還原設定.bat`、`使用說明.txt`、`更新日志.txt`、`config.example.json`，以及 `lr/`（Locale Remulator 元件，Big5 解碼，LGPL-3.0）→ [前往主分支 SkipLaunche](https://github.com/LyaVe/TRSkipLauncher-Redeem/tree/SkipLaunche)。

> 說明：`launcher/runtime/`（可攜 Python 3.13 + NumPy，約 79 MB）、`redeem/source/node_modules/` 與編譯好的可攜包（`TRSkipLauncher.zip`、`TRRedeem.exe` 綠色目錄）未提交到倉庫。從原始碼執行 `launcher/` 需要 Python 3.11+ 與 `numpy`（`pip install --target runtime numpy` 可產生相同的 `runtime/` 目錄）；`redeem/source/` 執行 `npm install` 即可。

### 序號兌換（本分支 `redeem/`）功能與流程

- **獨立視窗**（Electron）：左側多帳號面板，右側嵌入官方兌換頁（`https://trevent.funtown.com.hk/serial/app/serial_code.php`）。
- **帳號管理**：輸入名稱＋帳號＋密碼 → 按「儲存」＝ 新增；同名即修改；下拉可切換、可刪除。
- **自動填入**：在官方頁內自動填入帳號、密碼與序號（支援多個序號，每行一個；欄位 `account` / `passward` / `code`；`passward` 為官網原文拼寫）。
- **驗證通過自動提交**：監控 Cloudflare Turnstile 的 `cf-turnstile-response`，驗證 token 出現後自動送出表單。
- **批量兌換**：支援一次輸入多個序號（每行一個，也可用逗號／頓號／分號分隔，空白與重複自動去掉）；**所有帳號都會依次兌換全部序號**（帳號 × 序號），逐項填表、讀回結果並按「帳號 / 序號」彙總；可隨時中止。只有 1 個序號時與舊版相同（該序號套用到所有帳號）。
- **資料位置**：帳號存 `%APPDATA%\tr-redeem\tr_accounts.json`，與程式目錄分開，更新／移動程式不會遺失。

**兌換流程**

1. 雙擊 `Launch.bat`（或 `TRRedeem.exe`）開啟程式。
2. 左側輸入名稱／帳號／密碼 → 按「儲存」建好帳號（可建多個）。
3. 右側載入官方兌換頁；在「序號清單」輸入一或多個序號（每行一個，也可用逗號等分隔；例如 `WAQ28R`），下方即時顯示「已輸入 N 個序號」。
4. 按「▶ 開始兌換全部帳號」。
5. 右側出現 Cloudflare 驗證 → **由你本人點「我不是機器人」**。
6. 驗證通過 → 程式自動提交表單 → 讀回結果 → 自動換下一個任務（同一帳號的下一個序號，換完再換下一個帳號）。
7. 完成後下方顯示每次兌換的結果彙總（帳號 / 序號 / 結果）；中途可按「■ 停止批次」。

**注意事項**

- Cloudflare Turnstile 必須真人點擊；程式不繞過、不破解人機驗證（無有效 token 的請求會被擋回，如 `result=22`）。
- 帳密明文存本機 JSON；勿在公用電腦使用，也不要上傳或分享該檔案。
- 大量／異常兌換可能違反官網條款，後果自負。
- 若官網頁面結構或欄位名變更，自動填入可能失效，需對照頁面更新 `2、RedeemPatch` 分支的 `redeem/source/main.js`。
- 源碼建置：`cd redeem/source && npm install && npm start`（開發執行）；打包可用 `electron-builder`，或照 `使用說明.txt` 用 `asar` 打成綠色版。

### 啟動器（launcher/）功能說明　→ [前往主分支 SkipLaunche](https://github.com/LyaVe/TRSkipLauncher-Redeem/tree/SkipLaunche)

- **跳過更新**：臨時把 `patch.xml`、`patch.st` 內的更新伺服器位址改為 `127.0.0.1`，讓官方啟動器走自帶的「更新程式失敗（要繼續進行遊戲嗎?）→ 是」分支；只改文字設定，不動任何 exe / dll，反作弊照常啟動。
- **自動確認**：自動按 Enter 確認啟動器的「更新程式失敗」彈窗，並排除主視窗（標題「跑Online」），不會浪費按鍵次數。
- **自動還原**：最慢 N 秒（預設 12 秒，可調 3–600）後還原那兩個設定檔；偵測到遊戲啟動或按任意鍵時提前還原。
- **免 302 快速跳過**：`127.0.0.1:80` 無人監聽（例如沒開 302）時，工具臨時在該埠起一個迷你假更新應答（回 `HTTP 404` + `Content-Length: 0`），約 1 秒即判失敗，不必等 Windows 約 18–20 秒的 TCP 連線逾時；若 302 正在監聽則直接沿用。
- **Big5 解碼**：系統「非 Unicode 程式語言」為簡體（CP936）時，以內附的 Locale Remulator（`lr/`）把被啟動的遊戲行程樹模擬成香港繁體（CP950／LCID 3076），遊戲內繁體文字正常顯示；系統 ACP 已是 950 或 `config.json` 設 `"locale_hook": false` 時自動略過。工具路徑含非 ASCII 字元時，會自動把 `lr/` 暫存到純英文目錄再注入。
- **反作弊殘留清理**：啟動前清理上次殘留的反作弊行程（`*.xem`、`xldr_*`、`xm.exe`、`treac.exe` 等），僅在主程式未執行時動作。
- **開服檢測**（選單 [7] / `check`）：以官網公告的「更新預告維護時段」＋「完成維護公告」為準，埠探測只作前置條件（埠不通＝一定未開）。
- **帳號管理與自動登入**（選單 [8] / `accounts`）：多組帳號增刪改；選定帳號後自動等登錄畫面、填入帳密並登入。遊戲剛打開時兩欄必為空白：首次輸入不清空，直接按第一版速度填入（按鍵與逐字不留間隔），輸完截一張圖確認兩欄有字才送 Enter；若登入失敗（或首次輸入未確認到字）才進入「雙清」流程（End/Home→Backspace/Delete 清空＋像素確認全空，較慢按鍵間隔，兩欄確認有字才送 Enter）。

### 啟動器設定與使用方法

**環境**：Windows 10 / 11 x64。可攜包已內含 Python 執行環境；從原始碼執行需 Python 3.11+ 與 `numpy`。

**首次使用**

1. 把可攜包解壓到任意**純英文路徑**（中文路徑雖會自動處理 `lr/`，仍建議英文路徑）。
2. 雙擊 `啟動.bat` 或 `Launch.bat` 開啟選單。
3. 首次會要求指定遊戲安裝目錄（內含 `talesrunner.exe`、`patch.xml`、`patch.st`），之後記在 `config.json`。
4. 選單按 `[1]` 即「跳過更新並啟動」。

**選單項目**：`[1]` 跳過更新並啟動　`[2]` 查看狀態　`[3]` 立即還原設定　`[4]` 變更遊戲目錄　`[5]` 使用說明　`[6]` 調整自動還原秒數　`[7]` 檢測是否已開服　`[8]` 帳號管理　`[0]` 離開

**命令列**

```
runtime\python.exe tr_launch.py menu
runtime\python.exe tr_launch.py skip [秒數]
runtime\python.exe tr_launch.py status | restore | check | accounts
runtime\python.exe tr_launch.py set-path <遊戲目錄>
```

**config.json**（與 `tr_launch.py` 同目錄，UTF-8；首次執行自動產生，範例見 `launcher/config.example.json`）

| 鍵 | 說明 | 預設 |
|---|---|---|
| `game_dir` | 遊戲安裝目錄 | 首次執行時選擇 |
| `restore_delay` | 自動還原秒數（3–600） | `12` |
| `locale_hook` | 是否啟用 LR Big5 解碼鉤子 | `true` |
| `game_server_ip` / `game_server_ips` | 開服檢測指定 IP（不填則動態 DNS ＋ 內建候選 IP） | — |
| `game_server_ports` | 開服檢測的埠 | `[9000, 9153]` |
| `accounts_path` | accounts.json 位置（一般不用改） | `%APPDATA%\TRSkipLauncher\accounts.json` |

**注意事項**

- 只改寫 `patch.xml` 與 `patch.st`，並先備份到 `<遊戲目錄>\_launch_backup\`；中途異常可雙擊 `還原設定.bat` 手動還原。
- 帳號密碼以明文存於 `%APPDATA%\TRSkipLauncher\accounts.json`（獨立於程式目錄），請勿外傳。
- 使用本工具可能違反遊戲官方條款，風險自負。

### 第三方元件：LR 解碼倉庫引用與歸屬

本倉庫 `launcher/lr/` 隨附第三方元件 **Locale Remulator**（簡稱 LR），用於上述 Big5 解碼：

- **倉庫網址**：https://github.com/InWILL/Locale_Remulator
- **作者／歸屬**：InWILL 及 Locale Remulator 專案貢獻者（著作權歸原作者所有）
- **授權**：GNU Lesser General Public License v3.0（LGPL-3.0），完整條款見 `launcher/lr/LICENSE`
- **用途**：以 Detours 注入目標行程，把其 ANSI 代碼頁與地區設定模擬為 CP950／LCID 3076（香港繁體），讓 Big5 編碼的《跑 Online (HK)》在簡體或其他非繁體 Windows 上正確顯示文字。本工具只使用其「Run in HK (Admin)」profile（GUID `464cbe2a-d6ab-4217-8a23-86920ae19fac`）。
- **本倉庫的改動**：僅把 `lr/LRConfig.xml` 內 HK profile 的 `HookIME`、`HookLCID` 由 `true` 改為 `false`；其餘二進位檔原樣隨附，未修改、未重新編譯（詳見 `launcher/lr/README.md`）。
- **備註**：若你的 LR 解碼元件實際來自其他倉庫／分支，請把上面的網址替換為實際來源（占位：`<LR_REPO_URL>`），並保留原作者歸屬。

另：`redeem/` 以 Electron（MIT 授權）建置；啟動器開服檢測會讀取官網公告頁。

### 許可與致謝

- 本倉庫內的兩個工具為個人自用腳本，按現狀（AS IS）提供、不附帶任何擔保；使用造成的一切後果（含帳號風險）由使用者自負。
- 感謝 Locale Remulator 的作者 InWILL 開源分享。

<a id="en"></a>

## English

### Overview

This repository holds two Windows desktop helpers for **Tales Runner (HK)**, maintained by branch; this branch is the serial redemption branch:

| Project | Folder | Description |
|---|---|---|
| **TR Serial Redeem** | `redeem/` (this branch `2、RedeemPatch`) | Standalone Electron window for redeeming serial codes: multi-account vault, auto-fills account/password/code, waits for the human to solve Cloudflare Turnstile then submits automatically, supports batch redemption. |
| **TRSkipLauncher** | `launcher/` (main line on the default branch `SkipLaunche`, [go to main branch](https://github.com/LyaVe/TRSkipLauncher-Redeem/tree/SkipLaunche)) | Portable launcher that skips the official launcher's slow update check and starts the game directly, plus account manager / auto-login, server-status check and Big5 decoding. |

Both are portable (no installation), run locally only and upload nothing.

### Repository layout

```
TRSkipLauncher-Redeem/  (branch 2、RedeemPatch)
├── README.md
├── redeem/                    serial-redeem Electron source + notes
│   ├── 使用說明.txt
│   └── source/                main.js / preload.js / renderer.html
│                              package.json / package-lock.json / icon.ico
│                              _download_electron.js
└── launcher/                  TRSkipLauncher snapshot (main line on branch SkipLaunche)
    ├── tr_launch.py            main program (menu / skip / restore / server check)
    ├── tr_autologin.py         account manager and auto-login module
    ├── 启动.bat / Launch.bat    entry points
    ├── 設定遊戲目錄.bat / 還原設定.bat / Launch.ps1
    ├── 使用說明.txt / 更新日志.txt
    ├── config.example.json     sample configuration
    └── lr/                     Locale Remulator binaries (Big5 decoding, LGPL-3.0)
```

> Note: `redeem/source/node_modules/`, `launcher/runtime/` (portable Python 3.13 + NumPy, ~79 MB) and the prebuilt portable packages (`TRSkipLauncher.zip`, the `TRRedeem.exe` portable folder) are not committed.
> Run `npm install` inside `redeem/source/` to develop; running `launcher/` from source needs Python 3.11+ with `numpy`.

### Serial redemption (redeem/) — features

- **Standalone window** (Electron): account panel on the left, embedded official redemption page on the right (`https://trevent.funtown.com.hk/serial/app/serial_code.php`).
- **Account vault**: enter name + account + password → "儲存" adds a new account (same name overwrites); dropdown to select, delete as needed.
- **Auto-fill**: injects account, password and the serial code into the page (multiple codes supported, one per line; fields `account` / `passward` / `code`; `passward` is the official site's own spelling).
- **Auto-submit after verification**: watches Cloudflare Turnstile's `cf-turnstile-response`; once the human solves it and the token appears, the form is submitted automatically.
- **Batch**: accepts one or more serial codes (one per line, or separated by commas/semicolons; blanks and duplicates are removed) and **every stored account redeems every code in turn** (account x code), reading each result back and summarizing by account / code; can be stopped at any time. With a single code the behaviour is identical to the previous version.
- **Data location**: accounts live in `%APPDATA%\tr-redeem\tr_accounts.json`, separate from the app folder.

### Serial redemption flow & notes

**Flow**

1. Launch with `Launch.bat` (or `TRRedeem.exe`).
2. Create one or more accounts in the left panel ("儲存").
3. Enter one or more serial codes under "序號清單" (one per line, or comma-separated); the counter below shows how many codes were recognized.
4. Click "▶ 開始兌換全部帳號".
5. When Cloudflare Turnstile appears on the right, **click "I'm not a robot" yourself**.
6. The app then submits automatically, reads the result and moves to the next task (next code for the same account, then the next account).
7. Review the summary of every redemption (account / code / result) at the bottom; "■ 停止批次" stops midway.

**Notes**

- Cloudflare Turnstile must be solved by a human; the tool neither bypasses nor automates the captcha (requests without a valid token are rejected, e.g. `result=22`).
- Credentials are stored in plain-text JSON locally — do not use on shared PCs and never upload or share that file.
- Heavy/abnormal redemption may violate the official terms; use at your own risk.
- If the site changes its page structure or field names, auto-fill may break — update `redeem/source/main.js` on the `2、RedeemPatch` branch accordingly.
- Building from source: `cd redeem/source && npm install && npm start` (dev run); package with `electron-builder`, or pack it into a portable folder with `asar` as described in `使用說明.txt`.

### Features — TRSkipLauncher　→ [View on main branch SkipLaunche](https://github.com/LyaVe/TRSkipLauncher-Redeem/tree/SkipLaunche)

- **Skip update**: temporarily rewrites the update host in `patch.xml` / `patch.st` to `127.0.0.1`, so the official launcher falls into its built-in "update failed → continue to play? → Yes" branch. Only text configs are touched; no exe/dll is modified and anti-cheat starts normally.
- **Auto-confirm**: presses Enter on the launcher's "update failed" dialogs; the main window is excluded so presses are not wasted.
- **Auto-restore**: restores the two config files after at most N seconds (default 12 s, adjustable 3–600), or earlier once the game starts / any key is pressed.
- **Fast skip without 302**: when nothing is listening on `127.0.0.1:80` (e.g. the 302 helper is not running), the tool temporarily spins up a tiny fake update responder there (any request gets `HTTP 404` + `Content-Length: 0`), so the launcher fails in about 1 second instead of waiting for the ~18–20 s Windows TCP connect timeout. If something (e.g. 302) is already listening, it is reused as-is.
- **Big5 decoding**: on Simplified-Chinese (CP936) Windows, the bundled Locale Remulator (`lr/`) emulates a Hong Kong Traditional Chinese (CP950 / LCID 3076) code page for the launched game process tree, so Big5 text renders correctly. Automatically skipped when the system ACP is already 950 or `"locale_hook": false`. If the tool path contains non-ASCII characters, `lr/` is copied to an ASCII-only temp folder first (works around LR's ANSI-path mojibake).
- **Anti-cheat residue cleanup**: cleans leftover XignCode processes (`*.xem`, `xldr_*`, `xm.exe`, `treac.exe`, ...) from the previous session before launching, only while the game itself is not running.
- **Server-open check** (menu [7] / `check`): decides whether the game server is open based on the official maintenance-window & "maintenance completed" notices, with TCP probing as a precondition (port closed ⇒ definitely not open).
- **Account manager & auto-login** (menu [8] / `accounts`): stores multiple accounts, waits for the login screen, fills credentials and logs in. When the game has just opened both fields are guaranteed empty: the first attempt skips clearing and types at the original (v1.3) speed — no hold/gap on keys, no per-char delay — then takes one screenshot to confirm both fields have text before pressing Enter. If login fails (or the fast attempt could not confirm both fields), it switches to the standard double-clear flow: click each field, clear with End/Home→Backspace/Delete and verify by pixels that it is empty, type again with slower key gaps, and press Enter only after both fields are confirmed non-empty.

### Configuration & usage — TRSkipLauncher

**Requirements**: Windows 10 / 11 x64. The portable package bundles Python; running from source needs Python 3.11+ with numpy.

**Getting started**

1. Extract the portable package to an **ASCII-only path** (non-ASCII paths are handled for `lr/` automatically, but ASCII is still recommended).
2. Run `啟動.bat` or `Launch.bat` to open the menu.
3. On first use you will be asked for the game folder (must contain `talesrunner.exe`, `patch.xml`, `patch.st`); it is stored in `config.json`.
4. Choose menu `[1]` to skip updates and start.

**Menu**: `[1]` skip & start　`[2]` status　`[3]` restore now　`[4]` change game folder　`[5]` help　`[6]` restore delay　`[7]` server check　`[8]` accounts　`[0]` exit

**Command line**

```
runtime\python.exe tr_launch.py menu
runtime\python.exe tr_launch.py skip [seconds]
runtime\python.exe tr_launch.py status | restore | check | accounts
runtime\python.exe tr_launch.py set-path <game dir>
```

**config.json** (next to `tr_launch.py`, UTF-8; created on first run; see `launcher/config.example.json`)

| Key | Meaning | Default |
|---|---|---|
| `game_dir` | Game installation folder | chosen on first run |
| `restore_delay` | Seconds before auto-restore (3–600) | `12` |
| `locale_hook` | Enable the LR Big5 decoding hook | `true` |
| `game_server_ip` / `game_server_ips` | Explicit IP(s) for the server check (otherwise DNS + built-in candidates) | — |
| `game_server_ports` | Ports for the server check | `[9000, 9153]` |
| `accounts_path` | Location of accounts.json (usually leave alone) | `%APPDATA%\TRSkipLauncher\accounts.json` |

**Caveats**

- Only `patch.xml` and `patch.st` are rewritten (backed up to `<game_dir>\_launch_backup\` first); if interrupted, run `還原設定.bat` to restore manually.
- Credentials are stored in plain text in `%APPDATA%\TRSkipLauncher\accounts.json` (separate from the app folder) — keep that file private.
- Using this tool may violate the game's terms of service; use at your own risk.

### Third-party notice — Locale Remulator (LR) reference & attribution

`launcher/lr/` bundles the third-party **Locale Remulator** (LR) project for the Big5 decoding described above:

- **Repository URL**: https://github.com/InWILL/Locale_Remulator
- **Author / ownership**: InWILL and the Locale Remulator contributors (copyright belongs to the original authors)
- **License**: GNU Lesser General Public License v3.0 (LGPL-3.0); full text in `launcher/lr/LICENSE`
- **Purpose**: uses Detours to inject into the target process and emulate its ANSI code page and locale as CP950 / LCID 3076 (Hong Kong Traditional Chinese), so Big5-encoded *Tales Runner (HK)* text renders correctly on Simplified Chinese Windows. Only its "Run in HK (Admin)" profile is used (GUID `464cbe2a-d6ab-4217-8a23-86920ae19fac`).
- **Our changes**: only `HookIME` and `HookLCID` in the HK profile of `lr/LRConfig.xml` are set to `false`; all binaries are redistributed unmodified and not recompiled (see `launcher/lr/README.md`).
- **Note**: if your LR binaries actually come from another repository/fork, replace the URL above with the real source (placeholder: `<LR_REPO_URL>`) and keep the original attribution.

Also: `redeem/` is built on Electron (MIT). The launcher's server check fetches the official notice pages.

### License & acknowledgements

- The two tools in this repository are personal-use scripts provided **as is**, without warranty of any kind; you are responsible for your own use (including account risks).
- Many thanks to InWILL for open-sourcing Locale Remulator.
