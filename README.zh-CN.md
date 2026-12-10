# CC Switch

简体中文 | [English](README.md)

> 保存多套 Claude Code API 配置，一键切换 `settings.json`。

CC Switch 是一个给 [Claude Code](https://claude.com/claude-code) 用的小工具。
把「API 地址 + 令牌 + 模型 + 额外环境变量」保存成有名字的配置档案，需要时点一下
「应用并切换」，它会把配置写入 `~/.claude/settings.json`，并在写入前自动备份。

界面只用 **Tkinter**，没有第三方运行依赖，同一份代码可以跑在 Windows、Linux 和
macOS 上。

## 下载即用（无需安装 Python）

预编译安装包发布在 [Releases](https://github.com/qing1-coder/cc-switch-tk/releases) 页面：

| 系统 | 文件 | 安装方式 |
|------|------|----------|
| Windows 10/11 x64 | `CC-Switch-<版本>-Setup.exe` | 双击，按向导下一步即可，自动创建桌面和开始菜单快捷方式。 |
| Windows 便携版 | `CC-Switch-<版本>-portable.exe` | 双击运行，不写注册表、不安装。 |
| Linux x86_64 | `CC-Switch-<版本>-x86_64.AppImage` / `cc-switch-tk_<版本>_amd64.deb` | AppImage：右键属性勾选“允许执行”后双击；deb：双击安装，或 `sudo apt install ./cc-switch-tk_*.deb`。 |
| Linux arm64 | `cc-switch-tk_<版本>_arm64.deb` / `CC-Switch-<版本>-aarch64-portable.tar.gz` | 双击安装 deb；或解压 tar.gz 后运行 `cc-switch/cc-switch`。 |

- Windows 安装包没有代码签名，SmartScreen 可能提示“Windows 已保护你的电脑”：
  点 **更多信息 → 仍要运行**。
- 部分发行版运行 AppImage 需要 FUSE；若无法启动，执行
  `./CC-Switch-*.AppImage --appimage-extract-and-run`。
- 安装包已内置 Python 和 Tkinter，**不需要**另外安装 Python。
- Linux 包基于 Ubuntu 20.04（glibc 2.31）构建，兼容麒麟 V10、Debian 11、RHEL 9
  及更新系统，同时提供 **x86_64** 和 **aarch64/arm64** 两个架构。AppImage 仅提供
  x86_64；arm64 用户请用 `.deb` 或便携 tar.gz。

## 功能

- **多套配置档案** —— DeepSeek、公司网关、代理…… 各存一份，随时切换。
- **安全切换** —— 只整体替换 `ANTHROPIC_*` / `CLAUDE_CODE_*` 开头的键，
  `PATH`、`NODE_PATH` 等其它内容原样保留。
- **自动备份** —— 每次切换前把旧配置复制到 `~/.claude/backups/cc-switch/`
  （保留最近 50 份），界面右下角可直接打开该目录。
- **连通性测试** —— 向配置的地址发一个最小请求，显示 HTTP 状态与往返延迟；
  遇到 401/403 会自动改用 `Authorization: Bearer` 再试一次。
- **导入当前** —— 把此刻 `settings.json` 里生效的配置直接存成新档案。
- **附带命令行** —— `cc-switch --list / --current / --apply / --test`。
- **无遥测** —— 只有你主动点「测试连通性」时才会发出网络请求。

## 环境要求

- Python 3.8 及以上
- Tkinter（Windows / macOS 官方安装包自带）

Debian / Ubuntu / 银河麒麟：

```bash
sudo apt install python3 python3-tk
```

Fedora / openEuler：

```bash
sudo dnf install python3 python3-tkinter
```

## 从源码安装

### Linux

```bash
git clone https://github.com/qing1-coder/cc-switch-tk.git
cd cc-switch-tk
./scripts/install.sh
cc-switch
```

安装脚本会把程序复制到 `~/.local/share/cc-switch`，在 `~/.local/bin` 创建
`cc-switch` 命令，并添加应用菜单项和桌面图标。已有的配置档案不会被改动。

### Windows

1. 从 [python.org](https://www.python.org/downloads/) 安装 Python 3.8+，
   安装时勾选 **Add python.exe to PATH**。
2. 克隆或下载本仓库。
3. 运行 `scripts\install-windows.bat`。

脚本会把程序安装到 `%LOCALAPPDATA%\cc-switch`，创建桌面和开始菜单快捷方式，
并把安装目录加入用户 `PATH`（新开终端后 `cc-switch` 命令可用）。

### 直接从源码运行（任意系统）

```bash
git clone https://github.com/qing1-coder/cc-switch-tk.git
cd cc-switch-tk
python3 -m cc_switch            # 图形界面
python3 -m cc_switch --list     # 命令行
```

## 使用

窗口左侧是配置列表，单击只查看，不会切换。确认无误后点右上角的
**「应用并切换」** 才会写入 `settings.json`。

表单里的修改会在以下时机自动保存：点「保存修改」、点「测试连通性」、
切换到别的配置，或点「应用并切换」。

切换只影响**新开的** Claude Code 会话。

### 命令行

```text
cc-switch --list                     列出配置（* 表示当前生效）
cc-switch --current                  显示当前生效的配置
cc-switch --apply "DeepSeek"         按名称或 ID 切换
cc-switch --test "DeepSeek" [模型]    测试连通性与延迟
cc-switch                            打开图形界面
```

## 文件位置

| 内容 | Linux | Windows | macOS |
|------|-------|---------|-------|
| `settings.json` | `~/.claude/settings.json`（或 `$CLAUDE_CONFIG_DIR/settings.json`） | `%USERPROFILE%\.claude\settings.json` | `~/.claude/settings.json` |
| 配置档案 | `$XDG_CONFIG_HOME/cc-switch/profiles.json` | `%APPDATA%\cc-switch\profiles.json` | `~/Library/Application Support/cc-switch/profiles.json` |
| 备份 | `~/.claude/backups/cc-switch/` | `%USERPROFILE%\.claude\backups\cc-switch\` | `~/.claude/backups/cc-switch/` |

环境变量 `CC_SWITCH_CONFIG_DIR` 可覆盖配置档案目录；
`CLAUDE_CONFIG_DIR` 可覆盖 Claude Code 目录（Claude Code 本身也认这个变量）。

## 切换规则

一套配置保存的是 `env` 字典和一个可选的顶层 `model`。应用时：

1. 删除 `settings.json` 中原有的 `ANTHROPIC_*` / `CLAUDE_CODE_*` 键；
2. 写入配置档案里的同名键（空值不写）；
3. 其它环境变量、其它顶层字段一律保持原样；
4. 档案的 `model` 非空时覆盖顶层 `model`；
5. 先备份旧文件，再原子写入新文件。

## 安全说明

- 令牌以**明文**保存在 `profiles.json` 和 `settings.json` 中。POSIX 系统会把
  这两个文件创建为 `600` 权限；Windows 没有等价的权限位，请保护好自己的账户。
- 不要把 `profiles.json` 或 `settings.json` 提交到仓库。
- 连通性测试只会向你配置的地址发送一个 `max_tokens: 1` 的最小请求，除此之外
  程序不会上传任何数据。

## 开发

```bash
python3 -m unittest discover -s tests -v
```

界面测试需要显示环境；无头 Linux 可以用：

```bash
xvfb-run -a python3 -m unittest discover -s tests -v
```

本地构建独立安装包（需要网络下载 `appimagetool`）：

```bash
bash packaging/linux/build.sh 2.0.0          # Linux: AppImage + .deb
powershell -File packaging/windows/build.ps1 -Version 2.0.0   # Windows: exe + Setup
```

重新生成图标（需要 Pillow）：

```bash
python3 scripts/generate_icon.py
```

目录结构：

```text
cc_switch/
  core.py           配置档案、settings 合并、备份、连通性测试
  cli.py            命令行入口
  gui.py            Tkinter 界面
  platform_utils.py 跨平台打开文件/目录
  assets/           图标
scripts/            安装脚本与图标生成
tests/              单元测试 + 界面冒烟测试
```

欢迎提交 PR，尤其欢迎 Windows 实际测试和界面翻译。

## 许可证

[MIT](LICENSE)