import subprocess
import json
import os
import sqlite3
import tempfile
import unittest
from unittest import mock

import session_manager


class LaunchMimoSessionTests(unittest.TestCase):
    def test_uses_portable_launcher_and_session_directory(self):
        session_id = "ses_test"
        directory = r"C:\work path\project"
        process = object()

        with mock.patch.object(
            session_manager.subprocess, "Popen", return_value=process
        ) as popen, mock.patch.object(
            session_manager.os.path, "isdir", return_value=True
        ), mock.patch.object(
            session_manager, "bridge_runtime_dirs", return_value=[]
        ):
            result, fallback_dir = session_manager.launch_mimo_session(session_id, directory)

        self.assertIs(result, process)
        self.assertIsNone(fallback_dir)
        self.assertEqual(
            session_manager.MIMO_CMD,
            r"D:\AI\Mimo2 Codex\.tools\node-v22.22.3-win-x64\mimo.cmd",
        )
        popen.assert_called_once_with(
            [session_manager.MIMO_CMD, "-s", session_id],
            cwd=directory,
            creationflags=subprocess.CREATE_NEW_CONSOLE,
        )

    def test_bridge_worktree_missing_falls_back_to_workspace_path(self):
        session_id = "ses_bridge"
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        runtime_dir = os.path.join(temp_dir.name, "runtime")
        tasks_dir = os.path.join(runtime_dir, "tasks")
        os.makedirs(tasks_dir)
        workspace = os.path.join(temp_dir.name, "original-project")
        os.makedirs(workspace)
        worktree_dir = os.path.join(runtime_dir, "worktrees", "repo1", "task_abc123")
        with open(os.path.join(tasks_dir, "task_abc123.json"), "w", encoding="utf-8") as f:
            json.dump({
                "task_id": "task_abc123",
                "session_id": session_id,
                "config": {"workspace_path": workspace},
            }, f)
        process = object()

        with mock.patch.object(
            session_manager.subprocess, "Popen", return_value=process
        ) as popen, mock.patch.object(
            session_manager, "bridge_runtime_dirs", return_value=[runtime_dir]
        ):
            result, fallback_dir = session_manager.launch_mimo_session(session_id, worktree_dir)

        self.assertIs(result, process)
        self.assertEqual(fallback_dir, workspace)
        popen.assert_called_once_with(
            [session_manager.MIMO_CMD, "-s", session_id],
            cwd=workspace,
            creationflags=subprocess.CREATE_NEW_CONSOLE,
        )

    def test_sub_session_resolves_fallback_via_session_id_scan(self):
        session_id = "ses_sub_001"
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        runtime_dir = os.path.join(temp_dir.name, "runtime")
        tasks_dir = os.path.join(runtime_dir, "tasks")
        os.makedirs(tasks_dir)
        workspace = os.path.join(temp_dir.name, "sub-project")
        os.makedirs(workspace)
        worktree_dir = os.path.join(runtime_dir, "worktrees", "repo1", "task_xyz999")
        with open(os.path.join(tasks_dir, "task_xyz999.json"), "w", encoding="utf-8") as f:
            json.dump({
                "task_id": "task_xyz999",
                "session_id": session_id,
                "config": {"workspace_path": workspace},
            }, f)
        process = object()

        with mock.patch.object(
            session_manager.subprocess, "Popen", return_value=process
        ) as popen, mock.patch.object(
            session_manager, "bridge_runtime_dirs", return_value=[runtime_dir]
        ):
            result, fallback_dir = session_manager.launch_mimo_session(session_id, worktree_dir)

        self.assertEqual(fallback_dir, workspace)
        popen.assert_called_once_with(
            [session_manager.MIMO_CMD, "-s", session_id],
            cwd=workspace,
            creationflags=subprocess.CREATE_NEW_CONSOLE,
        )

    def test_empty_directory_resolves_fallback_via_session_id_scan(self):
        session_id = "ses_scan_only"
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        runtime_dir = os.path.join(temp_dir.name, "runtime")
        tasks_dir = os.path.join(runtime_dir, "tasks")
        os.makedirs(tasks_dir)
        workspace = os.path.join(temp_dir.name, "scan-project")
        os.makedirs(workspace)
        with open(os.path.join(tasks_dir, "task_scan001.json"), "w", encoding="utf-8") as f:
            json.dump({
                "task_id": "task_scan001",
                "session_id": session_id,
                "config": {"workspace_path": workspace},
            }, f)
        process = object()

        with mock.patch.object(
            session_manager.subprocess, "Popen", return_value=process
        ) as popen, mock.patch.object(
            session_manager, "bridge_runtime_dirs", return_value=[runtime_dir]
        ):
            result, fallback_dir = session_manager.launch_mimo_session(session_id, "")

        self.assertIs(result, process)
        self.assertEqual(fallback_dir, workspace)
        popen.assert_called_once_with(
            [session_manager.MIMO_CMD, "-s", session_id],
            cwd=workspace,
            creationflags=subprocess.CREATE_NEW_CONSOLE,
        )

    def test_missing_directory_without_bridge_task_passes_none_cwd(self):
        session_id = "ses_no_bridge"
        directory = r"C:\nonexistent\path\that\does_not_exist"

        process = object()

        with mock.patch.object(
            session_manager.subprocess, "Popen", return_value=process
        ) as popen, mock.patch.object(
            session_manager, "bridge_runtime_dirs", return_value=[]
        ):
            result, fallback_dir = session_manager.launch_mimo_session(session_id, directory)

        self.assertIs(result, process)
        self.assertIsNone(fallback_dir)
        popen.assert_called_once_with(
            [session_manager.MIMO_CMD, "-s", session_id],
            cwd=None,
            creationflags=subprocess.CREATE_NEW_CONSOLE,
        )


class SessionMutationTests(unittest.TestCase):
    def test_rename_updates_database_without_mutating_sqlite_row(self):
        session_id = "ses_test"
        with mock.patch.object(session_manager.sqlite3, "connect") as connect:
            connection = connect.return_value
            cursor = connection.cursor.return_value

            session_manager.rename_session(session_id, "新标题")

        cursor.execute.assert_called_once_with(
            "UPDATE session SET title = ? WHERE id = ?",
            ("新标题", session_id),
        )
        connection.commit.assert_called_once_with()
        connection.close.assert_called_once_with()


class DirectoryActionTests(unittest.TestCase):
    def test_open_directory_uses_system_file_browser(self):
        directory = r"C:\work path\project"
        with mock.patch.object(session_manager.os.path, "isdir", return_value=True), \
                mock.patch.object(session_manager.os, "startfile") as startfile:
            session_manager.open_directory(directory)

        startfile.assert_called_once_with(directory)

    def test_open_directory_rejects_missing_directory(self):
        with mock.patch.object(session_manager.os.path, "isdir", return_value=False), \
                mock.patch.object(session_manager.os, "startfile") as startfile:
            with self.assertRaises(FileNotFoundError):
                session_manager.open_directory(r"C:\missing")

        startfile.assert_not_called()

    def test_open_directory_with_fallback_opens_bridge_workspace(self):
        session_id = "ses_fallback_test"
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        runtime_dir = os.path.join(temp_dir.name, "runtime")
        tasks_dir = os.path.join(runtime_dir, "tasks")
        os.makedirs(tasks_dir)
        workspace = os.path.join(temp_dir.name, "original-project")
        os.makedirs(workspace)
        worktree_dir = os.path.join(runtime_dir, "worktrees", "repo1", "task_fallback1")
        with open(os.path.join(tasks_dir, "task_fallback1.json"), "w", encoding="utf-8") as f:
            json.dump({
                "task_id": "task_fallback1",
                "session_id": session_id,
                "config": {"workspace_path": workspace},
            }, f)

        with mock.patch.object(
            session_manager, "bridge_runtime_dirs", return_value=[runtime_dir]
        ), mock.patch.object(
            session_manager.os, "startfile"
        ) as startfile:
            fallback_dir = session_manager.open_directory_with_fallback(
                session_id, worktree_dir
            )

        self.assertEqual(fallback_dir, workspace)
        startfile.assert_called_once_with(workspace)


class BridgeDeletedSessionFilterTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.db_path = os.path.join(self.temp_dir.name, "mimocode.db")
        self.tombstone_path = os.path.join(self.temp_dir.name, "deleted-mimo-sessions.json")
        self.runtime_dir = os.path.join(self.temp_dir.name, "bridge-runtime")
        self.db_patch = mock.patch.object(session_manager, "DB_PATH", self.db_path)
        self.path_patch = mock.patch.object(
            session_manager,
            "bridge_deleted_session_paths",
            return_value=[self.tombstone_path],
        )
        self.runtime_patch = mock.patch.object(
            session_manager,
            "bridge_runtime_dirs",
            return_value=[self.runtime_dir],
        )
        self.db_patch.start()
        self.path_patch.start()
        self.runtime_patch.start()
        self.addCleanup(self.db_patch.stop)
        self.addCleanup(self.path_patch.stop)
        self.addCleanup(self.runtime_patch.stop)
        self._create_db()

    def _create_db(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE session (
                id TEXT PRIMARY KEY,
                title TEXT,
                directory TEXT,
                time_created INTEGER,
                time_updated INTEGER,
                time_archived INTEGER,
                project_id TEXT,
                summary_additions INTEGER,
                summary_deletions INTEGER,
                summary_files INTEGER,
                parent_id TEXT
            )
            """
        )
        rows = [
            ("ses_keep", "Keep", r"C:\work\keep", 1, 30, None, "p", 0, 0, 0, None),
            ("ses_deleted", "Deleted", r"C:\work\deleted", 1, 20, None, "p", 0, 0, 0, None),
            ("ses_task_dir", "Task Dir", r"C:\work\task_bridge_deleted", 1, 10, None, "p", 0, 0, 0, None),
            ("ses_active_task_dir", "Active Task Dir", r"C:\work\task_bridge_active", 1, 9, None, "p", 0, 0, 0, None),
            ("ses_child_keep", "Child Keep", r"C:\work\child_keep", 1, 5, None, "p", 0, 0, 0, "ses_keep"),
            ("ses_child_deleted", "Child Deleted", r"C:\work\child_deleted", 1, 4, None, "p", 0, 0, 0, "ses_keep"),
        ]
        cursor.executemany(
            """
            INSERT INTO session (
                id, title, directory, time_created, time_updated, time_archived,
                project_id, summary_additions, summary_deletions, summary_files, parent_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.commit()
        conn.close()

    def _write_tombstones(self):
        with open(self.tombstone_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "version": 1,
                    "sessions": [
                        {"task_id": "task_bridge_deleted", "session_id": None, "deleted_at": "2026-06-22T00:00:00Z"},
                        {"task_id": "task_other", "session_id": "ses_deleted", "deleted_at": "2026-06-22T00:00:01Z"},
                        {"task_id": "task_child", "session_id": "ses_child_deleted", "deleted_at": "2026-06-22T00:00:02Z"},
                    ],
                },
                f,
            )

    def test_get_sessions_hides_bridge_deleted_rows(self):
        self._write_tombstones()

        rows = session_manager.get_sessions(root_only=True)
        ids = [row["id"] for row in rows]

        self.assertEqual(ids, ["ses_keep", "ses_active_task_dir"])

    def test_get_sessions_all_hides_deleted_sub_sessions_too(self):
        self._write_tombstones()

        rows = session_manager.get_sessions(root_only=False)
        ids = [row["id"] for row in rows]

        self.assertIn("ses_keep", ids)
        self.assertIn("ses_child_keep", ids)
        self.assertIn("ses_active_task_dir", ids)
        self.assertNotIn("ses_deleted", ids)
        self.assertNotIn("ses_task_dir", ids)
        self.assertNotIn("ses_child_deleted", ids)

    def test_sub_sessions_and_count_honor_bridge_deleted_rows(self):
        self._write_tombstones()

        rows = session_manager.get_sub_sessions("ses_keep")

        self.assertEqual([row["id"] for row in rows], ["ses_child_keep"])
        self.assertEqual(session_manager.get_sub_session_count("ses_keep"), 1)

    def test_missing_or_malformed_tombstone_shows_all_sessions(self):
        rows_without_file = session_manager.get_sessions(root_only=True)
        self.assertEqual(
            [row["id"] for row in rows_without_file],
            ["ses_keep", "ses_deleted", "ses_task_dir", "ses_active_task_dir"],
        )

        with open(self.tombstone_path, "w", encoding="utf-8") as f:
            f.write("{not valid json")

        rows_with_bad_file = session_manager.get_sessions(root_only=True)
        self.assertEqual(
            [row["id"] for row in rows_with_bad_file],
            ["ses_keep", "ses_deleted", "ses_task_dir", "ses_active_task_dir"],
        )

    def test_missing_bridge_task_file_hides_old_deleted_task_session(self):
        tasks_dir = os.path.join(self.runtime_dir, "tasks")
        os.makedirs(tasks_dir)
        with open(os.path.join(tasks_dir, "task_bridge_active.json"), "w", encoding="utf-8") as f:
            f.write("{}")

        rows = session_manager.get_sessions(root_only=True)
        ids = [row["id"] for row in rows]

        self.assertIn("ses_keep", ids)
        self.assertIn("ses_deleted", ids)
        self.assertIn("ses_active_task_dir", ids)
        self.assertNotIn("ses_task_dir", ids)


if __name__ == "__main__":
    unittest.main()
