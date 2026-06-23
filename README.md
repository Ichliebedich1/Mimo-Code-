# MiMo Code 会话管理

一个用于查看和管理 MiMo Code 本地会话记录的 Windows 桌面工具。界面采用深色开发者工具风格，直接读取 MiMo Code 的 SQLite 数据库。

## 免安装版

下载以下文件后直接双击运行，无需安装 Python：

```text
release/MiMo-Code-Session-Manager.exe
```

主程序以 Windows 图形应用模式打包，启动时不会显示额外的命令行窗口。

> “打开会话”会单独启动 MiMo Code 命令行窗口，这是恢复交互式会话所必需的正常行为。

## 功能

- 查看和搜索根会话或全部子会话
- 查看会话 ID、项目、时间、消息、Parts 和文件变更
- 查看记忆文件、Diff 文件及子会话状态
- 复制工作目录路径，或直接打开工作目录文件夹
- 读取 MiMo Bridge 的 deleted-mimo-sessions.json，隐藏已在 Bridge 管理后台删除的任务会话
- 打开并恢复指定 MiMo Code 会话
- 重命名会话
- 删除会话，可选择同时删除消息记录
- 手动备份数据库
- 重建全文搜索索引

## 使用要求

- Windows 10 或 Windows 11
- MiMo Code 已运行过，并已创建本地数据库
- 当前便携版 MiMo Code 入口：

```text
D:\AI\Mimo2 Codex\.tools\node-v22.22.3-win-x64\mimo.cmd
```

会话数据库根据当前 Windows 用户目录自动定位：

```text
%USERPROFILE%\.local\share\mimocode\mimocode.db
```

数据库备份会保存到 EXE 所在目录的 `backups` 文件夹。

## 操作说明

| 操作 | 说明 |
|---|---|
| 搜索 | 按标题、工作目录或会话 ID 过滤 |
| 显示子会话 | 在列表中显示 MiMo Code 内部子会话 |
| 工作目录：复制 | 将当前会话的工作目录复制到剪贴板 |
| 工作目录：打开 | 在文件资源管理器中打开当前会话的工作目录 |
| 打开会话 | 启动 MiMo Code 并恢复当前会话 |
| 重命名 | 修改当前会话标题 |
| 删除会话 | 删除会话元数据，保留消息表记录 |
| 删除（含消息） | 同时删除关联的 `message` 和 `part` 记录 |
| 备份数据库 | 将当前数据库复制到 `backups` |
| 重建搜索索引 | 重建 SQLite 全文搜索索引 |

双击左侧会话也可以直接打开该会话。按 `Ctrl+F` 聚焦搜索框，按 `F5` 刷新。

## 数据安全

本工具会直接修改 MiMo Code 的 SQLite 数据库。

- 删除操作前会自动备份数据库。
- 执行删除或重建索引前，建议关闭其他 MiMo Code 窗口。
- “删除（含消息）”会永久删除消息与 Parts 记录。
- 会话记忆目录和 Diff 文件会随会话一并删除。

## 从源码运行

项目只使用 Python 标准库：

```powershell
python session_manager.py
```

运行测试：

```powershell
python -m unittest -v
```

## 构建 EXE

构建需要 Python 3.10 或更高版本以及 PyInstaller：

```powershell
python -m pip install pyinstaller
powershell -NoProfile -ExecutionPolicy Bypass -File .\build_exe.ps1
```

构建完成后生成：

```text
release/MiMo-Code-Session-Manager.exe
```

PyInstaller 的临时 `build` 和 `dist` 目录不会提交到 Git。

## 项目结构

```text
.
├── session_manager.py
├── test_session_manager.py
├── session_manager.spec
├── build_exe.ps1
├── release/
│   └── MiMo-Code-Session-Manager.exe
└── README.md
```
