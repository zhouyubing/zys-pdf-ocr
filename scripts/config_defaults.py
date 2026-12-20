#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""L0 内置默认值（随包分发，只读）

纪律：
1. 新增/调整默认值时同步更新本文件注释与 profile.py 的校验表；
2. 这里只放默认值，不放读取逻辑；读取一律经 profile.py；
3. 引擎顺序固定为：OXR（默认）→ 硅基流动 → 讯飞星辰 → RapidOCR。
"""

DEFAULTS = {
    # ---------- 引擎路由 ----------
    "engine": {
        # 默认引擎：OXR（免鉴权、无需密钥/额外依赖，仅需联网即可开工）
        "default": "oxr",
        # 按引擎声明回退目标：仅当**该引擎**初始化失败时才会用到。
        # 默认只保留 rapid（本地依赖缺失）→ oxr（默认引擎，无需配置即可接管）。
        # 云端引擎默认不回退——密钥/端点配错必须立刻报错，
        # 否则会出现「请求 xfyun、实际跑 siliconflow」而验收结论失真的问题。
        "fallback": {
            "oxr": [],
            "siliconflow": [],
            "xfyun": [],
            "rapid": ["oxr"],
        },
    },

    # ---------- 服务商 ----------
    "providers": {
        # OXR（默认引擎）：免鉴权（api_key 占位 dummy 即可），Free API 由官方自费维护，注意变动
        "oxr": {
            "api_key": "dummy",
            "base_url": "https://free-oxr.somark.cn/api/v1",
            "timeout": 300,
            "max_attempts": 3,
            "max_file_mb": 10,
            "max_pages": 20,
            # Free API 排队服务，429/5xx 退避基数（改造前硬编码 8）
            "retry_backoff": 8,
            # 自动分块：单块页数上限（默认等于 API 上限）；
            # 实际块大小由「均衡」决定（块数 = ⌈N/split_pages⌉），不必人工选 18/19/20
            "split_pages": 20,
            # 跨页合并页按需补：某块首页 merge_content_from_pre_page=true 时回退 1 页重取
            "merge_overlap": True,
        },
        "siliconflow": {
            "api_key": "",
            "model": "PaddlePaddle/PaddleOCR-VL-1.5",
            # 改造前硬编码在 SiliconFlowOCREngine.__init__ 内，v1.3.0 首次暴露
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "timeout": 300,
            "max_attempts": 3,
        },
        "xfyun": {
            "api_key": "",
            "model": "xoppaddleocrv16",
            "base_url": "https://maas-api.cn-huabei-1.xf-yun.com/v2/chat/completions",
            "timeout": 300,
            "max_attempts": 3,
        },
    },

    # ---------- 请求调优 ----------
    "request": {
        "temperature": 0.1,
        "max_tokens": 4000,
        # 超时/网络异常退避基数：wait = base * attempt（改造前硬编码 5）
        "backoff_seconds": 5,
    },

    # ---------- 长图切分 ----------
    "long_image": {
        "ratio": 3.0,
        "max_pixels": 4000000,
        "seg_height": 2000,
        "overlap": 0.10,
        # 首段高度占段高的比例（改造前硬编码 0.6）
        "first_seg_ratio": 0.6,
        # 按引擎的默认并发段数
        "concurrency": {
            "oxr": 1,
            "siliconflow": 2,
            "xfyun": 4,
            "rapid": 1,
        },
    },

    # ---------- 输出 ----------
    "output": {
        # OXR 逐页锚点：true 时每页前加「## 第 N 页」；false 恢复整块 markdown（旧行为）
        "page_anchor": True,
        # 从表格单元格抽取「标签:值」为附加字段列表（不改动原表格）
        "extract_pairs": False,
    },

    # ---------- 提示词 ----------
    "prompts": {        # 空 = 用 <技能目录>/templates/prompts；可指向 L1 自定义目录
        "dir": "",
        "single": "page.txt",
        "segment": "segment.txt",
        "first_hint": "segment_first.txt",
    },
}

# 引擎别名 → 规范 id（与 PDFOCRProcessor.ENGINE_ALIASES 保持一致，属对外口令契约，不做配置化）
ENGINE_ALIASES = {
    "oxr": "oxr", "somark": "oxr", "文档解析": "oxr", "oxr解析": "oxr",
    "siliconflow": "siliconflow", "sf": "siliconflow", "硅基流动": "siliconflow",
    "xfyun": "xfyun", "xf": "xfyun", "xingchen": "xfyun",
    "讯飞星辰": "xfyun", "讯飞": "xfyun",
    "rapid": "rapid", "local": "rapid", "本地": "rapid",
}

# 环境变量 → 点分键（兼容层：存量 .env 一字不改仍然生效，且优先级高于 L1）
ENV_MAP = {
    "OCR_ENGINE": "engine.default",
    "OXR_API_KEY": "providers.oxr.api_key",
    "OXR_BASE_URL": "providers.oxr.base_url",
    "OXR_MAX_FILE_MB": "providers.oxr.max_file_mb",
    "OXR_MAX_PAGES": "providers.oxr.max_pages",
    "OXR_TIMEOUT": "providers.oxr.timeout",
    "OXR_MAX_ATTEMPTS": "providers.oxr.max_attempts",
    "SILICON_FLOW_API_KEY": "providers.siliconflow.api_key",
    "SILICON_FLOW_OCR_MODEL": "providers.siliconflow.model",
    "SILICON_FLOW_TIMEOUT": "providers.siliconflow.timeout",
    "SILICON_FLOW_MAX_ATTEMPTS": "providers.siliconflow.max_attempts",
    "XFYUN_MAAS_API_KEY": "providers.xfyun.api_key",
    "XFYUN_OCR_MODEL": "providers.xfyun.model",
    "XFYUN_MAAS_BASE_URL": "providers.xfyun.base_url",
    "XFYUN_TIMEOUT": "providers.xfyun.timeout",
    "XFYUN_MAX_ATTEMPTS": "providers.xfyun.max_attempts",
    "OCR_LONG_RATIO": "long_image.ratio",
    "OCR_MAX_PIXELS": "long_image.max_pixels",
    "OCR_SEG_HEIGHT": "long_image.seg_height",
    "OCR_SEG_OVERLAP": "long_image.overlap",
    # OCR_SEG_CONCURRENCY 特殊：作用于「当前引擎」，由 profile.concurrency() 单独处理
    "OCR_SEG_CONCURRENCY": "long_image.concurrency.__current__",
}

# 敏感键（show 默认打码；init --from-env 写入 L1 时也不打印明文）
SECRET_KEYS = {
    "providers.oxr.api_key",
    "providers.siliconflow.api_key",
    "providers.xfyun.api_key",
}
