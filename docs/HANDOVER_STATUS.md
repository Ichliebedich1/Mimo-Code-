# Project Handover Status

## Scope

MiMo Code 会话管理，本地 Windows 桌面工具。它直接读取 MiMo Code 的 SQLite 会话库，用于查看、搜索、重命名、删除和恢复本地 MiMo 会话。

## Task Goal

修复通过 Codex/MiMo Bridge 下发的 MiMo 任务会话无法打开的问题：这些会话的数据库 `directory` 可能指向已清理的 Bridge 临时 Git Worktree，不能再作为 `mimo.cmd -s <session_id>` 的启动目录。

## Current Progress

- Branch: `master`.
- Latest commit: `f3fc5efd docs: add session manager handover`.
- Latest code commit: `09f70d03 fix: fallback for cleaned Bridge worktree sessions`.
- EXE 已重新打包：`release/MiMo-Code-Session-Manager.exe`.
- 本次交接文档刷新前的提交基线：提交后干净，仅本地分支 ahead 2。
- 如果本文件刚为上下文压缩更新但用户未要求提交，`git status` 可能显示 documentation-only 修改。
- 本项目仍是纯 Python 标准库 + Tkinter + PyInstaller 打包。

## Completed

- 已兼容 MiMo Bridge 删除任务后的会话隐藏：
  - 读取 Bridge `deleted-mimo-sessions.json`.
  - 隐藏已在 Bridge 管理后台删除的任务会话。
  - 对历史残留 `task_xxx` 目录进行隐藏兼容。
- 已修复已清理 Worktree 的会话打开：
  - 如果原 `directory` 存在，继续用原目录启动。
  - 如果原目录不存在且 basename 是 `task_xxx`，读取 Bridge `runtime/tasks/task_xxx.json`，使用 `config.workspace_path` 作为 fallback。
  - 如果无法从目录提取任务 ID，会扫描 Bridge tasks 并用 `session_id` 匹配。
  - 如果 fallback 也不存在，则不传 `cwd`，只按 session id 尝试打开，避免路径不存在直接报错。
  - `打开工作目录` 也支持 fallback 到原项目目录。
- 已验证截图中的真实会话 `ses_10fca9a3affekdEZNtzayPX2D6` 可解析到原项目根目录：
  - `C:\Users\86172\Desktop\MiMo Code project\Agent 协作项目\mimo-bridge-mcp`

## Collaboration Needed

- Codex：继续负责设计、审核、测试、打包和最终提交。
- MiMo：可以执行窄范围代码修改，但需要把本项目加入 MiMo Bridge allowedRoots。
- MiMo Bridge：提供 `runtime/tasks/*.json`、`runtime/deleted-mimo-sessions.json` 和本机配置中的 `runtimeDir`。

## Remaining Work

- 如要迁移到其他电脑，需要确认 MiMo Bridge 配置能找到正确的 `runtimeDir`。
- 如果未来 Bridge 删除任务文件本身，则只能按 session id 尝试打开，不能可靠恢复原项目目录。
- 可考虑后续把 `MIMO_CMD` 做成配置项，避免当前硬编码到本机 MiMo 便携路径。

## Risks / Blockers

- 本工具直接读写 MiMo Code SQLite 数据库；删除、重建索引等操作前应关闭其他 MiMo 窗口。
- `directory` fallback 依赖 Bridge task JSON 仍存在；如果任务 JSON 被删，fallback 信息会丢失。
- PowerShell 输出中文路径时可能显示乱码，实际文件内容和 Python/Node 读取不一定有问题。
- `build/`、`dist/`、`__pycache__/` 是可再生中间产物，不应作为交接依据。

## Recommended Next Action

压缩上下文后优先读取：

1. `docs/HANDOVER_STATUS.md`
2. `docs/modules/bridge-session-fallback.md`
3. `README.md`

恢复后先运行：

```powershell
git status --short --branch
git log -3 --oneline
```

提交基线预期状态：

```text
master...origin/master [ahead 2]
f3fc5efd docs: add session manager handover
09f70d03 fix: fallback for cleaned Bridge worktree sessions
```

需要继续开发时先运行：

```powershell
python -m unittest -v
```

需要重新打包时运行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\build_exe.ps1
```
