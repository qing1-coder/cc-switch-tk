# -*- coding: utf-8 -*-
"""命令行入口。"""

import argparse
import sys

from . import core


def _print_profiles(profiles, active_id):
    if not profiles:
        print("（暂无配置）")
        return
    for p in profiles:
        mark = "*" if p["id"] == active_id else " "
        env = p.get("env", {})
        print("%s %-24s %-42s %s" % (
            mark, p["name"], env.get(core.KEY_BASE_URL, ""),
            env.get(core.KEY_MODEL, "")))


def _mask(token):
    token = token or ""
    if len(token) > 14:
        return token[:8] + "…" + token[-4:]
    return "…"


def cmd_list(profiles):
    _print_profiles(profiles, core.active_profile_id(profiles))
    return 0


def cmd_current(profiles):
    settings = core.load_settings()
    env = core.managed_env(settings)
    active = core.active_profile_id(profiles)
    name = next((p["name"] for p in profiles if p["id"] == active),
                "（未匹配已保存配置）")
    print("配置：%s" % name)
    for key in sorted(env):
        value = _mask(env[key]) if key == core.KEY_TOKEN else env[key]
        print("  %s = %s" % (key, value))
    if settings.get("model"):
        print("  model = %s" % settings["model"])
    return 0


def cmd_apply(profiles, ident):
    profile = core.find_profile(profiles, ident)
    if not profile:
        print("找不到配置：%s" % ident, file=sys.stderr)
        return 2
    if not profile["env"].get(core.KEY_BASE_URL):
        print("配置「%s」缺少 %s，拒绝应用。" % (profile["name"], core.KEY_BASE_URL),
              file=sys.stderr)
        return 3
    backup = core.apply_profile(profile)
    print("已切换到：%s" % profile["name"])
    if backup:
        print("已备份：%s" % backup)
    return 0


def cmd_selftest():
    """验证打包后的程序能加载 Tk（供 CI 和 AppImage/deb 冒烟测试）。"""
    try:
        import tkinter as tk
    except Exception as exc:
        if sys.stderr is not None:
            print("Tk 不可用：%s" % exc, file=sys.stderr)
        return 1
    root = tk.Tk()
    root.withdraw()
    root.update()
    version = tk.TkVersion
    root.destroy()
    if sys.stdout is not None:
        print("Tk %s OK" % version)
    return 0


def cmd_test(profiles, ident, model=None):
    profile = core.find_profile(profiles, ident)
    if not profile:
        print("找不到配置：%s" % ident, file=sys.stderr)
        return 2
    print("正在测试「%s」%s…" % (profile["name"], model or ""), file=sys.stderr)
    result = core.test_profile_connection(profile.get("env", {}), model=model)
    if result["ok"]:
        print("正常  %d ms  (HTTP %s, 模型 %s)" % (
            result["ms"], result["status"], result["model"]))
        return 0
    status = ("HTTP %s" % result["status"]) if result.get("status") else "网络错误"
    print("失败  %d ms  (%s)  %s" % (
        result["ms"], status, result.get("detail", "")), file=sys.stderr)
    return 1


def build_parser():
    parser = argparse.ArgumentParser(
        prog="cc-switch",
        description="Claude Code 配置一键切换器。不带参数启动图形界面。",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--list", action="store_true", help="列出全部配置（* 为当前生效）")
    group.add_argument("--current", action="store_true", help="显示当前生效配置")
    group.add_argument("--apply", metavar="名称|ID", help="直接切换配置")
    group.add_argument("--test", nargs="+", metavar=("名称|ID", "模型"),
                       help="测试连通性与延迟，可选指定模型")
    group.add_argument("--gui", action="store_true", help="启动图形界面")
    group.add_argument("--selftest", action="store_true",
                       help=argparse.SUPPRESS)
    parser.add_argument("--version", action="version",
                        version="%s %s" % (core.APP_NAME, core.APP_VERSION))
    return parser


def _relax_stdio():
    """避免在编码受限的终端（如英文 Windows 控制台）打印中文时崩溃。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass


def main(argv=None):
    _relax_stdio()
    argv = list(sys.argv[1:] if argv is None else argv)
    # 无参数：启动图形界面
    if not argv:
        from .gui import main as gui_main
        return gui_main()

    parser = build_parser()
    args = parser.parse_args(argv)

    if args.gui:
        from .gui import main as gui_main
        return gui_main()
    if args.selftest:
        return cmd_selftest()
    if not any((args.list, args.current, args.apply, args.test)):
        parser.print_help()
        return 2

    try:
        profiles = core.load_profiles()
    except Exception as exc:
        print("错误：%s" % exc, file=sys.stderr)
        return 1

    if args.list:
        return cmd_list(profiles)
    if args.current:
        return cmd_current(profiles)
    if args.apply:
        return cmd_apply(profiles, args.apply)
    if args.test:
        ident = args.test[0]
        model = args.test[1] if len(args.test) > 1 else None
        return cmd_test(profiles, ident, model)
    return 2


if __name__ == "__main__":
    sys.exit(main())