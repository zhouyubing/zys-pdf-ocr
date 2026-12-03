#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PDF OCR处理脚本
支持四种OCR引擎：
1. 硅基流动 PaddleOCR-VL（云端，默认）
2. 讯飞星辰 MaaS PaddleOCR-VL（云端，可选）
3. OXR 文档解析（云端，免鉴权）
4. RapidOCR（本地，可选；需手动安装依赖）

配置：一律经 scripts/profile.py 读取（优先级：入参 > 环境变量/.env > L1 config.yaml > L0 默认值）。
本文件内不得出现 os.getenv —— 新增配置项请改 config_defaults.py。
说明：requests / python-dotenv / PDF、图片基础依赖缺失时会自动安装；本地OCR引擎依赖需手动安装。
"""

import os
import re
import sys
import json
import time
import base64
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional

# 配置单一入口（同目录）：禁止在本文件内直接读 .env 或 os.getenv
sys.path.insert(0, str(Path(__file__).resolve().parent))
import profile  # noqa: E402
from config_defaults import ENGINE_ALIASES  # noqa: E402


def install_dependency(package):
    """自动安装缺失的依赖"""
    print(f"正在安装依赖: {package}")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", package])
        print(f"依赖 {package} 安装成功")
        return True
    except subprocess.CalledProcessError as e:
        print(f"依赖 {package} 安装失败: {e}")
        return False


def _require(module_name, pip_name=None):
    """导入必需依赖；缺失时自动安装后重试

    requests / python-dotenv 为运行必需依赖，环境缺失时自动补齐，
    避免用户直接拿到裸 ModuleNotFoundError。
    """
    try:
        return __import__(module_name)
    except ImportError:
        pkg = pip_name or module_name
        if install_dependency(pkg):
            try:
                return __import__(module_name)
            except ImportError:
                pass
        raise SystemExit(f"缺少必需依赖 {pkg}，自动安装失败，请手动执行: pip install {pkg}")


requests = _require("requests")
# 仅用于保持「缺依赖自动安装」的既有行为；实际加载由 profile.load_dotenv_file() 负责
_require("dotenv", "python-dotenv")

# 配置对象：一次加载，全局复用（优先级与来源见 profile.py 文件头）
CFG = profile.get_config()


# ---------------- 长图识别支持 ----------------
def _encode_image_base64(img, jpeg_min_pixels: int = 1000000, quality: int = 90):
    """编码为 (base64, mime)；大图用 JPEG（体积小、上传快），小图用 PNG

    选择依据是**上传体积**：大图 JPEG 可省约 30% 流量；小图 PNG 与 JPEG 相差不大，
    取 PNG 保证无损、避免压缩伪影影响小字识别。
    """
    import io
    buffered = io.BytesIO()
    if img.width * img.height >= jpeg_min_pixels:
        img.save(buffered, format="JPEG", quality=quality)
        return base64.b64encode(buffered.getvalue()).decode(), "image/jpeg"
    img.save(buffered, format="PNG")
    return base64.b64encode(buffered.getvalue()).decode(), "image/png"


def _long_image_segments(width: int, height: int, seg_h: int, overlap_ratio: float,
                         first_h: int = None):
    """按高度切分长图，返回 [(top, bottom), ...]；段间保留重叠，避免跨段断行

    first_h 用于单独指定首段高度：长截图顶部常是状态栏 + 横幅 + 标签栏等 UI，
    首段过高时模型容易整段跳过顶部正文（实测 2000px 首段会漏掉页面标题与
    首节前两条；1200px 首段可正常读出）。
    """
    seg_h = max(200, min(int(seg_h), height))
    first_h = max(200, min(int(first_h or seg_h), height))
    overlap = int(seg_h * overlap_ratio)
    step = max(1, seg_h - overlap)

    boxes = [(0, min(first_h, height))]
    if boxes[0][1] >= height:
        return boxes

    top = boxes[0][1] - overlap
    while True:
        bottom = min(top + seg_h, height)
        boxes.append((top, bottom))
        if bottom >= height:
            break
        top += step
    return boxes


def _clean_ocr_text(text: str) -> str:
    """清理 OCR 退化产物

    模型在手机状态栏 / 图标密集区域可能输出同一符号的长串重复（如 ☎ 近千个），
    既污染结果又挤占输出额度。此处做保守清理：
      1. 同一符号连续重复 ≥5 个 → 折叠为 2 个；
      2. 不含中英文字符、也无 4 位以上连续数字的长行（纯图标/装饰）→ 删除。
    """
    text = re.sub(r"([^\w\u4e00-\u9fff])\1{4,}", r"\1\1", text)
    # 连续 6 个以上非文字符号（允许中间夹半角空格，如「☐ ☐ ☐ ☐ …」）→ 折叠为一个空格
    text = re.sub(r"(?:[^\w\u4e00-\u9fff][ \t]*){6,}", " ", text)
    out = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            out.append("")
            continue
        has_letter = re.search(r"[\u4e00-\u9fffA-Za-z]", s)
        has_number = re.search(r"\d{4,}", s)
        if not has_letter and not has_number and len(s) > 6:
            continue
        out.append(ln.rstrip())
    return "\n".join(out)


def _merge_segment_texts(texts: List[str], max_check: int = 40) -> str:
    """拼接分段识别结果：按行级精确匹配去重叠（归一化后比较）

    归一化 = 去空白/标点 + **去行首编号**（模型分段后编号会重新计数，
    如「1. xxx」与「2. xxx」实为同一行）。
    匹配时跳过空行（段首常有空行，会破坏对齐），并映射回原始行号裁切。
    判定门槛：≥2 行且合计 ≥12 有效字符；或单行但 ≥15 字符（边界长句重复）。
    不使用模糊匹配——本类文档模板句跨小节高度相似，模糊匹配会误删正文。
    """

    def norm(s: str) -> str:
        s = re.sub(r"^\s*[\d一二三四五六七八九十]+[.、)．]\s*", "", s)
        return re.sub(r"[\s，。；：、,.;:·\-—|<>「」『』]", "", s)

    acc: List[str] = []
    for seg in texts:
        lines = seg.splitlines()
        if not acc:
            acc.extend(lines)
            continue
        acc_pairs = [(i, norm(l)) for i, l in enumerate(acc) if norm(l)]
        seg_pairs = [(i, norm(l)) for i, l in enumerate(lines) if norm(l)]
        limit = min(max_check, len(acc_pairs), len(seg_pairs))
        cut = 0
        for size in range(limit, 0, -1):
            head = [v for _, v in seg_pairs[:size]]
            tail = [v for _, v in acc_pairs[-size:]]
            if head != tail:
                continue
            if size >= 2 and sum(len(x) for x in head) < 8:
                continue
            if size == 1 and len(head[0]) < 15:
                continue
            cut = seg_pairs[size - 1][0] + 1
            break
        acc.extend(lines[cut:])
    return "\n".join(acc)


def _fmt_wait(value):
    """退避秒数的显示格式：整数值不带小数点，与历史输出保持一致"""
    f = float(value)
    return int(f) if f.is_integer() else f


# ---------------- OXR 分块与页锚点 ----------------
def _plan_balanced(total: int, max_pages: int) -> List[tuple]:
    """把 1..total 均分为最少的块，使每块页数 ≤ max_pages

    例：63 页 / 上限 20 → 4 块，每块 16 页（而非 20/20/20/3，避免末块过小浪费固定开销）。
    结果确定：同一输入必得同一分块，便于页锚点复现。
    """
    if total <= 0:
        return []
    n_blocks = max(1, (total + max_pages - 1) // max_pages)
    size = (total + n_blocks - 1) // n_blocks
    out, start = [], 1
    while start <= total:
        end = min(start + size - 1, total)
        out.append((start, end))
        start = end + 1
    return out


def _norm_index_map(s: str):
    """去掉所有空白字符，并返回「归一化位置 → 原串索引」映射"""
    chars, idx = [], []
    for i, ch in enumerate(s):
        if not ch.isspace():
            chars.append(ch)
            idx.append(i)
    return "".join(chars), idx


def _page_texts(markdown: str, pages: List[dict]) -> List[tuple]:
    """把整份 markdown 切成逐页文本

    锚点选择：从该页非图片 block 中，优先取「在全篇只出现一次」的最长文本（前 30 字），
    其次取最长者；顺序定位避免页眉重复误切。
    切片校验：若该页切片显著短于其 blocks 总字数（<50%），改用 blocks 拼接兜底，
    宁可丢标题层级，也不丢正文。返回 [(0 基 page_num, 该页文本), ...]
    """
    if not pages:
        return []
    norm, idxmap = _norm_index_map(markdown or "")
    cands = []
    for pg in pages:
        cs = []
        for bi, b in enumerate(pg.get("blocks") or []):
            if b.get("type") == "Picture":
                continue
            t = re.sub(r"\s+", "", b.get("content") or "")
            if len(t) >= 10:
                cs.append((bi, t[:30]))
        cands.append(cs)

    hits, hit_block, pos, cnt_cache = [], [], 0, {}

    def _cnt(c):
        if c not in cnt_cache:
            cnt_cache[c] = norm.count(c)
        return cnt_cache[c]

    for cs in cands:
        best = None  # (norm_pos, unique, block_idx)
        for bi, c in sorted(cs, key=lambda x: len(x[1]), reverse=True):
            p = norm.find(c, pos)
            if p < 0:
                continue
            uniq = _cnt(c) == 1
            if best is None or (uniq and not best[1]):
                best = (p, uniq, bi)
            if uniq:
                break
        hits.append(best[0] if best else None)
        hit_block.append(best[2] if best else None)
        if best:
            pos = best[0] + 1

    # 归一化位置 → 原串索引
    raw_hits = [idxmap[h] if h is not None and h < len(idxmap) else None
                for h in hits]

    out = []
    for i, pg in enumerate(pages):
        blocks_all = pg.get("blocks") or []
        blocks = [b for b in blocks_all if b.get("type") != "Picture"]
        blocksum = sum(len(re.sub(r"\s+", "", b.get("content") or "")) for b in blocks)
        text = None
        start = raw_hits[i]
        if start is not None:
            nxt = next((h for h in raw_hits[i + 1:] if h is not None), len(markdown))
            if nxt > start:
                text = markdown[start:nxt]
        if not text or (blocksum >= 200
                        and len(re.sub(r"\s+", "", text)) < blocksum * 0.5):
            text = "\n\n".join((b.get("content") or "") for b in blocks)
        else:
            bi = hit_block[i]
            if bi:  # 锚点不是本页首块：把前导块补回来，避免丢标题/页眉
                prefix = "\n\n".join((b.get("content") or "")
                                     for b in blocks_all[:bi]
                                     if b.get("type") != "Picture")
                if prefix.strip():
                    text = prefix + "\n\n" + text
        out.append((int(pg.get("page_num", i)), text))
    return out


class RapidOCREngine:
    """RapidOCR本地OCR引擎"""
    
    def __init__(self):
        self.ocr = None
        self._init_engine()
    
    def _init_engine(self):
        """初始化RapidOCR引擎。

        本地引擎策略：不自动安装；未安装时直接抛出异常，
        由上层自动回退到云端 siliconflow 引擎。
        """
        try:
            from rapidocr_onnxruntime import RapidOCR
            self.ocr = RapidOCR()
        except ImportError:
            raise Exception(
                "RapidOCR 本地引擎未安装。"
                "如确需本地识别，请手动执行: pip install rapidocr_onnxruntime"
            )
    
    def recognize(self, image_path: str) -> str:
        """识别单张图片"""
        if self.ocr is None:
            raise Exception("RapidOCR引擎未初始化")
        
        result, _ = self.ocr(image_path)
        
        if not result:
            return ""
        
        # 提取文本
        texts = []
        for line in result:
            if len(line) >= 2:
                texts.append(line[1])
        
        return "\n".join(texts)


class OpenAICompatOCREngine:
    """OpenAI Chat Completions 兼容的云端 OCR 引擎（基类）

    硅基流动与讯飞星辰 MaaS 均提供 OpenAI 兼容接口，共用同一套请求/重试逻辑，
    差异仅在 base_url / api_key / model / 超时参数。
    """

    def __init__(self, api_key: str, model: str, base_url: str,
                 timeout: int, max_attempts: int):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
        self.timeout = timeout
        self.max_attempts = max_attempts
        # 请求调优统一取自配置层（默认值与改造前一致：0.1 / 4000 / 5 秒）
        self.temperature = float(CFG.get("request.temperature"))
        self.max_tokens = int(CFG.get("request.max_tokens"))
        self.backoff = float(CFG.get("request.backoff_seconds"))
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }

    @staticmethod
    def _extract_text(data: dict) -> str:
        """取模型输出：优先 content，为空时兼容 reasoning_content"""
        msg = ((data.get("choices") or [{}])[0].get("message")) or {}
        text = (msg.get("content") or "").strip()
        if not text:
            text = (msg.get("reasoning_content") or "").strip()
        return text
    
    def recognize(self, image_base64: str, page_num: int = 1,
                  seg_index: int = 0, seg_total: int = 0, mime: str = "image/png") -> str:
        """识别单张图片（长图分段时传入 seg_index/seg_total）"""
        if seg_total > 1:
            first_hint = ("\n" + CFG.prompt("first_hint").strip("\n") + "\n"
                          if seg_index == 1 else "\n")
            prompt = CFG.prompt("segment").format(
                page_num=page_num, seg_index=seg_index,
                seg_total=seg_total, first_hint=first_hint)
        else:
            prompt = CFG.prompt("single").format(page_num=page_num)
        
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": prompt
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{mime};base64,{image_base64}"
                            }
                        }
                    ]
                }
            ],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens
        }

        last_err = None
        for attempt in range(1, self.max_attempts + 1):
            try:
                response = requests.post(
                    self.base_url,
                    headers=self.headers,
                    json=payload,
                    timeout=self.timeout
                )
                response.raise_for_status()
                return self._extract_text(response.json())
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
                last_err = e
                if attempt < self.max_attempts:
                    wait = _fmt_wait(self.backoff * attempt)
                    print(f"  [云端OCR] 第 {attempt} 次请求超时/网络异常，{wait} 秒后重试（共 {self.max_attempts} 次）...")
                    time.sleep(float(wait))
            except Exception as e:
                last_err = e
                break
        return f"【OCR识别失败: {str(last_err)}】"


class SiliconFlowOCREngine(OpenAICompatOCREngine):
    """硅基流动 API OCR 引擎（默认引擎，模型 PaddleOCR-VL-1.5）"""

    def __init__(self, api_key: str = "", model: str = ""):
        conf = CFG.provider("siliconflow")
        key = api_key or conf.get("api_key", "")
        if not key:
            raise Exception(
                "未检测到 SILICON_FLOW_API_KEY（硅基流动 API 密钥）——本技能默认使用云端引擎，需先完成密钥配置。\n"
                "\n"
                "① 推荐方案：使用硅基流动平台的免费 OCR 模型 PaddleOCR-VL-1.5。"
                "请先前往官网注册账号并创建 API 密钥：https://cloud.siliconflow.cn/i/xheBSplQ\n"
                "\n"
                "② 配置方式（二选一）：\n"
                "   · 自行配置：复制技能目录下 assets/env.example（部分平台包内为 "
                "env.example.txt）为根目录 .env，填入 API 密钥即可正常使用；\n"
                "   · 托管配置：直接在会话中把 API 密钥发给助手，由助手代为写入 .env。\n"
                "\n"
                "③ 备选方案：本技能同时支持 RapidOCR 本地引擎（完全离线、免费，但对电脑配置要求较高）。"
                "本地引擎依赖未安装；如需启用，可在会话中发送指令由助手代为安装，或手动执行: pip install rapidocr_onnxruntime。\n"
                "\n"
                "配置完成后，重新发起识别即可。"
            )
        super().__init__(
            api_key=key,
            model=model or conf.get("model"),
            base_url=conf.get("base_url"),
            timeout=int(conf.get("timeout")),
            max_attempts=int(conf.get("max_attempts")),
        )


class XfyunMaaSOCREngine(OpenAICompatOCREngine):
    """讯飞星辰 MaaS OCR 引擎（PaddleOCR-VL-1.6，免费额度）

    平台默认并发 20、TPM 100 万，适合长图分段并发识别。
    """

    def __init__(self, api_key: str = "", model: str = ""):
        conf = CFG.provider("xfyun")
        key = api_key or conf.get("api_key", "")
        if not key:
            raise Exception(
                "未检测到 XFYUN_MAAS_API_KEY（讯飞星辰 MaaS 密钥）。\n"
                "\n"
                "配置方式：在技能根目录 .env 中设置 XFYUN_MAAS_API_KEY=你的密钥"
                "（模板见 assets/env.example，部分平台包内为 env.example.txt）；"
                "也可在会话中把密钥发给助手代配。\n"
                "\n"
                "如暂无密钥，可改用默认的硅基流动引擎（OCR_ENGINE=siliconflow）。"
            )
        super().__init__(
            api_key=key,
            model=model or conf.get("model"),
            base_url=conf.get("base_url"),
            timeout=int(conf.get("timeout")),
            max_attempts=int(conf.get("max_attempts")),
        )


class OxrOCREngine:
    """OXR（SoMark 开源文档解析模型）云端引擎

    Free API：https://free-oxr.somark.cn/api/v1
    - 免鉴权：`api_key` 字段必须存在但不校验，可填任意值（默认 dummy）
    - 限制：单文件 ≤10MB、单次 ≤20 页；请求排队处理，稳定性不作保证
    - 接口为「上传文件 → 返回 markdown/json」的解析式接口（非 OpenAI Chat 兼容），
      故单独实现；`recognize()` 与其它云端引擎保持同签名，便于长图分段复用
    """

    def __init__(self, api_key: str = "", base_url: str = ""):
        conf = CFG.provider("oxr")
        self.api_key = api_key or conf.get("api_key", "dummy")
        self.base_url = (base_url or conf.get("base_url", "")).rstrip("/")
        self.timeout = int(conf.get("timeout"))
        self.max_attempts = int(conf.get("max_attempts"))
        self.max_file_mb = float(conf.get("max_file_mb"))
        self.max_pages = int(conf.get("max_pages"))
        self.retry_backoff = float(conf.get("retry_backoff"))

    def _request(self, file_bytes: bytes, filename: str, want_json: bool = False) -> dict:
        """调用 /parse/sync；返回 {"markdown", "pages", "error"}

        want_json=True 时同时请求 json（含 pages[].page_num / blocks / merge_content_from_pre_page），
        用于逐页锚点与页级指标；响应体积约翻倍。
        """
        url = f"{self.base_url}/parse/sync"
        data = {
            "api_key": self.api_key,
            "output_formats": ["markdown", "json"] if want_json else ["markdown"],
            # image=none 避免 base64 图片撑大响应；表格用 markdown、公式用 latex
            "element_formats": json.dumps(
                {"image": "none", "formula": "latex", "table": "markdown"}),
            "feature_config": json.dumps({"keep_header_footer": False}),
        }
        files = {"file": (filename, file_bytes)}

        last_err = None
        for attempt in range(1, self.max_attempts + 1):
            try:
                response = requests.post(url, data=data, files=files, timeout=self.timeout)
                response.raise_for_status()
                payload = response.json()
                code = payload.get("code", -1)
                if code != 0:
                    return {"markdown": "", "pages": [],
                            "error": f"OXR code={code} {payload.get('message', '')}"}
                outs = (((payload.get("data") or {}).get("result") or {})
                        .get("outputs") or {})
                md = (outs.get("markdown") or "").strip()
                pages = []
                if want_json:
                    raw = outs.get("json")
                    if isinstance(raw, str):
                        try:
                            raw = json.loads(raw)
                        except Exception:
                            raw = None
                    if isinstance(raw, dict):
                        pages = raw.get("pages") or []
                return {"markdown": md, "pages": pages, "error": None}
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
                last_err = e
                if attempt < self.max_attempts:
                    wait = _fmt_wait(self.retry_backoff * attempt)
                    print(f"  [OXR] 第 {attempt} 次请求超时/网络异常，{wait} 秒后重试"
                          f"（共 {self.max_attempts} 次）...")
                    time.sleep(float(wait))
            except requests.exceptions.HTTPError as e:
                # Free API 为排队服务，突发并发/频率易返回 429，退避后重试
                status = getattr(getattr(e, "response", None), "status_code", 0)
                last_err = e
                if status in (429, 500, 502, 503, 504) and attempt < self.max_attempts:
                    wait = _fmt_wait(self.retry_backoff * attempt)
                    print(f"  [OXR] 第 {attempt} 次请求返回 {status}，{wait} 秒后重试"
                          f"（共 {self.max_attempts} 次）...")
                    time.sleep(float(wait))
                else:
                    break
            except Exception as e:
                last_err = e
                break
        return {"markdown": "", "pages": [], "error": str(last_err)}

    def _post_parse(self, file_bytes: bytes, filename: str) -> str:
        """兼容旧签名：只取 markdown；失败返回【OCR识别失败: ...】"""
        res = self._request(file_bytes, filename, want_json=False)
        if res["error"]:
            return f"【OCR识别失败: {res['error']}】"
        return res["markdown"]

    def parse_document_pages(self, path: str) -> dict:
        """整份解析并返回逐页文本

        返回 {"markdown", "pages": [(0 基页号, 文本)], "page_count", "error"}
        """
        size_mb = os.path.getsize(path) / 1024 / 1024
        if size_mb > self.max_file_mb:
            return {"markdown": "", "pages": [], "page_count": 0,
                    "error": f"文件 {size_mb:.1f}MB 超出 OXR 上限 {self.max_file_mb:.0f}MB"}
        with open(path, "rb") as f:
            content = f.read()
        res = self._request(content, os.path.basename(path), want_json=True)
        if res["error"]:
            return {"markdown": "", "pages": [], "page_count": 0,
                    "error": res["error"]}
        pages = _page_texts(res["markdown"], res["pages"])
        merge_first = bool(res["pages"] and res["pages"][0].get(
            "merge_content_from_pre_page"))
        return {"markdown": res["markdown"], "pages": pages,
                "page_count": len(pages) or 1, "merge_first": merge_first,
                "error": None}

    def recognize(self, image_base64: str, page_num: int = 1,
                  seg_index: int = 0, seg_total: int = 0, mime: str = "image/png") -> str:
        """与其它云端引擎同签名：base64 图片 → markdown/纯文本"""
        ext = ".jpg" if ("jpeg" in mime or "jpg" in mime) else ".png"
        suffix = f"_seg{seg_index}" if seg_total > 1 else ""
        name = f"page_{page_num}{suffix}{ext}"
        try:
            raw = base64.b64decode(image_base64)
        except Exception as e:
            return f"【OCR识别失败: 图片解码失败 {e}】"
        return self._post_parse(raw, name)

    def parse_document(self, path: str) -> str:
        """整份文档解析（PDF/图片），返回 markdown；超限抛异常由上层降级"""
        size_mb = os.path.getsize(path) / 1024 / 1024
        if size_mb > self.max_file_mb:
            raise Exception(
                f"文件 {size_mb:.1f}MB 超出 OXR Free API 上限 {self.max_file_mb:.0f}MB")
        with open(path, "rb") as f:
            content = f.read()
        return self._post_parse(content, os.path.basename(path))


class PDFOCRProcessor:
    """PDF OCR处理器 - 支持多种OCR引擎"""

    # 引擎别名：命令行参数 / 自然语言口令统一归一（来自 config_defaults，属对外口令契约）
    ENGINE_ALIASES = ENGINE_ALIASES

    def __init__(self, engine: Optional[str] = None):
        """
        初始化PDF OCR处理器

        Args:
            engine: OCR引擎类型，可选值（支持中英文别名）：
                - "siliconflow" / "硅基流动"：硅基流动 PaddleOCR-VL-1.5（默认，需 API 密钥）
                - "xfyun" / "讯飞星辰"：讯飞星辰 MaaS PaddleOCR-VL-1.6（需 MaaS 密钥，免费额度）
                - "oxr" / "文档解析"：OXR 开源文档解析模型（Free API 免鉴权，≤10MB/≤20 页）
                - "rapid" / "本地"：RapidOCR 本地引擎（需手动安装依赖）
                - None: 从配置层读取 engine.default（环境变量 OCR_ENGINE 优先），默认为 "siliconflow"
        """
        raw = (engine or CFG.get("engine.default", "siliconflow")).strip()
        key = raw.lower() if raw.isascii() else raw
        self.engine_type = self.ENGINE_ALIASES.get(key, key)
        self.rapid_engine: Optional[RapidOCREngine] = None
        # 云端引擎：OpenAI 兼容（siliconflow / xfyun）或 OXR 解析式引擎
        self.cloud_engine: Optional[Any] = None
        
        # 初始化选定的引擎
        self._init_engine()
    
    def _init_engine(self):
        """按 engine.fallback 回退链初始化；链耗尽则抛出最后一个异常

        默认链（与改造前硬编码行为等价）：rapid 初始化失败 → siliconflow。
        主引擎为云端且自身失败时，若链中没有后续项，异常原样抛出——不静默降级。
        """
        chain = CFG.engine_chain(self.engine_type)
        for idx, eng in enumerate(chain):
            try:
                if eng == "rapid":
                    self.rapid_engine = RapidOCREngine()
                elif eng == "siliconflow":
                    self.cloud_engine = SiliconFlowOCREngine()
                elif eng == "xfyun":
                    self.cloud_engine = XfyunMaaSOCREngine()
                elif eng == "oxr":
                    self.cloud_engine = OxrOCREngine()
                else:
                    raise ValueError(
                        f"不支持的OCR引擎类型: {eng}"
                        f"（可选：siliconflow / xfyun / oxr / rapid）")
                self.engine_type = eng
                return
            except Exception as e:
                nxt = chain[idx + 1] if idx + 1 < len(chain) else None
                if nxt is None:
                    raise
                if eng == "rapid":
                    print(f"RapidOCR初始化失败: {e}")
                    print("将回退到默认的硅基流动云端引擎..." if nxt == "siliconflow"
                          else f"将回退到 {nxt} 引擎...")
                else:
                    print(f"{eng} 引擎初始化失败: {e}")
                    print(f"将回退到 {nxt} 引擎...")
    
    def pdf_to_images(self, pdf_path: str, output_dir: Optional[str] = None) -> List[str]:
        """
        将PDF转换为图片列表
        
        Args:
            pdf_path: PDF文件路径
            output_dir: 图片输出目录，如果为None则返回base64编码列表
        
        Returns:
            如果output_dir为None，返回base64编码列表；否则返回图片文件路径列表
        """
        try:
            import fitz  # PyMuPDF
            from PIL import Image
            import io
            
            doc = fitz.open(pdf_path)
            images = []
            
            for page_num in range(len(doc)):
                page = doc[page_num]
                
                # 将PDF页面转换为图片
                zoom = 2  # 放大倍数
                mat = fitz.Matrix(zoom, zoom)
                pix = page.get_pixmap(matrix=mat)
                
                # 转换为PIL Image
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                
                if output_dir:
                    # 保存到文件
                    os.makedirs(output_dir, exist_ok=True)
                    img_path = os.path.join(output_dir, f"page_{page_num + 1}.png")
                    img.save(img_path, "PNG")
                    images.append(img_path)
                else:
                    # 转换为base64
                    buffered = io.BytesIO()
                    img.save(buffered, format="PNG")
                    img_base64 = base64.b64encode(buffered.getvalue()).decode()
                    images.append(img_base64)
            
            doc.close()
            return images
            
        except ImportError:
            print("PDF处理依赖未安装，正在尝试自动安装...")
            if install_dependency("pymupdf") and install_dependency("pillow"):
                try:
                    import fitz  # PyMuPDF
                    from PIL import Image
                    import io
                    
                    doc = fitz.open(pdf_path)
                    images = []
                    
                    for page_num in range(len(doc)):
                        page = doc[page_num]
                        
                        # 将PDF页面转换为图片
                        zoom = 2  # 放大倍数
                        mat = fitz.Matrix(zoom, zoom)
                        pix = page.get_pixmap(matrix=mat)
                        
                        # 转换为PIL Image
                        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                        
                        if output_dir:
                            # 保存到文件
                            os.makedirs(output_dir, exist_ok=True)
                            img_path = os.path.join(output_dir, f"page_{page_num + 1}.png")
                            img.save(img_path, "PNG")
                            images.append(img_path)
                        else:
                            # 转换为base64
                            buffered = io.BytesIO()
                            img.save(buffered, format="PNG")
                            img_base64 = base64.b64encode(buffered.getvalue()).decode()
                            images.append(img_base64)
                    
                    doc.close()
                    return images
                except ImportError:
                    raise Exception("PDF处理依赖安装失败，请手动安装: pip install pymupdf pillow")
            else:
                raise Exception("PDF处理依赖安装失败，请手动安装: pip install pymupdf pillow")
        except Exception as e:
            raise Exception(f"PDF转图片失败: {str(e)}")
    
    def _postprocess(self, text: str) -> str:
        """结果后处理

        - OXR 输出为 markdown：剥掉图片引用（`![](...)`，对纯文本结果属噪声）、
          压缩多余空行；**不做符号折叠清理**，否则会破坏表格分隔线。
        - 其他聊天式引擎：清理退化符号串（☎ ☐ 长串）。
        """
        if self.engine_type == "oxr":
            text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
            text = re.sub(r"!\[[^\]]*\]\[[^\]]*\]", "", text)
            text = re.sub(r"[ \t]+\n", "\n", text)
            text = re.sub(r"\n{3,}", "\n\n", text)
            return text.strip()
        return _clean_ocr_text(text)

    def ocr_pdf(self, pdf_path: str, save_images: bool = False) -> Dict[str, Any]:
        """
        OCR识别整个PDF
        
        Args:
            pdf_path: PDF文件路径
            save_images: 是否保存中间图片文件（RapidOCR模式下）
        
        Returns:
            包含text和page_count的字典
        """
        result = {
            "text": "",
            "page_count": 0,
            "engine": self.engine_type
        }
        
        try:
            if self.engine_type == "rapid":
                # 使用RapidOCR本地识别
                result = self._ocr_with_rapid(pdf_path, save_images)
            elif self.engine_type == "oxr":
                # OXR：整份文档解析（超限或失败时自动降级为逐页图片识别）
                result = self._ocr_with_oxr(pdf_path)
            else:
                # 其他云端引擎：逐页转图识别
                result = self._ocr_with_cloud(pdf_path)
            
        except Exception as e:
            raise Exception(f"OCR识别失败: {str(e)}")
        
        return result

    def _ocr_with_oxr(self, pdf_path: str) -> Dict[str, Any]:
        """OXR：自动分块 + 逐页锚点

        - 分块：均衡切分（块数 = ⌈N/split_pages⌉），单块超 max_file_mb 时按页二分；
        - 锚点：每块请求 markdown+json，用各页首块在 markdown 中顺序定位切分；
        - 重叠：默认 0；某块首页 merge_content_from_pre_page=true 时，回退一页重取并丢弃重叠页。
        """
        import tempfile
        import shutil
        import fitz

        doc = fitz.open(pdf_path)
        total = doc.page_count
        doc.close()
        if total <= 0:
            return {"text": "", "page_count": 0, "engine": "oxr"}

        max_pages = int(CFG.get("providers.oxr.split_pages", 20)) or 20
        max_mb = float(getattr(self.cloud_engine, "max_file_mb", 10))
        overlap_on_merge = bool(CFG.get("providers.oxr.merge_overlap", True))
        page_anchor = bool(CFG.get("output.page_anchor", True))
        extract_pairs = bool(CFG.get("output.extract_pairs", False))

        tmpdir = tempfile.mkdtemp(prefix="oxr_split_")
        collected: List[tuple] = []
        chunks_info: List[dict] = []
        try:
            ranges = []
            for (a, b) in _plan_balanced(total, max_pages):
                ranges.extend(self._oxr_bisect(pdf_path, a, b, max_mb, tmpdir))
            print(f"  [OXR] {total} 页 → {len(ranges)} 块："
                  + "、".join(f"{a}-{b}" for a, b, _ in ranges))

            for start, end, cpath in ranges:
                res = self.cloud_engine.parse_document_pages(cpath)
                if res["error"]:
                    print(f"  [OXR] 第 {start}-{end} 页解析失败：{res['error']}")
                    for g in range(start, end + 1):
                        collected.append({"page": g, "range": (start, end),
                                          "text": f"【OCR识别失败: {res['error']}】",
                                          "failed": True})
                    chunks_info.append({"range": f"{start}-{end}", "failed": True})
                    continue

                start_eff, overlapped = start, False
                if overlap_on_merge and start > 1 and res.get("merge_first"):
                    retry = self.cloud_engine.parse_document_pages(
                        self._make_chunk(pdf_path, start - 1, end, tmpdir))
                    if not retry["error"] and len(retry["pages"]) > 1:
                        print(f"  [OXR] 第 {start} 页跨页合并，回退 1 页重取（{start - 1}-{end}）")
                        res, start_eff, overlapped = retry, start - 1, True

                if not res["pages"]:
                    # 接口只回 markdown（无 json）时不能丢内容：整块降级，标注页范围
                    body = self._postprocess(res.get("markdown") or "")
                    collected.append({"page": None, "range": (start, end),
                                      "text": body, "failed": "【OCR识别失败" in body})
                    chunks_info.append({"range": f"{start}-{end}",
                                        "overlapped": overlapped, "anchored": False})
                    continue

                for num, text in res["pages"]:
                    g = start_eff + num  # num 为块内 0 基页号
                    if g < start:        # 丢弃为补跨页而重复的页
                        continue
                    body = self._postprocess(text)
                    if extract_pairs:
                        pairs = self._extract_pairs(body)
                        if pairs:
                            body += ("\n\n#### 字段抽取（自动）\n\n" + "\n".join(pairs))
                    collected.append({"page": g, "range": (start, end),
                                      "text": body,
                                      "failed": "【OCR识别失败" in body})
                chunks_info.append({"range": f"{start}-{end}",
                                    "overlapped": overlapped, "anchored": True})

            # 去重并按页号排序（整块降级的条目排在所属块起始页位置）
            def _order(item):
                return item["page"] if item["page"] is not None else item["range"][0]

            seen, ordered = set(), []
            for item in sorted(collected, key=_order):
                if item["page"] is not None:
                    if item["page"] in seen:
                        continue
                    seen.add(item["page"])
                ordered.append(item)

            def _head(item):
                if item["page"] is not None:
                    return f"## 第 {item['page']} 页"
                a, b = item["range"]
                return f"## 第 {a}–{b} 页（整块解析）"

            if page_anchor:
                text = "\n\n".join(f"{_head(it)}\n\n{it['text'].strip()}" for it in ordered)
            else:
                text = "\n\n".join(it["text"].strip() for it in ordered)

            failed = [(_head(it).replace("## ", "")) for it in ordered if it["failed"]]
            return {
                "text": text,
                "page_count": total,
                "engine": "oxr",
                "page_chars": [len(it["text"]) for it in ordered
                               if it["page"] is not None],
                "chunks": chunks_info,
                "failed_pages": failed,
            }
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def _extract_pairs(self, text: str) -> List[str]:
        """从 markdown 表格单元格里抽取「标签:值」对（只读，不改原表格）"""
        pairs = []
        for line in text.splitlines():
            s = line.strip()
            if not s.startswith("|"):
                continue
            for cell in s.strip("|").split("|"):
                m = re.match(
                    r"^([\u4e00-\u9fffA-Za-z（）()·]{2,10})\s*[:：]\s*(\S.{0,40})$",
                    cell.strip())
                if m:
                    pairs.append(f"- {m.group(1).strip()}：{m.group(2).strip()}")
        seen, out = set(), []
        for p in pairs:
            if p not in seen:
                seen.add(p)
                out.append(p)
        return out

    def _make_chunk(self, pdf_path: str, start: int, end: int, tmpdir: str) -> str:
        """切出 [start, end]（1 基，含端点）的临时 PDF"""
        import fitz
        doc = fitz.open(pdf_path)
        nd = fitz.open()
        nd.insert_pdf(doc, from_page=start - 1, to_page=end - 1)
        path = os.path.join(tmpdir, f"chunk_{start}_{end}.pdf")
        nd.save(path)
        nd.close()
        doc.close()
        return path

    def _oxr_bisect(self, pdf_path: str, start: int, end: int,
                    max_mb: float, tmpdir: str) -> List[tuple]:
        """单块超过字节上限时按页二分，直到每块 ≤ max_mb"""
        path = self._make_chunk(pdf_path, start, end, tmpdir)
        size_mb = os.path.getsize(path) / 1024 / 1024
        if size_mb <= max_mb or start == end:
            return [(start, end, path)]
        mid = (start + end) // 2
        return (self._oxr_bisect(pdf_path, start, mid, max_mb, tmpdir)
                + self._oxr_bisect(pdf_path, mid + 1, end, max_mb, tmpdir))

    
    def _ocr_with_rapid(self, pdf_path: str, save_images: bool = False) -> Dict[str, Any]:
        """使用RapidOCR识别PDF"""
        import tempfile
        import shutil
        
        # 创建临时目录存放图片
        if save_images:
            temp_dir = os.path.join(os.path.dirname(pdf_path), "pdf_images")
        else:
            temp_dir = tempfile.mkdtemp()
        
        try:
            # 转换PDF为图片
            image_paths = self.pdf_to_images(pdf_path, output_dir=temp_dir)
            
            text_parts = []
            for idx, img_path in enumerate(image_paths, 1):
                page_text = self.rapid_engine.recognize(img_path)
                text_parts.append(f"=== 第 {idx} 页 ===\n{page_text}")
            
            return {
                "text": "\n\n".join(text_parts),
                "page_count": len(image_paths),
                "engine": "rapid",
                "images_dir": temp_dir if save_images else None
            }
            
        finally:
            # 清理临时文件
            if not save_images and os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)
    
    def _ocr_with_cloud(self, pdf_path: str) -> Dict[str, Any]:
        """使用硅基流动API识别PDF"""
        images = self.pdf_to_images(pdf_path)
        
        text_parts = []
        for idx, img_base64 in enumerate(images, 1):
            print(f"  [云端OCR] 正在识别第 {idx}/{len(images)} 页 ...")
            page_text = _clean_ocr_text(self.cloud_engine.recognize(img_base64, idx))
            text_parts.append(f"=== 第 {idx} 页 ===\n{page_text}")
        
        return {
            "text": "\n\n".join(text_parts),
            "page_count": len(images),
            "engine": self.engine_type
        }
    
    def ocr_image_file(self, image_path: str) -> Dict[str, Any]:
        """OCR识别单个图片文件（长图自动切分，短图沿用单次整图识别）"""
        result = {
            "text": "",
            "page_count": 1,
            "engine": self.engine_type
        }
        
        try:
            if self.engine_type == "rapid":
                result["text"] = self.rapid_engine.recognize(image_path)
                return result
            
            # 图片处理依赖（缺失时尝试自动安装）
            try:
                from PIL import Image
            except ImportError:
                print("图片处理依赖未安装，正在尝试自动安装...")
                if install_dependency("pillow"):
                    from PIL import Image
                else:
                    raise Exception("图片处理依赖安装失败，请手动安装: pip install pillow")
            
            img = Image.open(image_path)
            img.load()  # 立即完成解码：PIL 惰性解码在多线程切分时存在竞争风险
            if img.mode != "RGB":
                img = img.convert("RGB")
            
            width, height = img.size
            pixels = width * height
            ratio_threshold = float(CFG.get("long_image.ratio"))
            max_pixels = int(CFG.get("long_image.max_pixels"))
            seg_h = int(CFG.get("long_image.seg_height"))
            overlap_ratio = float(CFG.get("long_image.overlap"))
            first_ratio = float(CFG.get("long_image.first_seg_ratio"))
            # 并发：OCR_SEG_CONCURRENCY 优先；否则按引擎取 long_image.concurrency.<engine>
            concurrency = CFG.concurrency(self.engine_type)
            
            is_long = (height / max(1, width) >= ratio_threshold) or (pixels > max_pixels)
            
            # 常规比例图片：单次整图识别（原行为，不变）
            if not is_long:
                b64, mime = _encode_image_base64(img)
                result["text"] = self._postprocess(
                    self.cloud_engine.recognize(b64, 1, mime=mime))
                return result
            
            # 长图：按高度切分为多段，逐段识别后拼接去重
            # 首段取 60% 段高，避免顶部状态栏/横幅拉高首段导致模型漏读正文
            boxes = _long_image_segments(width, height, seg_h, overlap_ratio,
                                         first_h=int(seg_h * first_ratio))
            total = len(boxes)
            overlap_px = int(seg_h * overlap_ratio)
            print(f"  [长图切分] {width}x{height}（1:{height / max(1, width):.2f}，"
                  f"{pixels / 1e6:.1f}M 像素）→ {total} 段，段高 {seg_h}px，"
                  f"重叠 {overlap_px}px，并发 {concurrency}")
            
            def _run_segment(idx: int) -> str:
                top, bottom = boxes[idx]
                try:
                    seg_img = img.crop((0, top, width, bottom))
                    b64, mime = _encode_image_base64(seg_img)
                    print(f"  [云端OCR] 第 {idx + 1}/{total} 段（y={top}-{bottom}）...")
                    return self._postprocess(self.cloud_engine.recognize(
                        b64, 1, seg_index=idx + 1, seg_total=total, mime=mime))
                except Exception as seg_err:
                    # 单段异常不拖垮整图：降级为该段标记失败，其余段照常返回
                    return (f"【OCR识别失败: 第 {idx + 1} 段 - "
                            f"{type(seg_err).__name__}: {seg_err or '无错误信息'}】")
            
            if concurrency > 1 and total > 1:
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(max_workers=min(concurrency, total)) as pool:
                    texts = list(pool.map(_run_segment, range(total)))
            else:
                texts = [_run_segment(i) for i in range(total)]
            
            failed = [i + 1 for i, t in enumerate(texts) if "【OCR识别失败" in t]
            result["text"] = _merge_segment_texts(texts)
            result["segment_count"] = total
            if failed:
                result["failed_segments"] = failed
                result["text"] += ("\n\n【注意：第 "
                                   + "、".join(str(i) for i in failed)
                                   + " 段识别失败，结果可能不完整】")
            
        except Exception as e:
            raise Exception(f"图片OCR识别失败: {str(e)}")
        
        return result


def process_pdf_ocr(pdf_path: str, engine: Optional[str] = None) -> Dict[str, Any]:
    """
    处理PDF OCR的主函数
    
    Args:
        pdf_path: PDF文件路径
        engine: OCR引擎类型，可选 "rapid" 或 "siliconflow"
    
    Returns:
        包含text、page_count和engine的字典
    """
    processor = PDFOCRProcessor(engine=engine)
    return processor.ocr_pdf(pdf_path)


if __name__ == "__main__":
    # 测试代码
    if len(sys.argv) > 1:
        pdf_path = sys.argv[1]
        engine = sys.argv[2] if len(sys.argv) > 2 else None
    else:
        print("使用方法: python pdf_ocr_processor.py <pdf或图片文件路径> [engine]")
        print("engine可选值: siliconflow (默认) | xfyun (讯飞星辰) | oxr (OXR文档解析) | rapid (本地)")
        sys.exit(1)
    
    if not os.path.exists(pdf_path):
        print(f"文件不存在: {pdf_path}")
        sys.exit(1)
    
    # 按扩展名分流：图片文件走单图识别，其余按 PDF 处理
    image_exts = {'.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tiff', '.webp'}
    is_image = os.path.splitext(pdf_path)[1].lower() in image_exts
    
    try:
        if is_image:
            processor = PDFOCRProcessor(engine=engine)
            result = processor.ocr_image_file(pdf_path)
        else:
            result = process_pdf_ocr(pdf_path, engine=engine)
        
        # 识别失败（如 API 401、超时等）时以非零退出码结束，避免误报成功
        if "【OCR识别失败" in result["text"]:
            print(f"OCR识别失败（引擎: {result['engine']}），错误详情：")
            print(result["text"])
            sys.exit(2)
        
        if is_image:
            print(f"识别完成，使用引擎: {result['engine']}")
        else:
            print(f"OCR识别完成，共 {result['page_count']} 页")
            print(f"使用引擎: {result['engine']}")
        print("\n识别结果:")
        print(result["text"])
    except Exception as e:
        print(f"处理失败: {e}")
        sys.exit(1)
