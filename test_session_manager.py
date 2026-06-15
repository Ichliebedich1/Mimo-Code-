import subprocess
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
        ) as popen:
            result = session_manager.launch_mimo_session(session_id, directory)

        self.assertIs(result, process)
        self.assertEqual(
            session_manager.MIMO_CMD,
            r"D:\AI\Mimo2 Codex\.tools\node-v22.22.3-win-x64\mimo.cmd",
        )
        popen.assert_called_once_with(
            [session_manager.MIMO_CMD, "-s", session_id],
            cwd=directory,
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


if __name__ == "__main__":
    unittest.main()
