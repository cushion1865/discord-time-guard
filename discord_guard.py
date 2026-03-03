"""
discord_guard.py — Discord 起動制限スクリプト（システムトレイ版）

許可時間帯以外に Discord.exe が起動していたら強制終了する。
タスクバーのトレイアイコンから一時停止・再開が可能。

起動方法:
  python discord_guard.py

Windows タスクスケジューラへの登録:
  - トリガー: ログオン時
  - 操作: pythonw C:\\path\\to\\discord_guard.py  (ウィンドウを出さない)
  - 全般: 最上位の特権で実行
"""
import json
import logging
import os
import sys
import threading
import time
from datetime import datetime, timezone, timedelta

import psutil
import pystray
from PIL import Image, ImageDraw

from settings_window import SettingsWindow

# ────────────────────────────────────────────
# 設定
# ────────────────────────────────────────────
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")
DISCORD_PROCESS_NAME = "Discord.exe"
CHECK_INTERVAL_SECONDS = 30
JST = timezone(timedelta(hours=9))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(
            os.path.join(os.path.dirname(__file__), "guard.log"),
            encoding="utf-8",
        ),
    ],
)
logger = logging.getLogger(__name__)


# ────────────────────────────────────────────
# 状態管理
# ────────────────────────────────────────────
class GuardState:
    """スレッドセーフなガード状態"""

    def __init__(self):
        self._lock = threading.Lock()
        self._paused = False
        self._resume_at: datetime | None = None  # タイマー一時停止の終了時刻

    @property
    def paused(self) -> bool:
        with self._lock:
            # タイマーが切れていたら自動再開
            if self._paused and self._resume_at:
                if datetime.now(JST) >= self._resume_at:
                    self._paused = False
                    self._resume_at = None
                    logger.info("タイマー終了 — ガード再開")
            return self._paused

    def pause(self, hours: float | None = None):
        with self._lock:
            self._paused = True
            if hours:
                self._resume_at = datetime.now(JST) + timedelta(hours=hours)
                logger.info(f"ガード一時停止: {hours}時間 (再開: {self._resume_at.strftime('%H:%M')})")
            else:
                self._resume_at = None
                logger.info("ガード一時停止: 手動解除まで")

    def resume(self):
        with self._lock:
            self._paused = False
            self._resume_at = None
            logger.info("ガード再開")

    def remaining_minutes(self) -> int | None:
        """タイマー一時停止の残り分数。手動停止の場合は None"""
        with self._lock:
            if self._resume_at:
                delta = self._resume_at - datetime.now(JST)
                return max(0, int(delta.total_seconds() / 60))
            return None


state = GuardState()


# ────────────────────────────────────────────
# 許可時間判定
# ────────────────────────────────────────────
def load_allowed_times() -> list[dict]:
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
        return config.get("guard", {}).get("allowed_times", [])
    except Exception as e:
        logger.error(f"config.json の読み込み失敗: {e}")
        return []


def is_allowed_now() -> bool:
    allowed_times = load_allowed_times()
    if not allowed_times:
        return True

    now = datetime.now(JST)
    now_minutes = now.hour * 60 + now.minute

    for slot in allowed_times:
        sh, sm = map(int, slot["start"].split(":"))
        eh, em = map(int, slot["end"].split(":"))
        if (sh * 60 + sm) <= now_minutes < (eh * 60 + em):
            return True
    return False


def get_next_allowed_time() -> str:
    allowed_times = load_allowed_times()
    if not allowed_times:
        return "未設定"

    now = datetime.now(JST)
    now_minutes = now.hour * 60 + now.minute
    candidates = sorted(
        (int(s["start"].split(":")[0]) * 60 + int(s["start"].split(":")[1]), s["start"])
        for s in allowed_times
    )
    for mins, label in candidates:
        if mins > now_minutes:
            return label
    return candidates[0][1] if candidates else "未設定"


# ────────────────────────────────────────────
# プロセス操作
# ────────────────────────────────────────────
def find_discord_processes() -> list[psutil.Process]:
    found = []
    for proc in psutil.process_iter(["name", "pid"]):
        try:
            if proc.info["name"] == DISCORD_PROCESS_NAME:
                found.append(proc)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return found


def kill_discord():
    for proc in find_discord_processes():
        try:
            proc.kill()
            logger.info(f"Discord を強制終了 (PID={proc.pid})")
        except (psutil.NoSuchProcess, psutil.AccessDenied) as e:
            logger.warning(f"終了失敗 (PID={proc.pid}): {e}")


# ────────────────────────────────────────────
# システムトレイアイコン生成
# ────────────────────────────────────────────
ICON_SIZE = 64
COLOR_ACTIVE = "#2ECC71"   # 緑: ガード有効
COLOR_PAUSED = "#E74C3C"   # 赤: 一時停止中
COLOR_ALLOWED = "#3498DB"  # 青: 許可時間内


def make_icon(color: str) -> Image.Image:
    """指定色の丸アイコンを生成する"""
    img = Image.new("RGBA", (ICON_SIZE, ICON_SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    margin = 4
    draw.ellipse(
        [margin, margin, ICON_SIZE - margin, ICON_SIZE - margin],
        fill=color,
    )
    return img


# ────────────────────────────────────────────
# トレイメニュー構築
# ────────────────────────────────────────────
def build_menu(tray_icon: pystray.Icon):
    """現在の状態に合わせてメニューを再構築する"""

    def pause_manual(icon, item):
        state.pause()
        update_tray(icon)

    def pause_1h(icon, item):
        state.pause(hours=1)
        update_tray(icon)

    def pause_2h(icon, item):
        state.pause(hours=2)
        update_tray(icon)

    def pause_4h(icon, item):
        state.pause(hours=4)
        update_tray(icon)

    def resume(icon, item):
        state.resume()
        update_tray(icon)

    def open_settings(icon, item):
        def on_save():
            # 保存後にアイコンを更新
            update_tray(icon)

        def run_window():
            SettingsWindow(on_save=on_save).run()

        threading.Thread(target=run_window, daemon=True, name="SettingsWindow").start()

    def show_status(icon, item):
        allowed = is_allowed_now()
        allowed_times = load_allowed_times()
        times_str = ", ".join(
            f"{s['start']}〜{s['end']}" for s in allowed_times
        ) or "未設定"
        paused = state.paused
        remaining = state.remaining_minutes()

        lines = [
            f"状態: {'⏸ 一時停止中' if paused else ('🟢 有効' if not allowed else '🔵 許可時間内')}",
        ]
        if paused and remaining is not None:
            lines.append(f"残り: {remaining}分")
        lines.append(f"許可時間: {times_str}")
        logger.info(" | ".join(lines))

        # Windows トースト通知（シンプルに標準出力へ）
        import subprocess
        msg = "\n".join(lines)
        subprocess.Popen(
            [
                "powershell", "-WindowStyle", "Hidden", "-Command",
                f"[System.Reflection.Assembly]::LoadWithPartialName('System.Windows.Forms') | Out-Null;"
                f"[System.Windows.Forms.MessageBox]::Show('{msg}','Discord Guard')"
            ],
            creationflags=0x08000000,  # CREATE_NO_WINDOW
        )

    def exit_guard(icon, item):
        logger.info("discord_guard 終了")
        icon.stop()

    # 状態テキスト
    if state.paused:
        remaining = state.remaining_minutes()
        if remaining is not None:
            status_text = f"⏸ 停止中 (残り {remaining}分)"
        else:
            status_text = "⏸ 停止中 (手動)"
    elif is_allowed_now():
        status_text = "🔵 許可時間内"
    else:
        status_text = "🟢 ガード有効"

    menu_items = [
        pystray.MenuItem(status_text, None, enabled=False),
        pystray.Menu.SEPARATOR,
    ]

    if state.paused:
        menu_items.append(pystray.MenuItem("▶ 再開", resume))
    else:
        menu_items += [
            pystray.MenuItem("⏸ 一時停止（手動解除まで）", pause_manual),
            pystray.MenuItem(
                "⏱ タイマー一時停止",
                pystray.Menu(
                    pystray.MenuItem("1時間", pause_1h),
                    pystray.MenuItem("2時間", pause_2h),
                    pystray.MenuItem("4時間", pause_4h),
                ),
            ),
        ]

    menu_items += [
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("⚙️ 設定を開く", open_settings),
        pystray.MenuItem("📋 状態を表示", show_status),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("❌ 終了", exit_guard),
    ]

    return pystray.Menu(*menu_items)


def update_tray(icon: pystray.Icon):
    """アイコンとメニューを現在の状態に更新する"""
    if state.paused:
        icon.icon = make_icon(COLOR_PAUSED)
        icon.title = "Discord Guard — 一時停止中"
    elif is_allowed_now():
        icon.icon = make_icon(COLOR_ALLOWED)
        icon.title = "Discord Guard — 許可時間内"
    else:
        icon.icon = make_icon(COLOR_ACTIVE)
        icon.title = "Discord Guard — 有効"

    icon.menu = build_menu(icon)


# ────────────────────────────────────────────
# 監視ループ（バックグラウンドスレッド）
# ────────────────────────────────────────────
def monitor_loop(tray_icon: pystray.Icon):
    logger.info("監視ループ開始")
    while True:
        try:
            if state.paused:
                # 一時停止中はアイコンを定期更新（残り時間表示のため）
                update_tray(tray_icon)
            elif not is_allowed_now():
                procs = find_discord_processes()
                if procs:
                    logger.warning(
                        f"許可時間外に Discord 起動を検知 — 強制終了 (次の許可: {get_next_allowed_time()})"
                    )
                    kill_discord()
                    update_tray(tray_icon)
            else:
                # 許可時間内
                update_tray(tray_icon)

        except Exception as e:
            logger.error(f"監視ループエラー: {e}", exc_info=True)

        time.sleep(CHECK_INTERVAL_SECONDS)


# ────────────────────────────────────────────
# エントリーポイント
# ────────────────────────────────────────────
def main():
    if sys.platform == "win32":
        import ctypes
        if not ctypes.windll.shell32.IsUserAnAdmin():
            logger.warning("管理者権限なし — プロセス終了に失敗する場合があります")

    logger.info("discord_guard 起動（システムトレイ版）")

    initial_color = COLOR_ALLOWED if is_allowed_now() else COLOR_ACTIVE
    icon = pystray.Icon(
        name="discord_guard",
        icon=make_icon(initial_color),
        title="Discord Guard — 起動中",
    )
    icon.menu = build_menu(icon)

    # 監視ループをバックグラウンドスレッドで起動
    monitor_thread = threading.Thread(
        target=monitor_loop,
        args=(icon,),
        daemon=True,
        name="MonitorLoop",
    )
    monitor_thread.start()

    # pystray はメインスレッドで動かす必要がある
    icon.run()


if __name__ == "__main__":
    main()
