#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_update.py — 技能自身版本检查（只读、静默、绝不改动技能文件）

由 zys-skill-studio 的 `--with-update-check` 注入到技能 scripts/ 下，随技能分发。

设计约束（务必保持）：
  1. 只发起一次 GET，超时 5 秒（可用 SKILL_UPDATE_TIMEOUT 覆盖）；任何失败都静默退出 0，不打断任务；
  2. 结果缓存 24 小时（默认 `~/.zys-skills/.update-cache/<id>.json`，宿主无关；
     可用 SKILL_UPDATE_CACHE_DIR 覆盖），缓存命中不发请求；
  3. 只读：除缓存外不写任何文件，**绝不修改技能目录**；
  4. 渠道判定优先级：**包内 `channel` 字段（渠道版自声明）** → 平台标记文件（`_skillhub_meta.json` 等）
     → `.skill-origin.json` 的 repo → 都没有则视为本机自建，不提示；
  5. 端点中性默认：不内置任何站点地址；GitHub 渠道优先走 GitHub；其余渠道仅在通过环境变量
     `SKILL_UPDATE_ENDPOINT` 显式指定清单端点时联网检查，否则跳过（静默）。

用法：
  python scripts/check_update.py           # 正常检查（缓存过期才联网）
  python scripts/check_update.py --force   # 忽略缓存
  python scripts/check_update.py --json    # 输出机器可读结果
  python scripts/check_update.py --quiet   # 无更新时不输出

退出码：恒为 0（检查失败不是错误）；--json 模式下语义相同。
"""
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

TTL_SECONDS = 24 * 3600
# 超时默认 5 秒：正式站实测 1.2–1.9s（跨境 + Cloudflare），3 秒余量偏紧
TIMEOUT = float(os.environ.get("SKILL_UPDATE_TIMEOUT", "5"))

# 端点模板（中性默认：不内置站点地址）。GitHub 渠道优先走 GitHub；
# 需要站点清单时由环境变量 SKILL_UPDATE_ENDPOINT 显式指定（含 {id} 或完整 .json 地址）。
DEFAULT_ENDPOINT = ""

# 安装来源痕迹 → 档位键（与 manifest 的 channels 键一致）
PLATFORM_MARKERS = {
    "_skillhub_meta.json": "skillhub",
    "_knot_meta.json": "wbstore",
}

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def read_local():
    """读技能自身 SKILL.md 的 id / version / 渠道声明；返回 (id, version, 目录, frontmatter)"""
    here = Path(__file__).resolve().parent.parent
    fm = {}
    p = here / "SKILL.md"
    if not p.is_file():
        return None, None, here, {}
    text = p.read_text(encoding="utf-8", errors="replace")
    m = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            if not line.strip() or line.lstrip() != line or ":" not in line:
                continue
            k, v = line.split(":", 1)
            v = v.strip()
            if v and not v.startswith(("'", '"')):
                v = re.sub(r"\s+#.*$", "", v)
            fm[k.strip()] = v.strip().strip("'\"")
    sid = fm.get("slug") or fm.get("name") or here.name
    return sid, fm.get("version"), here, fm


# 合法渠道标识（与 manifest 的 channels 键一致）
VALID_CHANNELS = {"github", "wbstore", "skillhub", "imastore", "doubaostore", "qwenstore"}


def detect_edition(skill_dir: Path, fm: dict):
    """推断渠道：① 包内自声明（channel 字段）→ ② 平台标记文件 → ③ 安装来源 → None（本机自建）

    自声明优先，因为它随包走、不被平台改写；标记文件依赖平台私有实现，仅作回落。
    """
    ch = (fm.get("channel") or "").strip().lower()
    if ch in VALID_CHANNELS:
        return ch
    for marker, key in PLATFORM_MARKERS.items():
        if (skill_dir / marker).is_file():
            return key
    origin = skill_dir / ".skill-origin.json"
    if origin.is_file():
        try:
            data = json.loads(origin.read_text(encoding="utf-8"))
            if data.get("repo"):
                return "github"
        except Exception:
            pass
    return None


def vkey(v):
    parts = re.findall(r"\d+", v or "")
    nums = [int(x) for x in parts[:3]]
    return tuple(nums + [0] * (3 - len(nums)))


def default_cache_root() -> Path:
    """宿主无关缓存根（不绑定 WorkBuddy；豆包 / 千问 / DSH 共用）"""
    return Path.home() / ".zys-skills" / ".update-cache"


def cache_path(sid: str) -> Path:
    base = (os.environ.get("SKILL_UPDATE_CACHE_DIR") or "").strip()
    root = Path(base).expanduser() if base else default_cache_root()
    return root / f"{sid}.json"


def load_cache(sid: str):
    p = cache_path(sid)
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if time.time() - float(data.get("checked_at", 0)) < TTL_SECONDS:
            return data
    except Exception:
        pass
    return None


def save_cache(sid: str, payload: dict):
    p = cache_path(sid)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        payload = dict(payload)
        payload["checked_at"] = time.time()
        p.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def endpoint_for(sid: str) -> str:
    """端点解析：未配置返回空串（=不检查站点清单）；含 {id} 则格式化；以 .json 结尾视为完整地址；否则当基址拼路径"""
    tpl = (os.environ.get("SKILL_UPDATE_ENDPOINT") or DEFAULT_ENDPOINT).strip()
    if not tpl:
        return ""
    if "{id}" in tpl:
        return tpl.format(id=sid)
    if tpl.lower().endswith(".json"):
        return tpl
    return tpl.rstrip("/") + f"/{sid}/latest.json"


def fetch(url: str):
    """一次 GET；任何异常返回 None（静默）。兼容 file://（无 status 属性）"""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "skill-update-check/1"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            code = getattr(resp, "status", None)
            if code not in (None, 200):
                return None
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def origin_repo(skill_dir: Path):
    """从 .skill-origin.json 取 (owner, repo)；无该文件或解析失败返回 None"""
    f = skill_dir / ".skill-origin.json"
    if not f.is_file():
        return None
    try:
        repo = (json.loads(f.read_text(encoding="utf-8")) or {}).get("repo") or ""
    except Exception:
        return None
    m = re.search(r"github\.com[/:]([^/]+)/([^/\s]+?)(?:\.git)?/?$", repo.strip())
    return (m.group(1), m.group(2)) if m else None


def _tag_from_redirect(owner: str, repo: str):
    """无 API 配额兜底：GET /releases/latest 的 302 Location 形如 .../releases/tag/v1.2.3"""
    url = f"https://github.com/{owner}/{repo}/releases/latest"

    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    try:
        opener = urllib.request.build_opener(_NoRedirect)
        req = urllib.request.Request(url, headers={"User-Agent": "skill-update-check/1"})
        with opener.open(req, timeout=TIMEOUT) as r:
            loc = r.headers.get("Location") or ""
    except urllib.error.HTTPError as e:
        loc = e.headers.get("Location") or ""
    except Exception:
        return None
    m = re.search(r"/releases/tag/([^/?#]+)", loc)
    return (m.group(1), f"https://github.com/{owner}/{repo}/releases") if m else None


def fetch_github_version(owner: str, repo: str):
    """公开仓库版本探测：API(releases/latest → tags) 优先；限流时退 302 跳转解析。失败返回 None"""
    base = f"https://api.github.com/repos/{owner}/{repo}"
    rel = fetch(base + "/releases/latest")
    if isinstance(rel, dict) and rel.get("tag_name"):
        return rel["tag_name"], (rel.get("html_url") or base)
    tags = fetch(base + "/tags?per_page=1")
    if isinstance(tags, list) and tags and isinstance(tags[0], dict) and tags[0].get("name"):
        return tags[0]["name"], base + "/releases"
    got = _tag_from_redirect(owner, repo)
    if got:
        return got
    return _tag_from_tags_page(owner, repo)


def _fetch_text(url, timeout=None):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "skill-update-check/1"})
        with urllib.request.urlopen(req, timeout=timeout or TIMEOUT) as r:
            return r.read(200000).decode("utf-8", "ignore")
    except Exception:
        return ""


def _tag_from_tags_page(owner: str, repo: str):
    """无 Release、API 限流时的兜底：从 /tags 页 HTML 取标签，按版本号取最大"""
    html = _fetch_text(f"https://github.com/{owner}/{repo}/tags")
    found = re.findall(r"/releases/tag/([^\"'?#]+)", html)
    if not found:
        return None
    best = max(dict.fromkeys(found), key=vkey)
    return best, f"https://github.com/{owner}/{repo}/releases/tag/{best}"


def pick(manifest: dict, edition_key: str, source: str):
    """从站点清单取该渠道版本；渠道缺失时回落 latest"""
    ch = (manifest.get("channels") or {}).get(edition_key) or {}
    return {"source": source,
            "remote": ch.get("version") or manifest.get("latest"),
            "notes_url": manifest.get("notes_url") or ""}


def resolve_remote(sid: str, skill_dir: Path, edition_key: str):
    """按优先级解析远端版本：显式端点 → GitHub（公开仓库）→ 站点清单（需显式端点）；都不通则 None"""
    # ① 显式端点覆盖（私有部署/自建站换源）
    if os.environ.get("SKILL_UPDATE_ENDPOINT"):
        url = endpoint_for(sid)
        m = fetch(url) if url else None
        return pick(m, edition_key, "endpoint") if m else None

    # ② GitHub 渠道且本地存有可匿名访问的仓库来源
    if edition_key == "github":
        r = origin_repo(skill_dir)
        if r:
            got = fetch_github_version(*r)
            if got:
                return {"source": "github", "remote": got[0], "notes_url": got[1]}

    # ③ 站点清单（仅当显式配置了 SKILL_UPDATE_ENDPOINT；中性默认不联网）
    url = endpoint_for(sid)
    if not url:
        return None
    m = fetch(url)
    return pick(m, edition_key, "site") if m else None


def main():
    force = "--force" in sys.argv
    as_json = "--json" in sys.argv
    quiet = "--quiet" in sys.argv

    sid, local_ver, skill_dir, fm = read_local()
    if not sid or not local_ver:
        if as_json:
            print(json.dumps({"ok": False, "reason": "no-local-version"}, ensure_ascii=False))
        return 0

    edition_key = detect_edition(skill_dir, fm)
    if edition_key is None:
        if as_json:
            print(json.dumps({"ok": True, "edition": "local", "update": False,
                              "reason": "本机自建，跳过"}, ensure_ascii=False))
        return 0

    cached = None if force else load_cache(sid)
    if cached is not None:
        probe = cached.get("probe") or (
            pick(cached["manifest"], edition_key, "site") if cached.get("manifest") else None)
    else:
        probe = resolve_remote(sid, skill_dir, edition_key)
        if not probe:
            if as_json:
                print(json.dumps({"ok": False, "reason": "fetch-failed"}, ensure_ascii=False))
            return 0
        save_cache(sid, {"probe": probe})

    remote_ver = (probe or {}).get("remote")
    notes = (probe or {}).get("notes_url") or ""
    source = (probe or {}).get("source")
    if not remote_ver:
        if as_json:
            print(json.dumps({"ok": True, "edition": edition_key, "update": False,
                              "reason": "未取到远端版本", "source": source}, ensure_ascii=False))
        return 0

    update = vkey(remote_ver) > vkey(local_ver)
    if as_json:
        print(json.dumps({"ok": True, "id": sid, "edition": edition_key, "source": source,
                          "local": local_ver, "remote": remote_ver, "update": update,
                          "notes_url": notes}, ensure_ascii=False))
        return 0

    if update and not quiet:
        if edition_key == "github":
            print(f"[更新] {sid} 有新版本 {remote_ver}（当前 {local_ver}）"
                  f"→ 说「更新这个技能」即可；详情 {notes}")
        else:
            print(f"[更新] {sid} 新版本 {remote_ver} 已在平台市场上架（当前 {local_ver}）"
                  f"→ 请在 WorkBuddy 技能市场更新；详情 {notes}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
