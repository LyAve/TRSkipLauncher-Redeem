# -*- coding: utf-8 -*-
# @//author/ 落羽<vae.ave7@gmail.com>
"""
TRSkipLauncher — 跑 Online (HK) 跳過更新啟動器（可攜版主程式）

設計重點（供其他終端直接使用）：
  1. 遊戲目錄不寫死，首次執行會引導選擇，並儲存於 config.json（UTF-8）。
  2. 所有設定檔讀寫皆明確指定編碼，批次檔為純 ASCII，
     不依賴系統「非 Unicode 程式語言」（936 簡體 / 950 繁體 / 其他皆可使用）。
  3. 僅走官方內建的「更新失敗 → 要繼續進行遊戲嗎？」分支，
     不更動任何 exe / dll，反作弊鏈完整。

用法：
  python tr_launch.py menu                 互動選單（預設）
  python tr_launch.py skip [秒數]         跳過更新並啟動（省略秒數則用設定值，預設 12）
  python tr_launch.py status              檢視目前狀態
  python tr_launch.py restore             還原官方設定
  python tr_launch.py check               檢測遊戲是否已開服
  python tr_launch.py accounts            帳號管理（新增/修改/自動登入）
  python tr_launch.py set-path [路徑]     設定遊戲目錄
  python tr_launch.py --game-dir <路徑> <指令>
"""
import os
import re
import sys
import json
import shutil
import ctypes
import msvcrt
import datetime
import subprocess
import threading
import time
from ctypes import wintypes

APP_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(APP_DIR, "config.json")

# 可攜版 Python 帶 python313._pth，會「覆寫」sys.path，不會自動把腳本
# 所在目錄加進去，導致 import tr_autologin 失敗（No module named ...）。
# 這裡手動補上本檔目錄，確保同目錄模組可正常匯入。
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)
DEFAULT_HOST = "patch.talesrunner.com.hk"
FAKE_HOST = "127.0.0.1"
PATCH_XML_NAME = "patch.xml"
PATCH_ST_NAME = "patch.st"

# 自動還原倒數（秒）。啟動器在啟動初期即讀完 patch 設定，
# 彈窗出現後便可安全還原，故預設由 45 秒縮短為 12 秒。
RESTORE_DELAY_DEFAULT = 12
RESTORE_DELAY_MIN = 3
RESTORE_DELAY_MAX = 600
GAME_GRACE_SEC = 2          # 偵測到遊戲啟動後的緩衝秒數

GAME_DIR = ""
BACKUP_DIR = ""
HOST_XML = DEFAULT_HOST
HOST_ST = DEFAULT_HOST


def fix_console():
    """讓中文輸出在任何系統 ANSI 代碼頁下都正常顯示。"""
    try:
        k = ctypes.windll.kernel32
        if k.GetConsoleOutputCP() != 65001:
            k.SetConsoleOutputCP(65001)
            k.SetConsoleCP(65001)
    except Exception:
        pass
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def out(*args):
    """輸出絕不因編碼問題崩潰。"""
    try:
        print(*args, flush=True)
    except UnicodeEncodeError:
        print(" ".join(str(x).encode("ascii", "replace").decode() for x in args), flush=True)


# ---------------------------------------------------------------
# 設定檔（一律明確 UTF-8，與系統代碼頁無關）
# ---------------------------------------------------------------
def load_config():
    if not os.path.isfile(CONFIG_PATH):
        return {}
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception as e:
        out("  [警告] 設定檔讀取失敗，將重新選擇遊戲目錄：%s" % e)
        return {}


def save_config(game_dir):
    global GAME_DIR, BACKUP_DIR
    GAME_DIR = os.path.abspath(game_dir)
    BACKUP_DIR = os.path.join(GAME_DIR, "_launch_backup")
    data = load_config()
    data.update({"game_dir": GAME_DIR, "version": 1})
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        out("  [警告] 設定檔無法寫入（%s），本次設定僅在本次執行有效。" % e)
        return False


def get_restore_delay():
    """讀取自動還原秒數，容許使用者在 config.json 自訂。"""
    try:
        v = int(load_config().get("restore_delay", RESTORE_DELAY_DEFAULT))
        return max(RESTORE_DELAY_MIN, min(RESTORE_DELAY_MAX, v))
    except (TypeError, ValueError):
        return RESTORE_DELAY_DEFAULT


def set_restore_delay(sec):
    data = load_config()
    data["restore_delay"] = sec
    data.setdefault("version", 1)
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        out("  [警告] 設定檔無法寫入（%s），本次調整僅在本次執行有效。" % e)
        return False


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_void_p),
        ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260),
    ]


def game_process_started(before_pids):
    """偵測是否有新的 trgame.exe 行程出現（表示使用者已點「是」進入遊戲）。"""
    try:
        k = ctypes.windll.kernel32
        k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        snap = k.CreateToolhelp32Snapshot(0x2, 0)   # TH32CS_SNAPPROCESS
        if snap == wintypes.HANDLE(-1).value or not snap:
            return False
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(entry)
        found = False
        try:
            ok = k.Process32FirstW(snap, ctypes.byref(entry))
            while ok:
                if (entry.szExeFile.lower() == "trgame.exe"
                        and entry.th32ProcessID not in before_pids):
                    found = True
                    break
                ok = k.Process32NextW(snap, ctypes.byref(entry))
        finally:
            k.CloseHandle(snap)
        return found
    except Exception:
        return False


def snapshot_game_pids():
    """記錄執行前已存在的 trgame.exe PID，避免誤判舊行程。"""
    return list_process_pids("trgame.exe")


def list_process_pids(exe_name):
    """列出指定行程名稱的所有 PID（大小寫不敏感）。"""
    try:
        k = ctypes.windll.kernel32
        k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        snap = k.CreateToolhelp32Snapshot(0x2, 0)   # TH32CS_SNAPPROCESS
        if snap == wintypes.HANDLE(-1).value or not snap:
            return set()
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(entry)
        pids = set()
        target = exe_name.lower()
        try:
            ok = k.Process32FirstW(snap, ctypes.byref(entry))
            while ok:
                if entry.szExeFile.lower() == target:
                    pids.add(entry.th32ProcessID)
                ok = k.Process32NextW(snap, ctypes.byref(entry))
        finally:
            k.CloseHandle(snap)
        return pids
    except Exception:
        return set()


# 反作弊殘留行程
# 舊版只認 xxd-0.xem；2026-11 遊戲更新後的 XignCode 啟動鏈多了
# xldr_talesrunner_hk_loader_x64.exe（以及 xcorona/x3/xnina/xmag 等 .xem 模組、
# xm.exe、EasyAntiCheat 的 treac.exe）。只清 xxd-0.xem 會漏掉新殘留，
# 啟動器仍會因 mutex（rhaon_co_kr__TalesRunnerMutex）被判「相同的程式已在進行中」。
ANTICHEAT_EXACT = {
    "xxd-0.xem", "xm.exe", "treac.exe", "xigncode.exe",
    "easyanticheat.exe", "easyanticheat_launcher.exe",
}
ANTICHEAT_SUFFIXES = (".xem",)          # XignCode 模組：x3 / xcorona / xnina / xmag / xxd…
ANTICHEAT_PREFIXES = ("xldr_",)         # XignCode 載入器：xldr_<game>_loader*.exe
TERMINATE_TIMEOUT_MS = 1500             # 溫和關閉等待時間


def _is_anticheat_proc(exe_name):
    """判斷行程名稱是否屬於反作弊／載入器殘留。"""
    n = (exe_name or "").strip().lower()
    if not n:
        return False
    if n in ANTICHEAT_EXACT:
        return True
    if n.endswith(ANTICHEAT_SUFFIXES):
        return True
    if n.startswith(ANTICHEAT_PREFIXES):
        return True
    return False


def list_processes():
    """列出所有行程 [(小寫exe名稱, pid), ...]。"""
    try:
        k = ctypes.windll.kernel32
        k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        snap = k.CreateToolhelp32Snapshot(0x2, 0)   # TH32CS_SNAPPROCESS
        if snap == wintypes.HANDLE(-1).value or not snap:
            return []
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(entry)
        procs = []
        try:
            ok = k.Process32FirstW(snap, ctypes.byref(entry))
            while ok:
                procs.append((entry.szExeFile.lower(), entry.th32ProcessID))
                ok = k.Process32NextW(snap, ctypes.byref(entry))
        finally:
            k.CloseHandle(snap)
        return procs
    except Exception:
        return []


def find_anticheat_residue():
    """回傳目前殘留的反作弊／載入器行程 [(名稱, pid), ...]。"""
    return [(name, pid) for name, pid in list_processes() if _is_anticheat_proc(name)]


def cleanup_stale_anticheat():
    """trgame.exe 已結束時，結束仍殘留的反作弊/載入器行程。

    遊戲結束後 XignCode 的 xxd-0.xem / xldr_*loader*.exe / xcorona 等
    常短暫殘留；其中任一還活著都會讓官方啟動器誤判「遊戲仍在進行中」，
    導致無法快速切換/重新啟動。此函式只在「主程式已結束」時動作，
    不碰正在運行的遊戲，安全。

    回傳：(清理數量, 說明訊息)
    """
    game_pids = list_process_pids("trgame.exe")
    if game_pids:
        return 0, "主程式仍在運行（PID %s），略過清理" % ",".join(map(str, sorted(game_pids)))

    residue = find_anticheat_residue()
    if not residue:
        return 0, "無反作弊殘留行程"

    killed = []
    for name, pid in sorted(residue, key=lambda t: (t[0], t[1])):
        h = None
        try:
            k = ctypes.windll.kernel32
            k.OpenProcess.restype = wintypes.HANDLE
            k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            # PROCESS_TERMINATE(0x1) + SYNCHRONIZE(0x100000) + QUERY_LIMITED_INFO(0x2000)
            h = k.OpenProcess(0x1 | 0x100000 | 0x2000, False, pid)
            if not h:
                killed.append("%s(PID %d, 無權限)" % (name, pid))
                continue
            k.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
            ok = k.TerminateProcess(h, 0)
            killed.append("%s(PID %d, %s)" % (name, pid, "已結束" if ok else "結束失敗"))
            if ok:
                try:
                    k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
                    k.WaitForSingleObject(h, TERMINATE_TIMEOUT_MS)
                except Exception:
                    pass
        except Exception as e:
            killed.append("%s(PID %d, 錯誤 %s)" % (name, pid, e))
        finally:
            if h:
                try:
                    ctypes.windll.kernel32.CloseHandle(h)
                except Exception:
                    pass
    if not killed:
        return 0, "無反作弊殘留行程"
    return len(killed), "已清理：" + "、".join(killed)


# ---------------------------------------------------------------
# 遊戲伺服器開服偵測（選單 [7]）—— 2026-12-16 重寫
# ---------------------------------------------------------------
# 2026-12-16 實測：lvs.talesrunner.com.hk 的 DNS 指到 210.242.202.160，
# 但該 IP 全埠不通；真正還在服務的是舊 IP 210.242.202.150（9000/9153 開）。
# 所以不能只信 DNS，也不能只信寫死 IP —— 兩邊都當候選一起探測：
#   1. 候選 IP = DNS A 記錄 + 內建已知 IP（GAME_SERVER_FALLBACK_IPS）
#   2. config.json 可用 game_server_ip / game_server_ips 強制指定（只用指定）
#   3. 埠號可用 game_server_ports 覆蓋（預設 9000, 9153）
#   4. 埠不通 → 一定沒開；埠通 → 還要看官方公告（維護期間埠照樣可連）：
#      維護時段內且未公告完成 → 維護中；已公告完成或非維護日 → 已開服
LOGIN_HOST = "lvs.talesrunner.com.hk"
GAME_SERVER_PORTS_DEFAULT = (9000, 9153)
# 已知的遊戲服 IP（DNS 有時會指到不可用的入口）。2026-12-16：.150 可用、.160 不通。
GAME_SERVER_FALLBACK_IPS = ("210.242.202.150", "210.242.202.160")
PROBE_TIMEOUT = 2.5
OFFICIAL_NEWS_URL = "http://talesrunner.com.hk/launcher/news.html"


def resolve_host_ips(host):
    """解析主機的 IPv4（A 記錄）清單，失敗回傳 []。"""
    import socket
    ips = []
    try:
        for info in socket.getaddrinfo(host, None, socket.AF_INET, socket.SOCK_STREAM):
            ip = info[4][0]
            if ip not in ips:
                ips.append(ip)
    except Exception:
        return []
    return ips


def get_game_server_ports():
    """要探測的埠號清單（config.json 的 game_server_ports 可覆蓋）。"""
    try:
        v = load_config().get("game_server_ports")
        if isinstance(v, (list, tuple)):
            ports = []
            for p in v:
                try:
                    p = int(p)
                except (TypeError, ValueError):
                    continue
                if 0 < p < 65536 and p not in ports:
                    ports.append(p)
            if ports:
                return tuple(ports)
    except Exception:
        pass
    return GAME_SERVER_PORTS_DEFAULT


def get_game_server_ips():
    """回傳要探測的遊戲服 IP 清單。

    有在 config.json 明確設定 game_server_ip / game_server_ips → 只用指定的
    （支援逗號或空白分隔多個）；否則 = lvs.talesrunner.com.hk 的 DNS A 記錄
    + 內建候選 IP（GAME_SERVER_FALLBACK_IPS），兩邊都探測。
    2026-12-16 實測 DNS 指向 .160 但該 IP 全埠不通，實際服務在 .150。
    """
    cfg = load_config()
    raw = cfg.get("game_server_ips")
    if raw is None:
        raw = cfg.get("game_server_ip")
    explicit = []
    if isinstance(raw, (list, tuple)):
        for x in raw:
            x = str(x).strip()
            if x and x not in explicit:
                explicit.append(x)
    elif isinstance(raw, str):
        for x in raw.replace(";", ",").replace(" ", ",").split(","):
            x = x.strip()
            if x and x not in explicit:
                explicit.append(x)
    if explicit:
        return explicit
    ips = []
    for ip in resolve_host_ips(LOGIN_HOST) + list(GAME_SERVER_FALLBACK_IPS):
        if ip and ip not in ips:
            ips.append(ip)
    return ips


def get_game_server_ip():
    """相容舊介面：回傳第一個要探測的 IP（沒有則空字串）。"""
    ips = get_game_server_ips()
    return ips[0] if ips else ""


def fetch_official_news(limit=4, timeout=4.0):
    """讀官方啟動器新聞頁（Big5），回傳最新公告 [(日期, 標題), ...]。"""
    import re
    import urllib.request
    try:
        req = urllib.request.Request(OFFICIAL_NEWS_URL, headers={"User-Agent": "Mozilla/5.0"})
        raw = urllib.request.urlopen(req, timeout=timeout).read()
    except Exception:
        return []
    html = None
    for enc in ("big5", "big5hkscs", "cp950"):
        try:
            html = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if html is None:
        html = raw.decode("big5", errors="replace")
    items = re.findall(r'class="font"><a[^>]*>\s*([0-9]{2}/[0-9]{2}/[0-9]{2})[　\s]*([^<]+)</a>', html)
    return [(d.strip(), re.sub(r"\s+", " ", t).strip()) for d, t in items[:limit]]


# ---------------------------------------------------------------
# 官方公告解析（開服判定用）
# ---------------------------------------------------------------
# 為何不能只看埠連通：維護期間主機照樣 ping 得到、9000/9153 也可能還在 listen，
# 只是登入會被拒。2026-12-16 上午 09:00 起維護（原定 09:00~19:00，實際 18:25 完成），
# 當時 210.242.202.150 仍是通的 → 用「埠通 = 開服」會誤報。
# 改為三段資訊交叉判斷：
#   1. 官方「更新預告」（notice.php?type=patch）內含「維護日期及時間：M月D日 HH:MM~HH:MM」
#   2. 官方「完成維護公告」（notice.php?type=system）內含「(HH:MM) 遊戲維護已經完成」
#   3. 遊戲服 TCP 埠連通性（作為前置條件：不通 → 一定沒開）
NOTICE_URL = "https://www.talesrunner.com.hk/notice/notice.php"
NOTICE_PATCH_URL = NOTICE_URL + "?type=patch"


def fetch_notice_entries(url, timeout=6.0):
    """抓官方公告頁並解析為 [{date, title, body}, ...]。頁面為 UTF-8。"""
    import html as _html
    import urllib.request
    raw = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            raw = urllib.request.urlopen(req, timeout=timeout).read()
            break
        except Exception:
            raw = None
            if attempt < 2:
                time.sleep(0.5)
    if raw is None:
        return []
    page = raw.decode("utf-8", errors="replace")
    entries = []
    parts = re.split(r'<td class="date" height="20">&nbsp;(.*?)&nbsp;</td>', page)
    for i in range(1, len(parts) - 1, 2):
        d = parts[i].strip()
        rest = parts[i + 1]
        tm = re.search(r'<td width="8">\|</td>\s*<td>\s*(.*?)\s*</td>', rest, re.S)
        if not tm:
            continue
        title = re.sub(r"<[^>]+>", " ", tm.group(1))
        title = re.sub(r"\s+", " ", _html.unescape(title)).strip()
        bm = re.search(r'<div class="notice-body">(.*?)</div>', rest, re.S)
        body = ""
        if bm:
            body = re.sub(r"<[^>]+>", " ", bm.group(1))
            body = re.sub(r"\s+", " ", _html.unescape(body)).strip()
        try:
            dt = datetime.date.fromisoformat(d)
        except ValueError:
            continue
        entries.append({"date": dt, "title": title, "body": body})
    return entries


def _resolve_notice_year(base_date, month, day):
    """公告可能年底發、維護在隔年 1 月；月份比公告小很多就進位一年。"""
    year = base_date.year
    if month < base_date.month - 6:
        year += 1
    try:
        return datetime.date(year, month, day)
    except ValueError:
        return None


def _notice_date_from_title(title, fallback):
    """公告標題含「M月D日」→ 用標題日期（跨年時沿用 fallback 年份推算）。"""
    m = re.search(r"(\d{1,2})\s*月\s*(\d{1,2})\s*日", title)
    if not m:
        return fallback
    return _resolve_notice_year(fallback, int(m.group(1)), int(m.group(2))) or fallback


def _parse_hhmm(h, m, ampm=None):
    h, m = int(h), int(m)
    if ampm:
        ap = ampm.lower()
        if ap == "pm" and h < 12:
            h += 12
        elif ap == "am" and h == 12:
            h = 0
    if not (0 <= h < 24 and 0 <= m < 60):
        return None
    return datetime.time(h, m)


def parse_maintenance_info(system_entries, patch_entries):
    """解析官方維護時段與完成時間。

    回傳 {"schedule": [...], "done": [...]}：
      schedule：{date, start: datetime, end: datetime|None, title, kind}
      done：    {date, done_at: datetime, title}
    """
    schedule = []
    done = []

    # 1) 更新預告的「維護日期及時間：12月16日(三) 09:00~19:00」
    for e in patch_entries:
        m = re.search(
            r"維護日期及時間\s*[：:]\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日"
            r"[^0-9]{0,12}(\d{1,2})\s*[:：]\s*(\d{2})\s*[~～\-–—]\s*(\d{1,2})\s*[:：]\s*(\d{2})",
            e["body"])
        if not m:
            continue
        md = _resolve_notice_year(e["date"], int(m.group(1)), int(m.group(2)))
        t1 = _parse_hhmm(m.group(3), m.group(4))
        t2 = _parse_hhmm(m.group(5), m.group(6))
        if not (md and t1 and t2):
            continue
        start = datetime.datetime.combine(md, t1)
        end = datetime.datetime.combine(md, t2)
        if end <= start:
            end += datetime.timedelta(days=1)
        schedule.append({"date": md, "start": start, "end": end,
                         "title": e["title"], "kind": "update"})

    # 2) 系統公告：完成公告 / 緊急維護 / 點數維護 / 其他維護公告
    for e in system_entries:
        t, b = e["title"], e["body"]
        if "維護" not in t and "維護" not in b:
            continue
        if "討論區" in t:
            continue
        # 完成公告：(18:25) 遊戲維護已經完成 … 可正常進入遊戲
        mc = re.search(r"[（(]\s*(\d{1,2})\s*[:：]\s*(\d{2})\s*[)）][^。]{0,20}?維護(?:已經)?完成", b)
        if mc:
            tm = _parse_hhmm(mc.group(1), mc.group(2))
            if tm:
                dd = _notice_date_from_title(t, e["date"])
                done.append({"date": dd, "done_at": datetime.datetime.combine(dd, tm), "title": t})
            continue
        if "完成" in t:
            continue
        # 未完成的維護公告：抓開始時間
        md, tm = None, None
        m2 = re.search(r"(?:將於|於)\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日[^。]{0,40}?(\d{1,2})\s*[:：]\s*(\d{2})", b)
        if m2:
            md = _resolve_notice_year(e["date"], int(m2.group(1)), int(m2.group(2)))
            tm = _parse_hhmm(m2.group(3), m2.group(4))
        else:
            m3 = re.search(r"(?:將於|於)\s*(\d{1,2})\s*[:：]\s*(\d{2})\s*(am|pm)\s*(?:進行|開始)?[^。]{0,12}維護", b, re.I)
            if m3:
                md = _notice_date_from_title(t, e["date"])
                tm = _parse_hhmm(m3.group(1), m3.group(2), m3.group(3))
        if md and tm:
            kind = "emergency" if "緊急" in t else "system"
            schedule.append({"date": md, "start": datetime.datetime.combine(md, tm), "end": None,
                             "title": t, "kind": kind})
    return {"schedule": schedule, "done": done}


def evaluate_server_state(now, info, tcp_ok):
    """綜合官方公告與埠連通性判斷是否開服。

    回傳 (is_open, state, reason)；state ∈ open / maintenance / closed
    """
    if not tcp_ok:
        return False, "closed", "遊戲伺服器連接埠不通（主機未開放或防火牆擋住）"

    schedule = info.get("schedule") or []
    done = info.get("done") or []
    done_by_date = {}
    for x in done:
        k = x["date"]
        if k not in done_by_date or x["done_at"] > done_by_date[k]:
            done_by_date[k] = x["done_at"]

    today = now.date()
    todays = [s for s in schedule if s["start"].date() == today]
    if todays:
        s = max(todays, key=lambda x: x["start"])
        done_at = done_by_date.get(today)
        if done_at and now >= done_at:
            return True, "open", "官方公告：維護已於 %s 完成（%s）" % (
                done_at.strftime("%H:%M"), s["title"])
        if now < s["start"]:
            return True, "open", "今日表定 %s 才開始維護（%s）" % (
                s["start"].strftime("%H:%M"), s["title"])
        if not s.get("end"):
            return False, "maintenance", "官方公告：%s 起維護中，尚未公告完成時間（%s）" % (
                s["start"].strftime("%H:%M"), s["title"])
        if now < s["end"]:
            return False, "maintenance", "官方公告：表定維護時段 %s~%s（%s）" % (
                s["start"].strftime("%H:%M"), s["end"].strftime("%H:%M"), s["title"])
        return False, "maintenance", "已過表定結束時間（%s），官方尚未公告維護完成，可能延長中" % s["end"].strftime("%H:%M")

    return True, "open", "今日無表定維護，且遊戲埠可連線"


def tcp_probe(host, port, timeout=PROBE_TIMEOUT):
    """TCP 連線探測，回傳 (是否連通, 狀態碼, 說明)。

    狀態碼：open / refused / timeout / dns / error
    """
    import socket
    s = None
    t0 = time.time()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(timeout)
        s.connect((host, port))
        return True, "open", "可連線 (%.2fs)" % (time.time() - t0)
    except socket.timeout:
        return False, "timeout", "連線逾時"
    except ConnectionRefusedError:
        return False, "refused", "主機回應拒絕（服務未開放）"
    except socket.gaierror as e:
        return False, "dns", "DNS 解析失敗（%s）" % e
    except OSError as e:
        return False, "error", "連線失敗（%s）" % e
    finally:
        if s:
            try:
                s.close()
            except Exception:
                pass


def check_server():
    """檢測遊戲伺服器是否已開服，回傳 True=開服 / False=未開服。"""
    out("")
    out("  ==================================================")
    out("  遊戲伺服器開服偵測（官方公告 + 埠探測）")
    out("  ==================================================")
    out("")
    out("  測的是【遊戲伺服器】，不是啟動器的更新伺服器。")
    out("")

    cfg = load_config()
    ports = get_game_server_ports()
    now = datetime.datetime.now()

    # 1) DNS 解析登入入口
    dns_ips = resolve_host_ips(LOGIN_HOST)
    if dns_ips:
        out("  [登入入口] %s -> %s（DNS 正常）" % (LOGIN_HOST, ", ".join(dns_ips)))
    else:
        out("  [登入入口] %s  DNS 解析失敗" % LOGIN_HOST)

    # 2) 決定探測對象
    ips = get_game_server_ips()
    if ips:
        src = "config.json 指定" if (cfg.get("game_server_ip") or cfg.get("game_server_ips")) else "DNS 解析 + 已知候選 IP"
        out("  [遊戲伺服器] %s（來源：%s）" % (", ".join(ips), src))
    else:
        out("  [遊戲伺服器] 無法取得 IP（DNS 失敗且未在 config.json 指定）")
    out("  [探測埠號] %s（config.json 可用 game_server_ports 覆蓋）" % ", ".join(map(str, ports)))
    out("")

    any_open = False
    any_refused = False
    any_timeout = False
    open_eps = []
    for ip in ips:
        for port in ports:
            ok, code, desc = tcp_probe(ip, port)
            out("    %-16s : %-6d %s  %s" % (ip, port, "連通" if ok else "不通", desc))
            if ok:
                any_open = True
                open_eps.append("%s:%d" % (ip, port))
            elif code == "refused":
                any_refused = True
            elif code == "timeout":
                any_timeout = True

    # 3) 官方公告：維護時段 + 完成公告
    sys_entries = fetch_notice_entries(NOTICE_URL)
    sys_entries += fetch_notice_entries(NOTICE_URL + "?type=system&year=%d&page=2" % now.year)
    patch_entries = fetch_notice_entries(NOTICE_PATCH_URL)
    info = parse_maintenance_info(sys_entries, patch_entries)
    got_notice = bool(sys_entries or patch_entries)

    out("")
    out("  [官方公告]（官網 notice.php，讀取時間 %s）" % now.strftime("%H:%M"))
    schedules = sorted(info["schedule"], key=lambda x: x["start"])
    dones = sorted(info["done"], key=lambda x: x["done_at"])
    if schedules:
        for s in schedules[-2:]:
            span = s["start"].strftime("%m-%d %H:%M")
            if s.get("end"):
                span += "~" + s["end"].strftime("%H:%M")
            out("    維護時段：%s  %s" % (span, s["title"]))
    if dones:
        for x in dones[-2:]:
            out("    完成公告：%s 維護完成  %s" % (x["done_at"].strftime("%m-%d %H:%M"), x["title"]))
    if not got_notice:
        out("    （無法取得官方公告，只能依連線狀態判斷）")
    elif not schedules and not dones:
        out("    （近期沒有維護相關公告）")

    # 4) 判定
    if not got_notice:
        is_open = any_open
        state = "open" if is_open else ("maintenance" if (any_refused or any_timeout) else "closed")
        reason = "無法取得官方公告，僅依埠連通性判斷（維護期間埠仍可能可連，結果僅供參考）"
    else:
        is_open, state, reason = evaluate_server_state(now, info, any_open)

    out("")
    out("  [判定] " + reason)
    if is_open:
        out("  [結論] ✅ 已開服（%s）—— 可以啟動遊戲。" % ", ".join(open_eps))
    elif state == "maintenance":
        out("  [結論] ⏳ 目前維護中（遊戲埠可能仍可連，但官方尚未開放）—— 請稍後再試。")
    elif not ips:
        out("  [結論] ❓ 無法解析登入入口 IP（DNS 失敗），請檢查網路或 DNS。")
    else:
        out("  [結論] ❌ 遊戲伺服器未開服（遊戲埠不通）。")

    out("")
    out("  提示：")
    out("   · 2026-12-16 起：只看「埠通不通」會誤判，改用官網「更新預告」的維護時段＋")
    out("     「完成維護公告」的完成時間，再配合埠探測。")
    out("   · 預設自動解析 %s 的 DNS，同時探測已知候選 IP，不必手動填。" % LOGIN_HOST)
    out("   · 若日後官方更換 IP 或埠，可在 config.json 加：")
    out("       \"game_server_ip\": \"1.2.3.4\"   或   \"game_server_ips\": [\"1.2.3.4\", \"5.6.7.8\"]")
    out("       \"game_server_ports\": [9000, 9153]")
    out("   · 命令列：tr_launch.py check（開服回傳 0，未開回傳 1）")
    out("")
    return is_open


def validate_game_dir(path):
    """目錄必須同時具備啟動器與更新設定檔。"""
    if not path:
        return False, "路徑為空"
    path = os.path.abspath(path)
    if not os.path.isdir(path):
        return False, "目錄不存在"
    missing = [f for f in ("talesrunner.exe", PATCH_XML_NAME, PATCH_ST_NAME)
               if not os.path.isfile(os.path.join(path, f))]
    if missing:
        return False, "缺少檔案：" + "、".join(missing)
    return True, ""


def clean_path_input(raw):
    """支援直接拖放資料夾（Windows 會加引號），並去掉多餘空白。"""
    if raw is None:
        return ""
    s = str(raw).strip()
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        s = s[1:-1]
    return s.strip().rstrip("\\/") if len(s) > 3 else s.strip()


def guess_game_dirs():
    """自動偵測常見安裝位置，只做淺層掃描，避免卡住。"""
    cands = []
    here = APP_DIR
    parent = os.path.dirname(here)
    for base in (here, parent):
        for name in ("TalesRunner", "TalesRunnerHK", "跑Online", "跑 Online", "TalesRunner_HK"):
            cands.append(os.path.join(base, name))
    for drive in "CDEFGH":
        root = drive + ":\\"
        if not os.path.isdir(root):
            continue
        cands.append(os.path.join(root, "TalesRunner"))
        try:
            for d in os.listdir(root):
                p = os.path.join(root, d)
                if os.path.isdir(p):
                    for name in ("TalesRunner", "跑Online", "TalesRunnerHK"):
                        cands.append(os.path.join(p, name))
        except Exception:
            pass
    seen, valid = set(), []
    for c in cands:
        c = os.path.abspath(c)
        if c.lower() in seen:
            continue
        seen.add(c.lower())
        ok, _ = validate_game_dir(c)
        if ok:
            valid.append(c)
    return valid


def choose_game_dir(prefill=None):
    """引導使用者自行選擇遊戲目錄。"""
    out("")
    out("  ========== 設定跑 Online 安裝目錄 ==========")
    out("")
    guesses = guess_game_dirs()
    if guesses:
        out("  偵測到以下可能的安裝目錄：")
        for i, g in enumerate(guesses, 1):
            out("    [%d] %s" % (i, g))
        out("")
        out("  輸入序號採用，或直接貼上／拖入其他目錄後按 Enter。")
    else:
        out("  未自動偵測到安裝目錄，請直接貼上或拖入資料夾後按 Enter。")
    out("  （目錄內需有 talesrunner.exe、patch.xml、patch.st）")
    out("  輸入 q 可取消。")
    if prefill:
        out("  附帶路徑：%s" % prefill)
    out("")
    try:
        ans = clean_path_input(input("  請輸入："))
    except (EOFError, KeyboardInterrupt):
        return ""
    if not ans and prefill:
        ans = prefill
    if ans.lower() in ("q", "quit", "exit"):
        return ""
    if ans.isdigit() and guesses and 1 <= int(ans) <= len(guesses):
        ans = guesses[int(ans) - 1]
    ok, why = validate_game_dir(ans)
    if not ok:
        out("  [錯誤] %s" % why)
        return ""
    target = os.path.abspath(ans)
    save_config(target)
    out("  [完成] 已設定遊戲目錄：%s" % target)
    out("         設定已儲存至 config.json，下次執行不必再選。")
    return target


def resolve_game_dir(prefill=None, allow_prompt=True):
    """決定遊戲目錄：命令列 > 設定檔 > 引導選擇。"""
    saved = clean_path_input(load_config().get("game_dir", ""))
    for c in (prefill, saved):
        c = clean_path_input(c)
        if not c:
            continue
        ok, _ = validate_game_dir(c)
        if ok:
            save_config(c)
            return c
    if not allow_prompt:
        return ""
    return choose_game_dir(prefill=prefill)


# ---------------------------------------------------------------
# 更新伺服器字串（從該終端實際的設定檔動態讀取，避免寫死）
# ---------------------------------------------------------------
def discover_hosts():
    global HOST_XML, HOST_ST
    HOST_XML, HOST_ST = DEFAULT_HOST, DEFAULT_HOST
    try:
        txt = open(os.path.join(GAME_DIR, PATCH_XML_NAME), "rb").read().decode("utf-8-sig", errors="replace")
        m = re.search(r'<patch[^>]*\bhost\s*=\s*["\']([^"\']+)["\']', txt, re.I)
        if m:
            HOST_XML = m.group(1).strip()
    except Exception:
        pass
    try:
        raw = open(os.path.join(GAME_DIR, PATCH_ST_NAME), "rb").read()
        for enc in ("utf-16", "utf-8-sig", "cp950"):
            try:
                m = re.search(r'^\s*7\s*=\s*(\S+)', raw.decode(enc), re.M)
                if m:
                    HOST_ST = m.group(1).strip()
                    break
            except UnicodeDecodeError:
                continue
    except Exception:
        pass


def replace_bytes(data, old_bytes, new_bytes):
    if not old_bytes or old_bytes not in data:
        return data, 0
    return data.replace(old_bytes, new_bytes), data.count(old_bytes)


def config_files():
    return [os.path.join(GAME_DIR, PATCH_XML_NAME),
            os.path.join(GAME_DIR, PATCH_ST_NAME)]


def ensure_backup():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    for p in config_files():
        if not os.path.isfile(p):
            continue
        dst = os.path.join(BACKUP_DIR, os.path.basename(p) + ".orig")
        if not os.path.exists(dst):
            shutil.copy2(p, dst)
            out("  [備份] %s" % os.path.basename(p))


def apply_skip():
    """把更新伺服器指向 127.0.0.1，讓官方內建的『繼續遊戲』分支出現。"""
    discover_hosts()
    pairs = [(PATCH_XML_NAME, HOST_XML, "utf-8"),
             (PATCH_ST_NAME, HOST_ST, "utf-16le")]
    changed = 0
    for name, host, enc in pairs:
        p = os.path.join(GAME_DIR, name)
        if not os.path.isfile(p) or not host:
            continue
        raw = open(p, "rb").read()
        data = raw
        for e in (enc, "utf-8", "utf-16le"):
            try:
                ob, nb = host.encode(e), FAKE_HOST.encode(e)
            except Exception:
                continue
            data, n = replace_bytes(data, ob, nb)
            changed += n
        if data != raw:
            open(p, "wb").write(data)
            out("  [改寫] %s → 更新伺服器指向 %s" % (name, FAKE_HOST))
    if not changed:
        out("  [提示] 未找到更新伺服器字串，可能已處於跳過狀態。")
    out("  [檢查] patch.xml 使用：%s ；patch.st 使用：%s" % (HOST_XML, HOST_ST))
    return changed


# ---------------------------------------------------------------
# 本地假更新伺服器（127.0.0.1:80 迷你應答器）
# ---------------------------------------------------------------
# 啟動器更新檢查會連 http://<patch host>/<path>filelist.txt；patch host 已改為
# 127.0.0.1。若 127.0.0.1:80 沒有程式監聽（例如沒開 302 等本地代理），Windows 上
# 這個連線會卡約 18~20 秒才逾時失敗，之後才彈「更新程式失敗」→ 啟動被拖慢。
# 若該埠已被其他程式（如 302）佔用，對方會立刻回應，維持原狀即可。
# 這裡在埠空閒時自己起一個迷你 TCP 應答器：收到任何請求就回 HTTP 404 +
# Content-Length: 0（實測啟動器約 1 秒內就跳「更新程式失敗」並走「繼續遊戲」分支）。
FAKE_SERVER_PORT = 80


def start_fake_patch_server(host=FAKE_HOST, port=FAKE_SERVER_PORT):
    """若 host:port 可綁定，起迷你應答執行緒。回傳 dict（可 .stop）或 None。"""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if os.name == "nt":
            # 不與其他程式共用埠：若 302 已佔用 127.0.0.1:80，bind 會直接失敗（預期）
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        s.bind((host, port))
        s.listen(8)
        s.settimeout(0.3)
    except OSError:
        try:
            s.close()
        except Exception:
            pass
        return None

    stop = threading.Event()

    def _serve():
        while not stop.is_set():
            try:
                c, _ = s.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            try:
                c.settimeout(0.5)
                try:
                    c.recv(2048)
                except Exception:
                    pass
                c.sendall(b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            except Exception:
                pass
            finally:
                try:
                    c.close()
                except Exception:
                    pass
        try:
            s.close()
        except Exception:
            pass

    th = threading.Thread(target=_serve, daemon=True)
    th.start()
    return {"thread": th, "stop": stop, "sock": s}


def stop_fake_patch_server(srv):
    if not srv:
        return
    try:
        srv["stop"].set()
    except Exception:
        pass
    try:
        srv["sock"].close()
    except Exception:
        pass


def restore():
    if not os.path.isdir(BACKUP_DIR):
        out("  [提示] 沒有備份，無需還原。")
        return
    for p in config_files():
        dst = os.path.join(BACKUP_DIR, os.path.basename(p) + ".orig")
        if os.path.isfile(dst):
            shutil.copy2(dst, p)
            out("  [還原] %s" % os.path.basename(p))


def status():
    out("  遊戲目錄：%s" % (GAME_DIR or "（尚未設定）"))
    if not GAME_DIR:
        return
    for p in config_files():
        name = os.path.basename(p)
        if not os.path.isfile(p):
            out("  %-12s 檔案不存在" % name)
            continue
        raw = open(p, "rb").read()
        skipped = (FAKE_HOST.encode("utf-8") in raw or
                   FAKE_HOST.encode("utf-16le") in raw)
        out("  %-12s %s" % (name, "跳過更新狀態（已改寫）" if skipped else "原始狀態"))
    out("  備份目錄：%s（%s）" % (BACKUP_DIR, "存在" if os.path.isdir(BACKUP_DIR) else "不存在"))
    out("  自動還原：%d 秒（遊戲啟動或按任意鍵可提前）" % get_restore_delay())


# ---------------------------------------------------------------
# Big5 解碼：內建 Locale Remulator（LGPL-3.0，lr/ 目錄）
# 上游倉庫：https://github.com/InWILL/Locale_Remulator（作者 InWILL，LGPL-3.0）
# 本工具原樣內附其發行版元件（lr/ 含 LICENSE），未修改其程式碼；
# 用途：把行程樹的 ANSI 代碼頁模擬為 CP950（香港繁體）以免簡中系統下亂碼。
# ---------------------------------------------------------------
# 系統在簡中非 Unicode 環境（ACP=936）時，遊戲把 Big5 文字按 ANSI(CP_ACP)
# 解成 Unicode 會變亂碼。lr/ 放 Locale Remulator 的 x64 元件與 HK 檔案
# （CodePage 950 / LCID 3076），由 LRProc.exe 用 Detours 把 LRHookx64.dll
# 注入 talesrunner.exe，並自動傳播到後續子行程（xldr 載入器 → trgame.exe），
# 該行程樹的 GetACP/MultiByteToWideChar 等會被改寫為 950 → Big5 正確解碼。
# 系統 ACP 已是 950、或 config.json 設 "locale_hook": false 時走直接啟動。
LR_DIR = os.path.join(APP_DIR, "lr")
LR_PROC = os.path.join(LR_DIR, "LRProc.exe")
LR_HK_GUID = "464cbe2a-d6ab-4217-8a23-86920ae19fac"   # LRConfig.xml：Run in HK（950/3076）
# 注意：LRHookx32.dll 不能省。遊戲進程樹裡有 32 位子行程（反作弊/更新器），
# x64 鉤子遇到 32 位元子行程時會用系統的 rundll32 去拉起「同目錄的 x32 版」
# 注入；少了它會跳出「RunDLL 找不到指定的模組」對話框把流程卡死。
LR_REQUIRED = ("LRProc.exe", "LRHookx64.dll", "LRHookx32.dll",
               "LRSubMenus.dll", "SharpShell.dll",
               "System.Drawing.Common.dll", "LRConfig.xml")


def locale_hook_available():
    return all(os.path.isfile(os.path.join(LR_DIR, name)) for name in LR_REQUIRED)


def _is_ascii_path(p):
    try:
        p.encode("ascii")
        return True
    except UnicodeEncodeError:
        return False


_LR_RUNTIME_CACHE = {}


def _prepare_lr_runtime():
    """回傳實際要執行的 LRProc.exe 路徑；失敗回傳 None。

    LRProc/LRHook 內部是用 ANSI 版 API 傳 DLL 路徑（GetModuleFileNameA、
    StringToHGlobalAnsi），再被它自己掛的 CP950 代碼頁轉換處理。若 lr 目錄
    路徑含中文（例如把資料夾放在桌面並改成中文名），32 位注入時路徑
    會被轉成亂碼，rundll32 就跳出「RunDLL 啟動 …\\lr\\LRHookx32.dll 時
    出現問題／找不到指定的模組」（對話框裡的路徑是 ÀÜOnline_… 這種亂碼）
    並卡住啟動。因此只要目前路徑含非 ASCII 字元，就把 lr/ 複製到純英文的
    暫存目錄再執行，從根本上避開這個編碼問題。
    """
    if _is_ascii_path(LR_DIR):
        return LR_PROC
    cached = _LR_RUNTIME_CACHE.get("exe")
    if cached and os.path.isfile(cached):
        return cached
    import tempfile
    cands = []
    try:
        t = tempfile.gettempdir()
        if t:
            cands.append(os.path.join(t, "TRSkipLauncher_lr"))
    except Exception:
        pass
    sd = os.environ.get("SystemDrive", "C:") or "C:"
    cands.append(os.path.join(sd + "\\", "ProgramData", "TRSkipLauncher_lr"))
    cands.append(os.path.join(sd + "\\", "Users", "Public", "TRSkipLauncher_lr"))
    for d in cands:
        if not _is_ascii_path(d):
            continue
        try:
            os.makedirs(d, exist_ok=True)
            for name in LR_REQUIRED:
                src = os.path.join(LR_DIR, name)
                dst = os.path.join(d, name)
                if not os.path.isfile(dst) or os.path.getsize(dst) != os.path.getsize(src):
                    with open(src, "rb") as fi, open(dst, "wb") as fo:
                        fo.write(fi.read())
            exe = os.path.join(d, "LRProc.exe")
            if os.path.isfile(exe):
                _LR_RUNTIME_CACHE["exe"] = exe
                return exe
        except Exception:
            continue
    return None


def run_launcher():
    exe = os.path.join(GAME_DIR, "talesrunner.exe")
    hook = True
    try:
        hook = bool(load_config().get("locale_hook", True))
    except Exception:
        pass
    if hook:
        try:
            acp = ctypes.windll.kernel32.GetACP()
        except Exception:
            acp = 0
        if acp == 950:
            out("  [編碼] 系統 ANSI 代碼頁已是 950（Big5），不需額外解碼鉤子。")
        elif not locale_hook_available():
            out("  [警告] 找不到 lr/ 的 Locale Remulator 元件，改為直接啟動（Big5 文字可能亂碼）。")
        else:
            lr_proc = _prepare_lr_runtime()
            if not lr_proc:
                out("  [警告] 工具路徑含非 ASCII 字元且無法複製 lr 到暫存目錄，改為直接啟動（Big5 文字可能亂碼）。")
            else:
                if os.path.dirname(lr_proc) != LR_DIR:
                    out("  [提示] 工具路徑含非 ASCII 字元（%s）" % APP_DIR)
                    out("  [提示] 已把 lr/ 暫存到純英文路徑：%s" % os.path.dirname(lr_proc))
                out("  [編碼] 經 Locale Remulator 啟動並強制 CP950（Big5），避免簡中系統下亂碼。")
                out("  [啟動] %s" % exe)
                try:
                    p = subprocess.Popen([lr_proc, LR_HK_GUID, exe], cwd=GAME_DIR, close_fds=True)
                    # LRProc 只負責建立注入後的子行程後即結束；等它收尾才能確認是否成功
                    try:
                        rc = p.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        rc = 0
                    if rc == 0:
                        return p
                    out("  [警告] Locale Remulator 啟動失敗（rc=%s），改為直接啟動。" % rc)
                except Exception as e:
                    out("  [警告] Locale Remulator 啟動異常：%s，改為直接啟動。" % e)
    out("  [啟動] %s" % exe)
    try:
        return subprocess.Popen([exe], cwd=GAME_DIR, close_fds=True)
    except Exception as e:
        out("  [錯誤] 啟動失敗：%s" % e)
        return None


# ---------------------------------------------------------------
# 自動確認「更新程式失敗(要繼續進行遊戲嗎?)」視窗
# ---------------------------------------------------------------
AUTO_CONFIRM_PRESSES = 2      # 啟動器會連續跳出兩個，各按一次 Enter
AUTO_CONFIRM_TIMEOUT = 90.0   # 最多等這麼久（實測第二個可能到 30 秒後才出現）


def _fg_window_info():
    """回傳前景視窗 (hwnd, 類名, 標題, PID)。"""
    u = ctypes.windll.user32
    hwnd = u.GetForegroundWindow()
    if not hwnd:
        return 0, "", "", 0
    cls = ctypes.create_unicode_buffer(64)
    u.GetClassNameW(hwnd, cls, 64)
    n = u.GetWindowTextLengthW(hwnd)
    title = ctypes.create_unicode_buffer(n + 1)
    u.GetWindowTextW(hwnd, title, n + 1)
    pid = wintypes.DWORD()
    u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return hwnd, cls.value, title.value, pid.value


def _send_enter():
    """送出 Enter（keybd_event，本機實測有效；SendInput 在此環境會被過濾）。"""
    u = ctypes.windll.user32
    u.keybd_event(0x0D, 0, 0, 0)
    try:
        time.sleep(0.05)
    finally:
        u.keybd_event(0x0D, 0, 2, 0)


def auto_confirm_update_fail(presses=AUTO_CONFIRM_PRESSES, timeout=AUTO_CONFIRM_TIMEOUT):
    """自動按 Enter 確認啟動器的「更新程式失敗，要繼續進行遊戲嗎?」視窗。

    只在「前景視窗是對話框(#32770)或屬於啟動器/遊戲行程」時才送 Enter，
    避免誤按到其他程式。回傳實際按下次數。
    """
    pressed = 0
    t0 = time.time()
    last_press = 0.0
    last_refresh = 0.0
    targets = set()
    while time.time() - t0 < timeout and pressed < presses:
        now = time.time()
        if now - last_refresh > 1.0:
            try:
                targets = (set(list_process_pids("talesrunner.exe"))
                           | set(list_process_pids("trgame.exe")))
            except Exception:
                targets = set()
            last_refresh = now
        hwnd, cls, title, pid = _fg_window_info()
        # 主視窗（class 也是 #32770、標題「跑Online」）不是彈窗，不能按；否則在
        # 302 未開、Error! 視窗要等 ~19 秒才出的情況下，兩次按鍵次數會先被主視窗
        # 耗光，真正的「更新程式失敗」視窗出來後就沒有人按，流程卡住。
        is_main = title.strip().lower().startswith("跑online")
        is_dialog = (not is_main) and ((cls == "#32770") or ("更新" in title))
        if hwnd and pid in targets and is_dialog and now - last_press > 1.2:
            _send_enter()
            pressed += 1
            last_press = time.time()
            out("    [自動確認] 已按 Enter 確認第 %d 個更新失敗視窗" % pressed)
            time.sleep(0.6)
        else:
            time.sleep(0.15)
    if pressed:
        out("    [自動確認] 共確認 %d 個視窗" % pressed)
    return pressed


def start_auto_confirm(presses=AUTO_CONFIRM_PRESSES, timeout=AUTO_CONFIRM_TIMEOUT):
    """在背景執行自動確認，不影響還原倒數。"""
    th = threading.Thread(target=auto_confirm_update_fail,
                          args=(presses, timeout), daemon=True)
    th.start()
    return th


def do_skip(wait_s=None, prompt=True):
    """改寫設定 → 啟動官方啟動器 → 等待後自動還原。

    prompt=False 時不詢問自動登入（由呼叫者自行接續，例如帳號選單）。

    提前還原條件（任一成立即還原）：
      1. 偵測到新的 trgame.exe 行程（使用者已點「是」進入遊戲）
      2. 使用者按任意鍵
      3. 倒數時間到（預設 12 秒，可由 config.json 自訂）
    """
    if wait_s is None:
        wait_s = get_restore_delay()
    try:
        wait_s = int(wait_s)
    except (TypeError, ValueError):
        wait_s = RESTORE_DELAY_DEFAULT
    wait_s = max(RESTORE_DELAY_MIN, min(RESTORE_DELAY_MAX, wait_s))

    # 啟動前先清理反作弊殘留（只在主程式已結束時動作）
    out("  [檢查] 反作弊行程殘留 ...")
    n, info = cleanup_stale_anticheat()
    out("    " + info)

    ensure_backup()
    applied = False
    fake_srv = None
    reason = "倒數時間到"
    try:
        applied = True
        apply_skip()
        before_pids = snapshot_game_pids()
        fake_srv = start_fake_patch_server()
        if fake_srv:
            out("  [更新服] 已在本機 %s:%d 啟動假更新應答（立即回失敗，免等逾時）"
                % (FAKE_HOST, FAKE_SERVER_PORT))
        else:
            out("  [更新服] %s:%d 已有其他程式在監聽（例如 302），直接沿用" % (FAKE_HOST, FAKE_SERVER_PORT))
        out("")
        out("  正在啟動官方啟動器 talesrunner.exe …")
        out("  「更新程式失敗(要繼續進行遊戲嗎?)」會自動按 Enter 確認（兩個）。")
        out("  最慢 %d 秒後自動還原設定；遊戲啟動或按任意鍵時會提前還原。" % wait_s)
        out("  （還原只影響更新設定，不影響已進入的遊戲）")
        out("")
        p = run_launcher()
        if p is None:
            reason = "啟動器無法啟動"
            return 3
        # 背景自動確認更新失敗視窗（不影響下方還原倒數）
        start_auto_confirm()

        deadline = time.time() + wait_s
        last_shown = -1
        while True:
            left = deadline - time.time()
            if left <= 0:
                break
            # 1) 使用者按任意鍵立即還原
            try:
                if msvcrt.kbhit():
                    msvcrt.getwch()
                    reason = "使用者按鍵"
                    break
            except Exception:
                pass
            # 2) 遊戲已啟動，緩衝數秒後還原
            if game_process_started(before_pids):
                out("    偵測到遊戲已啟動，%d 秒後還原設定 …" % GAME_GRACE_SEC)
                time.sleep(GAME_GRACE_SEC)
                reason = "遊戲已啟動"
                break
            sec = int(left) + 1
            if sec != last_shown and (sec <= 3 or sec % 5 == 0):
                out("    還原倒數 %d 秒 …" % sec)
                last_shown = sec
            time.sleep(0.25)
    except KeyboardInterrupt:
        out("")
        reason = "收到中斷（Ctrl+C）"
        raise
    finally:
        if applied:
            out("  [還原原因] %s" % reason)
            restore()
            stop_fake_patch_server(fake_srv)
            status()
    out("")
    out("  [完成] 設定已還原，下次啟動恢復官方正常更新檢查。")

    # 遊戲啟動後询问是否要自動登入（可選，默認不影響原流程）
    if prompt:
        try:
            if game_process_started(before_pids) or list_process_pids("trgame.exe"):
                import tr_autologin
                tr_autologin.post_launch_prompt()
        except Exception as e:
            out("  [提示] 自動登入模組不可用：%s" % e)
    return 0


# ---------------------------------------------------------------
# 選單（僅保留安全選項）
# ---------------------------------------------------------------
def do_menu():
    line = "=" * 60
    while True:
        out("")
        out(line)
        out("  TRSkipLauncher ｜ 跑 Online (HK) 跳過更新啟動器")
        out("  遊戲目錄：" + (GAME_DIR or "（尚未設定）"))
        out(line)
        out("")
        out("  [1] 跳過更新並啟動  <建議>")
        out("      走官方內建「更新程式失敗 — 要繼續進行遊戲嗎?」分支")
        out("      彈窗點「是」直接進入遊戲；設定最慢 %d 秒自動還原，帳號安全" % get_restore_delay())
        out("      遊戲啟動或按任意鍵時會提前還原")
        out("")
        out("  [2] 檢視目前狀態")
        out("  [3] 立即還原設定為官方原始狀態")
        out("  [4] 變更遊戲目錄")
        out("  [5] 使用說明")
        out("  [6] 調整自動還原秒數（目前 %d 秒）" % get_restore_delay())
        out("  [7] 檢測遊戲是否已開服（遊戲伺服器連通，非更新服）")
        out("  [8] 帳號管理（新增/修改/自動登入）")
        out("  [0] 離開")
        out("")
        try:
            ch = input("  請輸入序號並按 Enter：").strip()
        except EOFError:
            return 0
        except KeyboardInterrupt:
            out("")
            out("  [中斷] 已返回主選單。")
            continue
        if ch == "0":
            return 0
        try:
            if ch == "1":
                if not GAME_DIR:
                    out("  [提示] 請先設定遊戲目錄（選項 4）。")
                else:
                    do_skip()
            elif ch == "2":
                status()
            elif ch == "3":
                restore()
                status()
            elif ch == "4":
                if choose_game_dir():
                    discover_hosts()
            elif ch == "5":
                show_help()
            elif ch == "6":
                change_restore_delay()
            elif ch == "7":
                check_server()
            elif ch == "8":
                try:
                    import tr_autologin
                    tr_autologin.account_menu()
                except Exception as e:
                    out("  [錯誤] 自動登入模組不可用：%s" % e)
            else:
                out("  [提示] 無效序號，請重新輸入。")
                continue
        except KeyboardInterrupt:
            # Ctrl+C 只中止目前操作（do_skip 的 finally 已還原設定），回到初始選單
            out("")
            out("  [中斷] 已取消目前操作，返回主選單。")
            continue
        try:
            input("\n  按 Enter 返回選單 …")
        except EOFError:
            return 0
        except KeyboardInterrupt:
            out("")
            out("  [中斷] 已返回主選單。")
            continue


def change_restore_delay():
    """讓使用者自行調整自動還原秒數。"""
    cur = get_restore_delay()
    out("")
    out("  目前自動還原秒數：%d 秒（可設定 %d～%d）" %
        (cur, RESTORE_DELAY_MIN, RESTORE_DELAY_MAX))
    out("  啟動器在啟動初期就讀完更新設定，因此不必等太久；")
    out("  若你的電腦較慢、啟動器較晚才讀檔，可調高秒數。")
    out("  直接按 Enter 取消。")
    try:
        ans = input("  請輸入新秒數：").strip()
    except (EOFError, KeyboardInterrupt):
        return
    if not ans:
        out("  [取消] 維持 %d 秒。" % cur)
        return
    try:
        v = int(ans)
    except ValueError:
        out("  [錯誤] 請輸入數字。")
        return
    if v < RESTORE_DELAY_MIN or v > RESTORE_DELAY_MAX:
        out("  [錯誤] 請輸入 %d～%d 之間的數字。" %
            (RESTORE_DELAY_MIN, RESTORE_DELAY_MAX))
        return
    set_restore_delay(v)
    out("  [完成] 自動還原秒數已設為 %d 秒，並儲存至 config.json。" % v)


def show_help():
    out("")
    out("  【使用說明】")
    out("  · 本工具只短暫改寫 patch.xml 與 patch.st 中的更新伺服器位址，")
    out("    讓官方啟動器跳出「要繼續進行遊戲嗎?」，點「是」即可略過更新。")
    out("  · 設定最慢 %d 秒自動還原（選單 [6] 可調整），不更動任何 exe / dll，" % get_restore_delay())
    out("    反作弊鏈完整。")
    out("  · 遊戲一啟動、或按下任意鍵，都會提前還原，不必等完倒數。")
    out("  · 也可直接編輯 config.json 的 \"restore_delay\" 欄位自訂秒數。")
    out("  · 首次使用請用選項 [4] 指定遊戲安裝目錄，設定會存進 config.json。")
    out("  · 也可把遊戲資料夾直接拖到「啟動.bat」上，會自動帶入路徑。")
    out("  · 若啟動器顯示「相同的程式已經在進行中」，本工具會在主程式已結束時")
    out("    自動清理殘留的反作弊／載入器行程（xxd-0.xem、xldr_*loader*.exe、")
    out("    xcorona/x3/xnina/xmag 等 .xem、xm.exe、treac.exe），免得誤判遊戲仍在執行。")
    out("  · 選單 [7] 可檢測遊戲伺服器是否開服（不同於更新伺服器），")
    out("    維護日不必進啟動器就能判斷。會自動解析 %s 的 DNS，" % LOGIN_HOST)
    out("    預設探測 9000/9153 埠，並附上官方最新公告；IP/埠變更時可在 config.json")
    out("    用 \"game_server_ip\" 或 \"game_server_ports\" 覆蓋。")
    out("  · 支援簡體、繁體或其他非 Unicode 語系，不需安裝 Python。")
    out("  · 內附可攜式 Python 執行環境，複製整個資料夾即可在其它電腦使用。")


def _main():
    fix_console()
    argv = sys.argv[1:]

    prefill = ""
    if "--game-dir" in argv:
        i = argv.index("--game-dir")
        if i + 1 < len(argv):
            prefill = clean_path_input(argv[i + 1])
        del argv[i:i + 2]
    drag = ""
    if argv and os.path.isdir(clean_path_input(argv[0])):
        drag = clean_path_input(argv.pop(0))

    mode = (argv[0] if argv else "menu").lower()
    args = argv[1:]

    if mode in ("help", "-h", "--help"):
        show_help()
        return 0
    if mode == "error":
        out("")
        out("  [錯誤] 程式結束代碼：%s" % (args[0] if args else "未知"))
        out("  可能原因：遊戲目錄設定無效、檔案權限不足，或啟動器無法啟動。")
        out("  本次未更動任何檔案。請截取此視窗畫面，或執行「還原設定.bat」復原。")
        out("")
        return 0
    if mode == "hold":
        out("")
        try:
            input("  按 Enter 關閉視窗 …")
        except (EOFError, KeyboardInterrupt):
            pass
        return 0
    if mode == "set-path":
        target = clean_path_input(args[0]) if args else (drag or prefill)
        if target:
            ok, why = validate_game_dir(target)
            if not ok:
                out("  [錯誤] %s" % why)
                target = ""
        if not target:
            target = choose_game_dir(prefill=drag or prefill or None)
        else:
            save_config(target)
            out("  [完成] 已設定遊戲目錄：%s" % target)
        if target:
            discover_hosts()
            status()
            return 0
        return 1

    # check 模式只測網路，不需遊戲目錄
    if mode == "check":
        discover_hosts()
        ok = check_server()
        return 0 if ok else 1
    # accounts 模式只管理帳號，不需遊戲目錄
    if mode == "accounts":
        try:
            import tr_autologin
            tr_autologin.account_menu()
        except Exception as e:
            out("  [錯誤] 自動登入模組不可用：%s" % e)
        return 0

    global GAME_DIR
    GAME_DIR = resolve_game_dir(prefill=drag or prefill or None,
                                allow_prompt=(mode in ("menu", "skip")))
    if not GAME_DIR:
        out("  [中止] 尚未設定有效的遊戲目錄，未更動任何檔案。")
        if mode == "menu":
            try:
                input("\n  按 Enter 離開 …")
            except (EOFError, KeyboardInterrupt):
                pass
        return 2
    discover_hosts()

    if mode == "menu":
        while True:
            try:
                return do_menu()
            except KeyboardInterrupt:
                out("")
                out("  [中斷] 已返回主選單。")
    if mode == "status":
        status()
        return 0
    if mode == "restore":
        restore()
        status()
        return 0
    if mode == "skip":
        try:
            wait_s = int(args[0]) if args else get_restore_delay()
        except ValueError:
            wait_s = get_restore_delay()
        return do_skip(wait_s)

    out("  [錯誤] 未知指令：%s" % mode)
    out(__doc__)
    return 1


def main():
    """程式入口：Ctrl+C（中斷訊號）時乾淨結束，不印 Traceback。"""
    try:
        return _main()
    except KeyboardInterrupt:
        out("")
        out("  [中斷] 已收到 Ctrl+C，程式結束。")
        return 0


if __name__ == "__main__":
    sys.exit(main())
