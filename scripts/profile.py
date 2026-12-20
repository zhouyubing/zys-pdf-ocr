#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""profile.py — 用户配置唯一读写入口（PDF OCR 助手）

**铁律**：任何脚本只能通过本模块取配置，禁止各自读 .env / config.yaml。
理由：优先级、类型转换、缺项降级若分散实现，必然出现「这个引擎能配、那个报错」。

优先级（高 → 低）：
    显式参数（调用方入参） ＞ 环境变量（含技能根目录 .env） ＞ L1 config.yaml ＞ L0 config_defaults.py

「环境变量优先于配置文件」是刻意设计：存量用户全靠 .env 工作，若文件优先，
新增 L1 后旧 .env 会被静默旁路——属不可接受的破坏性变更。

用法：
  profile.py show [--reveal]              # 全量配置 + 每项的生效来源（敏感项打码）
  profile.py get <点分键>                  # 如 providers.oxr.max_pages
  profile.py set <点分键> <值>             # 写入 L1（先备份）
  profile.py path <skill|config|data|prompts|legacy>
  profile.py check [--strict]             # 依赖 + 配置 + 双源冲突自检
  profile.py init --from-env [--write]    # 由现有 .env 生成 L1；默认 dry-run 只打印
  profile.py migrate                      # 旧版 ~/.workbuddy/skill-data 配置迁移到 ~/.zys-skills/zys-pdf-ocr/

数据目录（宿主无关，WorkBuddy / 豆包工作 / 千问办公 / DSH 通用）：
  ~/.zys-skills/zys-pdf-ocr/config.yaml
  覆盖：环境变量 ZYS_PDF_OCR_L1_DIR 指向任意目录
  兼容：新路径不存在但旧版 ~/.workbuddy/skill-data/zys-pdf-ocr/config.yaml 存在时，
        自动只读兼容，并用 migrate 迁移。

退出码：0 正常／1 配置不完整或非法／2 参数或环境错误／3 依赖缺失
"""
import argparse
import os
import shutil
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config_defaults import (  # noqa: E402
    DEFAULTS, ENGINE_ALIASES, ENV_MAP, SECRET_KEYS,
)

SKILL_DIR = Path(__file__).resolve().parent.parent
# 固定 L1 目录名：不随安装目录名变化（宿主改名/带版本号安装时配置不丢）
SLUG = "zys-pdf-ocr"
# 宿主无关数据根（默认 ~/.zys-skills/<slug>/config.yaml）：
# 不绑定 WorkBuddy；豆包工作 / 千问办公 / DSH 等宿主均落到同一用户目录，换机/换宿主配置不丢
DEFAULT_DATA_ROOT_NAME = ".zys-skills"
# 旧版 WorkBuddy 路径（仅兼容读取；写入一律去新路径）
LEGACY_DATA_REL = (".workbuddy", "skill-data", SLUG)


def _home() -> Path:
    return Path(os.path.expanduser("~"))


def _l1_dir() -> Path:
    """L1 数据目录：环境变量 ZYS_PDF_OCR_L1_DIR > ~/.zys-skills/zys-pdf-ocr"""
    env = (os.environ.get("ZYS_PDF_OCR_L1_DIR") or "").strip()
    if env:
        return Path(env).expanduser()
    return _home() / DEFAULT_DATA_ROOT_NAME / SLUG


def _l1_file() -> Path:
    return _l1_dir() / "config.yaml"


def _legacy_dir() -> Path:
    return _home().joinpath(*LEGACY_DATA_REL)


def _legacy_file() -> Path:
    return _legacy_dir() / "config.yaml"


# 兼容旧引用（导入时快照）；模块内部一律走 _l1_dir()/_l1_file() 动态解析
L1_DIR = _l1_dir()
L1_FILE = _l1_file()
LEGACY_FILE = _legacy_file()
ENV_FILE = SKILL_DIR / ".env"
DEFAULT_PROMPT_DIR = SKILL_DIR / "templates" / "prompts"

MISSING = object()


# ---------------- 基础工具 ----------------
def _deep_get(tree, dotted, default=MISSING):
    cur = tree
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur


def _deep_set(tree, dotted, value):
    parts = dotted.split(".")
    cur = tree
    for part in parts[:-1]:
        nxt = cur.get(part)
        if not isinstance(nxt, dict):
            nxt = {}
            cur[part] = nxt
        cur = nxt
    cur[parts[-1]] = value


def _deep_merge(base: dict, overlay: dict) -> dict:
    out = dict(base)
    for k, v in (overlay or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def _leaf_keys(tree, prefix=""):
    for k, v in tree.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            yield from _leaf_keys(v, key + ".")
        else:
            yield key


def _coerce(raw: str, like):
    """按 L0 默认值的类型转换环境变量字符串"""
    if isinstance(like, bool):
        return raw.strip().lower() in ("1", "true", "yes", "on")
    if isinstance(like, int):
        return int(float(raw))  # 容忍 "3.0"
    if isinstance(like, float):
        return float(raw)
    if isinstance(like, list):
        return [s.strip() for s in raw.split(",") if s.strip()]
    return raw


def _norm_engine(value) -> str:
    raw = str(value or "").strip()
    key = raw.lower() if raw.isascii() else raw
    return ENGINE_ALIASES.get(key, key)


def _mask(value: str) -> str:
    s = str(value or "")
    if len(s) <= 8:
        return "***" if s else "（空）"
    return f"{s[:4]}…{s[-4:]}（{len(s)} 位）"


def load_dotenv_file():
    """加载技能根目录 .env（不覆盖已存在的真实环境变量）"""
    if not ENV_FILE.is_file():
        return False
    try:
        from dotenv import load_dotenv
    except ImportError:
        return False
    load_dotenv(ENV_FILE, override=False)
    return True


# ---------------- 校验 ----------------
def _validate_value(key, value):
    """返回错误文案或 None"""
    def is_int(v):
        return isinstance(v, int) and not isinstance(v, bool)

    if key in ("providers.siliconflow.timeout", "providers.xfyun.timeout",
               "providers.oxr.timeout"):
        if not is_int(value) or value < 10:
            return "必须是 ≥10 的整数（秒）"
    if key.endswith(".max_attempts"):
        if not is_int(value) or value < 1:
            return "必须是 ≥1 的整数"
    if key == "request.temperature":
        if not isinstance(value, (int, float)) or not (0 <= float(value) <= 2):
            return "必须在 0–2 之间"
    if key == "request.max_tokens":
        if not is_int(value) or value < 256:
            return "必须是 ≥256 的整数"
    if key == "request.backoff_seconds":
        if not isinstance(value, (int, float)) or value < 0:
            return "必须 ≥0"
    if key == "providers.oxr.max_file_mb":
        if not isinstance(value, (int, float)) or value <= 0:
            return "必须 >0"
    if key == "providers.oxr.max_pages":
        if not is_int(value) or value < 1:
            return "必须是 ≥1 的整数"
    if key == "providers.oxr.split_pages":
        if not is_int(value) or value < 1:
            return "必须是 ≥1 的整数（单块页数上限）"
        if value > 20:
            return "不得超过 OXR Free API 的 20 页上限"
    if key == "providers.oxr.merge_overlap":
        if not isinstance(value, bool):
            return "必须是 true / false"
    if key in ("output.page_anchor", "output.extract_pairs"):
        if not isinstance(value, bool):
            return "必须是 true / false"
    if key == "providers.oxr.retry_backoff":
        if not isinstance(value, (int, float)) or value < 0:
            return "必须 ≥0"
    if key == "long_image.ratio":
        if not isinstance(value, (int, float)) or value <= 1:
            return "必须 >1（宽高比阈值）"
    if key == "long_image.max_pixels":
        if not is_int(value) or value < 100000:
            return "必须是 ≥100000 的整数"
    if key == "long_image.seg_height":
        if not is_int(value) or not (200 <= value <= 20000):
            return "必须在 200–20000 之间"
    if key == "long_image.overlap":
        if not isinstance(value, (int, float)) or not (0 <= float(value) < 0.5):
            return "必须在 [0, 0.5) 之间"
    if key == "long_image.first_seg_ratio":
        if not isinstance(value, (int, float)) or not (0 < float(value) <= 1):
            return "必须在 (0, 1] 之间"
    if key.startswith("long_image.concurrency."):
        if not is_int(value) or value < 1:
            return "必须是 ≥1 的整数"
    if key == "engine.default":
        if not isinstance(value, str) or _norm_engine(value) not in \
                ("oxr", "siliconflow", "xfyun", "rapid"):
            return "必须为 oxr / siliconflow / xfyun / rapid（含中文别名）"
    if key.startswith("engine.fallback."):
        if not isinstance(value, list) or any(
                _norm_engine(x) not in ("oxr", "siliconflow", "xfyun", "rapid")
                for x in value):
            return "必须是引擎 id 列表，如 [oxr]；留空 [] 表示不回退"
        if key.split(".")[-1] in [_norm_engine(x) for x in value]:
            return "回退目标不能是该引擎自身"
    return None


class Config:
    """一次加载，多处读取；不缓存到磁盘"""

    def __init__(self, use_env=True, load_dotenv=True):
        self.warnings = []
        self.file_path = None
        if load_dotenv and use_env:
            load_dotenv_file()
        self.file_layer, self.file_error = self._load_file()
        self.env_layer, self.env_conflicts = self._load_env(use_env)
        self.effective = _deep_merge(
            _deep_merge(DEFAULTS, self.file_layer), self.env_layer)
        self.sources = self._build_sources()

    # ----- 各层 -----
    def _load_file(self):
        if yaml is None:
            return {}, "缺少 pyyaml，无法读取 L1 配置"
        path = _l1_file()
        legacy = False
        if not path.is_file() and _legacy_file().is_file():
            path, legacy = _legacy_file(), True
        if not path.is_file():
            return {}, None
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            if not isinstance(data, dict):
                return {}, f"L1 配置根节点必须是映射：{path}"
            self.file_path = path
            if legacy:
                self.warnings.append(
                    f"检测到旧版 WorkBuddy 路径配置（已兼容读取）：{path}；"
                    f"建议执行 python scripts/profile.py migrate 迁移到 {_l1_file()}")
            return data, None
        except Exception as e:  # 文件损坏 → 降级 L0，不阻断开工
            self.warnings.append(
                f"L1 配置无法解析，已降级使用 L0 默认值：{e}")
            return {}, f"L1 配置无法解析：{e}"

    def _load_env(self, use_env):
        layer, conflicts = {}, []
        if not use_env:
            return layer, conflicts
        for env_name, dotted in ENV_MAP.items():
            raw = os.environ.get(env_name)
            if raw is None or raw.strip() == "":
                continue
            if dotted.endswith("__current__"):
                continue  # 并发由 concurrency() 单独处理
            like = _deep_get(DEFAULTS, dotted, "")
            try:
                value = _coerce(raw, like)
            except (TypeError, ValueError):
                self.warnings.append(
                    f"环境变量 {env_name}={raw!r} 无法按 {type(like).__name__} 解析，已忽略")
                continue
            _deep_set(layer, dotted, value)
            fv = _deep_get(self.file_layer, dotted)
            if fv is not MISSING and fv != value:
                conflicts.append((env_name, dotted, fv, value))
        return layer, conflicts

    def _build_sources(self):
        sources = {}
        env_keys = set(_leaf_keys(self.env_layer))
        file_keys = set(_leaf_keys(self.file_layer))
        for key in _leaf_keys(self.effective):
            if key in env_keys:
                sources[key] = "env"
            elif key in file_keys:
                sources[key] = "file"
            else:
                sources[key] = "default"
        return sources

    # ----- 读取 -----
    def get(self, dotted, default=MISSING):
        value = _deep_get(self.effective, dotted, MISSING)
        if value is MISSING:
            if default is not MISSING:
                return default
            raise KeyError(f"配置项不存在：{dotted}")
        return value

    def provider(self, engine):
        eng = _norm_engine(engine)
        data = _deep_get(self.effective, f"providers.{eng}", None)
        if data is None:
            raise KeyError(f"未知服务商：{engine}")
        return dict(data)

    def concurrency(self, engine):
        """当前引擎的长图并发：环境变量 > L1 按引擎值 > L0 默认"""
        eng = _norm_engine(engine)
        raw = os.environ.get("OCR_SEG_CONCURRENCY", "").strip()
        if raw:
            try:
                return max(1, int(float(raw)))
            except ValueError:
                self.warnings.append(
                    f"OCR_SEG_CONCURRENCY={raw!r} 不是数字，已按引擎默认值处理")
        return max(1, int(_deep_get(self.effective,
                                    f"long_image.concurrency.{eng}", 2)))

    def prompt_dir(self) -> Path:
        custom = str(self.get("prompts.dir", "") or "").strip()
        return Path(custom).expanduser() if custom else DEFAULT_PROMPT_DIR

    def prompt(self, which) -> str:
        name = self.get(f"prompts.{which}")
        path = self.prompt_dir() / name
        if not path.is_file():
            raise FileNotFoundError(
                f"提示词模板缺失：{path}（可用 profile.py path prompts 查看模板目录）")
        return path.read_text(encoding="utf-8")

    def engine_chain(self, primary):
        """主引擎 + **该引擎专属**回退链（去重、去掉主引擎自身）

        回退按引擎声明：engine.fallback.<engine>。默认只有 rapid → oxr（默认引擎）；
        云端/默认引擎默认为空链，即初始化失败直接报错——不静默换引擎。
        """
        eng = _norm_engine(primary)
        chain = [eng]
        for item in self.get(f"engine.fallback.{eng}", []) or []:
            nxt = _norm_engine(item)
            if nxt not in chain:
                chain.append(nxt)
        return chain

    def errors(self):
        errs = []
        for key in _leaf_keys(self.effective):
            msg = _validate_value(key, self.get(key))
            if msg:
                errs.append((key, msg, self.get(key)))
        # 回退链与默认引擎重复是允许的：engine_chain() 会去重（主引擎始终排首位）
        return errs

    def raise_if_invalid(self):
        errs = self.errors()
        if errs:
            detail = "；".join(f"{k}={v!r}（{m}）" for k, m, v in errs)
            raise ValueError(f"配置非法：{detail}。请用 profile.py check 查看")
        return self


_CACHE = {}


def get_config(**kw) -> Config:
    """模块级便捷入口：同一进程内复用（环境变量在进程内不变）"""
    if "cfg" not in _CACHE:
        _CACHE["cfg"] = Config(**kw)
    return _CACHE["cfg"]


def reset_cache():
    _CACHE.clear()


# ---------------- CLI ----------------
def _cmd_show(args):
    cfg = Config()
    rows = []
    for key in _leaf_keys(cfg.effective):
        val = cfg.get(key)
        if key in SECRET_KEYS and not args.reveal and val:
            shown = _mask(val)
        else:
            shown = json_like(val)
        rows.append((key, shown, cfg.sources.get(key, "default")))
    w = max(len(r[0]) for r in rows)
    print(f"配置文件：{cfg.file_path or '（无，使用默认值）'}")
    print(f"{'配置项'.ljust(w)}  来源     值")
    print("-" * (w + 44))
    for k, v, s in rows:
        print(f"{k.ljust(w)}  {s:<8} {v}")
    for warn in cfg.warnings:
        print(f"[WARN] {warn}", file=sys.stderr)
    return 0


def json_like(v):
    if isinstance(v, str):
        return v if v else "（空）"
    if isinstance(v, list):
        return "[" + ", ".join(str(x) for x in v) + "]"
    return str(v)


def _cmd_get(args):
    cfg = Config()
    try:
        val = cfg.get(args.key)
    except KeyError as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return 2
    if args.key in SECRET_KEYS and not args.reveal:
        print(_mask(val))
    else:
        print(json_like(val))
    return 0


def _cmd_set(args):
    if yaml is None:
        print("[ERROR] 缺少 pyyaml，无法写入配置：pip install pyyaml", file=sys.stderr)
        return 3
    key = args.key
    like = _deep_get(DEFAULTS, key, MISSING)
    if like is MISSING:
        print(f"[ERROR] 未知配置项：{key}（用 show 查看可用键）", file=sys.stderr)
        return 2
    if isinstance(like, dict):
        print(f"[ERROR] {key} 是分组节点，请指定具体子键（如 {key}.rapid）", file=sys.stderr)
        return 2
    try:
        value = _coerce(args.value, like)
    except (TypeError, ValueError):
        print(f"[ERROR] 值 {args.value!r} 无法转换为 {type(like).__name__}", file=sys.stderr)
        return 2
    msg = _validate_value(key, value)
    if msg:
        print(f"[ERROR] {key}={value!r} 非法：{msg}", file=sys.stderr)
        return 2

    data = {}
    target = _l1_file()
    if target.is_file():
        data = yaml.safe_load(target.read_text(encoding="utf-8")) or {}
        bak = target.with_suffix(".yaml.bak")
        shutil.copy2(target, bak)
        print(f"[backup] {bak}")
    elif _legacy_file().is_file():
        data = yaml.safe_load(_legacy_file().read_text(encoding="utf-8")) or {}
        print(f"[legacy] 读取旧版配置 {_legacy_file()} → 写入新位置 {target}")
    _deep_set(data, key, value)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"[ok] {key} = {json_like(value)} → {target}")
    return 0


def _cmd_path(args):
    mapping = {
        "skill": SKILL_DIR,
        "config": _l1_file(),
        "data": _l1_dir(),
        "legacy": _legacy_file(),
        "prompts": Config().prompt_dir(),
    }
    if args.name not in mapping:
        print(f"[ERROR] 未知别名：{args.name}（可选：{', '.join(mapping)}）", file=sys.stderr)
        return 2
    print(mapping[args.name])
    return 0


def _cmd_check(args):
    code = 0
    cfg = Config()
    print("== 解释器 ==")
    sp = next((p for p in sys.path if p.endswith("site-packages")), "（未发现）")
    print(f"  {sys.executable}")
    print(f"  Python {sys.version.split()[0]}｜site-packages: {sp}")

    print("== 依赖 ==")
    miss = []
    if yaml is None:
        miss.append("pyyaml")
    try:
        import requests  # noqa: F401
    except ImportError:
        miss.append("requests")
    try:
        import fitz  # noqa: F401
    except ImportError:
        miss.append("pymupdf")
    try:
        import PIL  # noqa: F401
    except ImportError:
        miss.append("pillow")
    if miss:
        print(f"  ❌ 缺失：{', '.join(miss)}")
        print(f"  修复（装到当前解释器）：\"{sys.executable}\" -m pip install "
              f"-r \"{SKILL_DIR / 'requirements.txt'}\"")
        code = 3
    else:
        print("  ✅ 必需依赖齐备")

    print("== 配置 ==")
    print(f"  L1 配置文件：{cfg.file_path or '（无，使用默认值）'}")
    errs = cfg.errors()
    if errs:
        code = 1
        for k, m, v in errs:
            print(f"  ❌ {k} = {v!r}：{m}")
    else:
        print("  ✅ 取值合法")

    if cfg.file_error:
        code = 1
        print(f"  ❌ {cfg.file_error}")
    for warn in cfg.warnings:
        print(f"  ⚠️ {warn}")

    print("== 双源冲突（env 覆盖 L1） ==")
    if cfg.env_conflicts:
        for env_name, key, fv, ev in cfg.env_conflicts:
            print(f"  ⚠️ {key}：L1={json_like(fv)} / {env_name}={json_like(ev)} → 以 env 为准")
        if args.strict:
            code = 1
    else:
        print("  ✅ 无冲突")

    print("== 引擎可用性 ==")
    default_eng = _norm_engine(cfg.get("engine.default"))
    for eng in cfg.engine_chain(default_eng):
        if eng == "rapid":
            try:
                import rapidocr_onnxruntime  # noqa: F401
                print(f"  ✅ rapid（本地依赖已装）")
            except ImportError:
                print(f"  ⚠️ rapid（本地依赖未装，按回退链切换）")
        elif eng == "oxr":
            print(f"  ✅ oxr（免鉴权，无需密钥；需联网）")
        else:
            has_key = bool(str(cfg.provider(eng).get("api_key", "")).strip())
            print(f"  {'✅' if has_key else '❌'} {eng}（密钥{'已配置' if has_key else '未配置'}）")
            if not has_key and eng == default_eng:
                code = max(code, 1)
    return code


def _mask_secrets(tree):
    """深拷贝并把敏感键替换为打码值（预览/日志用）"""
    import copy as _copy
    out = _copy.deepcopy(tree)
    for key in SECRET_KEYS:
        val = _deep_get(out, key, MISSING)
        if val is not MISSING and val:
            _deep_set(out, key, _mask(val))
    return out


def _cmd_init(args):
    if yaml is None:
        print("[ERROR] 缺少 pyyaml", file=sys.stderr)
        return 3
    try:
        from dotenv import dotenv_values
    except ImportError:
        print("[ERROR] 缺少 python-dotenv", file=sys.stderr)
        return 3
    if not ENV_FILE.is_file():
        print(f"[ERROR] 未找到 {ENV_FILE}", file=sys.stderr)
        return 2
    raw = dotenv_values(ENV_FILE)
    data, mapped, skipped = {}, [], []
    for env_name, val in raw.items():
        dotted = ENV_MAP.get(env_name)
        if not dotted or dotted.endswith("__current__"):
            if env_name in ("OCR_SEG_CONCURRENCY",):
                continue
            skipped.append(env_name)
            continue
        if val is None or str(val).strip() == "":
            continue
        like = _deep_get(DEFAULTS, dotted, "")
        try:
            value = _coerce(str(val), like)
        except (TypeError, ValueError):
            skipped.append(env_name)
            continue
        _deep_set(data, dotted, value)
        mapped.append((env_name, dotted, "***" if dotted in SECRET_KEYS else json_like(value)))

    print(f"迁移源：{ENV_FILE}")
    print(f"识别 {len(raw)} 个变量 → 可迁移 {len(mapped)} 项，跳过 {len(skipped)} 项")
    print("-" * 62)
    for env_name, dotted, shown in mapped:
        print(f"  {env_name:<26} → {dotted:<34} {shown}")
    if skipped:
        print("  跳过（无对应配置项）：" + ", ".join(skipped))
    print("-" * 62)
    print("生成内容（敏感项已打码，--write 时写入真实值）：")
    preview = _mask_secrets(data)
    print(yaml.safe_dump(preview, allow_unicode=True, sort_keys=False))

    if not args.write:
        print("[dry-run] 未写入。确认无误后加 --write 落盘到：")
        print(f"          {_l1_file()}")
        return 0
    target = _l1_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_file():
        bak = target.with_suffix(".yaml.bak")
        shutil.copy2(target, bak)
        print(f"[backup] {bak}")
    target.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"[ok] 已写入 {target}")
    print("提示：.env 未被改动（env 优先级更高，若要验证 L1 生效请先移走 .env）")
    return 0


def _cmd_migrate(args):
    """旧版 WorkBuddy 路径配置 → 宿主无关目录（保留原文件，不覆盖已存在目标）"""
    src, dst = _legacy_file(), _l1_file()
    if not src.is_file():
        print(f"[ok] 未发现旧版配置：{src}（无需迁移）")
        return 0
    if dst.is_file():
        print(f"[ERROR] 目标已存在：{dst}；为避免覆盖已中止"
              f"（可手动比对/合并，或用 profile.py set 逐项写入）", file=sys.stderr)
        return 2
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"[ok] 已迁移（原文件保留）：{src}")
    print(f"      → {dst}")
    print("提示：确认新位置可用后，旧文件可自行移走（本命令不删除任何文件）")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="PDF OCR 助手 · 配置唯一入口")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("show", help="查看全量配置与生效来源")
    p.add_argument("--reveal", action="store_true", help="显示密钥明文（注意屏幕/共享日志泄露风险）")
    p.set_defaults(func=_cmd_show)

    p = sub.add_parser("get", help="读取单个配置项")
    p.add_argument("key")
    p.add_argument("--reveal", action="store_true", help="显示密钥明文（注意屏幕/共享日志泄露风险）")
    p.set_defaults(func=_cmd_get)

    p = sub.add_parser("set", help="写入 L1 配置")
    p.add_argument("key")
    p.add_argument("value")
    p.set_defaults(func=_cmd_set)

    p = sub.add_parser("path", help="路径别名")
    p.add_argument("name", nargs="?", default="config")
    p.set_defaults(func=_cmd_path)

    p = sub.add_parser("check", help="自检")
    p.add_argument("--strict", action="store_true", help="双源冲突也判失败")
    p.set_defaults(func=_cmd_check)

    p = sub.add_parser("init", help="由 .env 生成 L1（默认 dry-run）")
    p.add_argument("--from-env", action="store_true", help="从技能根目录 .env 迁移（当前唯一来源）")
    p.add_argument("--write", action="store_true", help="实际写入（默认只打印）")
    p.set_defaults(func=_cmd_init)

    p = sub.add_parser("migrate", help="旧版 ~/.workbuddy/skill-data 配置迁移到 ~/.zys-skills/zys-pdf-ocr")
    p.set_defaults(func=_cmd_migrate)

    args = ap.parse_args(argv)
    try:
        return args.func(args)
    except SystemExit:
        raise
    except Exception as e:
        print(f"[ERROR] {type(e).__name__}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
