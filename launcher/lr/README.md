# Locale Remulator（lr/ 內附元件）

本資料夾是第三方元件 **Locale Remulator** 的發行版檔案，**原樣內附、未作任何修改**。

- 專案名稱：Locale Remulator
- 作者 / 維護者：InWILL（及該專案的貢獻者）
- 上游倉庫：https://github.com/InWILL/Locale_Remulator
- 授權：GNU Lesser General Public License v3.0（LGPL-3.0，全文見同目錄 `LICENSE`）
- 版本對應：Locale Remulator 發行壓縮包之 `Locale_Remulator/` 目錄（LRProc / LRHookx64 / LRHookx32 等）

## 本專案用它做什麼

把被啟動行程（及其子行程）的 ANSI 代碼頁與地區設定模擬成 **CP950 / LCID 3076（香港繁體）**，
讓以 Big5（繁體中文）編碼的《跑 Online (HK)》在簡體或其他非繁體 Windows 上能正確顯示文字。
本工具只使用其內建的「Run in HK (Admin)」profile（GUID `464cbe2a-d6ab-4217-8a23-86920ae19fac`，
CodePage 950 / LCID 3076），以 `lr\LRProc.exe <GUID> <target.exe>` 啟動，
由 Detours 把 `LRHookx64.dll` / `LRHookx32.dll` 注入行程樹。

## 本工具做過的唯一設定調整

`LRConfig.xml` 內 HK profile 的 `<HookIME>true</HookIME>` 與 `<HookLCID>true</HookLCID>`
改為 `false`（避免與遊戲的輸入法／地區設定處理衝突）；其餘內容與上游相同。

## 其它檔案說明

`LRSubMenus.dll`、`SharpShell.dll`、`System.Drawing.Common.dll` 是上游用來註冊右鍵選單的附屬檔案；
本工具不使用右鍵選單，只是依上游「檔案放同目錄」的部署慣例一起附帶。

## 注意

- 本工具不執行 `LRInstaller.exe`，也不寫系統層的右鍵選單或語言設定。
- 若你的「LR 解碼元件」實際來自其他倉庫或 fork，請把上面的連結替換成該倉庫位址
  （佔位：`<LR_REPO_URL>`），並保留原始作者的歸屬說明。
