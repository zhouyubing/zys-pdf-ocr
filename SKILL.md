---
name: zys-pdf-ocr
description: 支持四种引擎（OXR 文档解析 / 硅基流动 / 讯飞星辰 / RapidOCR 本地）的 PDF OCR 识别技能，可从影印版 PDF 文件和图片文件中提取文字内容（默认 OXR，免鉴权、无需密钥即可开工）
description_zh: PDF OCR助手：支持四种引擎（OXR 文档解析 / 硅基流动 / 讯飞星辰 / RapidOCR 本地）的 PDF OCR 识别技能，可从影印版 PDF 文件和图片文件中提取文字内容；默认 OXR，免鉴权无需密钥即可开工。
description_en: 'PDF OCR Assistant: a multi-engine OCR skill with OXR document parsing as the default, plus SiliconFlow PaddleOCR-VL-1.5, iFlytek Spark MaaS PaddleOCR-VL-1.6 and an optional local RapidOCR engine; extracts text from scanned PDF files and images.'
slug: zys-pdf-ocr
display_name: PDF OCR助手
displayName: PDF OCR助手
display_name_en: PDF OCR Tool
summary: 多引擎OCR技能：从影印版PDF与图片中提取文字，默认 OXR 文档解析（免鉴权、无需密钥），可选硅基流动 PaddleOCR-VL-1.5、讯飞星辰 MaaS PaddleOCR-VL-1.6 与 RapidOCR 本地引擎。
version: 1.4.2
author: 周永三
author_email: izhouyongsan@agent.qq.com
author_url: https://zhouyongsan.cn
category: productivity
license: MIT
visibility: open            # 开源许可：公开仓库，MIT 分发
tags: [ocr, pdf, image, text-extraction, chinese, english, oxr, siliconflow, xfyun, document-parsing, rapidocr, local-ocr]
examples_zh:
  - 用 OXR 解析这份 PDF，保留标题和表格结构
  - 用硅基流动模型 OCR 处理这张图片
  - 用讯飞星辰模型 OCR 处理这张长图
examples_en:
  - Use the OXR document parser to extract this handout
  - Use the SiliconFlow model to OCR this image
  - Use the iFlytek Spark model to OCR this long screenshot
agent_created: true
---

# PDF OCR 助手（ZYS PDF OCR Tool）

PDF OCR技能用于从影印版PDF文件和图片文件中提取文字内容。支持四种OCR引擎（默认 OXR，无需配置即可开工）：

- **OXR**（云端引擎，**默认**）：SoMark 开源的 SOTA 文档解析模型（1.3B），Free API 免鉴权，**无需密钥与额外依赖、仅需联网即可开工**，输出 markdown/版面结构（≤10MB / ≤20 页，超限自动分块）
- **硅基流动 PaddleOCR-VL-1.5**（云端引擎，可选）：AI大模型高精度识别，需硅基流动 API 密钥（按 Token 计费）
- **讯飞星辰 MaaS PaddleOCR-VL-1.6**（云端引擎，可选）：0 元调用（平台限时免费，注意变动）、速度更快，需 MaaS 密钥
- **RapidOCR**（本地引擎，可选）：无需 API 密钥，完全离线，需手动安装依赖

> ⚠️ **隐私提示**：当选择 OXR / 硅基流动 PaddleOCR-VL-1.5 / 讯飞星辰 MaaS PaddleOCR-VL-1.6 三种云端 OCR 引擎时，文档/图像会上传第三方大模型；如需保护隐私/机密，建议脱敏/打码后再上传，或切换选择 RapidOCR 本地引擎。

**自然语言切换引擎**（直接这样说即可）：「用 OXR 解析」→ oxr（默认）；「用硅基流动模型 OCR 处理」→ siliconflow；「用讯飞星辰模型 OCR 处理」→ xfyun；「用本地引擎处理」→ rapid。

## 功能特性

- 支持影印版PDF文件的文字提取
- 支持多种图片格式的文字识别（JPG、PNG、BMP、GIF、TIFF、WEBP）
- **四引擎支持**（按默认与推荐顺序）：OXR（云端，默认，免鉴权、输出 markdown 结构）、硅基流动 PaddleOCR-VL-1.5（云端）、讯飞星辰 MaaS PaddleOCR-VL-1.6（云端）、RapidOCR（本地，可选）
- 支持中文和英文文字识别
- 保持文字的顺序和结构
- 自动将PDF页面转换为图片进行识别
- **长图自动切分**：超长截图按段识别并拼接去重，避免整图退化（见下方「长图识别」）
- **OXR 整份文档解析**：PDF 一次请求返回整份 markdown（含标题层级与表格）；超限自动均衡分块并逐页锚点
- 智能引擎回退：默认 OXR；主动选择本地 RapidOCR 但依赖缺失时，自动回退到默认 OXR 云端引擎

## 安装

### 依赖要求

```bash
pip install pymupdf pillow requests python-dotenv pyyaml
```

> `pyyaml` 用于读写用户级 `config.yaml`；缺少时 `profile.py` 会降级为仅使用环境变量/默认值并告警。
> 技能**不会**在运行时自动执行 `pip install`：依赖缺失时直接提示安装命令，由使用者自行安装。
> 平台包不携带根依赖清单文件，请直接使用上面的显式安装命令；从仓库克隆开发时可用仓库根依赖清单批量安装。

### 可选依赖（RapidOCR 本地引擎）

安装RapidOCR可获得本地离线识别能力（默认走云端，无需API密钥）：

```bash
pip install rapidocr_onnxruntime
```

## 版本与更新

技能内置 `scripts/check_update.py`：**只读、5 秒超时、失败静默、结果缓存 24 小时**，不改动任何技能文件。

- 手动检查：`python scripts/check_update.py`；加 `--json` 输出结构化结果（含 `source`）
- 按安装来源分别提示：平台安装 → 引导「去市场更新」；GitHub 安装 → 提示「说『更新这个技能』」；本机自建 → 不提示
- 版本源（按序）：GitHub Releases/tags（公开仓库）→ 构建/环境变量 `SKILL_UPDATE_ENDPOINT` 显式指定的清单端点（可选；未配置时不检查站点清单）
- 缓存目录：默认 `~/.zys-skills/.update-cache/`（宿主无关），可用 `SKILL_UPDATE_CACHE_DIR` 覆盖
- **只做发现与提示**：实际替换走 `zys-skill-installer` 的 `check` / `update`

## 配置：用户级 config.yaml（推荐）

> **推荐路径**：配置与技能目录分离、换机不丢、密钥不进包。日常配置只需这一处。

需要把配置与技能目录分离时（换机不丢、密钥不进包、按账号调参），写入 **L1 配置**：

```
~/.zys-skills/zys-pdf-ocr/config.yaml
```

> 数据目录**宿主无关**（位于 `~/.zys-skills/<技能名>/`，WorkBuddy / 豆包工作 / 千问办公 / DSH 等宿主均落到同一位置，不再写入 `~/.workbuddy/`）。
> 目录名固定为 `zys-pdf-ocr`（不随安装目录名变化）；可用 `ZYS_PDF_OCR_L1_DIR` 指到别处（便携部署 / 换机迁移 / 自动化测试）。
> **旧版兼容**：若新路径尚无配置而旧版 `~/.workbuddy/skill-data/zys-pdf-ocr/config.yaml` 存在，会只读兼容并告警；
> 执行 `python scripts/profile.py migrate` 可把旧配置复制到新路径（保留原文件，不覆盖已存在目标）。

统一用 `scripts/profile.py` 读写，**不要手改后不校验**：

```bash
python scripts/profile.py check            # 开工第一步：依赖 + 配置 + 双源冲突
python scripts/profile.py show             # 全量配置 + 每项生效来源（default/file/env）
python scripts/profile.py get providers.oxr.max_pages
python scripts/profile.py set long_image.seg_height 1800
python scripts/profile.py path config      # 输出 L1 配置文件路径
python scripts/profile.py migrate          # 旧版 ~/.workbuddy/skill-data 配置 → ~/.zys-skills/zys-pdf-ocr（保留原文件）
```

> `show --reveal` / `get --reveal` 会明文打印密钥——请勿在共享屏幕或会被记录到公共日志的环境中使用。

| 分组 | 键 | 默认 |
| --- | --- | --- |
| 路由 | `engine.default` / `engine.fallback.<engine>` | `oxr` / 仅 `rapid → oxr` |
| OXR | `providers.oxr.{api_key,base_url,timeout,max_attempts,max_file_mb,max_pages,retry_backoff,split_pages,merge_overlap}` | dummy / 10MB / 20 页 / 8s / 20 / true |
| 硅基流动 | `providers.siliconflow.{api_key,model,base_url,timeout,max_attempts}` | VL-1.5 / 300s / 3 |
| 讯飞星辰 | `providers.xfyun.{api_key,model,base_url,timeout,max_attempts}` | v16 / 300s / 3 |
| 输出 | `output.{page_anchor,extract_pairs}` | `true` / `false` |
| 请求 | `request.{temperature,max_tokens,backoff_seconds}` | 0.1 / 4000 / 5 |
| 长图 | `long_image.{ratio,max_pixels,seg_height,overlap,first_seg_ratio,concurrency.<engine>}` | 3.0 / 4e6 / 2000 / 0.10 / 0.6 |
| 提示词 | `prompts.{dir,single,segment,first_hint}` | 技能内 `templates/prompts/` |

**从现有 `.env` 迁移**（默认只打印，不落盘）：

```bash
python scripts/profile.py init --from-env           # dry-run：输出映射表 + 生成的 YAML
python scripts/profile.py init --from-env --write   # 确认后写入 L1（先备份旧文件）
```

⚠️ **迁移后必须移走技能根目录的 `.env`**：环境变量优先级高于 L1，`.env` 留着会让 `config.yaml` 的
同名键静默失效。`profile.py check` 会把这类双源冲突逐项列出。

**行为约定**：取值非法（如 `overlap=0.6`）→ 构造处理器（启动）即报错并给出行内提示，不静默回退；
`config.yaml` 无法解析 → 降级 L0 默认值并告警，不阻断开工。

**引擎回退按引擎声明**：`engine.fallback.<engine>` 默认为空，即**云端引擎/默认引擎初始化失败直接报错**，
不会偷偷换成别的引擎（避免"请求讯飞、实际跑硅基"导致结论失真）。唯一默认回退是
`rapid → oxr`（本地依赖缺失时）。如需跨引擎容错，显式配置：

```bash
python scripts/profile.py set engine.fallback.xfyun oxr   # 允许讯飞失败时改用 OXR
```

**自动分块与逐页锚点（OXR）**：超过 `providers.oxr.split_pages`（默认 20）页或单块超 `max_file_mb`
时自动分块——**块数 = ⌈总页数 / 上限⌉，每块页数均衡**（63 页 → 16/16/16/15 四块），单块仍超字节上限则按页二分。
每块请求 `markdown + json`，用各页首块在 markdown 中顺序定位切分，输出默认带 `## 第 N 页` 锚点
（`output.page_anchor: false` 可恢复整块 markdown）。若某块首页标记 `merge_content_from_pre_page`，
自动回退一页重取并丢弃重叠页（`providers.oxr.merge_overlap`）。

> **注意（1.3.1 起行为变化）**：OXR 通道的输出由「整块 markdown」改为「按页分节」。依赖旧格式的调用方
> 可设 `output.page_anchor: false` 恢复；`page_count`、`engine` 字段不变。

## 配置：环境变量 / .env（兼容层，可选）

> **兼容层**：为存量用户保留，优先级**高于** `config.yaml`（同名键以环境变量为准）。
> `assets/env.example` 是这一层的**兼容模板（可选）**——仅当需要以环境变量方式配置时，才复制为 `.env`。
> **新配置请优先用上一节的 `config.yaml`**，不要把这里当主路径。

1. 复制 `assets/env.example` 为技能根目录下的 `.env`（未配置密钥时调用将直接失败，并返回包含注册链接的配置指引）
   - 注：SkillHub 包内该模板文件名为 `assets/env.example.txt`（平台扩展名白名单限制，内容相同）
   - 请勿把含真实密钥的 `.env` 提交到仓库或随技能目录共享
2. 根据需要配置以下选项：

```env
# OCR引擎选择（默认 oxr，无需密钥即可开工）
# - "oxr": OXR 文档解析（默认，SoMark 开源模型 Free API，免鉴权）
# - "siliconflow": 硅基流动 PaddleOCR-VL-1.5（按 Token 计费，需要 API 密钥）
# - "xfyun": 讯飞星辰 MaaS PaddleOCR-VL-1.6（0 元调用/平台限时免费，注意变动，需要 MaaS 密钥）
# - "rapid": RapidOCR 本地引擎（免费，需本地部署）
OCR_ENGINE=oxr

# OXR（默认引擎，免鉴权，api_key 填任意值即可）
OXR_API_KEY=dummy
OXR_BASE_URL=https://free-oxr.somark.cn/api/v1
OXR_MAX_FILE_MB=10
OXR_MAX_PAGES=20

# 硅基流动（云端，按 Token 计费，需 API 密钥）
SILICON_FLOW_API_KEY=your_api_key_here
SILICON_FLOW_OCR_MODEL=PaddlePaddle/PaddleOCR-VL-1.5

# 讯飞星辰 MaaS（云端，0 元调用/平台限时免费，注意变动，需 API 密钥）
XFYUN_MAAS_API_KEY=your_xfyun_maas_key_here
XFYUN_OCR_MODEL=xoppaddleocrv16
XFYUN_MAAS_BASE_URL=https://maas-api.cn-huabei-1.xf-yun.com/v2/chat/completions

# 可选：云端请求调优（默认值如下，一般无需修改）
OXR_TIMEOUT=300
OXR_MAX_ATTEMPTS=3
SILICON_FLOW_TIMEOUT=300
SILICON_FLOW_MAX_ATTEMPTS=3
XFYUN_TIMEOUT=300
XFYUN_MAX_ATTEMPTS=3
```

## 快速开始

### 使用默认引擎（OXR，免鉴权，无需配置）

```python
from scripts.pdf_ocr_processor import PDFOCRProcessor

processor = PDFOCRProcessor()                 # 默认 oxr
result = processor.ocr_pdf('path/to/your/scanned.pdf')

print(f"识别完成，共 {result['page_count']} 页")
print(f"使用引擎: {result['engine']}")
print(f"是否成功: {result['ok']}  错误: {result['errors']}")
print(result['text'])
```

### 使用硅基流动 / 讯飞星辰（云端，需密钥）

```python
from scripts.pdf_ocr_processor import PDFOCRProcessor

# 先按「配置」一节写入 L1 或 .env；支持中文别名「硅基流动」「讯飞星辰」
processor = PDFOCRProcessor(engine="siliconflow")   # 或 engine="xfyun"
result = processor.ocr_pdf('path/to/your/scanned.pdf')
print(result['page_count'], result['engine'], result['ok'])
print(result['text'])
```

### 识别图片文件（含长图自动切分）

```python
from scripts.pdf_ocr_processor import PDFOCRProcessor

processor = PDFOCRProcessor()                 # 默认 oxr；可换 engine="siliconflow" / "xfyun" / "rapid"
result = processor.ocr_image_file('path/to/your/image.jpg')
print(result['text'])
```

### 命令行使用

```bash
# 默认引擎（OXR）
python scripts/pdf_ocr_processor.py your_document.pdf

# 显式指定引擎（也接受中文：文档解析 / 硅基流动 / 讯飞星辰 / 本地）
python scripts/pdf_ocr_processor.py your_document.pdf oxr
python scripts/pdf_ocr_processor.py your_document.pdf siliconflow
python scripts/pdf_ocr_processor.py your_document.pdf xfyun
python scripts/pdf_ocr_processor.py your_document.pdf rapid
```

## 支持的文件格式

- **PDF文件**: .pdf
- **图片文件**: .jpg, .jpeg, .png, .bmp, .gif, .tiff, .webp

## 输出格式

```python
{
    "text": "识别的完整文本内容",
    "page_count": 页数,            # 图片文件始终为 1
    "engine": "oxr" | "siliconflow" | "xfyun" | "rapid",  # 实际使用的引擎
    "ok": True,                    # False = 存在整篇/整图失败或部分页/段失败
    "errors": [],                  # 失败明细（无失败为空列表）
    # 长图另含：segment_count / failed_segments（失败段号，仅在有失败段时出现）
    # OXR 另含：page_chars / chunks / failed_pages
    # RapidOCR 且 save_images=True 时含：images_dir（PDF 同目录下 pdf_images/）
}
```

- 页标记差异：OXR 逐页锚点使用 `## 第 N 页`；云端兼容引擎与 RapidOCR 通道使用 `=== 第 N 页 ===`。
- 失败标记：引擎/接口失败的页或段仍会在 `text` 中保留 `【OCR识别失败: ...】` 字样（向后兼容）；
  新调用方请优先读取 `ok` / `errors`。

### 交付格式约定（OXR 通道）

**对外交付的 OXR 识别结果一律以「逐页锚点」形态为准**：每页以 `## 第 N 页` 开头，页序与 PDF 一致。
该形态即 `output.page_anchor: true`（默认值）的产物，便于按页引用、逐页校对与跨版本比对。

- 交付文件中**不要**把 `output.page_anchor` 改为 `false`；该开关仅用于兼容既有的整块 markdown 调用方；
- 交付件命名沿用 `<原文件名>-OXR-OCR.md`；若与旧版并存，新版加 `_v2` 后缀，并在文件头注明「逐页锚点版」；
- 同一文档如需多种形态，以逐页锚点版为正本，其余形态另存，不覆盖正本。

## 长图识别（自动切分）

超长截图（手机长截图等）直接整图送模型会因长宽比极端、像素过多而**整图退化**——实测 1220×8107 长图整图识别：输出 190 行重复幻觉、真实内容 0 命中。脚本已内置自动切分：

- **触发条件**：宽高比 ≥ `OCR_LONG_RATIO`（默认 3.0）**或**像素总量 > `OCR_MAX_PIXELS`（默认 4,000,000）；
- **切分方式**：首段取 60% 段高（顶部常为状态栏/横幅，首段过高会导致模型漏读正文），其余按 `OCR_SEG_HEIGHT`（默认 2000px）切分；段间重叠 `OCR_SEG_OVERLAP`（默认 10%）防跨段断行；
- **分段提示词**：注明段序，要求「只输出本段可见文字、不补全、不重复」；首段额外要求「标题与小节编号必须输出」；
- **拼接去重**：按行级精确匹配（去行首编号后）删除重叠行；不使用模糊匹配（模板句跨小节高度相似，会误删正文）；
- **退化清理**：折叠模型在状态栏/图标区产生的符号长串（如 ☎ ☐）；
- **单段降级**：某段失败仅标注该段并记入 `errors` / `failed_segments`，其余段照常返回；
- **常规图片与 PDF 路径行为不变**。

| 环境变量 | 默认 | 说明 |
| --- | --- | --- |
| `OCR_LONG_RATIO` | 3.0 | 宽高比触发阈值 |
| `OCR_MAX_PIXELS` | 4000000 | 像素总量触发阈值 |
| `OCR_SEG_HEIGHT` | 2000 | 分段高度（px） |
| `OCR_SEG_OVERLAP` | 0.10 | 段间重叠比例 |
| `OCR_SEG_CONCURRENCY` | OXR 1 / 硅基流动 2 / 讯飞星辰 4 | 并发段数（设 1 为最稳串行） |

> 长图参数也可在 `config.yaml` 的 `long_image.*` 中设置（`first_seg_ratio` 仅配置文件支持）；
> 环境变量优先。全部配置项见「配置」一节。

**实测基线**（同一张 1220×8107 长图，5 段）：

| 引擎 | 耗时 | 内容覆盖 | 符号垃圾 |
| --- | --- | --- | --- |
| OXR（串行） | 约 36 秒 | 9/9 模块 | 0 |
| 硅基流动（并发 2） | 约 4.5 分钟 | 9/9 模块 | 0 |
| 讯飞星辰（并发 4） | **约 15 秒** | 9/9 模块 | 0 |
| 整图方案（对照） | 111 秒 | **0**（全是重复幻觉） | ☎ ×998 |

**已知限制**：若某段包含大面积图形/横幅，模型仍可能漏读该段局部文字；可减小 `OCR_SEG_HEIGHT` 或用更小首段缓解。不同引擎对同一区域的排版还原略有差异（如标签栏合并），可按需换引擎比读。

## 使用场景

- 处理扫描版合同、协议等文档（敏感资料请先脱敏或改用本地引擎）
- 提取影印版书籍、报告中的文字
- 处理无法直接复制文字的PDF文件
- 批量处理扫描版PDF文档
- 识别截图、扫描件等图片中的文字
- 识别手机长截图（自动切分）

## 注意事项

0. **隐私提示（云端引擎）**：当选择 OXR / 硅基流动 PaddleOCR-VL-1.5 / 讯飞星辰 MaaS PaddleOCR-VL-1.6 三种云端 OCR 引擎时，文档/图像会上传第三方大模型；如需保护隐私/机密，建议脱敏/打码后再上传，或切换选择 RapidOCR 本地引擎。
1. **OXR 引擎（默认，云端，免鉴权）**：
   - 不需要密钥（`OXR_API_KEY` 填任意值）；**无需密钥与额外依赖，仅需联网即可开工**
   - Free API 由官方自费维护，注意变动，稳定性不作保证
   - 限制：单文件 ≤10MB、单次 ≤20 页；超出自动均衡分块（块数 = ⌈总页数 / 20⌉）
   - 输出为 **markdown**（标题带 `#`、表格为 markdown 表格），版面结构更完整
   - 服务端排队处理，**突发并发易返回 429**——长图分段默认串行（并发 1）
   - 自部署 OXR 可改 `OXR_BASE_URL` 指向 `http://<host>:8000/v1`，无大小/页数限制
2. **硅基流动 API 引擎（云端，需密钥）**：
   - 需要有效的 API 密钥（优先写入 L1：`python scripts/profile.py set providers.siliconflow.api_key <密钥>`）
   - 费用：按 Token 计费（新用户可通过作者邀请链接注册领 16 元平台代金券：https://cloud.siliconflow.cn/i/xheBSplQ ；通过作者邀请链接注册硅基流动账号，可获得 16 元平台代金券用于 Token 消耗）
   - 平台限额：RPM 1,000 / TPM 80,000
   - 单页请求默认 300 秒超时、失败（超时/断网）自动重试最多 3 次；大批量文档请预留时间
   - 模型默认 `PaddlePaddle/PaddleOCR-VL-1.5`
   - 未检测到密钥时不会发起请求，直接返回配置指引
3. **讯飞星辰 MaaS 引擎（云端，需密钥）**：
   - 需要 `XFYUN_MAAS_API_KEY`（优先写入 L1）
   - 模型 `xoppaddleocrv16`（PaddleOCR-VL-1.6），OpenAI 兼容接口
   - 费用：0 元调用（平台限时免费，注意变动）；平台默认并发 20、TPM 100 万，**长图分段识别明显更快**（实测 8107px 长图 5 段约 15 秒）
   - 未检测到密钥时不会发起请求，直接返回配置指引
4. **RapidOCR 引擎（本地，可选，需手动安装）**：
   - 完全免费、完全离线，无需网络连接
   - 需手动安装依赖后选用（`pip install rapidocr_onnxruntime`）
   - 首次使用会自动下载模型文件，识别速度取决于CPU性能，对电脑配置要求较高
5. 对于复杂的扫描版PDF或图片，识别准确率可能会有所不同
6. 建议使用高清晰度的扫描版PDF或图片以获得更好的识别效果
7. 多页 PDF 逐页串行请求，页数越多耗时越长（每页通常数十秒）
8. 长图按段请求：耗时与费用随段数增长（例：8107px 长图约 5 段；OXR 约 36 秒，硅基流动约 4.5 分钟，讯飞星辰约 15 秒）

## 触发使用不同引擎的提示词

### 📍 引擎口令速查

| 口令 | 引擎标识 | 说明 |
| --- | --- | --- |
| **「用 OXR 解析」** | `oxr` | 默认引擎，SoMark 开源文档解析，免鉴权，输出 markdown 结构 |
| **「用硅基流动模型 OCR 处理」** | `siliconflow` | PaddleOCR-VL-1.5，按 Token 计费（新用户可领16元代金券） |
| **「用讯飞星辰模型 OCR 处理」** | `xfyun` | PaddleOCR-VL-1.6，0 元调用（平台限时免费，注意变动）、速度快 |
| **「用本地引擎处理」** | `rapid` | RapidOCR 离线，需手动装依赖 |

也支持简称与中英文混写：`oxr` / `somark` / `文档解析`｜`siliconflow` / `sf` / `硅基流动`｜`xfyun` / `xf` / `讯飞星辰` / `讯飞`｜`rapid` / `local` / `本地`。

收到口令时：① 解析目标引擎 → ② 调用 `PDFOCRProcessor(engine=...)` → ③ 执行识别并返回结果。
更多示例对话、批量处理与进阶用法见 `README.md`。

## 故障排除

1. **未检测到 SILICON_FLOW_API_KEY（仅在显式选择硅基流动引擎时）**
   - 默认引擎 OXR 不需要任何密钥；若你选择了硅基流动且未配置密钥：按错误指引写入 L1（`profile.py set providers.siliconflow.api_key <密钥>`）或复制 `assets/env.example` 为 `.env` 填入；或改回默认 OXR（`OCR_ENGINE=oxr`）
   - 注册入口：https://cloud.siliconflow.cn/i/xheBSplQ （通过作者邀请链接注册硅基流动账号，可获得 16 元平台代金券用于 Token 消耗）
2. **硅基流动 API 401 错误**：密钥无效、过期或被删除——重新生成并更新 L1 配置 / `.env`
3. **未检测到 XFYUN_MAAS_API_KEY**：选择讯飞星辰时报错——写入 L1 或 `.env`（模板见 `assets/env.example`）；或改用默认 OXR 引擎
4. **讯飞星辰接口报错（401 / 403 / 429 / 500）**：401/403 检查密钥与模型开通状态；429 降低 `OCR_SEG_CONCURRENCY`（如 2）；500 稍后重试或切换引擎
5. **OXR 接口报错（429 / 1133 / 1137 / 文件超限）**
   - `429 Too Many Requests`：Free API 排队处理——已内置退避重试（8s/16s）；请将 `OCR_SEG_CONCURRENCY` 设为 1，或分批提交
   - `code=1133`：请求参数错误；`code=1137`：文档解析失败（文件损坏/格式不支持/内容无法解析）——换引擎重试
   - 文件超限：单文件 >10MB 或 >20 页 → PDF 自动分块/逐页识别；图片请先压缩或切分
   - 服务不稳定：Free API 由官方自费维护，注意变动；关键场景切换硅基流动/讯飞星辰，或自部署后改 `OXR_BASE_URL`
6. **云端请求超时（read timeout）**：脚本默认 300 秒超时并自动重试最多 3 次；仍失败可增大对应 `*_TIMEOUT`；确认网络可访问 `free-oxr.somark.cn` / `api.siliconflow.cn` / `maas-api.cn-huabei-1.xf-yun.com` 对应域名
7. **RapidOCR 初始化失败**：`ModuleNotFoundError: No module named 'rapidocr_onnxruntime'`——默认回退到 OXR；如确需本地识别：`pip install rapidocr_onnxruntime`
8. **PDF 转图片失败 / 缺少依赖**：`pip install pymupdf pillow requests python-dotenv pyyaml`（`pymupdf` / `pillow` / `pyyaml` 等缺失时都会给出安装提示，不再自动安装）
9. **识别结果为空**：确认是扫描版；换另一个引擎比读；确认原件清晰度
10. **改了 `config.yaml` 却没有生效**：环境变量（含 `.env`）优先级更高——`python scripts/profile.py check` 看「双源冲突」，或移走 `.env`
11. **启动即报「配置非法」**：`config.yaml` 或环境变量取值超出允许范围（如 `overlap=0.6`）——按错误文案改值；`python scripts/profile.py check` 一次列出全部问题

## 变更记录

- **1.4.2**（2026-12-21）：修复平台审核 / 上传阻断——`SKILL.md`、代码报错与 `profile.py check` 改为显式 `pip install pymupdf pillow requests python-dotenv pyyaml`，不再引用根依赖清单文件（平台包不含该文件）；
  平台包排除 `assets/examples/*`（二进制示例图被 SkillHub 拒收）；新增依赖清单一致性单测；仓库根依赖清单仍保留给开发 / `setup.py`
- **1.4.1**（2026-12-20）：数据目录改为**宿主无关**——L1 默认 `~/.zys-skills/zys-pdf-ocr/config.yaml`（原 `~/.workbuddy/skill-data/zys-pdf-ocr/`），
  更新缓存默认 `~/.zys-skills/.update-cache/`；新增旧版路径只读兼容与 `profile.py migrate` 迁移命令（不自动删除旧文件）
- **1.4.0**（2026-12-20）：默认引擎改为 **OXR**（免鉴权、无需配置即可开工），四引擎顺序统一为 OXR → 硅基流动 → 讯飞星辰 → RapidOCR；
  新增云端外发隐私提示；运行时不再自动 `pip install`；非法配置启动即阻断；返回结构新增 `ok` / `errors`；
  安装说明补 `pyyaml` 并给出依赖清单指引；密钥配置引导改走 L1 并移除「发给助手」文案；
  硅基流动邀请链接补利益披露；更新检查改中性默认端点；新增离线单测与示例样本；文档去重与版本口径修正
- **1.3.2**（2026-12-04）：内置版本更新自检（`scripts/check_update.py`，只读/静默/缓存 24h）；文档按「L1 配置优先、`.env` 仅兼容」重排，`env.example` 定位为兼容模板
- **1.3.1**（2026-12-03）：OXR 自动均衡分块、逐页锚点（`## 第 N 页`）、跨页合并按需补页、表格字段可选抽取；`profile.py check` 增解释器自检
- **1.3.0**（2026-12-02）：引入用户级配置层与 `profile.py` 统一入口；引擎回退改为按引擎声明；提示词外置
- **1.2.0**（2026-10-27）：新增 OXR 引擎（第三家云端）、长图自动切分与拼接去重
- **1.1.0**（2026-10-21）：新增讯飞星辰 MaaS 引擎
- **1.0.0**（2026-10-11）：首个版本（硅基流动 + RapidOCR 双引擎）

## 许可证

MIT License - 详见 [LICENSE](LICENSE)
