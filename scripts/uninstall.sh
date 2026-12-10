#!/usr/bin/env bash
# 卸载 CC Switch（保留配置档案与 settings.json 备份）。
set -euo pipefail

DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
PREFIX="$DATA_HOME/cc-switch"
BIN_DIR="$HOME/.local/bin"
APPS_DIR="$DATA_HOME/applications"

rm -rf "$PREFIX"
rm -f "$BIN_DIR/cc-switch"
rm -f "$APPS_DIR/cc-switch.desktop"
for desktop in "$HOME/桌面" "$HOME/Desktop"; do
    rm -f "$desktop/CC Switch.desktop"
done

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
fi

printf '已卸载 CC Switch。\n'
printf '配置档案仍保留在: %s\n' "${XDG_CONFIG_HOME:-$HOME/.config}/cc-switch/profiles.json"
printf '如需彻底删除: rm -rf "%s"\n' "${XDG_CONFIG_HOME:-$HOME/.config}/cc-switch"