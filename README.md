# MiMo Code 会话记录管理工具

一个用于查看和管理 MiMo Code 本地会话记录的 Windows 桌面工具。

项目使用 Python 标准库开发，通过 Tkinter 提供图形界面，直接读取 MiMo Code 的 SQLite 数据库，无需安装第三方 Python 依赖。

## 功能

- 查看 MiMo Code 会话列表
- 按标题、工作目录或会话 ID 搜索
- 查看会话详情、消息数量、文件变更和子会话
- 重命名会话
- 打开并恢复指定的 MiMo Code 会话
- 删除会话及其子会话
- 可选删除关联的消息和消息部件
- 默认隐藏 MiMo Code 内部生成的子会话
- 手动备份数据库
- 重建全文搜索索引

## 界面说明

| 操作 | 说明 |
|------|------|
| 刷新 | 重新读取 MiMo Code 会话数据库 |
| 重命名 | 修改当前选中会话的标题 |
| 删除会话 | 删除会话元数据及关联数据，但保留 `message` 和 `part` 表中的记录 |
| 删除（含消息） | 删除会话以及关联的消息和消息部件 |
| 打开会话 | 在新控制台窗口中启动 MiMo Code，并恢复当前会话 |
| 显示子会话 | 显示 MiMo Code 内部创建的记忆、检查点等子会话 |
| 重建搜索索引 | 重建 SQLite 全文搜索索引 |
| 备份数据库 | 将当前数据库复制到 `backups` 目录 |

双击会话列表中的记录可以快速重命名。

## 运行环境

- Windows 10 或 Windows 11
- Python 3.10 或更高版本
- Python 安装包含 Tkinter
- MiMo Code 便携版位于 `D:\AI\Mimo2 Codex`

可以使用下面的命令检查 Python 和 Tkinter：

```powershell
python --version
python -c "import tkinter; print('Tkinter 可用')"
```

## 快速开始

进入项目目录：

```powershell
cd "C:\Users\86172\Desktop\MiMo Code project\Mimo Code 会话管理"
```

启动程序：

```powershell
python session_manager.py
```

程序启动后：

1. 在左侧列表中选择一个会话。
2. 在右侧查看会话详情。
3. 点击“打开会话”恢复该会话，或使用其他管理功能。

## 路径配置

当前版本在 [session_manager.py](./session_manager.py) 顶部使用固定路径：

```python
DB_PATH = r"C:\Users\86172\.local\share\mimocode\mimocode.db"
MEMORY_BASE = r"C:\Users\86172\.local\share\mimocode\memory\sessions"
STORAGE_DIFF_BASE = r"C:\Users\86172\.local\share\mimocode\storage\session_diff"
BACKUP_DIR = r"C:\Users\86172\Desktop\MiMo Code project\Mimo Code 会话管理\backups"
MIMO_CMD = r"D:\AI\Mimo2 Codex\.tools\node-v22.22.3-win-x64\mimo.cmd"
```

如果 MiMo Code 或项目安装在其他位置，需要修改这些常量。

请注意，恢复会话必须使用便携版入口：

```text
D:\AI\Mimo2 Codex\.tools\node-v22.22.3-win-x64\mimo.cmd
```

不要直接使用其他路径的 mimo。后者不会设置便携版所需的 `XDG_*` 数据目录，可能导致 MiMo Code 在错误的数据库中查找会话并报告 `Session not found`。

## 数据位置

| 数据 | 默认位置 |
|------|----------|
| 会话数据库 | `C:\Users\86172\.local\share\mimocode\mimocode.db` |
| 会话记忆 | `C:\Users\86172\.local\share\mimocode\memory\sessions\<会话ID>` |
| 会话 Diff | `C:\Users\86172\.local\share\mimocode\storage\session_diff\<会话ID>.json` |
| 数据库备份 | 项目目录下的 `backups` 文件夹 |

## 数据安全

本工具会直接修改 MiMo Code 的 SQLite 数据库。执行重命名、删除或重建索引之前，建议先关闭所有 MiMo Code 窗口。

需要特别注意：

- 删除操作执行前会自动备份数据库。
- 重命名操作当前不会自动备份，重要会话建议先点击“备份数据库”。
- “删除会话”仍会删除会话元数据和部分关联数据，只是保留消息表记录。
- “删除（含消息）”会进一步删除 `message` 和 `part` 表中的记录。
- 文件系统中的会话记忆目录和 Diff 文件也会随会话一起删除。
- 不要手动删除或移动正在使用的数据库文件。

## 会话类型

MiMo Code 数据库中包含两类会话：

- 根会话：用户正常使用的聊天或开发会话。
- 子会话：MiMo Code 内部生成的检查点、记忆和辅助任务会话。

工具默认只显示根会话，避免内部子会话干扰日常管理。需要排查内部数据时，可以勾选“显示子会话”。

## 常见问题

### 点击“打开会话”后提示找不到会话

确认 `MIMO_CMD` 指向：

```text
D:\AI\Mimo2 Codex\.tools\node-v22.22.3-win-x64\mimo.cmd
```

同时确认工具读取的数据库与 MiMo Code 实际使用的数据库是同一个文件。

### 提示数据库被锁定

关闭所有 MiMo Code 窗口后重试。MiMo Code 使用 SQLite WAL 模式，运行期间可能占用数据库。

### 找不到数据库文件

检查 `DB_PATH` 是否正确，并确认 MiMo Code 至少成功运行过一次。

### 中文路径在终端中显示乱码

这通常是 PowerShell 或控制台编码问题，不一定影响程序运行。可以先执行：

```powershell
chcp 65001
```

## 测试

运行单元测试：

```powershell
python -m unittest -v
```

当前测试会验证会话恢复功能使用正确的便携版入口、会话 ID 和工作目录。

## 项目结构

```text
会话记录管理/
├── session_manager.py       主程序
├── test_session_manager.py  单元测试
├── README.md                使用说明
├── HANDOFF.md               开发交接记录
└── backups/                 运行时创建的数据库备份目录
```

## 后续计划

- 将固定路径改为可视化配置
- 增加右键菜单和批量操作
- 支持会话导出
- 增加 MiMo Code 运行状态检测
- 改进界面布局和操作反馈
