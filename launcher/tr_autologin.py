# -*- coding: utf-8 -*-
# @//author/ 落羽<vae.ave7@gmail.com>
"""
跑 Online (HK) — 遊戲登錄介面自動登入模組

設計：
  · 帳號密碼存 %APPDATA%\\TRSkipLauncher\\accounts.json（UTF-8），多組，
    名稱不存在＝新增、存在＝修改。刻意不放程式目錄，避免整個資料夾被
    複製或打包時把明文帳密一起帶出去；位置可在選單 [p] 變更。
  · 只做「模擬鍵盤/滑鼠」操作，不改任何遊戲檔案、不讀記憶體、不碰反作弊。
  · 登錄框定位：按 trgame.exe 的 PID 找其可見視窗（排除 1x1 隱藏視窗），
    只截取該視窗做影像辨識，避開全屏其他色彩干擾，且與螢幕解析度無關。
  · 全部判定用 NumPy 在該視窗內做颜色/模板比對，單次約 0.05 秒。
"""
import os
import sys
import json
import time
import ctypes
import shutil
import subprocess
from ctypes import wintypes

APP_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(APP_DIR, "config.json")

# 帳號資料夾名稱（放在 %APPDATA% 下，與程式目錄分開，避免洩漏或被一起打包）
DATA_DIR_NAME = "TRSkipLauncher"


# ---------------------------------------------------------------
# 帳號檔位置（可在帳號選單 [p] 變更，記錄在 config.json）
# ---------------------------------------------------------------
def _read_config():
    try:
        if os.path.isfile(CONFIG_PATH):
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                return d
    except Exception:
        pass
    return {}


def _write_config(data):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def data_dir():
    """使用者資料目錄：%APPDATA%\\TRSkipLauncher（與程式目錄分開）。"""
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, DATA_DIR_NAME)


def default_accounts_path():
    """預設帳號檔：%APPDATA%\\TRSkipLauncher\\accounts.json。

    刻意不放程式目錄：帳號密碼是明文，放在程式資料夾容易在整個資料夾
    被複製、打包、分享時一起外流。
    """
    return os.path.join(data_dir(), "accounts.json")


def legacy_accounts_path():
    """舊版位置：程式目錄下的 accounts.json（僅用於自動搬移）。"""
    return os.path.join(APP_DIR, "accounts.json")


def _migrate_legacy_accounts():
    """把舊版放在程式目錄的 accounts.json 搬到 APPDATA。回傳是否搬移。

    規則：舊檔有帳號才搬；新位置不存在或只有空陣列時才覆蓋，
    新位置已有帳號則不動（避免蓋掉使用者後來新增的資料）。
    """
    new = default_accounts_path()
    old = legacy_accounts_path()
    if not os.path.isfile(old):
        return False
    try:
        with open(old, "r", encoding="utf-8") as f:
            legacy = json.load(f)
    except Exception:
        return False
    if not isinstance(legacy, list) or not legacy:
        return False
    if os.path.isfile(new):
        try:
            with open(new, "r", encoding="utf-8") as f:
                cur = json.load(f)
        except Exception:
            cur = []
        if isinstance(cur, list) and cur:
            return False
    try:
        d = os.path.dirname(new)
        if d and not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        try:
            shutil.move(old, new)
        except Exception:
            shutil.copy2(old, new)
            os.remove(old)
        return True
    except Exception:
        return False


def get_accounts_path():
    """目前使用的帳號檔路徑。

    優先順序：config.json 指定的路徑 > APPDATA 預設位置（必要時自動搬移舊檔）。
    """
    p = _read_config().get("accounts_path", "")
    if isinstance(p, str) and p.strip():
        return os.path.abspath(p)
    new = default_accounts_path()
    if os.path.isfile(new):
        return new
    if _migrate_legacy_accounts():
        return new
    return new


def set_accounts_path(path):
    """設定帳號檔位置；path 為空字串＝恢復預設。回傳實際路徑。

    若給的是資料夾，自動補上 accounts.json。
    """
    global ACCOUNTS_PATH
    data = _read_config()
    if path:
        p = os.path.abspath(path)
        if os.path.isdir(p):
            p = os.path.join(p, "accounts.json")
        data["accounts_path"] = p
    else:
        data.pop("accounts_path", None)
        p = default_accounts_path()
    _write_config(data)
    ACCOUNTS_PATH = p
    return p


ACCOUNTS_PATH = get_accounts_path()

# ---- Windows API ----
u = ctypes.windll.user32
g = ctypes.windll.gdi32
k = ctypes.windll.kernel32

# ---- 常數 ----
GAME_EXE = "trgame.exe"
LOGIN_CHECK_SEC = 5       # Enter 後判定是否登入成功的等待秒數
RECHECK_SEC = 2           # 帳密均非空的再次確認等待
MAX_RETRY = 6             # 最大重試次數（避免無限循環）
POPUP_ERR_COLOR = (48, 120, 216)    # 圖3 密碼錯誤彈窗（亮藍底）
POPUP_FATAL_COLOR = (72, 120, 192)  # 圖6 多次失敗彈窗（暗藍灰底）
FOCUS_BLOCK_COLOR = (144, 129, 117) # 圖2 帳號框右側白塊 0x908175
COLOR_TOL = 24

_np = None
def np():
    global _np
    if _np is None:
        import numpy as _n
        _np = _n
    return _np


# ---------------------------------------------------------------
# 帳號儲存（名稱不存在＝新增，存在＝修改）
# ---------------------------------------------------------------
def load_accounts():
    try:
        if os.path.isfile(ACCOUNTS_PATH):
            with open(ACCOUNTS_PATH, "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, list):
                return d
    except Exception:
        pass
    return []


def save_accounts(items):
    try:
        d = os.path.dirname(ACCOUNTS_PATH)
        if d and not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        with open(ACCOUNTS_PATH, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        out("  [錯誤] 帳號檔寫入失敗：%s" % e)
        return False


def upsert_account(name, acc, pwd):
    """名稱存在＝修改，不存在＝新增。回傳 (項目, 是否新增)。"""
    items = load_accounts()
    for it in items:
        if it.get("name") == name:
            it["acc"] = acc
            it["pwd"] = pwd
            save_accounts(items)
            return it, False
    it = {"name": name, "acc": acc, "pwd": pwd}
    items.append(it)
    save_accounts(items)
    return it, True


def delete_account(name):
    items = [x for x in load_accounts() if x.get("name") != name]
    return save_accounts(items)


def out(*args):
    try:
        print(*args, flush=True)
    except UnicodeEncodeError:
        print(" ".join(str(x).encode("ascii", "replace").decode() for x in args), flush=True)


# ---------------------------------------------------------------
# 視窗 / 螢幕
# ---------------------------------------------------------------
class RECT(ctypes.Structure):
    _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                ("right", wintypes.LONG), ("bottom", wintypes.LONG)]


def _proc_pids(exe):
    """列舉指定 exe 名稱的進程 PID。"""
    pids = set()
    try:
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq %s" % exe,
                            "/FO", "CSV", "/NH"],
                           capture_output=True, text=True, errors="replace")
        for line in r.stdout.splitlines():
            parts = [p.strip('"') for p in line.split(',')]
            if len(parts) > 1 and parts[1].isdigit():
                pids.add(int(parts[1]))
    except Exception:
        pass
    return pids


def game_pids():
    return _proc_pids(GAME_EXE)


def launcher_pids():
    return _proc_pids("talesrunner.exe")


MIN_GAME_W = 640   # 遊戲主視窗最小寬度；啟動時的 256x256 進度小窗要排除
MIN_GAME_H = 480   # 遊戲主視窗最小高度


def find_game_window(min_w=MIN_GAME_W, min_h=MIN_GAME_H):
    """找 trgame 的可見主視窗，回傳 (hwnd, (x0,y0,x1,y1)) 或 None。

    必須設最小尺寸：遊戲剛啟動時會有一個 256x256 的啟動/進度小視窗，
    它會是當時「最大的」可見視窗而被誤選，導致後續在錯的畫面上判定
    （實測：小窗被誤判成登錄框，接著找不到輸入框而中止）。
    真正的遊戲視窗至少是 640x480 以上。
    """
    pids = game_pids()
    if not pids:
        return None
    best = [None, 0, None]
    CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, lparam):
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and u.IsWindowVisible(hwnd):
            rc = RECT()
            u.GetWindowRect(hwnd, ctypes.byref(rc))
            w = rc.right - rc.left
            h = rc.bottom - rc.top
            # 排除 1x1 / IME / GDI+ / 啟動進度小窗
            if w >= min_w and h >= min_h and w * h > best[1]:
                best[0] = hwnd
                best[1] = w * h
                best[2] = (rc.left, rc.top, rc.right, rc.bottom)
        return True

    u.EnumWindows(CB(cb), 0)
    if best[0] is None:
        return None
    return best[0], best[2]


def grab_rect(rect):
    """截取指定螢幕矩形，回傳 NumPy RGB array (H,W,3)。"""
    x0, y0, x1, y1 = rect
    w, h = x1 - x0, y1 - y0
    if w <= 0 or h <= 0:
        return None
    hdc = u.GetDC(0)
    mem = g.CreateCompatibleDC(hdc)
    bmp = g.CreateCompatibleBitmap(hdc, w, h)
    g.SelectObject(mem, bmp)
    g.BitBlt(mem, 0, 0, w, h, hdc, x0, y0, 0x00CC0020)

    class BIH(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
                    ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                    ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                    ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                    ("biClrImportant", wintypes.DWORD)]
    bi = BIH()
    bi.biSize = ctypes.sizeof(bi)
    bi.biWidth = w
    bi.biHeight = h
    bi.biPlanes = 1
    bi.biBitCount = 24
    bi.biCompression = 0
    # 關鍵：24bpp DIB 每行會補齊到 4 位元組邊界，
    # 若忽略這個填充，每行會錯位 1~3 位元組，造成整張圖色彩錯亂（逐行通道輪轉）。
    stride = ((w * 3 + 3) // 4) * 4
    buf = ctypes.create_string_buffer(stride * h)
    g.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0)
    raw = np().frombuffer(buf.raw, dtype=np().uint8).reshape(h, stride)
    arr = raw[:, :w * 3].reshape(h, w, 3)
    rgb = arr[:, :, ::-1][::-1]  # BGR->RGB, 上下翻轉
    g.DeleteObject(bmp)
    g.DeleteDC(mem)
    u.ReleaseDC(0, hdc)
    return rgb


def count_color(img, color, tol=COLOR_TOL):
    """統計影像中接近指定顏色的像素數。"""
    if img is None:
        return 0
    diff = np().abs(img.astype(np().int16) - np().array(color, dtype=np().int16))
    mask = (diff[:, :, 0] < tol) & (diff[:, :, 1] < tol) & (diff[:, :, 2] < tol)
    return int(mask.sum())


# ---------------------------------------------------------------
# 鍵盤 / 滑鼠輸入（SendInput）
# ---------------------------------------------------------------
INPUT_KEYBOARD = 1
KEYEVENTF_UNICODE = 0x0004
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_EXTENDEDKEY = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_ABSOLUTE = 0x8000   # 沒有這個旗標，dx/dy 會被當成「相對位移」而非絕對座標
VK_DELETE = 0x2E

class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t)]

class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

class INPUTUNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]

class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", INPUTUNION)]

VK_TAB = 0x09
VK_RETURN = 0x0D
VK_BACK = 0x08
VK_END = 0x23
VK_HOME = 0x24


def _key_event(vk, up=False, extended=False):
    """單一按鍵事件（按下或放開）。"""
    inp = INPUT()
    inp.type = INPUT_KEYBOARD
    inp.u.ki.wVk = vk
    inp.u.ki.wScan = 0
    flags = KEYEVENTF_KEYUP if up else 0
    if extended:
        flags |= KEYEVENTF_EXTENDEDKEY
    inp.u.ki.dwFlags = flags
    u.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def send_vk(vk, hold=0.03, gap=0.02):
    """按下並放開一個鍵。

    每個按鍵都留 hold/gap：輸入間隔若為 0，自繪輸入框常會漏接或
    合併事件，導致「以為送了、遊戲沒收到」。
    """
    ext = vk in (VK_TAB, VK_RETURN, VK_DELETE, VK_END, VK_HOME)
    _key_event(vk, up=False, extended=ext)
    try:
        time.sleep(hold)
    finally:
        # Ctrl+C 中斷時也必須放開按鍵，否則該鍵會卡在按下狀態
        _key_event(vk, up=True, extended=ext)
    if gap:
        time.sleep(gap)


def send_text(text, char_delay=0.035, unit_delay=0.008):
    """用 Unicode 事件逐字輸入字串（帳號/密碼）。

    預設在字元之間留小間隔（避免自繪輸入框漏接）；首次「兩欄必定空白」
    的快速輸入會傳 char_delay=0、unit_delay=0，回到第一版的即時輸入速度。
    """
    for ch in str(text):
        cp = ord(ch)
        if cp > 0xFFFF:
            cp -= 0x10000
            units = [0xD800 + (cp >> 10), 0xDC00 + (cp & 0x3FF)]
        else:
            units = [cp]
        for unit in units:
            for flags in (KEYEVENTF_UNICODE, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP):
                inp = INPUT()
                inp.type = INPUT_KEYBOARD
                inp.u.ki.wVk = 0
                inp.u.ki.wScan = unit
                inp.u.ki.dwFlags = flags
                u.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
            if unit_delay:
                time.sleep(unit_delay)
        if char_delay:
            time.sleep(char_delay)


def clear_field(erase_count=40):
    """清空當前輸入框。

    遊戲自繪輸入框不支援 Ctrl+A 全選（2026-12-16 實測無效），所以不用全選：
      1. 游標移到末尾（End）→ 連續 Backspace 刪光
      2. 游標移到開頭（Home）→ 連續 Delete 掃尾
         （防點擊把游標放在文字中間、或 End/Home 其一沒被遊戲接收）
    每鍵留 hold/gap 間隔避免漏接；呼叫端仍會用像素檢查確認真的清空。
    """
    send_vk(VK_END, hold=0.02, gap=0.02)
    time.sleep(0.03)
    for _ in range(erase_count):
        send_vk(VK_BACK, hold=0.015, gap=0.02)
    send_vk(VK_HOME, hold=0.02, gap=0.02)
    time.sleep(0.03)
    for _ in range(erase_count):
        send_vk(VK_DELETE, hold=0.015, gap=0.02)
    time.sleep(0.08)


def click_at(x, y):
    """點擊螢幕絕對座標 (x, y)。

    注意：本機實測 SendInput 的滑鼠事件「返回成功但游標不動」（被系統或
    防護軟體過濾），因此改用 SetCursorPos + mouse_event，兩者皆實測有效。
    """
    u.SetCursorPos(int(x), int(y))
    time.sleep(0.10)
    u.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    try:
        time.sleep(0.06)
    finally:
        # Ctrl+C 中斷時也必須放開左鍵，否則會卡在按住狀態
        u.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    time.sleep(0.12)


# ---------------------------------------------------------------
# 登錄介面狀態偵測
# ---------------------------------------------------------------
def ensure_front(hwnd):
    """確保遊戲視窗在前台：DirectX 畫面後台抓不到（BitBlt 會截到遮擋物）。"""
    try:
        if u.GetForegroundWindow() == hwnd and not u.IsIconic(hwnd):
            return True
        if u.IsIconic(hwnd):
            u.ShowWindow(hwnd, 9)   # SW_RESTORE
        u.SetForegroundWindow(hwnd)
        time.sleep(0.25)
        return u.GetForegroundWindow() == hwnd
    except Exception:
        return False


def _solid_run_metrics(img, color, tol=COLOR_TOL):
    """回傳 (像素數, 最長水平連續段, 長段行數)。

    彈窗是實心色塊 -> 存在很長的水平連續段；
    遊戲背景的相近色是碎點 -> 連續段很短。
    用這個特徵可以把「真的彈窗」和「背景雜色」分開。
    """
    if img is None:
        return 0, 0, 0
    a = img.astype(np().int16)
    m = ((np().abs(a[:, :, 0] - color[0]) < tol) &
         (np().abs(a[:, :, 1] - color[1]) < tol) &
         (np().abs(a[:, :, 2] - color[2]) < tol))
    n = int(m.sum())
    if n == 0:
        return 0, 0, 0
    h, w = m.shape
    long_th = max(60, int(w * 0.06))
    max_run = 0
    rows_long = 0
    for y in range(h):
        row = m[y]
        if not row.any():
            continue
        idx = np().flatnonzero(row)
        if idx.size == 1:
            run = 1
        else:
            brk = np().flatnonzero(np().diff(idx) > 1)
            if brk.size:
                bounds = np().concatenate(([0], brk + 1, [idx.size]))
                run = int(np().diff(bounds).max())
            else:
                run = int(idx.size)
        if run > max_run:
            max_run = run
        if run >= long_th:
            rows_long += 1
    return n, max_run, rows_long


def classify_image(img, rect=None):
    """對一張已截好的視窗影像做狀態判定（純函式，方便離線測試）。"""
    if img is None:
        return {"state": "no_window", "desc": "無影像"}
    h, w = img.shape[:2]
    if rect is None:
        rect = (0, 0, w, h)

    # 尺寸過小不可能是遊戲主視窗（例如啟動時的 256x256 進度窗），
    # 這種畫面不可拿來判定狀態，否則會被深色佔比誤判成登錄框。
    if w < 320 or h < 240:
        return {"state": "unknown", "desc": "畫面過小（%dx%d），非遊戲主視窗" % (w, h),
                "rect": rect, "w": w, "h": h}

    # ---------- 1. 彈窗 ----------
    # 關鍵：只在「彈窗出現的那塊局部區域」量藍色。
    # 整屏量會被背景藍紫星空淹沒（乾淨登錄界面就有 2.8 萬亮藍像素），
    # 但同一塊局部區域在乾淨畫面上是 0，彈窗出現時是 2 萬 —— 完美分離。
    px0, px1 = int(w * 0.42), int(w * 0.65)
    py0, py1 = int(h * 0.42), int(h * 0.56)
    pop = img[py0:py1, px0:px1]
    pop_area = pop.shape[0] * pop.shape[1] if pop.size else 0

    n_err_l, run_err_l, rows_err_l = _solid_run_metrics(pop, POPUP_ERR_COLOR)
    n_fatal_l, run_fatal_l, rows_fatal_l = _solid_run_metrics(pop, POPUP_FATAL_COLOR)
    frac_err_l = n_err_l / pop_area if pop_area else 0
    frac_fatal_l = n_fatal_l / pop_area if pop_area else 0

    # 實測：彈窗 亮藍 20011 (28.8%) / run 367 / rows 56；乾淨 0 / 0 / 0
    POPUP_MIN_FRAC = 0.05
    if frac_fatal_l > POPUP_MIN_FRAC and rows_fatal_l >= 15:
        return {"state": "fatal", "desc": "多次登入失敗彈窗",
                "frac": frac_fatal_l, "rows": rows_fatal_l,
                "rect": rect, "w": w, "h": h}
    if frac_err_l > POPUP_MIN_FRAC and rows_err_l >= 15:
        return {"state": "wrong_pwd", "desc": "帳號或密碼錯誤彈窗",
                "frac": frac_err_l, "rows": rows_err_l,
                "rect": rect, "w": w, "h": h}

    # ---------- 2. 載入／切換中的空白畫面 ----------
    # 遊戲啟動與登入成功後都會出現全黑載入畫面（只有右下角 logo），
    # 轉場時也可能閃一下全白。若不先排除：
    #   · 全黑會被「深色塊佔比」誤判成登錄框還在 → 反覆重輸帳密
    #   · 全白會被當成「無登錄框」→ 誤判登入成功
    lum_all = img.astype(np().int16).mean(axis=2)
    dark_all = float((lum_all < 40).mean()) if lum_all.size else 0.0
    if dark_all > 0.85:
        return {"state": "loading", "desc": "載入中（畫面幾乎全黑）",
                "dark": dark_all, "rect": rect, "w": w, "h": h}
    std_all = float(img.reshape(-1, 3).std(axis=0).mean()) if img.size else 0.0
    if std_all < 6.0:
        return {"state": "loading", "desc": "畫面空白（載入／切換中）",
                "std": std_all, "rect": rect, "w": w, "h": h}

    # ---------- 3. 登錄框（優先動態定位輸入框，不依賴固定座標） ----------
    acc_rect, pwd_rect = locate_fields(img)
    if acc_rect is not None and pwd_rect is not None:
        return {"state": "login", "desc": "登入框仍在（已定位輸入框）",
                "acc": acc_rect, "pwd": pwd_rect,
                "rect": rect, "w": w, "h": h}

    # 備援：用深色塊佔比判斷（登錄框是一整塊深棕黑矩形）
    cx0, cx1 = int(w * 0.40), int(w * 0.58)
    cy0, cy1 = int(h * 0.65), int(h * 0.79)
    center = img[cy0:cy1, cx0:cx1]
    lum = center.astype(np().int16).mean(axis=2)
    dark_ratio = float((lum < 100).mean()) if lum.size else 0.0

    if dark_ratio > 0.45:
        return {"state": "login", "desc": "登入框仍在",
                "dark": dark_ratio, "rect": rect, "w": w, "h": h}

    # ---------- 3. 已進入遊戲 ----------
    return {"state": "in_game", "desc": "畫面無登錄框，可能已進入遊戲",
            "dark": dark_ratio, "rect": rect, "w": w, "h": h}


def analyze_screen():
    """截取當前遊戲視窗並判定狀態。

    遊戲登錄界面是 1922x1202 全屏，登錄框疊在右下（圖1）。
    判據（皆在「該遊戲視窗」內以比例計算，與解析度無關）：

      · 彈窗：在彈窗出現區找「大片平坦近白區」或「藍色實心塊」。
        背景是藍紫星空，藍色像素量與彈窗相當，所以不能只看顏色。
        彈窗高度 <200px = 帳密錯誤（圖3）；>=200px = 多次失敗（圖6，更高）。
      · 登錄框：右下固定區域內深色塊佔比 > 0.45（登錄框是一整塊深棕黑矩形）。
      · 已進入遊戲：既無彈窗也無登錄框。
    """
    fw = find_game_window()
    if not fw:
        return {"state": "no_window", "desc": "找不到遊戲視窗"}
    hwnd, rect = fw
    ensure_front(hwnd)
    img = grab_rect(rect)
    if img is None:
        return {"state": "no_window", "desc": "截取視窗失敗"}
    return classify_image(img, rect)


def focus_game_window(hwnd):
    """把遊戲視窗帶到前台（SendInput 需要它接收按鍵）。"""
    try:
        if u.IsIconic(hwnd):
            u.ShowWindow(hwnd, 9)  # SW_RESTORE
        u.SetForegroundWindow(hwnd)
        time.sleep(0.2)
        return True
    except Exception:
        return False


# 帳號框比例（僅在 field_text_px 未取得實際矩形時作為最後備援；
# 點擊一律要求動態定位成功，不做比例盲點）
ACC_FIELD = (0.4688, 0.5297, 0.6955, 0.7130)   # x0,x1,y0,y1
FIELD_COLOR = (75, 44, 20)                      # 輸入框底色（固定 UI 素材色）


def _runs_in_band(band_mask, y_top, img_w):
    """把一個橫帶中「輸入框底色」的像素按水平連續段切開。

    同一橫帶上常有其他同色碎片（旁邊「會員帳號／密碼」標籤陰影、面板邊框、
    背景角色的棕色衣服…）。舊寫法取 min..max 會把碎片連成一大條，實測密碼欄
    矩形因此橫跨「密碼」標籤與「登入」按鈕（寬 346px，實際只有 118px），
    框明明是空的也被量到 169 個亮色字像素 → 誤判「一直有字、清不掉」。

    回傳 [(x0, y0, x1, y1, 欄位像素總量), ...]，已濾掉過窄的碎片。
    """
    n = np()
    bh, bw = band_mask.shape
    if bh <= 0 or bw <= 0:
        return []
    col = band_mask.sum(axis=0)
    active = col > bh * 0.30
    gap_allow = max(6, int(img_w * 0.006))
    runs = []
    x = 0
    while x < bw:
        if not active[x]:
            x += 1
            continue
        x0 = x1 = x
        gap = 0
        k = x + 1
        while k < bw:
            if active[k]:
                x1 = k
                gap = 0
            else:
                gap += 1
                if gap > gap_allow:
                    break
            k += 1
        mass = int(col[x0:x1 + 1].sum())
        runs.append((x0, y_top, x1, y_top + bh - 1, mass))
        x = k
    w_min = max(10, int(img_w * 0.02))
    return [r for r in runs if (r[2] - r[0] + 1) >= w_min]


def locate_fields(img):
    """在影像中動態找出帳號框與密碼框的實際矩形，不依賴任何固定座標。

    做法：
      1. 用顏色遮罩取出所有「輸入框底色 FIELD_COLOR」像素
      2. 按列密度切出連續「橫帶」，每條帶再按水平連續段切成候選框
         （避開同色的背景碎片；登入畫面是動態背景，角色衣服顏色會變）
      3. 從候選框裡找「上下相鄰、高度相近、左右對齊」的成對框，
         取欄位像素總量最大的一對 → 上=帳號框、下=密碼框
         （只取單一橫帶容易抓到背景裡偶然同色的色塊，必須成對才採用）

    回傳 (acc_rect, pwd_rect)，皆為影像內絕對像素 (x0,y0,x1,y1)；
    找不到時回傳 (None, None)，由上層用比例備援。
    """
    if img is None or img.size == 0:
        return None, None
    n = np()
    h, w = img.shape[:2]
    a = img.astype(n.int16)
    m = ((n.abs(a[:, :, 0] - FIELD_COLOR[0]) < 14) &
         (n.abs(a[:, :, 1] - FIELD_COLOR[1]) < 14) &
         (n.abs(a[:, :, 2] - FIELD_COLOR[2]) < 14))
    if not m.any():
        return None, None

    rows = m.sum(axis=1)
    row_th = max(8, int(w * 0.006))
    h_min = 0.006 * h
    h_max = 0.055 * h
    w_min = 0.02 * w
    w_max = 0.55 * w

    cands = []
    y = 0
    while y < h:
        if rows[y] > row_th:
            y2 = y
            while y2 + 1 < h and rows[y2 + 1] > row_th:
                y2 += 1
            bh = y2 - y + 1
            if h_min <= bh <= h_max:
                for c in _runs_in_band(m[y:y2 + 1], y, w):
                    if w_min <= (c[2] - c[0] + 1) <= w_max:
                        cands.append(c)
            y = y2 + 1
        else:
            y += 1

    if len(cands) < 2:
        return None, None

    gap_max = max(6, int(h * 0.02))
    x0_tol = max(6, int(w * 0.012))    # 左緣對齊容差
    x1_tol = max(10, int(w * 0.03))    # 右緣對齊容差
    best = None
    for i, a_ in enumerate(cands):
        ax0, ay0, ax1, ay1, am = a_
        aw, ah = ax1 - ax0 + 1, ay1 - ay0 + 1
        for j, b_ in enumerate(cands):
            if i == j:
                continue
            bx0, by0, bx1, by1, bm = b_
            gap = by0 - ay1
            if gap < 0 or gap > gap_max:
                continue
            bw, bh2 = bx1 - bx0 + 1, by1 - by0 + 1
            if not (0.7 <= float(bh2) / ah <= 1.4):
                continue
            if abs(bx0 - ax0) > x0_tol or abs(bx1 - ax1) > x1_tol:
                continue
            overlap = min(ax1, bx1) - max(ax0, bx0) + 1
            if overlap < min(aw, bw) * 0.7:
                continue
            score = am + bm
            if best is None or score > best[0]:
                best = (score, a_, b_)

    if best is None:
        return None, None
    _, a_, b_ = best
    return (a_[0], a_[1], a_[2], a_[3]), (b_[0], b_[1], b_[2], b_[3])


def click_account_field(rect, img=None):
    """點擊帳號輸入框（必須先動態定位成功才會點）。

    重要：定位失敗時「不點擊」。盲點固定座標非常危險——實測在
    1026x770 下盲點會落到「回到官網」按鈕，直接開瀏覽器；
    也可能落到「登入」鈕造成誤提交。寧可失敗回報，也不要亂點。

    回傳 (cx, cy, ok)；ok=False 表示沒點擊。
    """
    x0, y0, x1, y1 = rect
    if img is None:
        img = grab_rect(rect)
    acc, pwd = locate_fields(img)
    if not acc:
        return 0, 0, False
    # acc 是影像內座標（相對視窗左上角），換成螢幕座標
    cx = x0 + (acc[0] + acc[2]) // 2
    cy = y0 + (acc[1] + acc[3]) // 2
    click_at(cx, cy)
    time.sleep(0.15)
    return cx, cy, True


def field_text_px(img, rect=None, field=None):
    """統計帳號框內「亮色文字」像素數，用來確認輸入是否真的進去。

    field 可傳入 locate_fields 找到的實際矩形；否則用比例備援。
    """
    if img is None:
        return 0
    h, w = img.shape[:2]
    if field:
        x0, x1, y0, y1 = field[0], field[2], field[1], field[3]
    else:
        f = ACC_FIELD
        x0, x1 = int(w * f[0]), int(w * f[1])
        y0, y1 = int(h * f[2]), int(h * f[3])
    x0 = max(0, x0); y0 = max(0, y0)
    x1 = min(w, x1); y1 = min(h, y1)
    sub = img[y0:y1, x0:x1]
    if sub.size == 0:
        return 0
    a = sub.astype(np().int16)
    mean = a.mean(axis=2)
    mx = a.max(axis=2)
    mn = a.min(axis=2)
    return int(((mean > 140) & ((mx - mn) < 70)).sum())


# 欄位內容確認門檻（像素）
EMPTY_PX_MAX = 12      # 空白輸入框亮色像素上限（實測空白約 0）
ACC_TEXT_PX_MIN = 20   # 帳號框有文字的門檻
PWD_TEXT_PX_MIN = 6    # 密碼框有內容（星號/圓點）的門檻
FIELD_DIFF_MIN = 15    # 輸入前後框內「有變化像素」的最低數量（防呆）
FIELD_CLEAR_TRIES = 4


def _click_field_center(rect, field):
    """點擊欄位中心（field 為視窗內座標 [x0,y0,x1,y1]）。"""
    cx = rect[0] + (field[0] + field[2]) // 2
    cy = rect[1] + (field[1] + field[3]) // 2
    click_at(cx, cy)
    time.sleep(0.12)


def _field_diff_px(img_a, img_b, field):
    """兩張截圖在欄位區域內的明顯變化像素數（用來確認輸入/清空真的生效）。"""
    try:
        if img_a is None or img_b is None or not field:
            return 0
        h, w = img_a.shape[:2]
        x0, y0, x1, y1 = field[0], field[1], field[2], field[3]
        x0 = max(0, x0); y0 = max(0, y0); x1 = min(w, x1); y1 = min(h, y1)
        if x1 <= x0 or y1 <= y0:
            return 0
        a = img_a[y0:y1, x0:x1].astype(np().int16)
        b = img_b[y0:y1, x0:x1].astype(np().int16)
        d = np().abs(a - b).max(axis=2)
        return int((d > 40).sum())
    except Exception:
        return 0


def _clear_field_verified(rect, which):
    """點擊指定欄位 → 清空 → 截圖確認框內已無文字。

    which: "acc"=帳號欄 / "pwd"=密碼欄
    回傳 (ok, field_rect)。ok=False 表示重複清空後仍有殘留文字。
    """
    label = "帳號" if which == "acc" else "密碼"
    field = None
    for attempt in range(FIELD_CLEAR_TRIES):
        img = grab_rect(rect)
        acc_rect, pwd_rect = locate_fields(img)
        field = acc_rect if which == "acc" else pwd_rect
        if not field:
            out("  [提示] 找不到%s輸入框，稍後再試…" % label)
            time.sleep(0.15)
            continue
        _click_field_center(rect, field)
        clear_field()
        time.sleep(0.10)
        px = field_text_px(grab_rect(rect), field=field)
        if px <= EMPTY_PX_MAX:
            return True, field
        out("  [提示] %s框清空後仍有殘留文字（%d px），再清一次…" % (label, px))
    return False, field


def _type_into_field(rect, which, text, min_px):
    """點擊欄位 → 清空並確認已空 → 輸入文字 → 確認文字真的寫進去了。"""
    label = "帳號" if which == "acc" else "密碼"
    for attempt in range(3):
        img = grab_rect(rect)
        acc_rect, pwd_rect = locate_fields(img)
        field = acc_rect if which == "acc" else pwd_rect
        if not field:
            out("  [提示] 找不到%s輸入框，稍後再試…" % label)
            time.sleep(0.15)
            continue
        _click_field_center(rect, field)
        clear_field()
        time.sleep(0.10)
        before = grab_rect(rect)
        px0 = field_text_px(before, field=field)
        if px0 > EMPTY_PX_MAX:
            # 再清一次；仍不空就重來，絕不在有殘留字的框上直接輸入
            _click_field_center(rect, field)
            clear_field()
            time.sleep(0.10)
            before = grab_rect(rect)
            px0 = field_text_px(before, field=field)
            if px0 > EMPTY_PX_MAX:
                out("  [提示] %s框無法清空（仍有 %d px），稍後再試…" % (label, px0))
                continue
        send_text(text)
        time.sleep(0.35)
        after = grab_rect(rect)
        px1 = field_text_px(after, field=field)
        diff = _field_diff_px(before, after, field)
        if px1 >= min_px or diff >= FIELD_DIFF_MIN:
            return True
        out("  [提示] %s好像沒輸入成功（%d px / 變化 %d px），重新點擊再輸入…"
            % (label, px1, diff))
    return False


def _type_credentials(rect, acc, pwd):
    """自動登入輸入：先確認兩欄全空 → 輸入帳號 → 輸入密碼（不按 Enter）。

    設計要點（對應實測問題）：
      1. 登入失敗後遊戲不會自動清空舊內容；直接打字會變成「追加」，
         所以輸入前一定要先「清空 + 用像素確認兩欄真的空了」。
      2. 密碼欄改為直接點擊欄位中心，不依賴 Tab（自繪輸入框的 Tab
         不一定切換焦點，之前會把密碼打進帳號欄）。
      3. 帳號與密碼都逐字輸入並留間隔；兩欄都確認「有字」才回傳 True，
         呼叫端才可以送 Enter —— 避免出現「只打了帳號就送出」。
    """
    img = grab_rect(rect)
    acc_rect, pwd_rect = locate_fields(img)
    if not acc_rect or not pwd_rect:
        out("  [錯誤] 無法在畫面中辨識帳號/密碼輸入框，停止操作（不會盲點）。")
        return False

    # 1) 先把兩個欄位都清乾淨並確認是空的
    ok_acc, _ = _clear_field_verified(rect, "acc")
    if not ok_acc:
        out("  [錯誤] 帳號欄清空後仍有殘留文字，停止操作。")
        return False
    ok_pwd, _ = _clear_field_verified(rect, "pwd")
    if not ok_pwd:
        out("  [錯誤] 密碼欄清空後仍有殘留文字，停止操作。")
        return False

    # 2) 輸入帳號（呼叫前已確認空白），並確認真的有字
    if not _type_into_field(rect, "acc", acc, ACC_TEXT_PX_MIN):
        out("  [錯誤] 帳號輸入未成功，停止操作（不送 Enter）。")
        return False

    # 3) 輸入密碼（直接點密碼欄），並確認真的有內容
    if not _type_into_field(rect, "pwd", pwd, PWD_TEXT_PX_MIN):
        out("  [錯誤] 密碼輸入未成功，停止操作（不送 Enter）。")
        return False

    time.sleep(0.20)
    return True


def _type_credentials_fast(rect, acc, pwd):
    """首次登入（遊戲剛打開、帳號與密碼兩欄必定是空的）的快速輸入。

    不清空、不逐欄截圖驗證：直接點帳號框→輸入→點密碼框→輸入，按鍵與
    逐字都不留間隔（等於自動登入第一版的速度）。輸入完只截一張圖確認
    兩欄都有字就回傳 True（由呼叫端送 Enter）；沒確認到就回傳 False，
    由呼叫端改走標準「雙清」流程重輸，不會在欄位沒字的情況下盲送 Enter。
    """
    img = grab_rect(rect)
    acc_rect, pwd_rect = locate_fields(img)
    if not acc_rect or not pwd_rect:
        out("  [提示] 找不到帳號/密碼輸入框，首次快速輸入改用標準流程。")
        return False
    _click_field_center(rect, acc_rect)
    send_text(acc, char_delay=0.0, unit_delay=0.0)
    _click_field_center(rect, pwd_rect)
    send_text(pwd, char_delay=0.0, unit_delay=0.0)
    time.sleep(0.22)
    img2 = grab_rect(rect)
    px_acc = field_text_px(img2, field=acc_rect)
    px_pwd = field_text_px(img2, field=pwd_rect)
    if px_acc >= ACC_TEXT_PX_MIN and px_pwd >= PWD_TEXT_PX_MIN:
        out("  [輸入] 首次空白框快速輸入完成（帳號 %d px／密碼 %d px）" % (px_acc, px_pwd))
        return True
    out("  [提示] 快速輸入後欄位似未填好（帳號 %d px／密碼 %d px），改用標準「雙清」流程重輸。"
        % (px_acc, px_pwd))
    return False


# ---------------------------------------------------------------
# 自動登入狀態機
# ---------------------------------------------------------------
def _wait_user():
    """等待使用者按 Enter（非互動環境如管線輸入則直接略過）。"""
    try:
        if sys.stdin is not None and sys.stdin.isatty():
            input()
    except Exception:
        pass


def _report_fatal_and_wait():
    """輸出「登入失敗次數過多」的說明並停手，等使用者主動介入。

    這個提示不是可以用 Enter 關掉的彈窗：遊戲已判定本次登入流程結束，
    必須關閉並重新啟動整個遊戲進程才能再登入，所以程式不再送任何輸入。
    """
    out("")
    out("  ==================================================")
    out("  [登入失敗] 遊戲回報「登入失敗次數過多」")
    out("  ==================================================")
    out("  這個提示無法用 Enter 關閉，它也不是一般彈窗：")
    out("  必須關閉遊戲並重新啟動整個遊戲進程，才能再登入。")
    out("  程式已停止自動操作，不會再送出任何鍵盤/滑鼠輸入。")
    out("")
    out("  請你手動處理：")
    out("    1. 關閉遊戲視窗（必要時用工作管理員結束 trgame.exe）")
    out("    2. 用選單 [1] 重新啟動遊戲")
    out("    3. 若帳號被暫時鎖定，請等待一段時間，或到官網/APP 解鎖")
    out("")
    out("  （按 Enter 返回選單）")
    _wait_user()
    return False


def do_auto_login(acc, pwd, name=""):
    """對目前已啟動的遊戲登錄框執行自動登入。

    流程（依需求）：
      1. 確認在登錄框 -> 清空兩欄 -> 輸入帳號 -> Tab -> 輸入密碼 -> Enter
      2. 等 5 秒，登錄框消失＝成功，返回選單
      3. 失敗處理：
         a. 偵測到「帳號或密碼錯誤」彈窗 -> Enter 關閉 -> 清空重輸
         b. 偵測到「多次登入失敗」彈窗 -> 停止並要求人工介入
         c. 無彈窗但登錄框仍在 -> 先等 2 秒再確認，仍失敗則清空重輸
      4. 連續失敗 3 次仍未成功 -> 視同需要人工介入，停止

    回傳：True=登入成功 / False=失敗需人工介入
    """
    out("")
    out("  ===== 自動登入：%s =====" % (name or acc))
    out("  請勿操作鍵盤滑鼠，直到流程結束。")
    out("")

    fw = find_game_window()
    if not fw:
        out("  [失敗] 找不到遊戲登錄視窗，請確認遊戲已啟動並停在登錄畫面。")
        return False
    hwnd, rect = fw
    focus_game_window(hwnd)

    # 先等「遊戲視窗出現」且「載入畫面結束」（最多 120 秒）
    # 注意：啟動初期可能只有 256x256 進度小窗（find_game_window 會排除），
    #       這段時間狀態是 no_window，必須一起等，不能當成失敗。
    t_load = time.time()
    while time.time() - t_load < 120:
        st0 = analyze_screen()
        if st0["state"] not in ("loading", "no_window"):
            break
        out("  [等待] 遊戲視窗／載入中…")
        time.sleep(3)

    retry = 0
    fail_streak = 0
    fresh = True   # 本次自動登入的第一次輸入（遊戲剛開、兩欄必空）走快速流程
    t_start = time.time()
    while retry < MAX_RETRY and time.time() - t_start < 300:
        retry += 1
        st = analyze_screen()
        out("  [狀態 %d/%d] %s（%dx%d）" % (retry, MAX_RETRY, st["desc"],
                                            st.get("w", 0), st.get("h", 0)))

        # 已進入遊戲 -> 成功
        if st["state"] == "in_game":
            out("  [成功] 登錄框已消失，已進入遊戲。")
            return True

        # 多次失敗（登入失敗次數過多）-> 只輸出說明，停手等使用者介入
        if st["state"] == "fatal":
            return _report_fatal_and_wait()

        # 帳密錯誤彈窗 -> Enter 關閉 -> 清空重輸
        if st["state"] == "wrong_pwd":
            out("  [處理] 帳號或密碼錯誤 -> 按 Enter 關閉提示。")
            send_vk(VK_RETURN)
            time.sleep(0.8)
            st2 = analyze_screen()
            if st2["state"] == "wrong_pwd":
                out("  [處理] 提示仍在，再按一次 Enter。")
                send_vk(VK_RETURN)
                time.sleep(0.8)
            fail_streak += 1
            if fail_streak >= 3:
                out("")
                out("  [登入失敗] 已連續 %d 次帳密錯誤，停止自動重試。" % fail_streak)
                out("  請確認帳號密碼是否正確（選單 [8] 可修改）。")
                out("  若遊戲已鎖定登入，需關閉並重新啟動整個遊戲進程。")
                out("")
                _wait_user()
                return False
            fresh = False
            if not _type_credentials(rect, acc, pwd):
                return False
            send_vk(VK_RETURN)
            out("  [重輸] 已重新輸入並送出，等待判定…")
            time.sleep(LOGIN_CHECK_SEC)
            continue

        # 登錄框仍在 -> 輸入帳密
        if st["state"] == "login":
            # 重試時：只有「連輸入框都抓不到」才按 Enter（可能有彈窗擋住）。
            # 不要在正常登錄框上盲按 Enter —— 空欄位送出也會被算一次登入失敗。
            if retry > 1:
                _img_chk = grab_rect(rect)
                _acc_chk, _pwd_chk = locate_fields(_img_chk)
                if not _acc_chk or not _pwd_chk:
                    out("  [處理] 找不到輸入框，可能是未辨識的彈窗，按 Enter 嘗試關閉。")
                    send_vk(VK_RETURN)
                    time.sleep(0.6)
            typed = False
            if fresh:
                fresh = False
                typed = _type_credentials_fast(rect, acc, pwd)
            if not typed:
                if not _type_credentials(rect, acc, pwd):
                    return False
            send_vk(VK_RETURN)
            out("  [送出] 已輸入帳密並按 Enter，%d 秒後判定…" % LOGIN_CHECK_SEC)
            time.sleep(LOGIN_CHECK_SEC)

            st2 = analyze_screen()
            if st2["state"] in ("in_game", "no_window", "loading"):
                out("  [成功] 登錄框已消失（%s），判定登入成功。" % st2["desc"])
                return True
            if st2["state"] == "fatal":
                return _report_fatal_and_wait()
            if st2["state"] == "wrong_pwd":
                fail_streak += 1
                continue

            # 無彈窗但登錄框還在：可能只是伺服器回應慢，先等 2 秒再確認
            out("  [判定] 登錄框仍在且無彈窗，等 %d 秒再確認…" % RECHECK_SEC)
            time.sleep(RECHECK_SEC)
            st3 = analyze_screen()
            if st3["state"] in ("in_game", "no_window", "loading"):
                out("  [成功] 再次確認：登錄框已消失（%s）。" % st3["desc"])
                return True
            if st3["state"] == "fatal":
                return _report_fatal_and_wait()
            if st3["state"] == "wrong_pwd":
                fail_streak += 1
                continue
            fail_streak += 1
            if fail_streak >= 3:
                out("")
                out("  [登入失敗] 連續 %d 次登入失敗，停止自動重試。" % fail_streak)
                out("  請自行查看遊戲登錄視窗的提示訊息。")
                out("  若遊戲已鎖定登入，需關閉並重新啟動整個遊戲進程。")
                out("")
                _wait_user()
                return False
            out("  [處理] 仍停在登錄框，清空兩欄後重新輸入。")
            continue

        if st["state"] == "no_window":
            out("  [失敗] 遊戲視窗消失，可能已崩潰或退出。")
            return False

        if st["state"] == "loading":
            out("  [等待] 遊戲載入中…")
            time.sleep(3)
            retry -= 1   # 載入不計入重試次數（另有 300 秒總時限）
            continue

        out("  [等待] 狀態不明，稍後再試…")
        time.sleep(1)

    out("")
    out("  [放棄] 已重試 %d 次仍未成功，請人工介入。" % MAX_RETRY)
    return False


# ---------------------------------------------------------------
# 帳號選單
# ---------------------------------------------------------------
def _launch_game_via_skip():
    """用選單 [1] 的「跳過更新並啟動」流程啟動遊戲。

    從帳號選單直接呼叫時，tr_launch 的 GAME_DIR 可能尚未解析，
    這裡先補上再執行；prompt=False 避免再跳一次「1/2」詢問。
    """
    try:
        import tr_launch as L
    except Exception as e:
        out("    [錯誤] 無法載入啟動模組：%s" % e)
        return False
    try:
        if not getattr(L, "GAME_DIR", ""):
            gd = L.resolve_game_dir(allow_prompt=False)
            if not gd:
                out("    [錯誤] 尚未設定遊戲目錄，請先用選單 [6] 設定。")
                return False
            L.GAME_DIR = gd
            L.BACKUP_DIR = os.path.join(gd, "_launch_backup")
        L.do_skip(prompt=False)
        return True
    except Exception as e:
        out("    [錯誤] 啟動失敗：%s" % e)
        return False


def ensure_login_ready(wait_sec=180, grace=45.0):
    """確保遊戲停在登錄畫面，必要時自動啟動。回傳 True=可以自動登入。

    完全由程式判斷，不詢問使用者：
      · 遊戲沒開         -> 用選單 [1] 的跳過更新流程啟動，並等登錄畫面
      · 已開且在登錄畫面 -> 直接可登入
      · 已開但載入中     -> 回傳 True，由 do_auto_login 內部的等待邏輯處理
      · 已在遊戲中       -> 回報並回傳 False（不需再登入）

    grace：剛啟動的前 N 秒畫面還在轉場，此時的「in_game」判定不可信
    （實測剛啟動 2 秒就會被誤判成 in_game），必須先等這段寬限期過去。
    """
    fw = find_game_window()

    if fw:
        st = analyze_screen()
        if st["state"] == "login":
            return True
        if st["state"] == "in_game":
            # 再確認一次，避免剛好抓到轉場畫面
            time.sleep(2)
            if analyze_screen()["state"] == "in_game":
                out("  [提示] 遊戲已在進行中（不在登錄畫面），略過自動登入。")
                return False
    elif game_pids() or launcher_pids():
        # 沒有主視窗，但進程已在跑（啟動中的進度小窗）-> 不可重複啟動
        out("  [等待] 遊戲正在啟動中…")
    else:
        out("  [啟動] 遊戲尚未啟動，自動用「跳過更新」流程啟動…")
        if not _launch_game_via_skip():
            return False

    out("  [等待] 等待遊戲進入登錄畫面（最多 %d 秒）…" % wait_sec)
    t0 = time.time()
    while time.time() - t0 < wait_sec:
        if find_game_window():
            st = analyze_screen()
            if st["state"] == "login":
                out("  [就緒] 已到登錄畫面（%.0f 秒）。" % (time.time() - t0))
                return True
            # 啟動初期畫面不穩，in_game 要等寬限期過後才可信
            if st["state"] == "in_game" and time.time() - t0 > grace:
                out("  [提示] 遊戲已在進行中，略過自動登入。")
                return False
        time.sleep(2)
    out("  [失敗] 等待登錄畫面逾時。")
    return False


def account_menu():
    """帳號管理選單：新增 / 修改 / 返回 / 選擇登入。

    使用者在 tr_launch.py 選單 [1] 啟動後輸入 2 進入此選單。
    """
    while True:
        items = load_accounts()
        out("")
        out("  ==================================================")
        out("  帳號管理（已存 %d 組）" % len(items))
        out("  帳號檔：%s" % ACCOUNTS_PATH)
        out("  ==================================================")
        if items:
            for i, it in enumerate(items, 1):
                acc = it.get("acc", "")
                masked = acc[:2] + "***" + acc[-1] if len(acc) > 4 else acc
                out("    [%d] %s  (%s)" % (i, it.get("name", ""), masked))
        else:
            out("    （尚無帳號）")
        out("")
        out("    [n] 新增帳號")
        out("    [e] 修改選中帳號")
        out("    [d] 刪除選中帳號")
        out("    [p] 變更帳號檔位置")
        out("    [1~%d] 選擇該帳號並自動登入" % max(1, len(items)))
        out("    [b] 返回上層選單")
        out("")
        try:
            ch = input("    請輸入：").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return

        if ch in ("b", "back", ""):
            return
        if ch in ("n", "new"):
            name = input("    名稱：").strip()
            if not name:
                out("    [取消] 名稱不可為空。")
                continue
            acc = input("    帳號：").strip()
            pwd = input("    密碼：").strip()
            it, is_new = upsert_account(name, acc, pwd)
            out("    [完成] %s「%s」" % ("已新增" if is_new else "已修改", name))
            continue
        if ch in ("e", "edit"):
            if not items:
                out("    [提示] 尚無帳號可修改。")
                continue
            s = input("    輸入要修改的編號：").strip()
            if not s.isdigit() or not (1 <= int(s) <= len(items)):
                out("    [錯誤] 無效編號。")
                continue
            it = items[int(s) - 1]
            out("    (直接按 Enter 保留原值)")
            name = input("    名稱 [%s]：" % it.get("name", "")).strip() or it.get("name", "")
            acc = input("    帳號 [%s]：" % it.get("acc", "")).strip() or it.get("acc", "")
            pwd = input("    密碼 [%s]：" % ("*" * len(it.get("pwd", "")))).strip() or it.get("pwd", "")
            old = it.get("name")
            if old != name:
                delete_account(old)
                it["name"] = name
            it["acc"] = acc
            it["pwd"] = pwd
            save_accounts(items)
            out("    [完成] 已修改「%s」" % name)
            continue
        if ch in ("d", "del", "delete"):
            if not items:
                out("    [提示] 尚無帳號可刪除。")
                continue
            s = input("    輸入要刪除的編號：").strip()
            if not s.isdigit() or not (1 <= int(s) <= len(items)):
                out("    [錯誤] 無效編號。")
                continue
            it = items[int(s) - 1]
            if input("    確定刪除「%s」? (Y/N)：" % it.get("name", "")).strip().lower() == "y":
                delete_account(it.get("name"))
                out("    [完成] 已刪除")
            continue
        if ch in ("p", "path"):
            out("")
            out("    目前帳號檔：%s" % ACCOUNTS_PATH)
            out("    預設位置：%s" % default_accounts_path())
            out("    輸入新路徑（可為檔案或資料夾，資料夾會自動補 accounts.json）")
            out("    直接按 Enter 取消；輸入 - 恢復預設位置。")
            s = input("    新路徑：").strip().strip('"')
            if not s:
                continue
            if s == "-":
                newp = set_accounts_path("")
                out("    [完成] 已恢復預設：%s" % newp)
                continue
            oldp = ACCOUNTS_PATH
            newp = set_accounts_path(s)
            # 新位置沒有檔案、舊位置有資料 -> 自動搬一份過去
            if not os.path.exists(newp) and os.path.isfile(oldp):
                try:
                    import shutil
                    d = os.path.dirname(newp)
                    if d and not os.path.isdir(d):
                        os.makedirs(d, exist_ok=True)
                    shutil.copy2(oldp, newp)
                    out("    [提示] 已把原有帳號資料複製到新位置。")
                except Exception as e:
                    out("    [警告] 複製原有帳號資料失敗：%s" % e)
            out("    [完成] 帳號檔已改為：%s" % newp)
            continue
        if ch.isdigit() and 1 <= int(ch) <= len(items):
            it = items[int(ch) - 1]
            out("")
            out("    選擇：「%s」 帳號 %s" % (it.get("name", ""), it.get("acc", "")))
            # 選了帳號就是明確要登入：不再二次確認，由程式自動判斷
            # 遊戲是否已開、是否停在登錄畫面，必要時自動啟動。
            if not ensure_login_ready():
                continue
            if do_auto_login(it.get("acc", ""), it.get("pwd", ""), it.get("name", "")):
                out("")
                out("  [完成] 已登入「%s」，返回主選單。" % it.get("name", ""))
                return
            continue
        out("    [提示] 無效輸入。")


def post_launch_prompt():
    """主程式啟動後提示：1/回車=返回選單，2=帳號選單。

    在 do_skip 啟動 talesrunner.exe 之後呼叫。
    回傳：True=要再進帳號選單 / False=返回選單
    """
    out("")
    out("  --------------------------------------------------")
    out("  遊戲啟動器已啟動。")
    out("    [1] 或直接按 Enter → 返回選單")
    out("    [2] 進入帳號選單（選擇帳號自動登入）")
    out("  --------------------------------------------------")
    try:
        ch = input("  請輸入：").strip()
    except (EOFError, KeyboardInterrupt):
        return False
    if ch == "2":
        account_menu()
        return True
    return False
