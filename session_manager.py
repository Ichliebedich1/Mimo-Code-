import sqlite3
import json
import os
import shutil
import subprocess
import sys
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

APP_DIR = (
    os.path.dirname(sys.executable)
    if getattr(sys, "frozen", False)
    else os.path.dirname(os.path.abspath(__file__))
)
MIMO_DATA_DIR = os.path.join(os.path.expanduser("~"), ".local", "share", "mimocode")
DB_PATH = os.path.join(MIMO_DATA_DIR, "mimocode.db")
MEMORY_BASE = os.path.join(MIMO_DATA_DIR, "memory", "sessions")
STORAGE_DIFF_BASE = os.path.join(MIMO_DATA_DIR, "storage", "session_diff")
BACKUP_DIR = os.path.join(APP_DIR, "backups")
MIMO_CMD = r"D:\AI\Mimo2 Codex\.tools\node-v22.22.3-win-x64\mimo.cmd"
BRIDGE_DELETED_SESSIONS_FILE = "deleted-mimo-sessions.json"
BRIDGE_TASK_PREFIX = "task_"

COLORS = {
    "bg": "#071018",
    "panel": "#08131B",
    "panel_alt": "#0B1720",
    "surface": "#101E28",
    "surface_hover": "#142731",
    "line": "#263741",
    "line_soft": "#172832",
    "text": "#E7EFF4",
    "muted": "#8797A2",
    "muted_dark": "#5F717D",
    "accent": "#20C6CB",
    "accent_dark": "#087C82",
    "accent_soft": "#12343A",
    "green": "#72CF70",
    "red": "#FF6767",
}


def ts_to_str(ts):
    if ts is None:
        return "无"
    try:
        return datetime.fromtimestamp(ts / 1000).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return str(ts)


def bridge_data_dir():
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return os.path.join(local_app_data, "MiMoBridge")
    return os.path.join(os.path.expanduser("~"), "AppData", "Local", "MiMoBridge")


def bridge_deleted_session_paths():
    paths = []
    explicit = os.environ.get("MIMO_BRIDGE_DELETED_SESSIONS_PATH")
    if explicit:
        paths.append(explicit)

    data_dir = bridge_data_dir()
    config_path = os.path.join(data_dir, "config.json")
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
        runtime_dir = config.get("runtimeDir")
        if isinstance(runtime_dir, str) and runtime_dir:
            paths.append(os.path.join(runtime_dir, BRIDGE_DELETED_SESSIONS_FILE))
    except Exception:
        pass

    paths.append(os.path.join(data_dir, BRIDGE_DELETED_SESSIONS_FILE))

    unique = []
    seen = set()
    for path in paths:
        normalized = os.path.normcase(os.path.abspath(path))
        if normalized not in seen:
            seen.add(normalized)
            unique.append(path)
    return unique


def bridge_runtime_dirs():
    paths = []
    explicit = os.environ.get("MIMO_BRIDGE_RUNTIME_DIR")
    if explicit:
        paths.append(explicit)

    config_path = os.path.join(bridge_data_dir(), "config.json")
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
        runtime_dir = config.get("runtimeDir")
        if isinstance(runtime_dir, str) and runtime_dir:
            paths.append(runtime_dir)
    except Exception:
        pass

    unique = []
    seen = set()
    for path in paths:
        normalized = os.path.normcase(os.path.abspath(path))
        if normalized not in seen:
            seen.add(normalized)
            unique.append(path)
    return unique


def load_bridge_active_tasks():
    task_ids = set()
    found_tasks_dir = False
    for runtime_dir in bridge_runtime_dirs():
        tasks_dir = os.path.join(runtime_dir, "tasks")
        if not os.path.isdir(tasks_dir):
            continue
        found_tasks_dir = True
        try:
            for name in os.listdir(tasks_dir):
                if name.startswith(BRIDGE_TASK_PREFIX) and name.endswith(".json"):
                    task_ids.add(name[:-5])
        except Exception:
            continue
    return {"available": found_tasks_dir, "task_ids": task_ids}


def load_bridge_deleted_sessions():
    session_ids = set()
    task_ids = set()
    for path in bridge_deleted_session_paths():
        if not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            continue
        sessions = data.get("sessions") if isinstance(data, dict) else None
        if not isinstance(sessions, list):
            continue
        for item in sessions:
            if not isinstance(item, dict):
                continue
            session_id = item.get("session_id")
            task_id = item.get("task_id")
            if isinstance(session_id, str) and session_id:
                session_ids.add(session_id)
            if isinstance(task_id, str) and task_id:
                task_ids.add(task_id)
    return {"session_ids": session_ids, "task_ids": task_ids}


def row_value(row, key, index=None):
    try:
        return row[key]
    except Exception:
        if index is not None:
            try:
                return row[index]
            except Exception:
                return None
        return None


def directory_basename(directory):
    if not directory:
        return ""
    return os.path.basename(os.path.normpath(str(directory)))


def resolve_bridge_fallback_directory(session_id, directory):
    if directory and os.path.isdir(directory):
        return None
    basename = directory_basename(directory)
    if basename.startswith(BRIDGE_TASK_PREFIX):
        for runtime_dir in bridge_runtime_dirs():
            tasks_dir = os.path.join(runtime_dir, "tasks")
            task_file = os.path.join(tasks_dir, basename + ".json")
            if os.path.isfile(task_file):
                try:
                    with open(task_file, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    workspace = (
                        data.get("config", {}).get("workspace_path")
                        if isinstance(data.get("config"), dict)
                        else data.get("workspace_path")
                    )
                    if isinstance(workspace, str) and workspace and os.path.isdir(workspace):
                        return workspace
                except Exception:
                    pass
    for runtime_dir in bridge_runtime_dirs():
        tasks_dir = os.path.join(runtime_dir, "tasks")
        if not os.path.isdir(tasks_dir):
            continue
        try:
            for name in os.listdir(tasks_dir):
                if name.startswith(BRIDGE_TASK_PREFIX) and name.endswith(".json"):
                    task_file = os.path.join(tasks_dir, name)
                    try:
                        with open(task_file, "r", encoding="utf-8") as f:
                            data = json.load(f)
                        task_session = data.get("session_id")
                        if task_session != session_id:
                            continue
                        workspace = (
                            data.get("config", {}).get("workspace_path")
                            if isinstance(data.get("config"), dict)
                            else data.get("workspace_path")
                        )
                        if isinstance(workspace, str) and workspace and os.path.isdir(workspace):
                            return workspace
                    except Exception:
                        continue
        except Exception:
            continue
    return None


def is_bridge_deleted_session(row, deleted=None):
    deleted = deleted or load_bridge_deleted_sessions()
    session_id = row_value(row, "id", 0)
    directory = row_value(row, "directory", 2)
    task_id = directory_basename(directory)
    if session_id in deleted["session_ids"] or task_id in deleted["task_ids"]:
        return True

    active_tasks = deleted.get("active_tasks")
    if active_tasks is None:
        active_tasks = load_bridge_active_tasks()
    return (
        task_id.startswith(BRIDGE_TASK_PREFIX)
        and active_tasks["available"]
        and task_id not in active_tasks["task_ids"]
    )


def filter_bridge_deleted_sessions(rows):
    deleted = load_bridge_deleted_sessions()
    active_tasks = load_bridge_active_tasks()
    deleted["active_tasks"] = active_tasks
    if not deleted["session_ids"] and not deleted["task_ids"] and not active_tasks["available"]:
        return rows
    return [row for row in rows if not is_bridge_deleted_session(row, deleted)]


def get_sessions(root_only=True):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    if root_only:
        cursor.execute("""
            SELECT id, title, directory, time_created, time_updated, time_archived,
                   project_id, summary_additions, summary_deletions, summary_files, parent_id
            FROM session
            WHERE parent_id IS NULL
            ORDER BY time_updated DESC
        """)
    else:
        cursor.execute("""
            SELECT id, title, directory, time_created, time_updated, time_archived,
                   project_id, summary_additions, summary_deletions, summary_files, parent_id
            FROM session
            ORDER BY time_updated DESC
        """)
    rows = cursor.fetchall()
    conn.close()
    return filter_bridge_deleted_sessions(rows)


def get_sub_session_count(session_id):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT id, title, directory FROM session WHERE parent_id = ?", (session_id,))
    rows = cursor.fetchall()
    conn.close()
    return len(filter_bridge_deleted_sessions(rows))


def get_message_count(session_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM message WHERE session_id = ?", (session_id,))
    count = cursor.fetchone()[0]
    conn.close()
    return count


def get_part_count(session_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM part WHERE session_id = ?", (session_id,))
    count = cursor.fetchone()[0]
    conn.close()
    return count


def get_sub_sessions(session_id):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT id, title, directory FROM session WHERE parent_id = ?", (session_id,))
    rows = cursor.fetchall()
    conn.close()
    return filter_bridge_deleted_sessions(rows)


def rename_session(session_id, new_title):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE session SET title = ? WHERE id = ?", (new_title, session_id))
    conn.commit()
    conn.close()


def backup_db():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.join(BACKUP_DIR, f"mimocode_{ts}.db")
    shutil.copy2(DB_PATH, backup_path)
    return backup_path


def delete_session(session_id, delete_messages=False):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 获取子会话
    cursor.execute("SELECT id FROM session WHERE parent_id = ?", (session_id,))
    sub_ids = [r[0] for r in cursor.fetchall()]

    all_ids = [session_id] + sub_ids

    for sid in all_ids:
        if delete_messages:
            cursor.execute("DELETE FROM part WHERE session_id = ?", (sid,))
            cursor.execute("DELETE FROM message WHERE session_id = ?", (sid,))
        cursor.execute("DELETE FROM history_fts WHERE session_id = ?", (sid,))
        cursor.execute("DELETE FROM task_event WHERE session_id = ?", (sid,))
        cursor.execute("DELETE FROM task WHERE session_id = ?", (sid,))
        cursor.execute("DELETE FROM actor_registry WHERE session_id = ?", (sid,))
        cursor.execute("DELETE FROM session_share WHERE session_id = ?", (sid,))
        cursor.execute("DELETE FROM todo WHERE session_id = ?", (sid,))
        cursor.execute("DELETE FROM inbox WHERE receiver_session_id = ? OR sender_session_id = ?", (sid, sid))
        cursor.execute("DELETE FROM workflow_run WHERE session_id = ?", (sid,))
        cursor.execute("DELETE FROM session WHERE id = ?", (sid,))

    conn.commit()
    conn.close()

    # 删除文件系统数据
    for sid in all_ids:
        memory_path = os.path.join(MEMORY_BASE, sid)
        if os.path.exists(memory_path):
            shutil.rmtree(memory_path, ignore_errors=True)
        diff_path = os.path.join(STORAGE_DIFF_BASE, f"{sid}.json")
        if os.path.exists(diff_path):
            os.remove(diff_path)

    return len(all_ids)


def rebuild_fts():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO history_fts(history_fts) VALUES('rebuild')")
    conn.commit()
    conn.close()


def launch_mimo_session(session_id, directory):
    fallback_dir = resolve_bridge_fallback_directory(session_id, directory)
    cwd = fallback_dir if fallback_dir else (directory if directory and os.path.isdir(directory) else None)
    process = subprocess.Popen(
        [MIMO_CMD, "-s", session_id],
        cwd=cwd,
        creationflags=subprocess.CREATE_NEW_CONSOLE,
    )
    return process, fallback_dir


def open_directory(directory):
    if not directory:
        raise FileNotFoundError("工作目录为空")
    if not os.path.isdir(directory):
        raise FileNotFoundError(directory)
    os.startfile(directory)


def open_directory_with_fallback(session_id, directory):
    if directory and os.path.isdir(directory):
        os.startfile(directory)
        return None
    fallback_dir = resolve_bridge_fallback_directory(session_id, directory)
    if fallback_dir:
        os.startfile(fallback_dir)
        return fallback_dir
    raise FileNotFoundError(directory or "工作目录为空")


class SessionManagerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("MiMo Code 会话管理")
        self.root.geometry("1440x900")
        self.root.minsize(1120, 700)
        self.root.configure(bg=COLORS["bg"])

        self.sessions = []
        self.selected_session = None
        self.show_all_var = tk.BooleanVar(value=False)
        self.search_var = tk.StringVar()
        self.status_var = tk.StringVar(value="正在连接数据库...")

        self._configure_styles()
        self._build_ui()
        self._bind_shortcuts()
        self._load_sessions()

    def _configure_styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")

        style.configure(
            "Dark.Treeview",
            background=COLORS["panel"],
            fieldbackground=COLORS["panel"],
            foreground=COLORS["text"],
            rowheight=38,
            borderwidth=0,
            relief="flat",
            font=("Microsoft YaHei UI", 9),
        )
        style.map(
            "Dark.Treeview",
            background=[("selected", "#12343A")],
            foreground=[("selected", "#E8FFFF")],
        )
        style.configure(
            "Dark.Treeview.Heading",
            background=COLORS["panel_alt"],
            foreground=COLORS["muted"],
            bordercolor=COLORS["line"],
            borderwidth=0,
            relief="flat",
            padding=(8, 9),
            font=("Microsoft YaHei UI", 8),
        )
        style.map("Dark.Treeview.Heading", background=[("active", COLORS["panel_alt"])])
        style.configure(
            "Dark.Vertical.TScrollbar",
            background=COLORS["surface"],
            troughcolor=COLORS["panel"],
            bordercolor=COLORS["panel"],
            arrowcolor=COLORS["muted"],
            relief="flat",
        )
        style.configure(
            "Dark.TCheckbutton",
            background=COLORS["panel"],
            foreground=COLORS["muted"],
            indicatorbackground=COLORS["surface"],
            indicatorforeground=COLORS["accent"],
            font=("Microsoft YaHei UI", 9),
        )
        style.map(
            "Dark.TCheckbutton",
            background=[("active", COLORS["panel"])],
            foreground=[("active", COLORS["text"])],
            indicatorbackground=[("selected", COLORS["accent_dark"])],
        )

    def _build_ui(self):
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(1, weight=1)

        self.left_panel = tk.Frame(
            self.root, width=520, bg=COLORS["panel"], highlightthickness=1,
            highlightbackground=COLORS["line"]
        )
        self.left_panel.grid(row=0, column=0, sticky="nsew")
        self.left_panel.grid_propagate(False)
        self.left_panel.grid_rowconfigure(4, weight=1)
        self.left_panel.grid_columnconfigure(0, weight=1)

        self.detail_panel = tk.Frame(self.root, bg=COLORS["panel_alt"])
        self.detail_panel.grid(row=0, column=1, sticky="nsew")
        self.detail_panel.grid_rowconfigure(1, weight=1)
        self.detail_panel.grid_columnconfigure(0, weight=1)

        self._build_session_browser()
        self._build_detail_panel()
        self._build_utility_bar()

    def _build_session_browser(self):
        header = tk.Frame(self.left_panel, bg=COLORS["panel"], padx=20, pady=16)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)
        tk.Label(
            header, text="LOCAL SESSION TOOL", bg=COLORS["panel"],
            fg=COLORS["accent"], font=("Cascadia Mono", 8, "bold")
        ).grid(row=0, column=0, sticky="w")
        tk.Label(
            header, text="MiMo Code 会话管理", bg=COLORS["panel"],
            fg=COLORS["text"], font=("Microsoft YaHei UI", 15, "bold")
        ).grid(row=1, column=0, sticky="w", pady=(3, 0))
        tk.Label(
            header, text="v1.0", bg=COLORS["panel"], fg=COLORS["muted_dark"],
            font=("Cascadia Mono", 8)
        ).grid(row=1, column=1, sticky="e")

        search = tk.Frame(
            self.left_panel, bg=COLORS["panel_alt"], height=40,
            highlightthickness=1, highlightbackground=COLORS["line"]
        )
        search.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 14))
        search.grid_propagate(False)
        search.grid_columnconfigure(1, weight=1)
        tk.Label(
            search, text="⌕", bg=COLORS["panel_alt"], fg=COLORS["muted"],
            font=("Segoe UI Symbol", 15)
        ).grid(row=0, column=0, padx=(11, 5))
        self.search_entry = tk.Entry(
            search, textvariable=self.search_var, bg=COLORS["panel_alt"],
            fg=COLORS["text"], insertbackground=COLORS["accent"], relief="flat",
            borderwidth=0, font=("Microsoft YaHei UI", 9)
        )
        self.search_entry.grid(row=0, column=1, sticky="ew", pady=6)
        self.search_entry.insert(0, "")
        tk.Label(
            search, text="Ctrl+F", bg=COLORS["panel_alt"], fg=COLORS["muted_dark"],
            font=("Cascadia Mono", 8)
        ).grid(row=0, column=2, padx=10)
        self.search_var.trace_add("write", self._on_search)

        filters = tk.Frame(self.left_panel, bg=COLORS["panel"], padx=20, pady=0)
        filters.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        filters.grid_columnconfigure(1, weight=1)
        self.root_only_button = self._make_flat_button(
            filters, "仅根会话", self._show_root_sessions, primary=True, width=10
        )
        self.root_only_button.grid(row=0, column=0, sticky="w")
        ttk.Checkbutton(
            filters, text="显示子会话", variable=self.show_all_var,
            command=self._on_toggle_sub_sessions, style="Dark.TCheckbutton"
        ).grid(row=0, column=2, sticky="e")

        tree_frame = tk.Frame(self.left_panel, bg=COLORS["panel"])
        tree_frame.grid(row=4, column=0, sticky="nsew")
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)

        columns = ("title", "directory", "updated", "messages", "sub_sessions")
        self.tree = ttk.Treeview(
            tree_frame, columns=columns, show="headings",
            selectmode="browse", style="Dark.Treeview"
        )
        headings = (
            ("title", "会话标题", tk.W),
            ("directory", "工作目录", tk.W),
            ("updated", "更新时间", tk.W),
            ("messages", "消息", tk.CENTER),
            ("sub_sessions", "子会话", tk.CENTER),
        )
        for name, text, anchor in headings:
            self.tree.heading(name, text=text, anchor=anchor)
        self.tree.column("title", width=155, minwidth=120, stretch=True)
        self.tree.column("directory", width=125, minwidth=80, stretch=True)
        self.tree.column("updated", width=90, minwidth=78, stretch=False)
        self.tree.column("messages", width=48, minwidth=42, anchor=tk.CENTER, stretch=False)
        self.tree.column("sub_sessions", width=54, minwidth=48, anchor=tk.CENTER, stretch=False)

        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(
            tree_frame, orient=tk.VERTICAL, command=self.tree.yview,
            style="Dark.Vertical.TScrollbar"
        )
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", lambda _event: self._open_in_mimo())

    def _build_detail_panel(self):
        self.detail_header = tk.Frame(
            self.detail_panel, bg=COLORS["panel_alt"], padx=28, pady=20,
            highlightthickness=1, highlightbackground=COLORS["line"]
        )
        self.detail_header.grid(row=0, column=0, sticky="ew")
        self.detail_header.grid_columnconfigure(0, weight=1)

        title_area = tk.Frame(self.detail_header, bg=COLORS["panel_alt"])
        title_area.grid(row=0, column=0, sticky="w")
        self.detail_title_var = tk.StringVar(value="请选择一个会话")
        tk.Label(
            title_area, textvariable=self.detail_title_var, bg=COLORS["panel_alt"],
            fg=COLORS["text"], font=("Microsoft YaHei UI", 18, "bold")
        ).pack(side=tk.LEFT)
        self.health_label = tk.Label(
            title_area, text="●  本地数据完整", bg=COLORS["panel_alt"],
            fg=COLORS["green"], font=("Microsoft YaHei UI", 9)
        )
        self.health_label.pack(side=tk.LEFT, padx=(16, 0))

        self.updated_summary_var = tk.StringVar(value="")
        tk.Label(
            self.detail_header, textvariable=self.updated_summary_var,
            bg=COLORS["panel_alt"], fg=COLORS["muted_dark"],
            font=("Microsoft YaHei UI", 8)
        ).grid(row=1, column=0, sticky="w", pady=(7, 0))

        actions = tk.Frame(self.detail_header, bg=COLORS["panel_alt"])
        actions.grid(row=0, column=1, rowspan=2, sticky="e")
        self._make_action_button(
            actions, "▶  打开会话", self._open_in_mimo, primary=True
        ).pack(side=tk.LEFT, padx=(0, 9))
        self._make_action_button(
            actions, "✎  重命名", self._rename_selected
        ).pack(side=tk.LEFT, padx=(0, 9))
        self._make_action_button(
            actions, "⋮", self._show_action_menu, width=3
        ).pack(side=tk.LEFT)

        body_container = tk.Frame(self.detail_panel, bg=COLORS["panel_alt"])
        body_container.grid(row=1, column=0, sticky="nsew")
        body_container.grid_rowconfigure(0, weight=1)
        body_container.grid_columnconfigure(0, weight=1)
        self.detail_canvas = tk.Canvas(
            body_container, bg=COLORS["panel_alt"], highlightthickness=0
        )
        self.detail_canvas.grid(row=0, column=0, sticky="nsew")
        body_scrollbar = ttk.Scrollbar(
            body_container, orient=tk.VERTICAL, command=self.detail_canvas.yview,
            style="Dark.Vertical.TScrollbar"
        )
        body_scrollbar.grid(row=0, column=1, sticky="ns")
        self.detail_canvas.configure(yscrollcommand=body_scrollbar.set)

        self.detail_body = tk.Frame(self.detail_canvas, bg=COLORS["panel_alt"])
        self.detail_window = self.detail_canvas.create_window(
            (0, 0), window=self.detail_body, anchor="nw"
        )
        self.detail_body.bind(
            "<Configure>",
            lambda _event: self.detail_canvas.configure(
                scrollregion=self.detail_canvas.bbox("all")
            ),
        )
        self.detail_canvas.bind(
            "<Configure>",
            lambda event: self.detail_canvas.itemconfigure(
                self.detail_window, width=event.width
            ),
        )
        self.detail_canvas.bind_all("<MouseWheel>", self._on_detail_mousewheel)

        self._build_metadata()
        self._build_metrics()
        self._build_diff_summary()
        self._build_local_files()
        self._build_child_sessions()

    def _build_metadata(self):
        section = tk.Frame(self.detail_body, bg=COLORS["panel_alt"], padx=28, pady=24)
        section.pack(fill=tk.X)
        section.grid_columnconfigure(1, weight=1)
        section.grid_columnconfigure(3, weight=1)
        self.meta_vars = {}
        fields = (
            ("会话 ID", "id", 0, 0),
            ("创建时间", "created", 0, 2),
            ("工作目录", "directory", 1, 0),
            ("更新时间", "updated", 1, 2),
            ("项目 ID", "project", 2, 0),
            ("归档时间", "archived", 2, 2),
        )
        for label, key, row, column in fields:
            tk.Label(
                section, text=label, bg=COLORS["panel_alt"], fg=COLORS["muted"],
                font=("Microsoft YaHei UI", 9)
            ).grid(row=row, column=column, sticky="w", pady=9, padx=(0, 16))
            variable = tk.StringVar(value="—")
            self.meta_vars[key] = variable
            font = ("Cascadia Mono", 9) if key in {"id", "directory", "project"} else (
                "Microsoft YaHei UI", 9
            )
            if key == "directory":
                value_frame = tk.Frame(section, bg=COLORS["panel_alt"])
                value_frame.grid(
                    row=row, column=column + 1, sticky="ew", pady=9, padx=(0, 32)
                )
                value_frame.grid_columnconfigure(0, weight=1)
                tk.Label(
                    value_frame, textvariable=variable, bg=COLORS["panel_alt"],
                    fg=COLORS["text"], font=font, anchor="w"
                ).grid(row=0, column=0, sticky="ew")
                self._make_inline_button(
                    value_frame, "复制", self._copy_work_directory
                ).grid(row=0, column=1, padx=(10, 6))
                self._make_inline_button(
                    value_frame, "打开", self._open_work_directory
                ).grid(row=0, column=2)
            else:
                tk.Label(
                    section, textvariable=variable, bg=COLORS["panel_alt"],
                    fg=COLORS["text"], font=font, anchor="w"
                ).grid(row=row, column=column + 1, sticky="ew", pady=9, padx=(0, 32))
        self._separator(self.detail_body)

    def _build_metrics(self):
        section = tk.Frame(self.detail_body, bg=COLORS["panel_alt"], padx=28, pady=23)
        section.pack(fill=tk.X)
        self.metric_vars = {}
        for column, (label, key) in enumerate((
            ("消息", "messages"), ("Parts", "parts"),
            ("子会话", "children"), ("影响文件", "files")
        )):
            section.grid_columnconfigure(column, weight=1)
            cell = tk.Frame(section, bg=COLORS["panel_alt"])
            cell.grid(row=0, column=column, sticky="ew")
            if column:
                tk.Frame(
                    section, bg=COLORS["line"], width=1, height=76
                ).grid(row=0, column=column, sticky="w")
            tk.Label(
                cell, text=label, bg=COLORS["panel_alt"], fg=COLORS["muted"],
                font=("Microsoft YaHei UI", 10)
            ).pack()
            variable = tk.StringVar(value="0")
            self.metric_vars[key] = variable
            tk.Label(
                cell, textvariable=variable, bg=COLORS["panel_alt"],
                fg=COLORS["accent"] if key in {"children", "files"} else COLORS["text"],
                font=("Cascadia Mono", 23, "bold")
            ).pack(pady=(9, 0))
        self._separator(self.detail_body)

    def _build_diff_summary(self):
        section = tk.Frame(self.detail_body, bg=COLORS["panel_alt"], padx=28, pady=24)
        section.pack(fill=tk.X)
        section.grid_columnconfigure(1, weight=3)
        section.grid_columnconfigure(3, weight=2)
        self.additions_var = tk.StringVar(value="+0")
        self.deletions_var = tk.StringVar(value="-0")
        tk.Label(
            section, textvariable=self.additions_var, bg=COLORS["panel_alt"],
            fg=COLORS["green"], font=("Cascadia Mono", 20, "bold")
        ).grid(row=0, column=0, sticky="w")
        tk.Label(
            section, text="添加行", bg=COLORS["panel_alt"], fg=COLORS["green"],
            font=("Microsoft YaHei UI", 9)
        ).grid(row=1, column=0, sticky="w")
        self.additions_bar = tk.Canvas(
            section, height=10, bg=COLORS["surface"], highlightthickness=0
        )
        self.additions_bar.grid(row=0, column=1, rowspan=2, sticky="ew", padx=(18, 34))
        tk.Label(
            section, textvariable=self.deletions_var, bg=COLORS["panel_alt"],
            fg=COLORS["red"], font=("Cascadia Mono", 20, "bold")
        ).grid(row=0, column=2, sticky="w")
        tk.Label(
            section, text="删除行", bg=COLORS["panel_alt"], fg=COLORS["red"],
            font=("Microsoft YaHei UI", 9)
        ).grid(row=1, column=2, sticky="w")
        self.deletions_bar = tk.Canvas(
            section, height=10, bg=COLORS["surface"], highlightthickness=0
        )
        self.deletions_bar.grid(row=0, column=3, rowspan=2, sticky="ew", padx=(18, 0))
        self._separator(self.detail_body)

    def _build_local_files(self):
        section = tk.Frame(self.detail_body, bg=COLORS["panel_alt"], padx=28, pady=22)
        section.pack(fill=tk.X)
        self._section_title(section, "LOCAL STORAGE", "本地文件")
        self.memory_status_var = tk.StringVar(value="—")
        self.diff_status_var = tk.StringVar(value="—")
        self.memory_path_var = tk.StringVar(value="")
        self.diff_path_var = tk.StringVar(value="")
        self._file_row(section, 2, "▤", "记忆文件", self.memory_path_var, self.memory_status_var)
        self._file_row(section, 3, "◇", "Diff 文件", self.diff_path_var, self.diff_status_var)
        self._separator(self.detail_body)

    def _build_child_sessions(self):
        section = tk.Frame(self.detail_body, bg=COLORS["panel_alt"], padx=28, pady=22)
        section.pack(fill=tk.BOTH, expand=True)
        self.child_heading_var = tk.StringVar(value="子会话 (0)")
        self._section_title(section, "RELATED SESSIONS", "", variable=self.child_heading_var)
        columns = ("title", "id")
        self.child_tree = ttk.Treeview(
            section, columns=columns, show="headings", height=5,
            style="Dark.Treeview", selectmode="none"
        )
        self.child_tree.heading("title", text="会话标题", anchor=tk.W)
        self.child_tree.heading("id", text="会话 ID", anchor=tk.W)
        self.child_tree.column("title", width=280, minwidth=180)
        self.child_tree.column("id", width=360, minwidth=220)
        self.child_tree.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        section.grid_columnconfigure(0, weight=1)

    def _build_utility_bar(self):
        bar = tk.Frame(
            self.root, height=58, bg=COLORS["panel"],
            highlightthickness=1, highlightbackground=COLORS["line"]
        )
        bar.grid(row=1, column=0, columnspan=2, sticky="ew")
        bar.grid_propagate(False)
        actions = tk.Frame(bar, bg=COLORS["panel"])
        actions.pack(side=tk.LEFT, fill=tk.Y, padx=12)
        self._make_footer_button(actions, "↻  刷新", self._load_sessions).pack(side=tk.LEFT)
        self._make_footer_button(actions, "▣  备份数据库", self._backup_db).pack(side=tk.LEFT)
        self._make_footer_button(actions, "⌕  重建搜索索引", self._rebuild_fts).pack(side=tk.LEFT)
        tk.Label(
            bar, textvariable=self.status_var, bg=COLORS["panel"],
            fg=COLORS["muted"], font=("Microsoft YaHei UI", 9)
        ).pack(side=tk.RIGHT, padx=22)

    def _bind_shortcuts(self):
        self.root.bind("<Control-f>", lambda _event: self.search_entry.focus_set())
        self.root.bind("<F5>", lambda _event: self._load_sessions())
        self.root.bind("<Return>", lambda _event: self._open_in_mimo())

    def _make_flat_button(self, parent, text, command, primary=False, width=None):
        return tk.Button(
            parent, text=text, command=command, width=width,
            bg=COLORS["accent_dark"] if primary else COLORS["surface"],
            fg="#E8FFFF" if primary else COLORS["text"],
            activebackground=COLORS["accent"] if primary else COLORS["surface_hover"],
            activeforeground=COLORS["bg"] if primary else COLORS["text"],
            relief="flat", borderwidth=0, padx=12, pady=7,
            font=("Microsoft YaHei UI", 9), cursor="hand2"
        )

    def _make_action_button(self, parent, text, command, primary=False, width=None):
        return tk.Button(
            parent, text=text, command=command, width=width,
            bg=COLORS["accent"] if primary else COLORS["surface"],
            fg=COLORS["bg"] if primary else COLORS["text"],
            activebackground="#55DADD" if primary else COLORS["surface_hover"],
            activeforeground=COLORS["bg"] if primary else COLORS["text"],
            highlightthickness=1,
            highlightbackground=COLORS["accent"] if primary else COLORS["line"],
            relief="flat", borderwidth=0, padx=15, pady=9,
            font=("Microsoft YaHei UI", 9, "bold" if primary else "normal"),
            cursor="hand2"
        )

    def _make_footer_button(self, parent, text, command):
        return tk.Button(
            parent, text=text, command=command, bg=COLORS["panel"],
            fg=COLORS["muted"], activebackground=COLORS["surface"],
            activeforeground=COLORS["text"], relief="flat", borderwidth=0,
            padx=14, pady=10, font=("Microsoft YaHei UI", 9), cursor="hand2"
        )

    def _make_inline_button(self, parent, text, command):
        return tk.Button(
            parent, text=text, command=command, bg=COLORS["surface"],
            fg=COLORS["muted"], activebackground=COLORS["surface_hover"],
            activeforeground=COLORS["text"], relief="flat", borderwidth=0,
            padx=9, pady=2, font=("Microsoft YaHei UI", 8), cursor="hand2"
        )

    def _separator(self, parent):
        tk.Frame(parent, bg=COLORS["line"], height=1).pack(fill=tk.X, padx=28)

    def _section_title(self, parent, eyebrow, title, variable=None):
        tk.Label(
            parent, text=eyebrow, bg=COLORS["panel_alt"], fg=COLORS["accent"],
            font=("Cascadia Mono", 8, "bold")
        ).grid(row=0, column=0, sticky="w")
        tk.Label(
            parent, text=title if variable is None else "",
            textvariable=variable, bg=COLORS["panel_alt"], fg=COLORS["text"],
            font=("Microsoft YaHei UI", 12, "bold")
        ).grid(row=1, column=0, sticky="w", pady=(4, 8))

    def _file_row(self, parent, row, icon, title, path_var, status_var):
        frame = tk.Frame(parent, bg=COLORS["panel_alt"], pady=10)
        frame.grid(row=row, column=0, sticky="ew")
        frame.grid_columnconfigure(2, weight=1)
        tk.Label(
            frame, text=icon, bg=COLORS["panel_alt"], fg=COLORS["muted"],
            font=("Segoe UI Symbol", 16)
        ).grid(row=0, column=0, padx=(0, 12))
        tk.Label(
            frame, text=title, bg=COLORS["panel_alt"], fg=COLORS["text"],
            font=("Microsoft YaHei UI", 9, "bold")
        ).grid(row=0, column=1, sticky="w", padx=(0, 22))
        tk.Label(
            frame, textvariable=path_var, bg=COLORS["panel_alt"],
            fg=COLORS["muted"], font=("Cascadia Mono", 8), anchor="w"
        ).grid(row=0, column=2, sticky="ew")
        tk.Label(
            frame, textvariable=status_var, bg=COLORS["panel_alt"],
            fg=COLORS["green"], font=("Microsoft YaHei UI", 9)
        ).grid(row=0, column=3, padx=(18, 0))

    def _on_detail_mousewheel(self, event):
        if (
            self.detail_canvas.winfo_exists()
            and event.x_root >= self.detail_panel.winfo_rootx()
        ):
            self.detail_canvas.yview_scroll(int(-event.delta / 120), "units")
            return "break"
        return None

    def _show_root_sessions(self):
        if self.show_all_var.get():
            self.show_all_var.set(False)
            self._load_sessions()

    def _show_action_menu(self):
        menu = tk.Menu(
            self.root, tearoff=False, bg=COLORS["surface"],
            fg=COLORS["text"], activebackground="#4A262B",
            activeforeground=COLORS["red"], relief="flat", borderwidth=1
        )
        menu.add_command(label="删除会话", command=self._delete_selected)
        menu.add_command(label="删除（含消息）", command=self._delete_with_messages)
        x = self.root.winfo_pointerx()
        y = self.root.winfo_pointery()
        menu.tk_popup(x, y)

    def _ask_for_title(self, current_title, session_id):
        dialog = tk.Toplevel(self.root)
        dialog.title("重命名会话")
        dialog.configure(bg=COLORS["panel_alt"])
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.geometry(f"460x220+{self.root.winfo_rootx() + 250}+{self.root.winfo_rooty() + 180}")

        result = {"value": None}
        tk.Label(
            dialog, text="重命名会话", bg=COLORS["panel_alt"],
            fg=COLORS["text"], font=("Microsoft YaHei UI", 15, "bold")
        ).pack(anchor="w", padx=24, pady=(22, 5))
        tk.Label(
            dialog, text=f"会话 ID: {session_id}", bg=COLORS["panel_alt"],
            fg=COLORS["muted"], font=("Cascadia Mono", 8)
        ).pack(anchor="w", padx=24)
        entry = tk.Entry(
            dialog, bg=COLORS["bg"], fg=COLORS["text"],
            insertbackground=COLORS["accent"], relief="flat",
            highlightthickness=1, highlightbackground=COLORS["line"],
            highlightcolor=COLORS["accent"], font=("Microsoft YaHei UI", 10)
        )
        entry.pack(fill=tk.X, padx=24, pady=18, ipady=8)
        entry.insert(0, current_title)
        entry.select_range(0, tk.END)
        entry.focus_set()

        buttons = tk.Frame(dialog, bg=COLORS["panel_alt"])
        buttons.pack(fill=tk.X, padx=24)
        self._make_action_button(buttons, "取消", dialog.destroy).pack(side=tk.RIGHT)

        def submit():
            value = entry.get().strip()
            if value:
                result["value"] = value
                dialog.destroy()

        self._make_action_button(
            buttons, "保存标题", submit, primary=True
        ).pack(side=tk.RIGHT, padx=(0, 9))
        entry.bind("<Return>", lambda _event: submit())
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        self.root.wait_window(dialog)
        return result["value"]

    def _selected_directory(self):
        if not self.selected_session:
            return ""
        return self.selected_session["directory"] or ""

    def _copy_work_directory(self):
        directory = self._selected_directory()
        if not directory:
            messagebox.showinfo("提示", "当前会话没有工作目录")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(directory)
        self.root.update()
        self.status_var.set(f"已复制工作目录: {directory}")

    def _open_work_directory(self):
        directory = self._selected_directory()
        sid = self.meta_vars["id"].get() if hasattr(self, "meta_vars") else ""
        try:
            fallback_dir = open_directory_with_fallback(sid, directory)
            if fallback_dir:
                self.status_var.set(
                    f"原 Worktree 已清理，已打开原项目目录: {fallback_dir}"
                )
            else:
                self.status_var.set(f"已打开工作目录: {directory}")
        except FileNotFoundError:
            messagebox.showerror("错误", f"工作目录不存在或不可访问：\n\n{directory or '无'}")
        except Exception as e:
            messagebox.showerror("错误", f"打开工作目录失败：{e}")

    def _load_sessions(self):
        self.status_var.set("加载中...")
        self.root.update_idletasks()

        try:
            previous_id = self.selected_session["id"] if self.selected_session else None
            root_only = not self.show_all_var.get()
            self.sessions = get_sessions(root_only=root_only)
            self._refresh_tree()
            hidden = len(get_sessions(root_only=False)) - len(self.sessions) if root_only else 0
            if hidden > 0:
                self.status_var.set(f"●  已加载 {len(self.sessions)} 个会话 · {hidden} 个子会话已隐藏")
            else:
                self.status_var.set(f"●  已加载 {len(self.sessions)} 个会话")
            target_id = previous_id if previous_id in self.tree.get_children() else None
            if target_id is None and self.tree.get_children():
                target_id = self.tree.get_children()[0]
            if target_id:
                self.tree.selection_set(target_id)
                self.tree.focus(target_id)
                self.tree.see(target_id)
                self._select_session_by_id(target_id)
        except Exception as e:
            messagebox.showerror("错误", f"加载失败: {e}")
            self.status_var.set("加载失败")

    def _on_toggle_sub_sessions(self):
        self._load_sessions()

    def _refresh_tree(self, sessions=None):
        self.tree.delete(*self.tree.get_children())
        data = sessions if sessions is not None else self.sessions

        for s in data:
            sid = s["id"]
            title = s["title"] or "(无标题)"
            display_title = title[:28] + "..." if len(title) > 28 else title
            directory = s["directory"] or ""
            display_dir = os.path.basename(directory.rstrip("\\/")) or directory
            updated = ts_to_str(s["time_updated"])
            if updated != "无":
                updated = updated[5:16]

            msg_count = get_message_count(sid)
            sub_count = get_sub_session_count(sid) if s["parent_id"] is None else 0

            self.tree.insert("", tk.END, iid=sid, values=(
                display_title, display_dir, updated, msg_count, sub_count
            ))

    def _on_search(self, *args):
        keyword = self.search_var.get().strip().lower()
        if not keyword:
            self._refresh_tree()
            return
        filtered = [s for s in self.sessions if keyword in (s["title"] or "").lower()
                    or keyword in (s["directory"] or "").lower()
                    or keyword in s["id"].lower()]
        self._refresh_tree(filtered)

    def _on_select(self, event):
        selection = self.tree.selection()
        if not selection:
            return
        self._select_session_by_id(selection[0])

    def _select_session_by_id(self, sid):
        session = next((s for s in self.sessions if s["id"] == sid), None)
        if not session:
            return
        self.selected_session = session
        self._show_detail(session)

    def _show_detail(self, session):
        sid = session["id"]
        msg_count = get_message_count(sid)
        part_count = get_part_count(sid)
        sub_sessions = get_sub_sessions(sid)

        has_memory = os.path.exists(os.path.join(MEMORY_BASE, sid))
        has_diff = os.path.exists(os.path.join(STORAGE_DIFF_BASE, f"{sid}.json"))

        title = session["title"] or "(无标题)"
        self.detail_title_var.set(title)
        self.updated_summary_var.set(f"最后更新于 {ts_to_str(session['time_updated'])}")
        self.meta_vars["id"].set(sid)
        self.meta_vars["directory"].set(session["directory"] or "无")
        self.meta_vars["project"].set(session["project_id"] or "无")
        self.meta_vars["created"].set(ts_to_str(session["time_created"]))
        self.meta_vars["updated"].set(ts_to_str(session["time_updated"]))
        self.meta_vars["archived"].set(ts_to_str(session["time_archived"]))

        self.metric_vars["messages"].set(str(msg_count))
        self.metric_vars["parts"].set(str(part_count))
        self.metric_vars["children"].set(str(len(sub_sessions)))
        self.metric_vars["files"].set(str(session["summary_files"] or 0))
        additions = session["summary_additions"] or 0
        deletions = session["summary_deletions"] or 0
        self.additions_var.set(f"+{additions}")
        self.deletions_var.set(f"-{deletions}")
        self._draw_diff_bars(additions, deletions)

        self.memory_path_var.set(os.path.join(MEMORY_BASE, sid))
        self.diff_path_var.set(os.path.join(STORAGE_DIFF_BASE, f"{sid}.json"))
        self.memory_status_var.set("正常" if has_memory else "无")
        self.diff_status_var.set("正常" if has_diff else "无")
        health = has_memory and has_diff
        self.health_label.config(
            text="●  本地数据完整" if health else "●  本地数据不完整",
            fg=COLORS["green"] if health else COLORS["red"],
        )

        self.child_tree.delete(*self.child_tree.get_children())
        for sub in sub_sessions:
            self.child_tree.insert(
                "", tk.END, values=(sub["title"] or "(无标题)", sub["id"])
            )
        self.child_heading_var.set(f"子会话 ({len(sub_sessions)})")
        self.detail_canvas.yview_moveto(0)

    def _draw_diff_bars(self, additions, deletions):
        self.root.update_idletasks()
        for canvas, value, color, maximum in (
            (self.additions_bar, additions, COLORS["green"], max(additions, deletions, 1)),
            (self.deletions_bar, deletions, COLORS["red"], max(additions, deletions, 1)),
        ):
            canvas.delete("all")
            width = max(canvas.winfo_width(), 20)
            height = max(canvas.winfo_height(), 10)
            fill_width = max(2, int(width * min(value / maximum, 1))) if value else 0
            canvas.create_rectangle(0, 0, fill_width, height, fill=color, outline="")

    def _rename_selected(self):
        if not self.selected_session:
            messagebox.showinfo("提示", "请先选择一个会话")
            return

        sid = self.selected_session["id"]
        current_title = self.selected_session["title"] or ""

        new_title = self._ask_for_title(current_title, sid)

        if new_title is None or new_title == current_title:
            return

        try:
            rename_session(sid, new_title)
            self._load_sessions()
            self.status_var.set(f"已重命名: {sid}")
            messagebox.showinfo("成功", "会话标题已更新")
        except Exception as e:
            messagebox.showerror("错误", f"重命名失败: {e}")

    def _open_in_mimo(self):
        if not self.selected_session:
            messagebox.showinfo("提示", "请先选择一个会话")
            return

        sid = self.selected_session["id"]
        directory = self.selected_session["directory"] or ""

        if not os.path.exists(MIMO_CMD):
            messagebox.showerror("错误", f"找不到 MiMo Code: {MIMO_CMD}")
            return

        try:
            process, fallback_dir = launch_mimo_session(sid, directory)
            if fallback_dir:
                self.status_var.set(f"原 Worktree 已清理，已用原项目目录打开会话: {sid}")
            elif not directory or not os.path.isdir(directory):
                self.status_var.set(f"原工作目录已不存在，已尝试仅按会话 ID 打开: {sid}")
            else:
                self.status_var.set(f"已打开会话: {sid}")
        except Exception as e:
            messagebox.showerror("错误", f"打开失败: {e}")

    def _delete_selected(self):
        self._do_delete(delete_messages=False)

    def _delete_with_messages(self):
        self._do_delete(delete_messages=True)

    def _do_delete(self, delete_messages):
        if not self.selected_session:
            messagebox.showinfo("提示", "请先选择一个会话")
            return

        sid = self.selected_session["id"]
        title = self.selected_session["title"] or "(无标题)"
        sub_sessions = get_sub_sessions(sid)

        msg = f"确定要删除以下会话吗？\n\n标题: {title[:60]}\nID: {sid}"
        if sub_sessions:
            msg += f"\n\n该会话有 {len(sub_sessions)} 个子会话，将一并删除"
        if delete_messages:
            msg += "\n\n注意: 会同时删除所有消息记录！"
        else:
            msg += "\n\n注意: 仅删除会话元数据，消息记录保留"

        msg += "\n\n操作前会自动备份数据库"

        if not messagebox.askyesno("确认删除", msg, icon="warning"):
            return

        try:
            self.status_var.set("备份数据库中...")
            self.root.update_idletasks()
            backup_path = backup_db()

            self.status_var.set("删除中...")
            self.root.update_idletasks()
            deleted_count = delete_session(sid, delete_messages)

            self.selected_session = None
            self._load_sessions()
            self.status_var.set(f"已删除 {deleted_count} 个会话，备份: {backup_path}")
            messagebox.showinfo("成功", f"已删除 {deleted_count} 个会话\n备份位置: {backup_path}")
        except Exception as e:
            messagebox.showerror("错误", f"删除失败: {e}\n\n请确保 MiMo Code 已关闭")
            self.status_var.set("删除失败")

    def _rebuild_fts(self):
        if not messagebox.askyesno("确认", "重建全文搜索索引？\n\n请确保 MiMo Code 已关闭"):
            return
        try:
            rebuild_fts()
            self.status_var.set("搜索索引已重建")
            messagebox.showinfo("成功", "全文搜索索引已重建")
        except Exception as e:
            messagebox.showerror("错误", f"重建失败: {e}")

    def _backup_db(self):
        try:
            self.status_var.set("备份中...")
            self.root.update_idletasks()
            path = backup_db()
            self.status_var.set(f"备份完成: {path}")
            messagebox.showinfo("成功", f"备份已保存到:\n{path}")
        except Exception as e:
            messagebox.showerror("错误", f"备份失败: {e}")


def main():
    if not os.path.exists(DB_PATH):
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(
            "MiMo Code 会话管理",
            f"找不到 MiMo Code 数据库：\n\n{DB_PATH}",
            parent=root,
        )
        root.destroy()
        return

    root = tk.Tk()
    SessionManagerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
