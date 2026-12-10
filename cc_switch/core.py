# -*- coding: utf-8 -*-
"""CC Switch 核心逻辑：配置档案、settings.json 写入、备份与连通性测试。

这一层不依赖图形界面，也不依赖第三方库，Linux / Windows / macOS 通用。

数据位置（可用环境变量覆盖）::

    ~/.claude/settings.json            Claude Code 实际读取（遵循 CLAUDE_CONFIG_DIR）
    <配置目录>/cc-switch/profiles.json  配置档案（POSIX 下权限 600）
    ~/.claude/backups/cc-switch/       每次切换前的备份

配置目录:
    Linux    $XDG_CONFIG_HOME/cc-switch 或 ~/.config/cc-switch
    Windows  %APPDATA%\\cc-switch
    macOS    ~/Library/Application Support/cc-switch
"""

import json
import os
import re
import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

APP_NAME = "CC Switch"
APP_VERSION = "2.0.0"

MANAGED_PREFIXES = ("ANTHROPIC_", "CLAUDE_CODE_")
KEY_BASE_URL = "ANTHROPIC_BASE_URL"
KEY_TOKEN = "ANTHROPIC_AUTH_TOKEN"
KEY_MODEL = "ANTHROPIC_MODEL"
ENV_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
BACKUP_KEEP = 50
TEST_TIMEOUT = 15


# --------------------------------------------------------------------------
# 路径
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Paths:
    """一组数据文件路径，便于测试时整体重定向。"""

    claude_dir: Path
    settings: Path
    config_dir: Path
    profiles: Path
    backup_dir: Path


def _config_home() -> Path:
    """返回各平台惯用的配置根目录。"""
    override = os.environ.get("CC_SWITCH_CONFIG_DIR")
    if override:
        return Path(override).expanduser()
    if sys.platform == "win32":
        base = os.environ.get("APPDATA")
        if not base:
            base = str(Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = str(Path.home() / "Library" / "Application Support")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base).expanduser() / "cc-switch"


def default_paths() -> Paths:
    """按平台推导默认数据路径。"""
    claude_dir = Path(
        os.environ.get("CLAUDE_CONFIG_DIR") or (Path.home() / ".claude")
    ).expanduser()
    config_dir = _config_home()
    return Paths(
        claude_dir=claude_dir,
        settings=claude_dir / "settings.json",
        config_dir=config_dir,
        profiles=config_dir / "profiles.json",
        backup_dir=claude_dir / "backups" / "cc-switch",
    )


def _resolve(paths: Optional[Paths]) -> Paths:
    return paths if paths is not None else default_paths()


# --------------------------------------------------------------------------
# 基础工具
# --------------------------------------------------------------------------

def now_stamp() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def is_managed(key: str) -> bool:
    return key.startswith(MANAGED_PREFIXES)


def read_json(path):
    path = Path(path)
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _replace_with_retry(src: str, dst: Path, attempts: int = 5) -> None:
    """os.replace 在 Windows 上可能遇到目标文件被短暂占用，重试几次。"""
    for i in range(attempts):
        try:
            os.replace(src, str(dst))
            return
        except PermissionError:
            if i == attempts - 1:
                raise
            time.sleep(0.05 * (i + 1))


def _chmod_private(path) -> None:
    """尽力设为仅本人可读写；Windows 没有等价的 POSIX 权限位。"""
    if os.name != "posix":
        return
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def atomic_write_json(path, data, mode: Optional[int] = 0o600) -> None:
    """原子写入 JSON，避免写一半损坏配置。"""
    path = Path(path)
    directory = path.parent
    directory.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".cc-switch-", suffix=".tmp", dir=str(directory))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        if os.name == "posix" and mode is not None:
            os.chmod(tmp, mode)
        _replace_with_retry(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# --------------------------------------------------------------------------
# settings.json 读写
# --------------------------------------------------------------------------

def load_settings(paths: Optional[Paths] = None) -> dict:
    p = _resolve(paths)
    if not p.settings.exists():
        return {}
    data = read_json(p.settings)
    if not isinstance(data, dict):
        raise ValueError("settings.json 的顶层不是 JSON 对象")
    return data


def managed_env(settings: dict) -> Dict[str, str]:
    env = settings.get("env") or {}
    if not isinstance(env, dict):
        return {}
    return {str(k): norm_value(v) for k, v in env.items() if is_managed(str(k))}


def norm_value(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


# --------------------------------------------------------------------------
# 连通性测试
# --------------------------------------------------------------------------

def messages_endpoint(base_url: str) -> str:
    """把 ANTHROPIC_BASE_URL 拼成 Messages API 端点。"""
    base = (base_url or "").strip().rstrip("/")
    if not base:
        return ""
    if base.endswith("/v1/messages"):
        return base
    if base.endswith("/v1"):
        return base + "/messages"
    return base + "/v1/messages"


def test_model(env: dict) -> str:
    """挑选用于测试的模型名，与 Claude Code 的取值优先级保持一致。"""
    for key in (KEY_MODEL, "ANTHROPIC_DEFAULT_SONNET_MODEL",
                "ANTHROPIC_DEFAULT_OPUS_MODEL", "ANTHROPIC_DEFAULT_HAIKU_MODEL"):
        value = (env.get(key) or "").strip()
        if value:
            return value
    return ""


def _extract_error(body: bytes) -> str:
    try:
        data = json.loads(body.decode("utf-8", "replace"))
        err = data.get("error")
        if isinstance(err, dict):
            msg = err.get("message") or err.get("type")
        elif isinstance(err, str):
            msg = err
        else:
            msg = data.get("message")
        if msg:
            return str(msg)[:300]
    except Exception:
        pass
    text = body.decode("utf-8", "replace").strip().replace("\r", " ").replace("\n", " ")
    return text[:300]


def _post_messages(url, token, payload, auth_style, timeout):
    headers = {
        "content-type": "application/json",
        "anthropic-version": "2023-06-01",
        "user-agent": "cc-switch/%s" % APP_VERSION,
    }
    if token:
        if auth_style == "bearer":
            headers["authorization"] = "Bearer " + token
        else:
            headers["x-api-key"] = token
    request = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            resp.read(8192)
            ms = int((time.perf_counter() - started) * 1000)
            return {"ok": True, "status": resp.status, "ms": ms, "detail": ""}
    except urllib.error.HTTPError as exc:
        body = exc.read(8192) if hasattr(exc, "read") else b""
        ms = int((time.perf_counter() - started) * 1000)
        return {"ok": False, "status": exc.code, "ms": ms,
                "detail": _extract_error(body)}
    except Exception as exc:  # URLError / timeout / TLS 等
        ms = int((time.perf_counter() - started) * 1000)
        reason = getattr(exc, "reason", None) or exc
        return {"ok": False, "status": None, "ms": ms, "detail": str(reason)[:300]}


def test_profile_connection(env, model: Optional[str] = None,
                            timeout: int = TEST_TIMEOUT) -> dict:
    """向配置的 API 发一个最小 Messages 请求，返回连通性和往返耗时。

    model 为空时按 ANTHROPIC_MODEL / 各 ANTHROPIC_DEFAULT_*_MODEL 依次取。
    先按 Anthropic 官方风格用 x-api-key；若返回 401/403 且配置了令牌，
    再用 Authorization: Bearer 重试（Claude Code 的 ANTHROPIC_AUTH_TOKEN 风格）。
    """
    base_url = (env.get(KEY_BASE_URL) or "").strip()
    if not base_url:
        return {"ok": False, "status": None, "ms": 0, "detail": "未填写 API 地址"}
    model = (model or "").strip() or test_model(env)
    if not model:
        return {"ok": False, "status": None, "ms": 0, "detail": "未指定测试模型"}
    token = (env.get(KEY_TOKEN) or "").strip()
    url = messages_endpoint(base_url)
    payload = json.dumps({
        "model": model,
        "max_tokens": 1,
        "messages": [{"role": "user", "content": "ping"}],
    }).encode("utf-8")

    styles = ["api_key"]
    if token:
        styles.append("bearer")
    result = None
    for style in styles:
        result = _post_messages(url, token, payload, style, timeout)
        if result["ok"] or result["status"] not in (401, 403):
            break
    result["model"] = model
    result["url"] = url
    result["time"] = now_stamp()
    return result


# --------------------------------------------------------------------------
# 环境变量文本（图形界面用）
# --------------------------------------------------------------------------

def parse_env_text(text: str) -> Tuple[Dict[str, str], List[str]]:
    """把 “KEY=VALUE 每行一条” 的文本解析为 env，返回 (env, errors)。"""
    env = {}
    errors = []
    for lineno, raw in enumerate((text or "").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            errors.append("第 %d 行缺少 '='：%s" % (lineno, line))
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not ENV_KEY_RE.match(key):
            errors.append("第 %d 行变量名不合法：%s" % (lineno, key))
            continue
        if value != "":
            env[key] = value
    return env, errors


def format_env_text(env: dict, exclude=()) -> str:
    exclude = set(exclude)
    return "\n".join("%s=%s" % (k, v) for k, v in sorted(env.items())
                     if k not in exclude)


# --------------------------------------------------------------------------
# 配置档案
# --------------------------------------------------------------------------

def new_profile(name: str = "", env: Optional[dict] = None,
                model: str = "") -> dict:
    return {
        "id": uuid.uuid4().hex[:12],
        "name": name,
        "env": dict(env or {}),
        "model": model or "",
        "updated": now_stamp(),
    }


def profile_from_current(name: Optional[str] = None,
                         paths: Optional[Paths] = None) -> dict:
    settings = load_settings(paths)
    env = managed_env(settings)
    if name is None:
        name = "当前配置 " + time.strftime("%m-%d %H:%M")
    return new_profile(name=name, env=env,
                       model=norm_value(settings.get("model", "")))


def load_profiles(paths: Optional[Paths] = None) -> List[dict]:
    """读取档案；首次运行时自动把当前 settings.json 导入为一份配置。"""
    p = _resolve(paths)
    if p.profiles.exists():
        try:
            data = read_json(p.profiles)
            profiles = data.get("profiles", [])
            if not isinstance(profiles, list):
                raise ValueError("profiles 字段格式错误")
            result = []
            for item in profiles:
                if not isinstance(item, dict):
                    continue
                env = item.get("env") or {}
                if not isinstance(env, dict):
                    env = {}
                profile = {
                    "id": item.get("id") or uuid.uuid4().hex[:12],
                    "name": item.get("name") or "未命名配置",
                    "env": {str(k): norm_value(v) for k, v in env.items()},
                    "model": norm_value(item.get("model", "")),
                    "updated": item.get("updated") or now_stamp(),
                }
                last_test = item.get("last_test")
                if isinstance(last_test, dict):
                    profile["last_test"] = last_test
                result.append(profile)
            return result
        except Exception as exc:
            raise RuntimeError("读取 %s 失败：%s" % (p.profiles, exc))

    profiles = []
    if p.settings.exists():
        try:
            profiles.append(profile_from_current("当前配置", paths))
        except Exception:
            pass
    save_profiles(profiles, paths)
    return profiles


def save_profiles(profiles: List[dict], paths: Optional[Paths] = None) -> None:
    p = _resolve(paths)
    atomic_write_json(p.profiles, {
        "version": 2,
        "app": APP_NAME,
        "profiles": profiles,
    }, mode=0o600)


def find_profile(profiles: List[dict], ident: str) -> Optional[dict]:
    ident = (ident or "").strip()
    ident_l = ident.lower()
    for p in profiles:
        if p.get("id") == ident:
            return p
    for p in profiles:
        if (p.get("name") or "").strip().lower() == ident_l:
            return p
    return None


def _profile_managed(profile: dict) -> Dict[str, str]:
    env = profile.get("env", {}) or {}
    return {str(k): norm_value(v) for k, v in env.items()
            if is_managed(str(k)) and norm_value(v) != ""}


def active_profile_id(profiles: List[dict],
                      paths: Optional[Paths] = None) -> Optional[str]:
    """找出与当前 settings.json 生效值一致的档案。"""
    try:
        settings = load_settings(paths)
    except Exception:
        return None
    cur_env = managed_env(settings)
    cur_model = norm_value(settings.get("model", ""))
    for p in profiles:
        if _profile_managed(p) != cur_env:
            continue
        model = norm_value(p.get("model", ""))
        if model and model != cur_model:
            continue
        return p.get("id")
    return None


# --------------------------------------------------------------------------
# 应用配置（核心）
# --------------------------------------------------------------------------

def backup_settings(paths: Optional[Paths] = None) -> Optional[str]:
    p = _resolve(paths)
    if not p.settings.exists():
        return None
    p.backup_dir.mkdir(parents=True, exist_ok=True)
    name = "settings-%s-%03d.json" % (
        time.strftime("%Y%m%d-%H%M%S"), int(time.time() * 1000) % 1000)
    dest = p.backup_dir / name
    shutil.copy2(p.settings, dest)
    _chmod_private(dest)
    # 只保留最近 BACKUP_KEEP 份
    try:
        files = sorted(f for f in os.listdir(p.backup_dir) if f.endswith(".json"))
        for old in files[:-BACKUP_KEEP]:
            try:
                os.unlink(p.backup_dir / old)
            except OSError:
                pass
    except OSError:
        pass
    return str(dest)


def apply_profile(profile: dict, paths: Optional[Paths] = None) -> Optional[str]:
    """把档案写入 settings.json。

    规则:
      - env 中以 ANTHROPIC_ / CLAUDE_CODE_ 开头的键视为“受管键”，整体替换；
      - PATH、NODE_PATH、DISABLE_AUTOUPDATER 等其它环境变量原样保留；
      - 档案 model 非空时更新顶层 model，为空则保持 settings.json 原值。
    """
    p = _resolve(paths)
    settings = load_settings(paths)
    old_env = settings.get("env") or {}
    if not isinstance(old_env, dict):
        old_env = {}

    new_env = {k: v for k, v in old_env.items() if not is_managed(str(k))}
    for k, v in (profile.get("env") or {}).items():
        if is_managed(k) and norm_value(v) != "":
            new_env[k] = norm_value(v)

    if new_env:
        settings["env"] = new_env
    else:
        settings.pop("env", None)

    model = norm_value(profile.get("model", ""))
    if model:
        settings["model"] = model

    mode = 0o600
    if p.settings.exists():
        try:
            mode = os.stat(p.settings).st_mode & 0o777
        except OSError:
            pass

    backup = backup_settings(paths)
    atomic_write_json(p.settings, settings, mode=mode)
    return backup