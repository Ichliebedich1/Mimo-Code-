# MiMo Code 会话记录管理工具 - 交接文档

## 项目概述

一个 Python GUI 工具，用于管理 MiMo Code 的会话记录（SQLite 数据库），支持查看、重命名、删除会话。

## 技术栈

- Python 3 + tkinter（GUI）
- SQLite3（数据库操作）
- 无第三方依赖

## 文件结构

```
C:\Users\Administrator\Desktop\MiMo Code Project\会话记录管理\
├── session_manager.py      # 主程序
├── backups/                # 数据库备份目录（运行时自动创建）
└── .git/                   # 版本控制
```

## 数据存储位置

| 位置 | 说明 |
|------|------|
| `D:\MiMoCode\home\.local\share\mimocode\mimocode.db` | **主数据库**（SQLite） |
| `D:\MiMoCode\home\.local\share\mimocode\memory\sessions\<id>\` | 每个会话的 checkpoint.md、notes.md、tasks/ |
| `D:\MiMoCode\home\.local\share\mimocode\storage\session_diff\<id>.json` | 会话 diff 记录 |

## 数据库关键表结构

### session 表（核心）
```sql
id              TEXT    -- 会话ID，如 ses_1461bbfcfffeB0XsxCcM2l66FI
title           TEXT    -- 会话标题（自动生成，用户想改的就是这个）
parent_id       TEXT    -- 父会话ID（NULL=根会话，非NULL=子会话）
directory       TEXT    -- 工作目录
project_id      TEXT    -- 项目ID
time_created    INTEGER -- 创建时间（毫秒时间戳）
time_updated    INTEGER -- 更新时间
time_archived   INTEGER -- 归档时间
summary_additions/deletions/files INTEGER -- 代码变更统计
```

### 其他关联表
- `message` — 聊天消息（session_id 外键）
- `part` — 消息部件（session_id 外键）
- `history_fts` — 全文搜索索引
- `actor_registry` — 子代理注册
- `task` / `task_event` — 任务相关
- `session_share` — 分享记录
- `todo` — 待办事项

## 会话层级结构

MiMo Code 有两种会话：

| 类型 | parent_id | 标题特征 | 数量 |
|------|-----------|----------|------|
| 根会话 | NULL | 有意义的名称（如 "AutoCAD PowerShell"） | 4个 |
| 子会话 | 指向父ID | "checkpoint-writer: Previous checkpoint..." | 13个 |

子会话是 MiMo Code 内部的记忆系统会话，不是用户聊天，应默认隐藏。

## 已实现功能

1. **查看会话列表** — 默认只显示根会话
2. **搜索过滤** — 按标题/目录/ID 实时搜索
3. **查看详情** — 点击会话显示完整信息（右侧面板）
4. **重命名** — 修改 session.title 字段
5. **删除会话** — 级联删除子会话 + 关联数据 + 文件系统数据
6. **删除(含消息)** — 同时删除 message 和 part 表数据
7. **显示/隐藏子会话** — 复选框切换
8. **重建搜索索引** — 修复 FTS 索引
9. **备份数据库** — 手动备份到 backups/ 目录
10. **打开会话** — 跳转到 MiMo Code（⚠️ 有问题）

## 已知问题

### ❌ "打开会话"功能不工作
- 目标：用 `mimo -s <session_id>` 恢复指定会话
- 已尝试：
  - `subprocess.Popen` + `start cmd /k` — 引号嵌套问题，黑屏
  - 临时 .bat 文件 + `os.startfile` — 无反应
  - 临时 .bat 文件 + `CREATE_NEW_CONSOLE` — 窗口弹出但无内容
- bat 文件内容验证正确：
  ```bat
  @echo off
  cd /d "工作目录"
  "D:\MiMoCode\mimo.cmd" -s ses_xxx
  pause
  ```
- 可能原因：mimo.cmd 是 TUI 应用，需要真正的终端环境；或者 mimo.cmd 内部的 Node.js 调用在 bat 环境下有问题

### 其他小问题
- 中文路径在 PowerShell 中显示乱码（控制台编码问题，不影响功能）
- 删除操作需要先关闭 MiMo Code（数据库锁定）

## 操作注意事项

1. **操作前必须关闭 MiMo Code**（SQLite WAL 模式会锁定数据库）
2. 删除和重命名操作前会**自动备份数据库**
3. `history_fts` 全文搜索索引修改后需要重建
4. 时间戳是毫秒级，除以 1000 才是秒级 Unix 时间戳

## Git 版本历史

```
8b75c23 fix: 使用 CREATE_NEW_CONSOLE 启动新窗口，修复 bat 编码为 gbk
f60c951 fix: 补充 parent_id 字段到查询语句
0d8f7bb fix: 修复 sqlite3.Row 没有 get 方法的错误
aeee65b v2: 默认隐藏子会话，添加显示/隐藏切换，显示子会话数量
4ee8fcb v1: 初始版本 - 基本会话管理功能
v2.1-stable -> f60c951 (tag)
v2.2-open-session-experimental -> 8b75c23 (tag)
```

## 待优化

1. **修复"打开会话"功能** — 可能需要研究 mimo.cmd 的正确调用方式
2. **UI 美化** — 当前界面比较朴素，可以加颜色、图标、更好的布局
3. **右键菜单** — 添加上下文菜单
4. **批量操作** — 支持多选删除
5. **会话导出** — 导出为 JSON/文本
6. **实时状态检测** — 检测 MiMo Code 是否在运行

## 启动方式

```bash
python "C:\Users\Administrator\Desktop\MiMo Code Project\会话记录管理\session_manager.py"
```

或双击运行（需要 Python 在 PATH 中）。
