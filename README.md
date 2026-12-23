# TRSkipLauncher-Redeem · 3、AnubisRaid

**阿努比斯伤害计算器 —— 单文件离线伤害计算 / 词条取舍 / AI 推演工具**
*Anubis Damage Calculator — a single-file offline damage calculator, stat-tradeoff comparator and allocation assistant*

[简体中文](#zh) ｜ [繁體中文](#zh-hant) ｜ [English](#en)

**分支 Branches**：[SkipLaunche](https://github.com/LyaVe/TRSkipLauncher-Redeem/tree/SkipLaunche) ｜ [2、RedeemPatch](https://github.com/LyaVe/TRSkipLauncher-Redeem/tree/2%E3%80%81RedeemPatch) ｜ [3、AnubisRaid](https://github.com/LyaVe/TRSkipLauncher-Redeem/tree/3%E3%80%81AnubisRaid)

<a id="zh"></a>

## 简体中文

### 项目介绍

本分支只收录一个工具：[阿努比斯伤害计算器.html](%E9%98%BF%E5%8A%AA%E6%AF%94%E6%96%AF%E4%BC%A4%E5%AE%B3%E8%AE%A1%E7%AE%97%E5%99%A8.html)，依据《阿努比斯伤害迷你计算器（修改版）.xlsx》的公式与参考表复现。

- **单文件、离线可用**：HTML + CSS + JS 全部内联，34 张图标以 base64 内嵌，简繁转换用离线词库；双击用浏览器打开即可，不联网、不装依赖、不加载任何外部资源。
- **本机存储**：配置与词条对比保存在浏览器 `localStorage`，只留在当前浏览器，不上传任何数据。
- **可发给客户直接使用**：对方拿到单个 `.html` 文件双击即可运行。

### 目录结构

```
3、AnubisRaid/
├── README.md
└── 阿努比斯伤害计算器.html     单文件应用（内联样式、脚本与图标）
```

### 功能说明

- **面板属性**：颜色阶段 / 等级阶段（带图标）、等级、力量加成、基础力量、攻击力加成（固定值）、暴击伤害加成（%）、愤怒伤害加成（%）、1.5 倍暴击伤害套用概率（%）。等级与鞋子双向联动：`等级 = 等级阶段 × 7 − (7 − 颜色序号)`，默认 77 对应「紫色 · 月神翼靴」。
- **能力设定与团技**：能力设定 SP ≤ 31（攻击力、1.5 倍概率、怒伤、爆伤；超出会提示），团技四项可独立设等级；「团技全满」时等级锁定为 Lv.4 并同步更新图标。可勾选「数值包含能力设定 / 团技」：勾选表示面板数值已含该项、不再叠加；未勾选时其加成实时并入面板。
- **模拟伤害**：普通伤害、爆伤、1.5 爆伤、1.5 爆伤期望（单次）、愤怒暴击、1.5 愤怒爆伤、1.5 愤怒爆伤期望（单次）；所有整数伤害舍去小数（如 927.70 → 927）。
- **配置存储与伤害差异对比**：可保存 / 读取 / 删除本机配置；「显示词条取舍」默认收起，展开后可做三组两两对比（攻击 vs 怒伤、攻击 vs 爆伤、爆伤 vs 怒伤），按公式判定哪侧更优并用红 / 绿与箭头标注。
- **AI 推演**：按目标伤害方向（普通 / 爆伤 / 1.5 爆伤 / 愤怒暴击 / 1.5 愤怒爆伤及其期望）枚举能力设定与团技的分配；自动把当前面板还原为「纯装备面板」（扣除已包含的能力 / 团技加成），能力设定受 SP ≤ 31 约束，团技按全满 Lv.4 推演，可一键应用分配结果。
- **语言切换**：简体中文 / 繁體中文。转换在纯 Unicode 层完成（离线短语词典 + 单字映射），不调用 `Intl`、locale 或代码页，非 Unicode 环境也能正确显示繁体。

### 计算口径

- 普通伤害 = `INT(等级 × 1.5 + 53 + (力量加成 + 基础力量 − 1) × 3 + 有效攻击力加成)`
- 爆伤 = `INT(普通伤害 × (2 + 有效暴伤%))`；愤怒暴击 = `INT(爆伤 × (1.2 + 有效怒伤%))`
- 1.5 系列 = 对应伤害 × 1.5；期望（单次）= 基础伤害 × `(1 + 0.5 × 1.5 倍套用概率%)`，概率为 0 时不增加（已去除「非 0 即默认 +50%」规则）。
- 词条对比：攻击 vs 词条 → `攻击差 × 最终系数` 对 `普通伤害 N × 差值%`；爆伤 vs 怒伤 → `爆伤差 × 最终怒伤系数` 对 `怒伤差 × 最终爆伤系数`（N 约掉）。差值填 1 表示 1%，留空按 0 处理。
- 能力设定：攻击 15/30/45/60/75，1.5 概率 2.5/5/7.5/10/12.5%，怒伤 4/8/12/16/20%，爆伤 1/2/3/4/5%。团技：攻击 10/20/30/40，怒伤 2/4/6/8%，爆伤 1.5/3/4.5/6%，1.5 概率 1/2/3/4%。
- 等级 = 鞋子阶段 × 7 − (7 − 颜色序号)：红 1 / 橙 2 / 黄 3 / 绿 4 / 蓝 5 / 深蓝 6 / 紫 7；18 个等级阶段 × 7 个颜色 = 126 种组合，缺失图标以同形态图标按目标颜色重着色生成、尺寸统一。

### 使用方法

1. 下载 [阿努比斯伤害计算器.html](%E9%98%BF%E5%8A%AA%E6%AF%94%E6%96%AF%E4%BC%A4%E5%AE%B3%E8%AE%A1%E7%AE%97%E5%99%A8.html)，放到任意目录（路径含中文也可以）。
2. 双击用浏览器打开；页面顶部可切换简繁。
3. 在「面板属性」选颜色 / 等级阶段或直接填等级与各项数值；再到「能力设定与团技」按实际情况设等级并勾选是否已包含在面板中。
4. 查看「模拟伤害」；需要比较装备时用「配置存储与伤害差异对比」中的「显示词条取舍」展开三组对比；想让工具自动分配点数则到「AI 推演」选目标后开始推演。

### 注意事项

- 计算结果仅供配装参考，数值口径以原 Excel 为准；游戏实际伤害受其他机制影响。
- 力量加成请自行计算（游戏内显示可能不准）；溢出的力量（>15）仍正常加攻击力。
- 配置存在浏览器 `localStorage`，清理浏览器数据会丢失；换浏览器 / 设备需重新填写。
- 本工具为个人自用脚本，按现状（AS IS）提供，不附带任何担保，使用后果自负。

### 许可与致谢

- 计算口径与参考表来自《阿努比斯伤害迷你计算器（修改版）.xlsx》。
- 图标取自使用者提供的游戏截图 / 图标资源，仅用于本地计算工具展示。

<a id="zh-hant"></a>

## 繁體中文

### 專案介紹

本分支只收錄一個工具：[阿努比斯傷害計算器.html](%E9%98%BF%E5%8A%AA%E6%AF%94%E6%96%AF%E4%BC%A4%E5%AE%B3%E8%AE%A1%E7%AE%97%E5%99%A8.html)，依據《阿努比斯傷害迷你計算器（修改版）.xlsx》的公式與參考表重現。

- **單檔、離線可用**：HTML + CSS + JS 全部內聯，34 張圖示以 base64 內嵌，簡繁轉換使用離線詞庫；雙擊以瀏覽器開啟即可，不連網、不裝依賴、不載入任何外部資源。
- **本機儲存**：設定與詞條對比儲存在瀏覽器 `localStorage`，只留在當前瀏覽器，不上傳任何資料。
- **可直接交付客戶**：對方取得單一 `.html` 檔後雙擊即可執行。

### 目錄結構

```
3、AnubisRaid/
├── README.md
└── 阿努比斯傷害計算器.html     單檔應用程式（內聯樣式、腳本與圖示）
```

### 功能說明

- **面板屬性**：顏色階段 / 等級階段（附圖示）、等級、力量加成、基礎力量、攻擊力加成（固定值）、暴擊傷害加成（%）、憤怒傷害加成（%）、1.5 倍暴擊傷害套用機率（%）。等級與鞋子雙向連動：`等級 = 等級階段 × 7 − (7 − 顏色序號)`，預設 77 對應「紫色 · 月神翼靴」。
- **能力設定與團技**：能力設定 SP ≤ 31（攻擊力、1.5 倍機率、怒傷、爆傷；超出會提示），團技四項可獨立設等級；勾選「團技全滿」時等級鎖定為 Lv.4 並同步更新圖示。可勾選「數值包含能力設定 / 團技」：勾選表示面板數值已含該項、不再疊加；未勾選時其加成即時併入面板。
- **模擬傷害**：普通傷害、爆傷、1.5 爆傷、1.5 爆傷期望（單次）、憤怒暴擊、1.5 憤怒爆傷、1.5 憤怒爆傷期望（單次）；所有整數傷害無條件捨去小數（如 927.70 → 927）。
- **設定儲存與傷害差異對比**：可儲存 / 讀取 / 刪除本機設定；「顯示詞條取捨」預設收合，展開後可做三組兩兩對比（攻擊 vs 怒傷、攻擊 vs 爆傷、爆傷 vs 怒傷），依公式判定哪側較優並以紅 / 綠與箭頭標註。
- **AI 推演**：依目標傷害方向（普通 / 爆傷 / 1.5 爆傷 / 憤怒暴擊 / 1.5 憤怒爆傷及其期望）列舉能力設定與團技的分配；自動把當前面板還原為「純裝備面板」（扣除已包含的的能力 / 團技加成），能力設定受 SP ≤ 31 約束，團技以全滿 Lv.4 推演，可一鍵套用分配結果。
- **語言切換**：簡體中文 / 繁體中文。轉換在純 Unicode 層完成（離線片語詞典 + 單字映射），不呼叫 `Intl`、locale 或字碼頁，非 Unicode 環境也能正確顯示繁體。

### 計算口徑

- 普通傷害 = `INT(等級 × 1.5 + 53 + (力量加成 + 基礎力量 − 1) × 3 + 有效攻擊力加成)`
- 爆傷 = `INT(普通傷害 × (2 + 有效暴傷%))`；憤怒暴擊 = `INT(爆傷 × (1.2 + 有效怒傷%))`
- 1.5 系列 = 對應傷害 × 1.5；期望（單次）= 基礎傷害 × `(1 + 0.5 × 1.5 倍套用機率%)`，機率為 0 時不增加（已移除「非 0 即預設 +50%」規則）。
- 詞條對比：攻擊 vs 詞條 → `攻擊差 × 最終係數` 對 `普通傷害 N × 差值%`；爆傷 vs 怒傷 → `爆傷差 × 最終怒傷係數` 對 `怒傷差 × 最終爆傷係數`（N 約掉）。差值填 1 表示 1%，留空以 0 處理。
- 能力設定：攻擊 15/30/45/60/75，1.5 機率 2.5/5/7.5/10/12.5%，怒傷 4/8/12/16/20%，爆傷 1/2/3/4/5%。團技：攻擊 10/20/30/40，怒傷 2/4/6/8%，爆傷 1.5/3/4.5/6%，1.5 機率 1/2/3/4%。
- 等級 = 鞋子階段 × 7 − (7 − 顏色序號)：紅 1 / 橙 2 / 黃 3 / 綠 4 / 藍 5 / 深藍 6 / 紫 7；18 個等級階段 × 7 個顏色 = 126 種組合，缺失圖示以同形態圖示依目標顏色重新著色生成、尺寸統一。

### 使用方法

1. 下載 [阿努比斯傷害計算器.html](%E9%98%BF%E5%8A%AA%E6%AF%94%E6%96%AF%E4%BC%A4%E5%AE%B3%E8%AE%A1%E7%AE%97%E5%99%A8.html)，放到任意目錄（路徑含中文亦可）。
2. 雙擊以瀏覽器開啟；頁面頂端可切換簡繁。
3. 在「面板屬性」選顏色 / 等級階段，或直接填等級與各項數值；再到「能力設定與團技」依實際情況設等級並勾選是否已包含於面板中。
4. 查看「模擬傷害」；需要比較裝備時展開「設定儲存與傷害差異對比」中的「顯示詞條取捨」進行三組對比；想讓工具自動分配點數則到「AI 推演」選目標後開始推演。

### 注意事項

- 計算結果僅供配裝參考，數值口徑以原 Excel 為準；遊戲實際傷害受其他機制影響。
- 力量加成請自行計算（遊戲內顯示可能不準）；溢出的力量（>15）仍正常增加攻擊力。
- 設定存於瀏覽器 `localStorage`，清除瀏覽器資料即會遺失；換瀏覽器 / 裝置需重新填寫。
- 本工具為個人自用腳本，按現狀（AS IS）提供，不附帶任何擔保，使用後果自負。

### 許可與致謝

- 計算口徑與參考表來自《阿努比斯傷害迷你計算器（修改版）.xlsx》。
- 圖示取自使用者提供的遊戲截圖 / 圖示資源，僅用於本機計算工具展示。

<a id="en"></a>

## English

### Overview

This branch contains a single tool: [阿努比斯伤害计算器.html](%E9%98%BF%E5%8A%AA%E6%AF%94%E6%96%AF%E4%BC%A4%E5%AE%B3%E8%AE%A1%E7%AE%97%E5%99%A8.html) (Anubis Damage Calculator), reproducing the formulas and reference tables from *Anubis Damage Mini Calculator (modified).xlsx*.

- **Single file, fully offline**: HTML, CSS and JS are all inlined, 34 icons are embedded as base64, and the Simplified↔Traditional conversion uses an offline dictionary. Double-click to open in a browser — no network, no dependencies, no external resources.
- **Local storage**: configurations and stat comparisons are saved in the browser's `localStorage` and never uploaded.
- **Ready to hand out**: send the single `.html` file to someone and it works on their machine.

### Repository layout

```
3、AnubisRaid/
├── README.md
└── 阿努比斯伤害计算器.html     single-file app (inlined styles, scripts and icons)
```

### Features

- **Panel stats**: colour tier / level tier (with icons), level, STR bonus, base STR, flat ATK bonus, critical damage %, rage damage %, and 1.5× crit-damage application probability %. Level and boots are linked both ways: `level = tier × 7 − (7 − colour index)`; the default 77 corresponds to "Purple · Moonlight Wing Boots".
- **Ability build & group skills**: ability build capped at SP 31 (ATK, 1.5× probability, rage damage, crit damage) with an over-budget warning; four group-skill slots with independent levels. Checking "group skills maxed" locks levels at Lv.4 and refreshes the icons. The "panel already includes ability / group skills" checkboxes control whether those bonuses are added on top (unchecked) or treated as already included (checked).
- **Simulated damage**: normal hit, crit, 1.5× crit, expected 1.5× crit, rage crit, 1.5× rage crit, expected 1.5× rage crit. Integer damage truncates decimals (e.g. 927.70 → 927).
- **Saved configs & trade-off comparison**: save / load / delete local configs. The "stat trade-off" block is collapsed by default; when expanded it runs three pairwise comparisons (ATK vs rage, ATK vs crit, crit vs rage) and marks the winning side with red / green and arrows.
- **AI allocation**: enumerates ability and group-skill point allocations for a chosen damage goal (normal / crit / 1.5× crit / rage crit / 1.5× rage crit, with expected-damage variants). It first reduces the current panel to "gear-only" stats by removing already-included ability / group bonuses, respects the SP ≤ 31 cap, assumes maxed group skills (Lv.4), and can apply the chosen allocation in one click.
- **Language switch**: Simplified Chinese / Traditional Chinese. Conversion runs purely on Unicode (offline phrase dictionary + character map) with no `Intl`, locale or code-page dependency, so Traditional Chinese renders correctly even in non-Unicode environments.

### Calculation rules

- Normal damage = `INT(level × 1.5 + 53 + (STR bonus + base STR − 1) × 3 + effective flat ATK)`
- Crit damage = `INT(normal × (2 + effective crit%))`; rage crit = `INT(crit × (1.2 + effective rage%))`
- The 1.5× variants multiply the corresponding damage by 1.5; expected (single hit) = base damage × `(1 + 0.5 × 1.5× probability%)`, with no increase at 0% (the old "non-zero ⇒ automatic +50%" rule was removed).
- Trade-offs: ATK vs a stat → `ATK difference × final multiplier` against `normal damage N × difference%`; crit vs rage → `crit difference × final rage multiplier` against `rage difference × final crit multiplier` (N cancels out). A difference of 1 means 1%; blank means 0.
- Ability build values: ATK 15/30/45/60/75, 1.5× probability 2.5/5/7.5/10/12.5%, rage 4/8/12/16/20%, crit 1/2/3/4/5%. Group skills: ATK 10/20/30/40, rage 2/4/6/8%, crit 1.5/3/4.5/6%, 1.5× probability 1/2/3/4%.
- Level = boots tier × 7 − (7 − colour index): red 1 / orange 2 / yellow 3 / green 4 / blue 5 / deep blue 6 / purple 7. With 18 level tiers × 7 colours = 126 combinations, missing icons are generated by recolouring an icon of the same shape to the target colour at a uniform size.

### Usage

1. Download [阿努比斯伤害计算器.html](%E9%98%BF%E5%8A%AA%E6%AF%94%E6%96%AF%E4%BC%A4%E5%AE%B3%E8%AE%A1%E7%AE%97%E5%99%A8.html) and place it anywhere (a path with non-ASCII characters is fine).
2. Double-click to open in a browser; use the switch at the top to change language.
3. Set the panel under "Panel stats" (colour / level tier, or type the level and values directly), then set ability / group-skill levels and tick whether they are already included in the panel.
4. Read "Simulated damage". To compare gear, expand "stat trade-off" under "Saved configs & damage comparison"; for automatic point allocation, pick a goal in "AI allocation" and run it.

### Caveats

- Results are a gear-planning reference only; the numerical rules follow the original Excel, while in-game damage depends on additional mechanics.
- Calculate the STR bonus yourself (the in-game display may be inaccurate); STR above 15 still contributes ATK normally.
- Configs live in browser `localStorage` — clearing browser data removes them, and a different browser / device starts empty.
- This is a personal-use script provided **as is**, without warranty of any kind; you are responsible for your own use.

### License & acknowledgements

- Calculation rules and reference tables come from *Anubis Damage Mini Calculator (modified).xlsx*.
- Icons come from game screenshots / icon assets supplied by the user and are used only for local display in this calculator.
