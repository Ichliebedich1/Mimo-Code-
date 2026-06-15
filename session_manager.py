import sqlite3
import os
import shutil
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from datetime import datetime
import threading

DB_PATH = r"D:\MiMoCode\home\.local\share\mimocode\mimocode.db"
MEMORY_BASE = r"D:\MiMoCode\home\.local\share\mimocode\memory\sessions"
STORAGE_DIFF_BASE = r"D:\MiMoCode\home\.local\share\mimocode\storage\session_diff"
BACKUP_DIR = r"C:\Users\Administrator\Desktop\MiMo Code Project\会话记录管理\backups"
MIMO_CMD = r"D:\MiMoCode\mimo.cmd"


def ts_to_str(ts):
    if ts is None:
        return "无"
    try:
        return datetime.fromtimestamp(ts / 1000).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return str(ts)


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
    return rows


def get_sub_session_count(session_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM session WHERE parent_id = ?", (session_id,))
    count = cursor.fetchone()[0]
    conn.close()
    return count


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
    cursor.execute("SELECT id, title FROM session WHERE parent_id = ?", (session_id,))
    rows = cursor.fetchall()
    conn.close()
    return rows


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


class SessionManagerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("MiMo Code 会话记录管理")
        self.root.geometry("1200x700")
        self.root.minsize(1000, 600)

        self.sessions = []
        self.all_sessions = []
        self.selected_session = None
        self.show_all_var = tk.BooleanVar(value=False)

        self._build_ui()
        self._load_sessions()

    def _build_ui(self):
        # 顶部工具栏
        toolbar = ttk.Frame(self.root, padding=5)
        toolbar.pack(fill=tk.X)

        ttk.Button(toolbar, text="刷新", command=self._load_sessions).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="重命名", command=self._rename_selected).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="删除会话", command=self._delete_selected).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="删除(含消息)", command=self._delete_with_messages).pack(side=tk.LEFT, padx=2)
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=5)
        ttk.Button(toolbar, text="打开会话", command=self._open_in_mimo).pack(side=tk.LEFT, padx=2)
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=5)
        ttk.Checkbutton(toolbar, text="显示子会话", variable=self.show_all_var,
                        command=self._on_toggle_sub_sessions).pack(side=tk.LEFT, padx=2)
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=5)
        ttk.Button(toolbar, text="重建搜索索引", command=self._rebuild_fts).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="备份数据库", command=self._backup_db).pack(side=tk.LEFT, padx=2)

        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(toolbar, textvariable=self.status_var).pack(side=tk.RIGHT, padx=5)

        # 搜索框
        search_frame = ttk.Frame(self.root, padding=(5, 0))
        search_frame.pack(fill=tk.X)
        ttk.Label(search_frame, text="搜索:").pack(side=tk.LEFT)
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", self._on_search)
        ttk.Entry(search_frame, textvariable=self.search_var, width=50).pack(side=tk.LEFT, padx=5)

        # 主内容区 - 左右分栏
        paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 左侧会话列表
        left_frame = ttk.Frame(paned)
        paned.add(left_frame, weight=2)

        columns = ("title", "directory", "updated", "messages", "sub_sessions")
        self.tree = ttk.Treeview(left_frame, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("title", text="会话标题", anchor=tk.W)
        self.tree.heading("directory", text="工作目录", anchor=tk.W)
        self.tree.heading("updated", text="最后更新", anchor=tk.W)
        self.tree.heading("messages", text="消息数", anchor=tk.CENTER)
        self.tree.heading("sub_sessions", text="子会话", anchor=tk.CENTER)

        self.tree.column("title", width=300, minwidth=150)
        self.tree.column("directory", width=200, minwidth=100)
        self.tree.column("updated", width=150, minwidth=120)
        self.tree.column("messages", width=60, minwidth=50, anchor=tk.CENTER)
        self.tree.column("sub_sessions", width=60, minwidth=50, anchor=tk.CENTER)

        scrollbar = ttk.Scrollbar(left_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", lambda e: self._rename_selected())

        # 右侧详情面板
        right_frame = ttk.LabelFrame(paned, text="会话详情", padding=10)
        paned.add(right_frame, weight=1)

        self.detail_text = tk.Text(right_frame, wrap=tk.WORD, state=tk.DISABLED, font=("Consolas", 10))
        detail_scroll = ttk.Scrollbar(right_frame, orient=tk.VERTICAL, command=self.detail_text.yview)
        self.detail_text.configure(yscrollcommand=detail_scroll.set)
        self.detail_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        detail_scroll.pack(side=tk.RIGHT, fill=tk.Y)

    def _load_sessions(self):
        self.status_var.set("加载中...")
        self.root.update_idletasks()

        try:
            root_only = not self.show_all_var.get()
            self.sessions = get_sessions(root_only=root_only)
            self._refresh_tree()
            hidden = len(get_sessions(root_only=False)) - len(self.sessions) if root_only else 0
            if hidden > 0:
                self.status_var.set(f"已加载 {len(self.sessions)} 个会话 ({hidden} 个子会话已隐藏)")
            else:
                self.status_var.set(f"已加载 {len(self.sessions)} 个会话")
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
            # 截断过长的标题（checkpoint-writer 的 prompt）
            display_title = title[:80] + "..." if len(title) > 80 else title
            directory = s["directory"] or ""
            # 截断目录路径
            display_dir = "..." + directory[-40:] if len(directory) > 40 else directory
            updated = ts_to_str(s["time_updated"])

            msg_count = get_message_count(sid)
            sub_count = get_sub_session_count(sid) if s["parent_id"] is None else 0

            self.tree.insert("", tk.END, iid=sid, values=(
                display_title, display_dir, updated, msg_count, sub_count if sub_count > 0 else ""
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
        sid = selection[0]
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

        lines = [
            f"会话ID: {sid}",
            f"",
            f"标题: {session['title'] or '(无标题)'}",
            f"",
            f"工作目录: {session['directory'] or '无'}",
            f"项目ID: {session['project_id'] or '无'}",
            f"",
            f"创建时间: {ts_to_str(session['time_created'])}",
            f"更新时间: {ts_to_str(session['time_updated'])}",
            f"归档时间: {ts_to_str(session['time_archived'])}",
            f"",
            f"消息数: {msg_count}",
            f"部件数: {part_count}",
            f"文件增加: {session['summary_additions'] or 0}",
            f"文件删除: {session['summary_deletions'] or 0}",
            f"影响文件: {session['summary_files'] or 0}",
            f"",
            f"记忆文件: {'有' if has_memory else '无'}",
            f"Diff文件: {'有' if has_diff else '无'}",
        ]

        if sub_sessions:
            lines.append(f"")
            lines.append(f"子会话 ({len(sub_sessions)}):")
            for sub in sub_sessions:
                sub_title = sub["title"] or "(无标题)"
                if len(sub_title) > 60:
                    sub_title = sub_title[:60] + "..."
                lines.append(f"  - {sub['id']}: {sub_title}")

        self.detail_text.config(state=tk.NORMAL)
        self.detail_text.delete("1.0", tk.END)
        self.detail_text.insert("1.0", "\n".join(lines))
        self.detail_text.config(state=tk.DISABLED)

    def _rename_selected(self):
        if not self.selected_session:
            messagebox.showinfo("提示", "请先选择一个会话")
            return

        sid = self.selected_session["id"]
        current_title = self.selected_session["title"] or ""

        new_title = simpledialog.askstring(
            "重命名会话",
            f"输入新标题:\n(会话ID: {sid})",
            initialvalue=current_title,
            parent=self.root
        )

        if new_title is None or new_title == current_title:
            return

        try:
            rename_session(sid, new_title)
            self.selected_session["title"] = new_title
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
            # 创建临时批处理文件，使用 GBK 编码避免中文路径问题
            bat_path = os.path.join(BACKUP_DIR, "_open_session.bat")
            os.makedirs(BACKUP_DIR, exist_ok=True)
            with open(bat_path, "w", encoding="gbk") as f:
                f.write(f'@echo off\n')
                f.write(f'cd /d "{directory}"\n')
                f.write(f'"{MIMO_CMD}" -s {sid}\n')
                f.write(f'pause\n')

            # 用 CREATE_NEW_CONSOLE 在新窗口中运行
            subprocess.Popen(
                ["cmd", "/c", bat_path],
                creationflags=subprocess.CREATE_NEW_CONSOLE
            )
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
    # 检查数据库是否存在
    if not os.path.exists(DB_PATH):
        print(f"错误: 找不到数据库文件 {DB_PATH}")
        return

    root = tk.Tk()
    app = SessionManagerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
