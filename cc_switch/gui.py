# -*- coding: utf-8 -*-
"""CC Switch 图形界面（Tkinter，Windows / Linux 通用）。"""

import queue
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox, simpledialog, ttk

from . import core
from .platform_utils import app_icon_ico, app_icon_png, open_path

# ---- 配色 ----------------------------------------------------------------

BG = "#f2f4f7"
CARD = "#ffffff"
BORDER = "#d9dee6"
TEXT = "#1f2328"
MUTED = "#6b7280"
ACCENT = "#2563eb"
ACCENT_DARK = "#1d4ed8"
GREEN = "#15803d"
AMBER = "#b45309"
RED = "#b91c1c"
FIELD = "#fbfcfd"
SOFT_BLUE = "#e8f0fe"

FONT_CANDIDATES = [
    "Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC",
    "Noto Sans CJK SC", "Source Han Sans SC", "WenQuanYi Micro Hei",
    "WenQuanYi Bitmap Song", "Droid Sans Fallback", "song ti",
]
MONO_CANDIDATES = [
    "Cascadia Mono", "Consolas", "DejaVu Sans Mono", "Noto Sans Mono CJK SC",
    "WenQuanYi Zen Hei Mono", "Courier New", "courier", "fixed",
]


def _pick_family(candidates, fallback=None):
    try:
        available = {f.lower(): f for f in tkfont.families()}
    except tk.TclError:
        return fallback
    for name in candidates:
        if name.lower() in available:
            return available[name.lower()]
    return fallback


# ---- 辅助控件 ------------------------------------------------------------

class ScrollFrame(ttk.Frame):
    """带垂直滚动条的容器，内容宽度跟随可视区域。"""

    def __init__(self, master, background=CARD):
        super().__init__(master, style="Card.TFrame")
        self.canvas = tk.Canvas(self, bg=background, highlightthickness=0, bd=0)
        self.vbar = ttk.Scrollbar(self, orient="vertical",
                                  command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.vbar.pack(side="right", fill="y")

        self.inner = ttk.Frame(self.canvas, style="Card.TFrame")
        self._window = self.canvas.create_window((0, 0), window=self.inner,
                                                 anchor="nw")
        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.bind("<Enter>", self._bind_wheel)
        self.bind("<Leave>", self._unbind_wheel)

    def _on_inner_configure(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event):
        self.canvas.itemconfigure(self._window, width=event.width)

    def _bind_wheel(self, _event=None):
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)
        self.canvas.bind_all("<Button-4>", self._on_wheel)
        self.canvas.bind_all("<Button-5>", self._on_wheel)

    def _unbind_wheel(self, _event=None):
        self.canvas.unbind_all("<MouseWheel>")
        self.canvas.unbind_all("<Button-4>")
        self.canvas.unbind_all("<Button-5>")

    def _on_wheel(self, event):
        if event.num == 4:
            delta = -1
        elif event.num == 5:
            delta = 1
        else:
            delta = -1 if event.delta > 0 else 1
        self.canvas.yview_scroll(delta, "units")


# ---- 主窗口 --------------------------------------------------------------

class App(tk.Tk):
    def __init__(self, paths=None):
        super().__init__(className="cc-switch")
        self.paths = paths or core.default_paths()
        self.profiles = []
        self.sel_id = None
        self.active_id = None
        self.dirty = False
        self.testing = False
        self._loading = False
        self._suppress = False
        self._status_job = None
        self._poll_job = None
        self._test_queue = queue.Queue()

        self.title("%s — Claude Code 配置切换" % core.APP_NAME)
        self.geometry("1220x820")
        self.minsize(920, 600)
        self.configure(bg=BG)

        self._setup_fonts()
        self._setup_style()
        self._setup_icon()

        self.var_name = tk.StringVar()
        self.var_url = tk.StringVar()
        self.var_token = tk.StringVar()
        self.var_model = tk.StringVar()
        self.var_top_model = tk.StringVar()
        for var in (self.var_name, self.var_url, self.var_token,
                    self.var_model, self.var_top_model):
            var.trace_add("write", self._on_field_changed)

        self._build_toolbar()
        self._build_body()
        self._build_statusbar()

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.reload_profiles()
        self.status(self._default_status(), timeout=0)
        self._poll_job = self.after(100, self._poll_test_queue)
        self._center()

    # ---- 样式 ----

    def _setup_fonts(self):
        family = _pick_family(FONT_CANDIDATES)
        if family:
            for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont",
                         "TkHeadingFont", "TkTooltipFont"):
                try:
                    tkfont.nametofont(name).configure(family=family, size=10)
                except tk.TclError:
                    pass
        mono = _pick_family(MONO_CANDIDATES, "TkFixedFont")
        self.font_family = family or tkfont.nametofont("TkDefaultFont").cget("family")
        self.font_mono = mono

    def _setup_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        family = self.font_family

        style.configure(".", background=BG, foreground=TEXT,
                        font=(family, 10))
        style.configure("TFrame", background=BG)
        style.configure("Card.TFrame", background=CARD)
        style.configure("Toolbar.TFrame", background=CARD)
        style.configure("Status.TFrame", background="#e9edf3")

        style.configure("TLabel", background=BG, foreground=TEXT)
        style.configure("Card.TLabel", background=CARD, foreground=TEXT)
        style.configure("Muted.TLabel", background=CARD, foreground=MUTED,
                        font=(family, 9))
        style.configure("Status.TLabel", background="#e9edf3", foreground=MUTED,
                        font=(family, 9))
        style.configure("Section.TLabel", background=CARD, foreground=TEXT,
                        font=(family, 10, "bold"))
        style.configure("Title.TLabel", background=CARD, foreground=TEXT,
                        font=(family, 13, "bold"))
        style.configure("State.TLabel", background=CARD, foreground=MUTED,
                        font=(family, 10, "bold"))
        style.configure("Ok.TLabel", background=CARD, foreground=GREEN,
                        font=(family, 9))
        style.configure("Err.TLabel", background=CARD, foreground=RED,
                        font=(family, 9))
        style.configure("Hint.TLabel", background=CARD, foreground=MUTED,
                        font=(family, 9))

        style.configure("TButton", padding=(12, 6), borderwidth=1,
                        background="#f7f8fa", focusthickness=0)
        style.map("TButton",
                  background=[("active", "#eceff4"), ("pressed", "#e2e6ec")])
        style.configure("Accent.TButton", padding=(16, 7), borderwidth=0,
                        background=ACCENT, foreground="#ffffff")
        style.map("Accent.TButton",
                  background=[("active", ACCENT_DARK), ("pressed", "#1e40af"),
                              ("disabled", "#a9c0ec")],
                  foreground=[("disabled", "#f2f6ff")])
        style.configure("Link.TButton", padding=(4, 2), borderwidth=0,
                        background="#e9edf3", foreground=ACCENT,
                        font=(family, 9))
        style.map("Link.TButton",
                  background=[("active", "#dde5f0")])

        style.configure("TEntry", padding=5, fieldbackground=FIELD,
                        bordercolor=BORDER, lightcolor=BORDER,
                        darkcolor=BORDER)
        style.map("TEntry",
                  bordercolor=[("focus", ACCENT)],
                  lightcolor=[("focus", ACCENT)],
                  darkcolor=[("focus", ACCENT)])
        style.configure("TCombobox", padding=4, fieldbackground=FIELD,
                        background=FIELD, arrowcolor=MUTED)
        style.map("TCombobox",
                  fieldbackground=[("readonly", FIELD)],
                  bordercolor=[("focus", ACCENT)])
        style.configure("TCheckbutton", background=CARD, foreground=TEXT)
        style.map("TCheckbutton", background=[("active", CARD)])

        style.configure("Treeview", background=CARD, fieldbackground=CARD,
                        foreground=TEXT, rowheight=34, borderwidth=0,
                        font=(family, 10))
        style.map("Treeview",
                  background=[("selected", SOFT_BLUE)],
                  foreground=[("selected", TEXT)])
        style.configure("Treeview.Heading", background="#f6f8fb",
                        foreground=MUTED, relief="flat",
                        font=(family, 9), padding=(8, 6))
        style.map("Treeview.Heading", background=[("active", "#eef2f7")])
        style.configure("TSeparator", background=BORDER)
        style.configure("Vertical.TScrollbar", background="#c7ced8",
                        troughcolor=CARD, bordercolor=CARD, arrowcolor=MUTED)
        style.configure("Horizontal.TScrollbar", background="#c7ced8",
                        troughcolor=CARD, bordercolor=CARD, arrowcolor=MUTED)

    def _setup_icon(self):
        self._icon_image = None
        try:
            if sys.platform == "win32" and app_icon_ico().exists():
                self.iconbitmap(default=str(app_icon_ico()))
            elif app_icon_png().exists():
                self._icon_image = tk.PhotoImage(file=str(app_icon_png()))
                self.iconphoto(True, self._icon_image)
        except Exception:
            pass

    def _center(self):
        self.update_idletasks()
        width = self.winfo_width()
        height = self.winfo_height()
        x = max(0, (self.winfo_screenwidth() - width) // 2)
        y = max(0, (self.winfo_screenheight() - height) // 2 - 20)
        self.geometry("+%d+%d" % (x, y))

    # ---- 顶部工具栏 ----

    def _build_toolbar(self):
        bar = ttk.Frame(self, style="Toolbar.TFrame", padding=(12, 10))
        bar.pack(side="top", fill="x")
        ttk.Separator(self, orient="horizontal").pack(side="top", fill="x")

        self.btn_new = ttk.Button(bar, text="新建", command=self.on_new)
        self.btn_new.pack(side="left", padx=(0, 6))
        self.btn_import = ttk.Button(bar, text="导入当前",
                                     command=self.on_import)
        self.btn_import.pack(side="left", padx=(0, 6))
        self.btn_open = ttk.Button(bar, text="打开 settings.json",
                                   command=self.on_open_settings)
        self.btn_open.pack(side="left", padx=(0, 6))

        self.btn_apply = ttk.Button(bar, text="应用并切换",
                                    style="Accent.TButton",
                                    command=self.on_apply)
        self.btn_apply.pack(side="right")

    # ---- 主体 ----

    def _build_body(self):
        self.paned = tk.PanedWindow(self, orient="horizontal", sashwidth=5,
                                    sashrelief="flat", bd=0, bg=BORDER,
                                    opaqueresize=True)
        self.paned.pack(side="top", fill="both", expand=True)

        left = ttk.Frame(self.paned, style="Card.TFrame", width=420)
        self.paned.add(left, minsize=310, width=420, stretch="never")
        self._build_sidebar(left)

        right = ttk.Frame(self.paned, style="Card.TFrame")
        self.paned.add(right, minsize=560, stretch="always")
        self._build_editor(right)

    def _build_sidebar(self, parent):
        head = ttk.Frame(parent, style="Card.TFrame", padding=(14, 12, 14, 6))
        head.pack(side="top", fill="x")
        ttk.Label(head, text="配置列表", style="Section.TLabel").pack(side="left")
        self.lbl_count = ttk.Label(head, text="", style="Muted.TLabel")
        self.lbl_count.pack(side="right")

        list_wrap = ttk.Frame(parent, style="Card.TFrame",
                              padding=(10, 0, 10, 0))
        list_wrap.pack(side="top", fill="both", expand=True)

        self.tree = ttk.Treeview(list_wrap, columns=("name", "url"),
                                 show="headings", selectmode="browse")
        self.tree.heading("name", text="配置", anchor="w")
        self.tree.heading("url", text="API 地址", anchor="w")
        self.tree.column("name", width=180, minwidth=100, stretch=False)
        self.tree.column("url", width=220, minwidth=90, stretch=True)
        self.tree.tag_configure("active", foreground=GREEN,
                                font=(self.font_family, 10, "bold"))
        self.tree.tag_configure("normal", foreground=TEXT)
        self.tree.bind("<<TreeviewSelect>>", self.on_row_selected)
        self.tree.bind("<Double-1>", lambda _e: self.on_apply())

        scroll = ttk.Scrollbar(list_wrap, orient="vertical",
                               command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        hint = ttk.Label(parent,
                         text="单击只查看；点右上角「应用并切换」才会生效",
                         style="Hint.TLabel", padding=(14, 8, 14, 12),
                         wraplength=330, justify="left")
        hint.pack(side="bottom", fill="x")

    def _build_editor(self, parent):
        self.scroll = ScrollFrame(parent, background=CARD)
        self.scroll.pack(side="top", fill="both", expand=True)
        inner = ttk.Frame(self.scroll.inner, style="Card.TFrame",
                          padding=(22, 14, 22, 10))
        inner.pack(fill="both", expand=True)
        inner.columnconfigure(1, weight=1)

        row = 0
        self.lbl_state = ttk.Label(inner, text="", style="State.TLabel",
                                   wraplength=680, justify="left")
        self.lbl_state.grid(row=row, column=0, columnspan=2, sticky="w",
                            pady=(0, 12))
        row += 1

        def add_field(label, widget, hint=None, tooltip=None):
            nonlocal row
            lbl = ttk.Label(inner, text=label, style="Card.TLabel")
            lbl.grid(row=row, column=0, sticky="w", padx=(0, 14), pady=(0, 6))
            if tooltip:
                _tooltip(lbl, tooltip)
            widget.grid(row=row, column=1, sticky="ew", pady=(0, 6))
            row += 1
            if hint:
                hint_lbl = ttk.Label(inner, text=hint, style="Hint.TLabel",
                                     wraplength=640, justify="left")
                hint_lbl.grid(row=row, column=1, sticky="w", pady=(0, 6))
                row += 1
            return widget

        self.entry_name = add_field(
            "配置名称",
            ttk.Entry(inner, textvariable=self.var_name),
            tooltip="用于识别这套配置，例如：DeepSeek / 公司网关")
        self.entry_url = add_field(
            "API 地址",
            ttk.Entry(inner, textvariable=self.var_url),
            hint="填入 ANTHROPIC_BASE_URL，例如 https://api.example.com/anthropic",
            tooltip="Claude Code 的 ANTHROPIC_BASE_URL")
        self.entry_url.configure(foreground=TEXT)

        token_box = ttk.Frame(inner, style="Card.TFrame")
        token_box.columnconfigure(0, weight=1)
        self.entry_token = ttk.Entry(token_box, textvariable=self.var_token,
                                     show="•")
        self.entry_token.grid(row=0, column=0, sticky="ew")
        self.var_show_token = tk.BooleanVar(value=False)
        ttk.Checkbutton(token_box, text="显示", variable=self.var_show_token,
                        command=self.on_toggle_token).grid(row=0, column=1,
                                                           padx=(8, 0))
        add_field(
            "认证令牌", token_box,
            hint="令牌以明文保存在仅本人可读的配置文件中（Windows 无 600 权限位）",
            tooltip=core.KEY_TOKEN)

        self.entry_model = add_field(
            "主模型",
            ttk.Entry(inner, textvariable=self.var_model),
            hint="写入 ANTHROPIC_MODEL；留空则不写该项",
            tooltip="例如 claude-sonnet-5-5 / deepseek-flash")

        self.entry_top_model = add_field(
            "默认模型",
            ttk.Entry(inner, textvariable=self.var_top_model),
            hint="settings.json 顶层 model，通常填 haiku / sonnet / opus；留空保持原值",
            tooltip="顶层 model 字段")

        ttk.Separator(inner, orient="horizontal").grid(
            row=row, column=0, columnspan=2, sticky="ew", pady=(4, 10))
        row += 1

        ttk.Label(inner, text="其他环境变量", style="Section.TLabel").grid(
            row=row, column=0, columnspan=2, sticky="w")
        row += 1
        ttk.Label(
            inner,
            text="每行一个 KEY=VALUE。ANTHROPIC_ / CLAUDE_CODE_ 开头的键在切换时整体替换；"
                 "PATH、NODE_PATH 等其它变量不受影响。",
            style="Hint.TLabel", wraplength=700, justify="left").grid(
            row=row, column=0, columnspan=2, sticky="w", pady=(4, 6))
        row += 1

        text_wrap = ttk.Frame(inner, style="Card.TFrame")
        text_wrap.columnconfigure(0, weight=1)
        self.text_env = tk.Text(
            text_wrap, height=6, wrap="word", undo=True,
            font=(self.font_mono, 10), bg=FIELD, fg=TEXT,
            insertbackground=TEXT, relief="solid", bd=1,
            highlightthickness=1, highlightbackground=BORDER,
            highlightcolor=ACCENT, padx=8, pady=6)
        text_scroll = ttk.Scrollbar(text_wrap, orient="vertical",
                                    command=self.text_env.yview)
        self.text_env.configure(yscrollcommand=text_scroll.set)
        self.text_env.grid(row=0, column=0, sticky="nsew")
        text_scroll.grid(row=0, column=1, sticky="ns")
        self.text_env.bind("<<Modified>>", self._on_text_modified)
        text_wrap.grid(row=row, column=0, columnspan=2, sticky="ew",
                       pady=(0, 8))
        row += 1

        # 底部信息与操作栏（固定在滚动区之外，始终可见）
        bottom = ttk.Frame(parent, style="Card.TFrame")
        bottom.pack(side="bottom", fill="x")
        ttk.Separator(bottom, orient="horizontal").pack(side="top", fill="x")

        info = ttk.Frame(bottom, style="Card.TFrame", padding=(18, 8, 18, 0))
        info.pack(side="top", fill="x")
        self.lbl_test = ttk.Label(info, text="连通性：未测试", style="Hint.TLabel",
                                  wraplength=700, justify="left")
        self.lbl_test.pack(side="top", anchor="w")
        self.lbl_meta = ttk.Label(info, text="", style="Hint.TLabel",
                                  wraplength=700, justify="left")
        self.lbl_meta.pack(side="top", anchor="w", pady=(2, 0))

        actions = ttk.Frame(bottom, style="Card.TFrame", padding=(18, 8, 18, 10))
        actions.pack(side="top", fill="x")

        row1 = ttk.Frame(actions, style="Card.TFrame")
        row1.pack(side="top", fill="x")
        self.btn_save = ttk.Button(row1, text="保存修改",
                                   command=self.on_save_clicked)
        self.btn_save.pack(side="left")
        self.btn_duplicate = ttk.Button(row1, text="复制一份",
                                        command=self.on_duplicate)
        self.btn_duplicate.pack(side="left", padx=(8, 0))
        self.btn_delete = ttk.Button(row1, text="删除",
                                     command=self.on_delete)
        self.btn_delete.pack(side="right")

        row2 = ttk.Frame(actions, style="Card.TFrame")
        row2.pack(side="top", fill="x", pady=(6, 0))
        ttk.Label(row2, text="测试模型", style="Muted.TLabel").pack(
            side="left", padx=(0, 8))
        self.combo_test = ttk.Combobox(row2, width=24, state="normal")
        self.combo_test.pack(side="left")
        self.btn_test = ttk.Button(row2, text="测试连通性",
                                   command=self.on_test)
        self.btn_test.pack(side="left", padx=(8, 0))

        self._set_editor_enabled(False)

    def _build_statusbar(self):
        bar = ttk.Frame(self, style="Status.TFrame", padding=(12, 6))
        bar.pack(side="bottom", fill="x")
        self.status_label = ttk.Label(bar, text="就绪", style="Status.TLabel")
        self.status_label.pack(side="left")
        self.btn_backup_dir = ttk.Button(bar, text="备份目录", style="Link.TButton",
                                         command=self.on_open_backups)
        self.btn_backup_dir.pack(side="right")

    # ---- 列表与表单 ----

    def reload_profiles(self, keep_selection=True):
        try:
            self.profiles = core.load_profiles(self.paths)
        except Exception as exc:
            self.show_error("读取配置失败", str(exc))
            self.profiles = []
        self.active_id = core.active_profile_id(self.profiles, self.paths)

        target_id = self.sel_id if keep_selection else None
        if target_id is None or not any(p["id"] == target_id
                                        for p in self.profiles):
            target_id = self.active_id or (self.profiles[0]["id"]
                                           if self.profiles else None)

        self._suppress = True
        for item in self.tree.get_children():
            self.tree.delete(item)
        for p in self.profiles:
            self._insert_row(p)
        self.lbl_count.configure(text="共 %d 套" % len(self.profiles))
        self._suppress = False

        if target_id:
            self._suppress = True
            self.tree.selection_set(target_id)
            self.tree.focus(target_id)
            self.tree.see(target_id)
            self._suppress = False
            self.sel_id = target_id
            self.load_form(self.get_profile(target_id))
        else:
            self.sel_id = None
            self.clear_form()
        self._update_meta()

    def _insert_row(self, profile):
        env = profile.get("env", {})
        active = profile["id"] == self.active_id
        marker = "● " if active else "○ "
        self.tree.insert(
            "", "end", iid=profile["id"],
            values=(marker + profile.get("name", ""),
                    env.get(core.KEY_BASE_URL, "")),
            tags=("active",) if active else ("normal",))

    def _refresh_row(self, profile):
        if not self.tree.exists(profile["id"]):
            return
        env = profile.get("env", {})
        active = profile["id"] == self.active_id
        marker = "● " if active else "○ "
        self.tree.item(
            profile["id"],
            values=(marker + profile.get("name", ""),
                    env.get(core.KEY_BASE_URL, "")),
            tags=("active",) if active else ("normal",))
        self.tree.tag_configure("active", foreground=GREEN,
                                font=(self.font_family, 10, "bold"))

    def get_profile(self, pid):
        for p in self.profiles:
            if p["id"] == pid:
                return p
        return None

    def _set_editor_enabled(self, enabled):
        state = "normal" if enabled else "disabled"
        for widget in (self.entry_name, self.entry_url, self.entry_token,
                       self.entry_model, self.entry_top_model):
            widget.configure(state=state)
        self.text_env.configure(state=state)
        for widget in (self.btn_save, self.btn_test, self.btn_duplicate,
                       self.btn_delete):
            widget.configure(state=state)
        self.combo_test.configure(state=state)
        self.btn_apply.configure(state=state)

    def clear_form(self):
        self._loading = True
        for var in (self.var_name, self.var_url, self.var_token,
                    self.var_model, self.var_top_model):
            var.set("")
        self.var_show_token.set(False)
        self.entry_token.configure(show="•")
        self._set_text("")
        self.lbl_meta.configure(text="")
        self.lbl_state.configure(text="")
        self.combo_test.configure(values=())
        self.combo_test.set("")
        self._show_test_result(None)
        self._loading = False
        self.dirty = False
        self._set_editor_enabled(False)

    def load_form(self, profile):
        if profile is None:
            self.clear_form()
            return
        env = profile.get("env", {})
        known = (core.KEY_BASE_URL, core.KEY_TOKEN, core.KEY_MODEL)

        self._loading = True
        self.var_name.set(profile.get("name", ""))
        self.var_url.set(env.get(core.KEY_BASE_URL, ""))
        self.var_token.set(env.get(core.KEY_TOKEN, ""))
        self.var_show_token.set(False)
        self.entry_token.configure(show="•")
        self.var_model.set(env.get(core.KEY_MODEL, ""))
        self.var_top_model.set(profile.get("model", ""))
        self._set_text(core.format_env_text(env, exclude=known))
        self._loading = False
        self.dirty = False
        self._set_editor_enabled(True)
        self._update_meta()
        self._update_state_label(profile)
        self._show_test_result(profile.get("last_test"))
        self._populate_test_models(profile)

    def _set_text(self, text):
        self.text_env.delete("1.0", "end")
        self.text_env.insert("1.0", text)
        self.text_env.edit_modified(False)

    def _on_text_modified(self, _event=None):
        if not self.text_env.edit_modified():
            return
        self.text_env.edit_modified(False)
        if self._loading:
            return
        self.dirty = True
        self._update_meta()

    def _on_field_changed(self, *_args):
        if self._loading:
            return
        self.dirty = True
        self._update_meta()

    def _update_meta(self):
        if not self.sel_id:
            self.lbl_meta.configure(text="")
            self.status_label.configure(
                text="尚无配置，点击「新建」或「导入当前」")
            return
        p = self.get_profile(self.sel_id)
        if p is None:
            return
        state = "当前生效" if p["id"] == self.active_id else "未生效（仅查看）"
        extra = "  ·  有未保存修改" if self.dirty else ""
        self.lbl_meta.configure(text="ID: %s    状态: %s    最后修改: %s%s" % (
            p.get("id", ""), state, p.get("updated", ""), extra))

    def _update_state_label(self, profile):
        if profile is None:
            self.lbl_state.configure(text="", style="State.TLabel")
        elif profile["id"] == self.active_id:
            self.lbl_state.configure(
                text="● 当前生效：这套配置正被 Claude Code 使用",
                style="State.TLabel")
            self.lbl_state.configure(foreground=GREEN)
        else:
            self.lbl_state.configure(
                text="● 仅查看，尚未生效 —— 点右上角「应用并切换」",
                style="State.TLabel")
            self.lbl_state.configure(foreground=AMBER)

    def _show_test_result(self, result):
        if not isinstance(result, dict):
            self.lbl_test.configure(text="连通性：未测试", foreground=MUTED)
            return
        model = str(result.get("model") or "").strip()
        model_part = ("模型 %s · " % model) if model else ""
        if result.get("ok"):
            self.lbl_test.configure(
                text="连通性：● 正常 · %s%d ms · HTTP %s" % (
                    model_part, int(result.get("ms") or 0), result.get("status")),
                foreground=GREEN)
        else:
            status = ("HTTP %s" % result.get("status")) if result.get("status") \
                else "网络错误"
            detail = (result.get("detail") or "").strip()
            text = "连通性：● 失败 · %s%s" % (model_part, status)
            if detail:
                text += " · " + detail
            self.lbl_test.configure(text=text, foreground=RED)

    def _populate_test_models(self, profile):
        env = profile.get("env", {}) if isinstance(profile, dict) else {}
        ordered = [core.KEY_MODEL, "ANTHROPIC_DEFAULT_OPUS_MODEL",
                   "ANTHROPIC_DEFAULT_SONNET_MODEL",
                   "ANTHROPIC_DEFAULT_HAIKU_MODEL",
                   "ANTHROPIC_REASONING_MODEL", "CLAUDE_CODE_SUBAGENT_MODEL"]
        seen = []
        for key in ordered:
            value = (env.get(key) or "").strip()
            if value and value not in seen:
                seen.append(value)
        for key in sorted(env):
            if key.endswith("_MODEL"):
                value = (env.get(key) or "").strip()
                if value and value not in seen:
                    seen.append(value)
        self.combo_test.configure(values=seen)

        choice = ""
        if isinstance(profile, dict):
            last = profile.get("last_test")
            if isinstance(last, dict):
                choice = str(last.get("model") or "").strip()
            if not choice:
                choice = core.test_model(env)
        if not choice and seen:
            choice = seen[0]
        self.combo_test.set(choice)

    def _default_status(self):
        if not self.sel_id:
            return "尚无配置，点击「新建」或「导入当前」"
        p = self.get_profile(self.sel_id)
        if p is None:
            return "就绪"
        if p["id"] == self.active_id:
            return "正在查看「%s」· 当前生效" % p["name"]
        active = self.get_profile(self.active_id) if self.active_id else None
        active_name = active["name"] if active else "无（与已保存配置不匹配）"
        return "正在查看「%s」· 当前生效：%s" % (p["name"], active_name)

    # ---- 表单读取 ----

    def collect_form(self):
        errors = []
        name = self.var_name.get().strip()
        if not name:
            errors.append("配置名称不能为空")

        env, text_errors = core.parse_env_text(
            self.text_env.get("1.0", "end-1c"))
        errors.extend(text_errors)

        for key, var in ((core.KEY_BASE_URL, self.var_url),
                         (core.KEY_TOKEN, self.var_token),
                         (core.KEY_MODEL, self.var_model)):
            value = var.get().strip()
            if value:
                env[key] = value
            else:
                env.pop(key, None)

        model = self.var_top_model.get().strip()
        return name, env, model, errors

    def save_current(self, silent=False):
        if not self.sel_id:
            return False
        profile = self.get_profile(self.sel_id)
        if profile is None:
            return False
        name, env, model, errors = self.collect_form()
        if errors:
            self.show_error("配置有误", "\n".join(errors))
            return False
        profile["name"] = name
        profile["env"] = env
        profile["model"] = model
        profile["updated"] = core.now_stamp()
        try:
            core.save_profiles(self.profiles, self.paths)
        except Exception as exc:
            self.show_error("保存失败", str(exc))
            return False
        self.dirty = False
        self._refresh_row(profile)
        self._update_meta()
        if not silent:
            self.status("已保存「%s」" % name)
        return True

    # ---- 事件 ----

    def on_row_selected(self, _event=None):
        if self._suppress:
            return
        selection = self.tree.selection()
        if not selection:
            return
        pid = selection[0]
        if pid == self.sel_id:
            return
        if self.dirty and self.sel_id:
            if not self.save_current(silent=True):
                self._suppress = True
                self.tree.selection_set(self.sel_id)
                self._suppress = False
                return
        self.sel_id = pid
        self.load_form(self.get_profile(pid))
        self.status(self._default_status(), timeout=0)

    def on_toggle_token(self):
        self.entry_token.configure(show="" if self.var_show_token.get() else "•")

    def on_save_clicked(self):
        if self.save_current():
            self.load_form(self.get_profile(self.sel_id))

    def on_new(self):
        if self.dirty and self.sel_id and not self.save_current(silent=True):
            return
        n = 1
        existing = {p["name"] for p in self.profiles}
        while ("新配置 %d" % n) in existing:
            n += 1
        profile = core.new_profile(name="新配置 %d" % n)
        self.profiles.append(profile)
        try:
            core.save_profiles(self.profiles, self.paths)
        except Exception as exc:
            self.show_error("保存失败", str(exc))
            return
        self.sel_id = profile["id"]
        self.reload_profiles()
        self.entry_name.focus_set()
        self.status("已新建「%s」，填写后点「应用并切换」" % profile["name"])

    def on_import(self):
        try:
            profile = core.profile_from_current(paths=self.paths)
        except Exception as exc:
            self.show_error("导入失败", "读取 settings.json 失败：%s" % exc)
            return
        default = profile["name"]
        name = simpledialog.askstring(
            "导入当前配置", "为这份配置起个名字：", initialvalue=default,
            parent=self)
        if name is None:
            return
        profile["name"] = name.strip() or default
        self.profiles.append(profile)
        try:
            core.save_profiles(self.profiles, self.paths)
        except Exception as exc:
            self.show_error("保存失败", str(exc))
            return
        self.sel_id = profile["id"]
        self.reload_profiles()
        self.status("已导入当前配置为「%s」" % profile["name"])

    def on_apply(self):
        if not self.sel_id:
            self.show_error("无法应用", "请先在左侧选择一套配置。")
            return
        name, env, model, errors = self.collect_form()
        if errors:
            self.show_error("配置有误", "\n".join(errors))
            return
        if not env.get(core.KEY_BASE_URL):
            self.show_error("无法应用",
                            "API 地址（%s）不能为空。" % core.KEY_BASE_URL)
            return
        profile = self.get_profile(self.sel_id)
        if profile is None:
            return
        profile["name"] = name
        profile["env"] = env
        profile["model"] = model
        profile["updated"] = core.now_stamp()
        try:
            core.save_profiles(self.profiles, self.paths)
            backup = core.apply_profile(profile, self.paths)
        except Exception as exc:
            self.show_error("切换失败", str(exc))
            return
        self.dirty = False
        self.reload_profiles(keep_selection=True)
        message = "已切换到「%s」" % name
        if backup:
            message += "，原配置已备份"
        message += "。新开的 Claude Code 会话生效"
        self.status(message, timeout=12)

    def on_duplicate(self):
        if not self.sel_id:
            return
        if self.dirty and not self.save_current(silent=True):
            return
        source = self.get_profile(self.sel_id)
        if source is None:
            return
        name = simpledialog.askstring(
            "复制配置", "新配置名称：",
            initialvalue=source["name"] + " 副本", parent=self)
        if name is None:
            return
        clone = core.new_profile(name=name.strip() or (source["name"] + " 副本"),
                                 env=dict(source["env"]), model=source["model"])
        self.profiles.append(clone)
        try:
            core.save_profiles(self.profiles, self.paths)
        except Exception as exc:
            self.show_error("保存失败", str(exc))
            return
        self.sel_id = clone["id"]
        self.reload_profiles()
        self.status("已复制为「%s」" % clone["name"])

    def on_delete(self):
        if not self.sel_id:
            return
        profile = self.get_profile(self.sel_id)
        if profile is None:
            return
        ok = messagebox.askyesno(
            "删除配置",
            "删除配置「%s」？\n\n只删除这份保存的配置，不会修改 settings.json。"
            % profile["name"], parent=self)
        if not ok:
            return
        self.profiles = [p for p in self.profiles if p["id"] != profile["id"]]
        try:
            core.save_profiles(self.profiles, self.paths)
        except Exception as exc:
            self.show_error("保存失败", str(exc))
            return
        self.sel_id = None
        self.reload_profiles()
        self.status("已删除「%s」" % profile["name"])

    def on_test(self):
        if not self.sel_id or self.testing:
            return
        name, env, model, errors = self.collect_form()
        if errors:
            self.show_error("配置有误", "\n".join(errors))
            return
        if not env.get(core.KEY_BASE_URL):
            self.show_error("无法测试",
                            "API 地址（%s）不能为空。" % core.KEY_BASE_URL)
            return
        chosen = self.combo_test.get().strip() or core.test_model(env)
        if not chosen:
            self.show_error("无法测试", "请选择或输入要测试的模型。")
            return
        profile = self.get_profile(self.sel_id)
        if profile is None:
            return
        profile["name"] = name
        profile["env"] = env
        profile["model"] = model
        profile["updated"] = core.now_stamp()
        try:
            core.save_profiles(self.profiles, self.paths)
        except Exception as exc:
            self.show_error("保存失败", str(exc))
            return
        self.dirty = False
        self._refresh_row(profile)
        self.testing = True
        self.btn_test.configure(state="disabled", text="测试中…")
        self.lbl_test.configure(
            text="正在用 %s 请求 %s …" % (
                chosen, core.messages_endpoint(env.get(core.KEY_BASE_URL))),
            foreground=MUTED)
        self.status("正在测试「%s」的模型 %s …" % (name, chosen), timeout=0)
        threading.Thread(
            target=self._run_test,
            args=(profile["id"], name, dict(env), chosen),
            daemon=True).start()

    def _run_test(self, pid, name, env, model):
        result = core.test_profile_connection(env, model=model)
        self._test_queue.put((pid, name, result))

    def _poll_test_queue(self):
        self._poll_job = None
        if not self.winfo_exists():
            return
        try:
            while True:
                pid, name, result = self._test_queue.get_nowait()
                self._test_done(pid, name, result)
        except queue.Empty:
            pass
        self._poll_job = self.after(100, self._poll_test_queue)

    def destroy(self):
        if self._poll_job:
            try:
                self.after_cancel(self._poll_job)
            except Exception:
                pass
            self._poll_job = None
        if self._status_job:
            try:
                self.after_cancel(self._status_job)
            except Exception:
                pass
            self._status_job = None
        super().destroy()

    def _test_done(self, pid, name, result):
        self.testing = False
        self.btn_test.configure(text="测试连通性",
                                state="normal" if self.sel_id else "disabled")
        profile = self.get_profile(pid)
        if profile is not None:
            profile["last_test"] = result
            try:
                core.save_profiles(self.profiles, self.paths)
            except Exception:
                pass
            self._refresh_row(profile)
        # 测试期间用户可能已经切换/编辑了别的配置，不要重置表单
        if pid == self.sel_id and profile is not None and not self.dirty:
            self._show_test_result(result)
        if result.get("ok"):
            self.status("「%s」模型 %s 连通正常，往返 %d ms（HTTP %s）" % (
                name, result.get("model") or "", int(result.get("ms") or 0),
                result.get("status")), timeout=12)
        else:
            status = ("HTTP %s" % result["status"]) if result.get("status") \
                else "网络错误"
            self.status("「%s」模型 %s 连接失败：%s %s" % (
                name, result.get("model") or "", status,
                (result.get("detail") or "").strip()), timeout=15)

    def on_open_settings(self):
        if not self.paths.settings.exists():
            self.show_error("无法打开",
                            "settings.json 不存在：\n%s" % self.paths.settings)
            return
        self._open_path(self.paths.settings)

    def on_open_backups(self):
        try:
            self.paths.backup_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.show_error("无法打开", str(exc))
            return
        self._open_path(self.paths.backup_dir)

    def _open_path(self, path):
        try:
            open_path(path)
        except Exception as exc:
            self.show_error("无法打开", "%s\n\n%s" % (path, exc))

    # ---- 提示 ----

    def status(self, text, timeout=6):
        self.status_label.configure(text=text)
        if self._status_job:
            try:
                self.after_cancel(self._status_job)
            except Exception:
                pass
            self._status_job = None
        if timeout:
            self._status_job = self.after(
                int(timeout * 1000), self._clear_status)

    def _clear_status(self):
        self._status_job = None
        self.status_label.configure(text=self._default_status())
        return False

    def show_error(self, title, text):
        messagebox.showerror(title, text, parent=self)

    def _on_close(self):
        if self.dirty and self.sel_id:
            answer = messagebox.askyesnocancel(
                "未保存的修改",
                "「%s」有未保存的修改，是否先保存？" % (
                    self.get_profile(self.sel_id) or {}).get("name", ""),
                parent=self)
            if answer is None:
                return
            if answer and not self.save_current(silent=True):
                return
        self.destroy()


def _tooltip(widget, text):
    """轻量 tooltip，避免额外依赖。"""
    state = {"tip": None, "job": None}

    def show(_event=None):
        if state["tip"] is not None:
            return
        state["job"] = widget.after(600, _popup)

    def _popup():
        if state["tip"] is not None:
            return
        try:
            x = widget.winfo_rootx() + 12
            y = widget.winfo_rooty() + widget.winfo_height() + 4
        except tk.TclError:
            return
        tip = tk.Toplevel(widget)
        tip.wm_overrideredirect(True)
        tip.wm_geometry("+%d+%d" % (x, y))
        label = tk.Label(tip, text=text, bg="#ffffe1", fg=TEXT,
                         relief="solid", bd=1, padx=6, pady=3,
                         font=(_tooltip_family(widget), 9))
        label.pack()
        state["tip"] = tip

    def hide(_event=None):
        if state["job"]:
            try:
                widget.after_cancel(state["job"])
            except Exception:
                pass
            state["job"] = None
        if state["tip"] is not None:
            try:
                state["tip"].destroy()
            except tk.TclError:
                pass
            state["tip"] = None

    widget.bind("<Enter>", show, add="+")
    widget.bind("<Leave>", hide, add="+")
    widget.bind("<ButtonPress>", hide, add="+")


def _tooltip_family(widget):
    try:
        return tkfont.nametofont("TkDefaultFont").cget("family")
    except tk.TclError:
        return "TkDefaultFont"


# ---- 入口 ----------------------------------------------------------------

def _enable_windows_dpi():
    if sys.platform != "win32":
        return
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def main():
    _enable_windows_dpi()
    try:
        app = App()
    except Exception as exc:
        # 没有图形环境时给出清晰提示
        try:
            print("无法启动图形界面：%s" % exc, file=sys.stderr)
            print("请确认已安装 Tkinter（Linux: python3-tk；Windows: 官方安装包默认自带）。",
                  file=sys.stderr)
        except Exception:
            pass
        return 1
    app.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())