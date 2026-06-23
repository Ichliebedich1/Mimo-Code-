# Bridge Session Fallback

## Module Goal

让 MiMo Code 会话管理程序能正常打开由 MiMo Bridge 创建的历史任务会话，即使该任务的临时 Worktree 已被合并或清理。

## Task Goal

当 MiMo 数据库里的会话 `directory` 指向不存在的 Bridge `runtime/worktrees/<repoId>/task_xxx` 时，自动回退到 Bridge task JSON 里的原项目目录 `config.workspace_path`。

## Current Status

Implemented and locally verified.

- Code commit: `09f70d03 fix: fallback for cleaned Bridge worktree sessions`.
- Docs commit: `f3fc5efd docs: add session manager handover`.
- Committed baseline before this handoff-doc refresh: `master...origin/master [ahead 2]`.
- If the current task only updated docs for context compression, `git status` may show uncommitted documentation-only changes.

## Entry Files

- `session_manager.py`
- `test_session_manager.py`
- `release/MiMo-Code-Session-Manager.exe`

## Main Classes / Functions

- `bridge_runtime_dirs()`: 从环境变量或 Bridge `%LOCALAPPDATA%\MiMoBridge\config.json` 找运行目录。
- `resolve_bridge_fallback_directory(session_id, directory)`: 核心 fallback 解析。
- `launch_mimo_session(session_id, directory)`: 启动 `mimo.cmd -s <session_id>`，只在 cwd 有效时传入 cwd。
- `open_directory_with_fallback(session_id, directory)`: 打开工作目录，必要时回退到原项目目录。
- `filter_bridge_deleted_sessions(rows)`: 隐藏 Bridge 已删除任务对应的 MiMo 会话。

## Public Interfaces

- GUI 按钮：`打开会话`
- GUI 按钮：工作目录 `打开`
- GUI 按钮：工作目录 `复制`
- 测试命令：`python -m unittest -v`
- 打包命令：`powershell -NoProfile -ExecutionPolicy Bypass -File .\build_exe.ps1`

## Dependencies

- MiMo Code 本地 SQLite：`%USERPROFILE%\.local\share\mimocode\mimocode.db`
- MiMo Bridge 本机配置：`%LOCALAPPDATA%\MiMoBridge\config.json`
- MiMo Bridge runtime task files：`runtime/tasks/task_xxx.json`
- MiMo Bridge tombstone file：`runtime/deleted-mimo-sessions.json`

## Collaboration Needed

- MiMo Bridge must keep enough task metadata for fallback while the user still expects old Bridge sessions to open.
- Codex should review this project with focused diff because it may be outside the main Bridge repo and may use `use_worktree=false`.
- MiMo can modify this project only after this folder is included in Bridge `allowedRoots`.

## Required Changes

Already complete:

- Do not pass a missing `directory` as `cwd` to `subprocess.Popen`.
- Resolve cleaned Bridge Worktree sessions by `task_xxx` basename.
- Resolve sessions by scanning task JSON for matching `session_id`.
- Keep the MiMo database unchanged; only choose a safer launch cwd at runtime.
- Keep details page showing the original database `directory`.

## Implementation Approach

Resolution order:

1. If `directory` exists, use it.
2. If `directory` basename is `task_xxx`, read `runtime/tasks/task_xxx.json`.
3. If no task id is available, scan `runtime/tasks/*.json` and match `session_id`.
4. If a valid `config.workspace_path` exists, use it as fallback cwd.
5. If no valid fallback exists, launch MiMo with no cwd and only `-s <session_id>`.

## Pending Work

- Consider making `MIMO_CMD` configurable.
- Consider showing a small UI hint when a displayed directory is stale but fallback is available.
- Consider adding a manual "locate Bridge runtime" setting for migrated machines.
- On another computer, confirm Bridge can locate the correct `runtimeDir`; otherwise fallback can only try `mimo.cmd -s <session_id>` with no cwd.

## Test Method

Run:

```powershell
python -m unittest -v
```

Expected current result:

```text
Ran 14 tests ... OK
```

Covered scenarios:

- Existing directory still launches with original cwd.
- Cleaned Bridge Worktree falls back via `task_xxx.json`.
- Empty/missing directory can still resolve via `session_id` scan.
- Missing directory with no Bridge metadata launches with `cwd=None`.
- `open_directory_with_fallback` opens original workspace for cleaned Bridge Worktree sessions.
