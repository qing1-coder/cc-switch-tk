#!/usr/bin/env bash
# 构建 Linux 独立可执行版本：PyInstaller onedir + AppImage + .deb
# 用法: ./packaging/linux/build.sh [版本号]
# 输出: dist/release/
set -Eeuo pipefail
trap 'rc=$?; echo "::error::build.sh failed at line $LINENO (exit $rc): $BASH_COMMAND"; exit $rc' ERR

VERSION="${1:-2.0.0}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PY="${PYTHON_BIN:-python3}"
APP="cc-switch"
BUILD="$ROOT/build/packaging"
OUT="$ROOT/dist/release"
ARCH="$(uname -m)"
case "$ARCH" in
    x86_64|amd64) DEBARCH="amd64"; DEFAULT_SKIP_APPIMAGE=0 ;;
    aarch64|arm64) DEBARCH="arm64"; DEFAULT_SKIP_APPIMAGE=1 ;;
    *) echo "不支持的架构: $ARCH" >&2; exit 1 ;;
esac

cd "$ROOT"
rm -rf "$BUILD" "$ROOT/dist/$APP" "$OUT"
mkdir -p "$OUT" "$BUILD"

echo "==> 使用 $PY，构建 PyInstaller onedir"
"$PY" -m PyInstaller --noconfirm --clean --onedir --windowed \
    --name "$APP" \
    --icon "$ROOT/cc_switch/assets/icon.png" \
    --add-data "$ROOT/cc_switch/assets:cc_switch/assets" \
    --paths "$ROOT" --hidden-import cc_switch.gui \
    --specpath "$BUILD" \
    packaging/entry_gui.py

echo "==> 打包便携版 tar.gz"
tar -C "$ROOT/dist" -czf "$OUT/CC-Switch-$VERSION-$ARCH-portable.tar.gz" "$APP"

echo "==> 冒烟测试打包后的程序"
TMP_CONFIG="$(mktemp -d)"
TMP_CLAUDE="$(mktemp -d)"
if command -v xvfb-run >/dev/null 2>&1 && [ -z "${DISPLAY:-}" ]; then
    RUNNER=(xvfb-run -a)
else
    RUNNER=()
fi
CC_SWITCH_CONFIG_DIR="$TMP_CONFIG" CLAUDE_CONFIG_DIR="$TMP_CLAUDE" \
    "${RUNNER[@]}" "dist/$APP/$APP" --selftest
rm -rf "$TMP_CONFIG" "$TMP_CLAUDE"

echo "==> 组装 AppImage"
APPDIR="$BUILD/AppDir"
mkdir -p "$APPDIR/usr/bin"
cp -a "dist/$APP/." "$APPDIR/usr/bin/"
cp packaging/linux/AppRun "$APPDIR/AppRun"
chmod +x "$APPDIR/AppRun"
cp cc_switch/assets/icon.png "$APPDIR/$APP.png"
ln -sf "$APP.png" "$APPDIR/.DirIcon"
cp packaging/linux/cc-switch.desktop "$APPDIR/$APP.desktop"

TOOL="$BUILD/appimagetool-$ARCH.AppImage"
SKIP_APPIMAGE="${SKIP_APPIMAGE:-$DEFAULT_SKIP_APPIMAGE}"
if [ "$SKIP_APPIMAGE" = "0" ] && [ ! -x "$TOOL" ]; then
    echo "   下载 appimagetool"
    if ! curl -fsSL --retry 2 --connect-timeout 15 -o "$TOOL" \
        "https://github.com/AppImage/AppImageKit/releases/download/continuous/appimagetool-$ARCH.AppImage"; then
        echo "警告：appimagetool 下载失败，跳过 AppImage" >&2
        rm -f "$TOOL"
        SKIP_APPIMAGE=1
    else
        chmod +x "$TOOL"
    fi
fi
if [ "$SKIP_APPIMAGE" = "0" ]; then
    ARCH="$ARCH" VERSION="$VERSION" "$TOOL" --appimage-extract-and-run \
        "$APPDIR" "$OUT/CC-Switch-$VERSION-$ARCH.AppImage"

    echo "==> AppImage 冒烟测试"
    TMP_CONFIG="$(mktemp -d)"
    TMP_CLAUDE="$(mktemp -d)"
    CC_SWITCH_CONFIG_DIR="$TMP_CONFIG" CLAUDE_CONFIG_DIR="$TMP_CLAUDE" \
        "${RUNNER[@]}" "$OUT/CC-Switch-$VERSION-$ARCH.AppImage" \
        --appimage-extract-and-run --selftest
    rm -rf "$TMP_CONFIG" "$TMP_CLAUDE"
else
    echo "   已跳过 AppImage（SKIP_APPIMAGE=1、下载失败或该架构不支持）"
fi

echo "==> 构建 .deb"
DEB="$BUILD/debroot"
rm -rf "$DEB"
mkdir -p "$DEB/DEBIAN" \
         "$DEB/opt/cc-switch" \
         "$DEB/usr/bin" \
         "$DEB/usr/share/applications" \
         "$DEB/usr/share/icons/hicolor/256x256/apps"
cp -a "dist/$APP/." "$DEB/opt/cc-switch/"
ln -s /opt/cc-switch/cc-switch "$DEB/usr/bin/cc-switch"
cp packaging/linux/cc-switch.desktop "$DEB/usr/share/applications/cc-switch.desktop"
cp cc_switch/assets/icon.png "$DEB/usr/share/icons/hicolor/256x256/apps/cc-switch.png"

cat > "$DEB/DEBIAN/control" <<EOF
Package: cc-switch-tk
Version: $VERSION
Section: utils
Priority: optional
Architecture: $DEBARCH
Depends: libc6, libx11-6, libxext6, libxrender1, libxft2, libfontconfig1, libfreetype6, libgcc-s1, libstdc++6
Maintainer: qing1-coder <108274369+qing1-coder@users.noreply.github.com>
Description: Claude Code API configuration switcher
 CC Switch keeps multiple Claude Code API profiles and switches
 ~/.claude/settings.json with one click. GUI built with Tkinter.
EOF

cat > "$DEB/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t /usr/share/icons/hicolor >/dev/null 2>&1 || true
fi
exit 0
EOF
cp "$DEB/DEBIAN/postinst" "$DEB/DEBIAN/postrm"
chmod 755 "$DEB/DEBIAN/postinst" "$DEB/DEBIAN/postrm"

dpkg-deb --root-owner-group --build "$DEB" \
    "$OUT/cc-switch-tk_${VERSION}_${DEBARCH}.deb"

echo "==> .deb 冒烟测试"
EXTRACT="$BUILD/deb-extract"
rm -rf "$EXTRACT"
dpkg-deb -x "$OUT/cc-switch-tk_${VERSION}_${DEBARCH}.deb" "$EXTRACT"
TMP_CONFIG="$(mktemp -d)"
TMP_CLAUDE="$(mktemp -d)"
CC_SWITCH_CONFIG_DIR="$TMP_CONFIG" CLAUDE_CONFIG_DIR="$TMP_CLAUDE" \
    "${RUNNER[@]}" "$EXTRACT/opt/cc-switch/cc-switch" --selftest
rm -rf "$TMP_CONFIG" "$TMP_CLAUDE" "$EXTRACT"

echo "==> 完成"
ls -lh "$OUT"