#!/usr/bin/env bash
# CC Switch Linux 安装脚本：复制程序到 ~/.local/share/cc-switch，
# 创建 ~/.local/bin/cc-switch 命令、应用菜单项和桌面图标。
# 不会改动已有配置档案（~/.config/cc-switch/profiles.json）。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
PREFIX="$DATA_HOME/cc-switch"
BIN_DIR="$HOME/.local/bin"
APPS_DIR="$DATA_HOME/applications"

say() { printf '%s\n' "$*"; }
die() { printf '错误：%s\n' "$*" >&2; exit 1; }

find_python() {
    local candidate
    for candidate in "${CCS_PYTHON:-}" python3 /usr/bin/python3 \
                     "$HOME/.local/opt/py312/bin/python3"; do
        [ -n "$candidate" ] || continue
        local resolved
        resolved="$(command -v "$candidate" 2>/dev/null || true)"
        [ -n "$resolved" ] || continue
        if "$resolved" -c 'import tkinter' >/dev/null 2>&1; then
            printf '%s\n' "$resolved"
            return 0
        fi
    done
    return 1
}

PYTHON="$(find_python)" || die "找不到带 Tkinter 的 Python 3。
请先安装：Debian/Ubuntu/麒麟: sudo apt install python3 python3-tk
          Fedora/openEuler:    sudo dnf install python3 python3-tkinter
也可以用环境变量指定：CCS_PYTHON=/path/to/python3 ./scripts/install.sh"

say "使用 Python: $PYTHON"

mkdir -p "$PREFIX/app" "$BIN_DIR" "$APPS_DIR"
rm -rf "$PREFIX/app/cc_switch"
cp -r "$ROOT/cc_switch" "$PREFIX/app/cc_switch"
find "$PREFIX/app" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
cp "$ROOT/cc_switch/assets/icon.png" "$PREFIX/icon.png"

# 命令行入口
cat > "$BIN_DIR/cc-switch" <<EOF
#!/bin/sh
PYTHONPATH="$PREFIX/app\${PYTHONPATH:+:\$PYTHONPATH}"
export PYTHONPATH
exec "$PYTHON" -m cc_switch "\$@"
EOF
chmod 755 "$BIN_DIR/cc-switch"

# 图形界面入口（供桌面文件调用）
cat > "$PREFIX/cc-switch-gui" <<EOF
#!/bin/sh
PYTHONPATH="$PREFIX/app\${PYTHONPATH:+:\$PYTHONPATH}"
export PYTHONPATH
exec "$PYTHON" -m cc_switch
EOF
chmod 755 "$PREFIX/cc-switch-gui"

# 应用菜单项
DESKTOP_FILE="$APPS_DIR/cc-switch.desktop"
cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=CC Switch
Name[zh_CN]=CC Switch 配置切换
GenericName=Claude Code Configuration Switcher
Comment=Save and one-click switch Claude Code API configurations
Comment[zh_CN]=保存多套 Claude Code 配置，一键切换 settings.json
Exec="$PREFIX/cc-switch-gui"
Path=$HOME
Icon=$PREFIX/icon.png
Terminal=false
Categories=Development;Utility;
Keywords=claude;code;anthropic;api;config;switch;
StartupNotify=true
StartupWMClass=cc-switch
EOF
chmod 644 "$DESKTOP_FILE"

# 桌面快捷方式（如果存在桌面目录）
for desktop in "$HOME/桌面" "$HOME/Desktop"; do
    if [ -d "$desktop" ]; then
        cp "$DESKTOP_FILE" "$desktop/CC Switch.desktop"
        chmod +x "$desktop/CC Switch.desktop"
        if command -v gio >/dev/null 2>&1; then
            gio set "$desktop/CC Switch.desktop" metadata::trusted true 2>/dev/null || true
        fi
        say "已创建桌面图标: $desktop/CC Switch.desktop"
        break
    fi
done

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
fi

say ""
say "安装完成。"
say "  命令:      cc-switch        （--list / --current / --apply / --test）"
say "  图形界面:  cc-switch        （不带参数）"
say "  程序目录:  $PREFIX"
say "  配置档案:  ${XDG_CONFIG_HOME:-$HOME/.config}/cc-switch/profiles.json（未改动）"
case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *) say ""; say "提示：$BIN_DIR 不在 PATH 中，请把它加入 PATH，或使用完整路径 $BIN_DIR/cc-switch" ;;
esac