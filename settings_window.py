"""
settings_window.py — Discord Guard 設定ウィンドウ（Tkinter）

トレイアイコンの右クリック → 設定を開く から呼び出す。
チェック時間・許可時間帯を GUI で編集して config.json に保存する。
"""
import json
import os
import re
import tkinter as tk
from tkinter import messagebox

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")

# ────────────────────────────────────────────
# 入力バリデーション
# ────────────────────────────────────────────
TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def is_valid_time(s: str) -> bool:
    return bool(TIME_RE.match(s.strip()))


# ────────────────────────────────────────────
# 設定ウィンドウ
# ────────────────────────────────────────────
class SettingsWindow:
    def __init__(self, on_save=None):
        """
        on_save: 保存後に呼ばれるコールバック（任意）。
                 ガードの再読み込みなどに使う。
        """
        self.on_save = on_save
        self.root = tk.Tk()
        self.root.title("Discord Guard — 設定")
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)

        # 内部状態
        self.check_times: list[str] = []
        self.allowed_times: list[dict] = []

        self._build_ui()
        self._load()

    # ── UI 構築 ────────────────────────────────
    def _build_ui(self):
        pad = {"padx": 10, "pady": 6}

        # ── チェック時間セクション ────────────
        check_frame = tk.LabelFrame(
            self.root, text="⏰ チェック時間（サマリーを投稿する時刻）",
            font=("", 10, "bold"), padx=8, pady=6,
        )
        check_frame.pack(fill="x", **pad)

        self.check_list_frame = tk.Frame(check_frame)
        self.check_list_frame.pack(fill="x")

        # 追加行
        add_check_row = tk.Frame(check_frame)
        add_check_row.pack(fill="x", pady=(4, 0))

        self.check_entry = tk.Entry(add_check_row, width=8, font=("", 11))
        self.check_entry.insert(0, "HH:MM")
        self.check_entry.bind("<FocusIn>", lambda e: self._clear_placeholder(self.check_entry, "HH:MM"))
        self.check_entry.pack(side="left", padx=(0, 6))

        tk.Button(
            add_check_row, text="＋ 追加",
            command=self._add_check_time,
            bg="#2ECC71", fg="white", relief="flat",
        ).pack(side="left")

        # ── 許可時間帯セクション ──────────────
        guard_frame = tk.LabelFrame(
            self.root, text="🛡️ 許可時間帯（Discord を起動できる時間）",
            font=("", 10, "bold"), padx=8, pady=6,
        )
        guard_frame.pack(fill="x", **pad)

        self.guard_list_frame = tk.Frame(guard_frame)
        self.guard_list_frame.pack(fill="x")

        # 追加行
        add_guard_row = tk.Frame(guard_frame)
        add_guard_row.pack(fill="x", pady=(4, 0))

        self.guard_start_entry = tk.Entry(add_guard_row, width=8, font=("", 11))
        self.guard_start_entry.insert(0, "HH:MM")
        self.guard_start_entry.bind("<FocusIn>", lambda e: self._clear_placeholder(self.guard_start_entry, "HH:MM"))
        self.guard_start_entry.pack(side="left", padx=(0, 4))

        tk.Label(add_guard_row, text="〜").pack(side="left", padx=2)

        self.guard_end_entry = tk.Entry(add_guard_row, width=8, font=("", 11))
        self.guard_end_entry.insert(0, "HH:MM")
        self.guard_end_entry.bind("<FocusIn>", lambda e: self._clear_placeholder(self.guard_end_entry, "HH:MM"))
        self.guard_end_entry.pack(side="left", padx=(4, 6))

        tk.Button(
            add_guard_row, text="＋ 追加",
            command=self._add_guard_time,
            bg="#2ECC71", fg="white", relief="flat",
        ).pack(side="left")

        # ── 保存・閉じるボタン ────────────────
        btn_frame = tk.Frame(self.root)
        btn_frame.pack(fill="x", padx=10, pady=10)

        tk.Button(
            btn_frame, text="💾 保存",
            command=self._save,
            bg="#3498DB", fg="white", font=("", 10, "bold"),
            relief="flat", padx=12, pady=4,
        ).pack(side="right", padx=(6, 0))

        tk.Button(
            btn_frame, text="閉じる",
            command=self.root.destroy,
            relief="flat", padx=12, pady=4,
        ).pack(side="right")

    # ── データ読み込み ──────────────────────
    def _load(self):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                config = json.load(f)
        except Exception as e:
            messagebox.showerror("エラー", f"config.json の読み込みに失敗:\n{e}")
            return

        self.check_times = list(config.get("check_times", []))
        self.allowed_times = list(config.get("guard", {}).get("allowed_times", []))
        self._refresh_check_list()
        self._refresh_guard_list()

    # ── チェック時間リスト描画 ──────────────
    def _refresh_check_list(self):
        for w in self.check_list_frame.winfo_children():
            w.destroy()

        if not self.check_times:
            tk.Label(self.check_list_frame, text="（未設定）", fg="gray").pack(anchor="w")
            return

        for i, t in enumerate(sorted(self.check_times)):
            row = tk.Frame(self.check_list_frame)
            row.pack(fill="x", pady=1)
            tk.Label(row, text=t, font=("", 11), width=8, anchor="w").pack(side="left")
            tk.Button(
                row, text="削除",
                command=lambda idx=i: self._remove_check_time(idx),
                fg="red", relief="flat",
            ).pack(side="left")

    # ── 許可時間帯リスト描画 ────────────────
    def _refresh_guard_list(self):
        for w in self.guard_list_frame.winfo_children():
            w.destroy()

        if not self.allowed_times:
            tk.Label(self.guard_list_frame, text="（未設定 — 全時間帯で制限なし）", fg="gray").pack(anchor="w")
            return

        for i, slot in enumerate(self.allowed_times):
            row = tk.Frame(self.guard_list_frame)
            row.pack(fill="x", pady=1)

            tk.Label(row, text=slot["start"], font=("", 11), width=7, anchor="w").pack(side="left")
            tk.Label(row, text="〜", font=("", 11)).pack(side="left", padx=2)

            # 終了時刻を編集可能にする
            end_var = tk.StringVar(value=slot["end"])
            end_entry = tk.Entry(row, textvariable=end_var, width=7, font=("", 11))
            end_entry.pack(side="left", padx=(2, 8))

            def make_update(idx, var):
                def update(event=None):
                    val = var.get().strip()
                    if is_valid_time(val):
                        self.allowed_times[idx]["end"] = val
                    else:
                        messagebox.showwarning("入力エラー", f"'{val}' は無効な時刻です。\n形式: HH:MM")
                return update

            end_entry.bind("<FocusOut>", make_update(i, end_var))
            end_entry.bind("<Return>", make_update(i, end_var))

            tk.Button(
                row, text="削除",
                command=lambda idx=i: self._remove_guard_time(idx),
                fg="red", relief="flat",
            ).pack(side="left")

    # ── チェック時間 追加・削除 ─────────────
    def _add_check_time(self):
        val = self.check_entry.get().strip()
        if not is_valid_time(val):
            messagebox.showwarning("入力エラー", f"'{val}' は無効な時刻です。\n形式: HH:MM")
            return
        if val in self.check_times:
            messagebox.showinfo("重複", f"{val} はすでに登録されています。")
            return
        self.check_times.append(val)
        self.check_entry.delete(0, tk.END)
        self.check_entry.insert(0, "HH:MM")
        self._refresh_check_list()

    def _remove_check_time(self, idx: int):
        t = sorted(self.check_times)[idx]
        self.check_times.remove(t)
        self._refresh_check_list()

    # ── 許可時間帯 追加・削除 ───────────────
    def _add_guard_time(self):
        start = self.guard_start_entry.get().strip()
        end = self.guard_end_entry.get().strip()

        if not is_valid_time(start):
            messagebox.showwarning("入力エラー", f"開始時刻 '{start}' が無効です。\n形式: HH:MM")
            return
        if not is_valid_time(end):
            messagebox.showwarning("入力エラー", f"終了時刻 '{end}' が無効です。\n形式: HH:MM")
            return
        if start >= end:
            messagebox.showwarning("入力エラー", "終了時刻は開始時刻より後にしてください。")
            return

        self.allowed_times.append({"start": start, "end": end})
        self.guard_start_entry.delete(0, tk.END)
        self.guard_start_entry.insert(0, "HH:MM")
        self.guard_end_entry.delete(0, tk.END)
        self.guard_end_entry.insert(0, "HH:MM")
        self._refresh_guard_list()

    def _remove_guard_time(self, idx: int):
        self.allowed_times.pop(idx)
        self._refresh_guard_list()

    # ── 保存 ────────────────────────────────
    def _save(self):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                config = json.load(f)

            config["check_times"] = sorted(self.check_times)
            config.setdefault("guard", {})["allowed_times"] = self.allowed_times

            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(config, f, ensure_ascii=False, indent=2)

        except Exception as e:
            messagebox.showerror("保存エラー", str(e))
            return

        if self.on_save:
            self.on_save()

        messagebox.showinfo("保存完了", "設定を保存しました。\nガードに反映されました。")

    # ── ユーティリティ ──────────────────────
    def _clear_placeholder(self, entry: tk.Entry, placeholder: str):
        if entry.get() == placeholder:
            entry.delete(0, tk.END)

    def run(self):
        self.root.mainloop()


# ────────────────────────────────────────────
# スタンドアロン起動用
# ────────────────────────────────────────────
if __name__ == "__main__":
    SettingsWindow().run()
