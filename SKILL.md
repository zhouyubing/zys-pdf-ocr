---
name: zys-pdf-ocr
description: 支持三种云端引擎（硅基流动/讯飞星辰/OXR）与本地引擎的PDF OCR识别技能，可从影印版PDF文件和图片文件中提取文字内容（云端优先定制版）
description_zh: PDF OCR助手：支持三种云端引擎（硅基流动/讯飞星辰/OXR）与本地引擎的PDF OCR识别技能，可从影印版PDF文件和图片文件中提取文字内容（云端优先定制版）。
description_en: 'PDF OCR Assistant: a multi-engine OCR skill (SiliconFlow / iFlytek Spark MaaS / OXR document parsing) with an optional local RapidOCR engine, extracting text from scanned PDF files and image files.'
slug: zys-pdf-ocr
display_name: PDF OCR助手
displayName: PDF OCR助手
display_name_en: PDF OCR Tool
summary: 多引擎OCR技能：从影印版PDF与图片中提取文字，默认硅基流动 PaddleOCR-VL-1.5，可选讯飞星辰 PaddleOCR-VL-1.6（免费额度、长图更快）、OXR 文档解析（免鉴权、输出 markdown 结构）与 RapidOCR 本地引擎。
version: 1.3.2
author: 周永三
author_email: izhouyongsan@agent.qq.com
author_url: https://zhouyongsan.cn
category: productivity
license: MIT
visibility: open            # 开源许可：公开仓库，MIT 分发
tags: [ocr, pdf, image, text-extraction, chinese, english, siliconflow, xfyun, oxr, document-parsing, rapidocr, local-ocr]
examples_zh:
  - 帮我把这个扫描版 PDF 识别成文字
  - 用硅基流动模型 OCR 处理这张图片
  - 用讯飞星辰模型 OCR 处理这张长图
examples_en:
  - Extract text from this scanned PDF
  - Use the SiliconFlow model to OCR this image
  - Use the OXR document parser to extract this handout
agent_created: true
---

# PDF OCR 助手（ZYS PDF OCR Tool）

PDF OCR技能用于从影印版PDF文件和图片文件中提取文字内容。该技能支持四种OCR引擎（云端优先，默认硅基流动）：
- **硅基流动 PaddleOCR-VL-1.5**（云端引擎，默认）：AI大模型高精度识别，需硅基流动 API 密钥
- **讯飞星辰 MaaS PaddleOCR-VL-1.6**（云端引擎，可选）：免费额度、速度更快，需 MaaS 密钥
- **OXR**（云端引擎，可选）：SoMark 开源的 SOTA 文档解析模型（1.3B），Free API 免鉴权，输出 markdown/版面结构
- **RapidOCR**（本地引擎，可选）：无需API密钥，完全离线，对电脑配置要求较高

**自然语言切换引擎**（直接这样说即可）：「用硅基流动模型 OCR 处理」→ siliconflow；「用讯飞星辰模型 OCR 处理」→ xfyun；「用 OXR 解析」→ oxr；「用本地引擎处理」→ rapid。

## 功能特性

- 支持影印版PDF文件的文字提取
- 支持多种图片格式的文字识别（JPG、PNG、BMP、GIF、TIFF、WEBP）
- **四引擎支持**：硅基流动（云端，默认）、讯飞星辰 MaaS（云端，免费额度）、OXR（云端，免鉴权、结构化 markdown）、RapidOCR（本地，可选）
- 支持中文和英文文字识别
- 保持文字的顺序和结构
- 自动将PDF页面转换为图片进行识别
- **长图自动切分**：超长截图按段识别并拼接去重，避免整图退化（见下方「长图识别」）
- **OXR 整份文档解析**：PDF 一次请求返回整份 markdown（含标题层级与表格）；超限自动降级逐页识别
- 智能引擎回退：默认硅基流动；主动选择本地 RapidOCR 但依赖缺失时，自动回退到硅基流动云端引擎

## 安装

### 依赖要求

```bash
pip install pymupdf pillow requests python-dotenv
```

### 可选依赖（RapidOCR 本地引擎）

安装RapidOCR可获得本地离线识别能力（默认走云端，无需API密钥）：

```bash
pip install rapidocr_onnxruntime
```

## 版本与更新

技能内置 `scripts/check_update.py`：**只读、5 秒超时、失败静默、结果缓存 24 小时**，不改动任何技能文件。

- 手动检查：`python scripts/check_update.py`；加 `--json` 输出结构化结果（含 `source`）
- 按安装来源分别提示：平台安装 → 引导「去市场更新」；GitHub 安装 → 提示「说『更新这个技能』」；本机自建 → 不提示
- 版本源（按序）：GitHub Releases/tags（公开仓库）→ 站点 `https://skills.zhouyongsan.cn/skills/zys-pdf-ocr/latest.json`；
  可用 `SKILL_UPDATE_ENDPOINT` 覆盖端点
- **只做发现与提示**：实际替换走 `zys-skill-installer` 的 `check` / `update`

## 配置：用户级 config.yaml（推荐）

> **推荐路径**：配置与技能目录分离、换机不丢、密钥不进包。日常配置只需这一处。

需要把配置与技能目录分离时（换机不丢、密钥不进包、按账号调参），写入 **L1 配置**：

```
~/.workbuddy/skill-data/zys-pdf-ocr/config.yaml
```

统一用 `scripts/profile.py` 读写，**不要手改后不校验**：

```bash
python scripts/profile.py check            # 开工第一步：依赖 + 配置 + 双源冲突
python scripts/profile.py show             # 全量配置 + 每项生效来源（default/file/env）
python scripts/profile.py get providers.oxr.max_pages
python scripts/profile.py set long_image.seg_height 1800
python scripts/profile.py path config      # 输出 L1 配置文件路径
```

| 分组 | 键 | 默认 |
| --- | --- | --- |
| 路由 | `engine.default` / `engine.fallback.<engine>` | `siliconflow` / 仅 `rapid → siliconflow` |
| 硅基流动 | `providers.siliconflow.{api_key,model,base_url,timeout,max_attempts}` | VL-1.5 / 300s / 3 |
| 讯飞星辰 | `providers.xfyun.{api_key,model,base_url,timeout,max_attempts}` | v16 / 300s / 3 |
| OXR | `providers.oxr.{api_key,base_url,timeout,max_attempts,max_file_mb,max_pages,retry_backoff,split_pages,merge_overlap}` | dummy / 10MB / 20 页 / 8s / 20 / true |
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

**行为约定**：取值非法（如 `overlap=0.6`）→ 启动即报错并给出行内提示，不静默回退；
`config.yaml` 无法解析 → 降级 L0 默认值并告警，不阻断开工。

**引擎回退按引擎声明**：`engine.fallback.<engine>` 默认为空，即**云端引擎初始化失败直接报错**，
不会偷偷换成别的引擎（避免"请求讯飞、实际跑硅基"导致结论失真）。唯一默认回退是
`rapid → siliconflow`（本地依赖缺失时）。如需跨引擎容错，显式配置：

```bash
python scripts/profile.py set engine.fallback.xfyun siliconflow   # 允许讯飞失败时改用硅基
```

**自动分块与逐页锚点（OXR）**：超过 `providers.oxr.split_pages`（默认 20）页或单块超 `max_file_mb`
时自动分块——**块数 = ⌈总页数 / 上限⌉，每块页数均衡**（63 页 → 16/16/15/16 四块），单块仍超字节上限则按页二分。
每块请求 `markdown + json`，用各页首块在 markdown 中顺序定位切分，输出默认带 `## 第 N 页` 锚点
（`output.page_anchor: false` 可恢复整块 markdown）。若某块首页标记 `merge_content_from_pre_page`，
自动回退一页重取并丢弃重叠页（`providers.oxr.merge_overlap`）。

> **注意（1.3.1 起行为变化）**：OXR 通道的输出由「整块 markdown」改为「按页分节」。依赖旧格式的调用方
> 可设 `output.page_anchor: false` 恢复；`page_count`、`engine` 字段不变。

高级：设置 `ZYS_PDF_OCR_L1_DIR` 可把 L1 目录指到别处（便携部署 / 换机迁移 / 自动化测试）。

## 配置：环境变量 / .env（兼容层，可选）

> **兼容层**：为存量用户保留，优先级**高于** `config.yaml`（同名键以环境变量为准）。
> `assets/env.example` 是这一层的**兼容模板（可选）**——仅当需要以环境变量方式配置时，才复制为 `.env`。
> **新配置请优先用上一节的 `config.yaml`**，不要把这里当主路径。

1. 复制 `assets/env.example` 为技能根目录下的 `.env`（未配置密钥时调用将直接失败，并返回包含注册链接的配置指引；也可在会话中直接把 API 密钥发给助手代配）
   - 注：SkillHub 包内该模板文件名为 `assets/env.example.txt`（平台扩展名白名单限制，内容相同）
2. 根据需要配置以下选项：

```env
# OCR引擎选择
# - "siliconflow": 硅基流动 PaddleOCR-VL-1.5（默认，需要API密钥）
# - "xfyun": 讯飞星辰 MaaS PaddleOCR-VL-1.6（需要 MaaS 密钥，免费额度）
# - "oxr": OXR 文档解析（SoMark 开源模型 Free API，免鉴权）
# - "rapid": RapidOCR 本地引擎（需手动安装依赖）
OCR_ENGINE=siliconflow

# 如果使用硅基流动API引擎，需要配置以下选项：
SILICON_FLOW_API_KEY=your_api_key_here
SILICON_FLOW_OCR_MODEL=PaddlePaddle/PaddleOCR-VL-1.5

# 如果使用讯飞星辰 MaaS 引擎，需要配置以下选项：
XFYUN_MAAS_API_KEY=your_xfyun_maas_key_here
XFYUN_OCR_MODEL=xoppaddleocrv16
XFYUN_MAAS_BASE_URL=https://maas-api.cn-huabei-1.xf-yun.com/v2/chat/completions

# 如果使用 OXR 引擎（免鉴权，api_key 填任意值）：
OXR_API_KEY=dummy
OXR_BASE_URL=https://free-oxr.somark.cn/api/v1
OXR_MAX_FILE_MB=10
OXR_MAX_PAGES=20

# 可选：云端请求调优（默认值如下，一般无需修改）
SILICON_FLOW_TIMEOUT=300
SILICON_FLOW_MAX_ATTEMPTS=3
XFYUN_TIMEOUT=300
XFYUN_MAX_ATTEMPTS=3
OXR_TIMEOUT=300
OXR_MAX_ATTEMPTS=3
```

## 快速开始

### 使用默认引擎（云端 siliconflow）

```python
# 导入OCR处理器
from scripts.pdf_ocr_processor import PDFOCRProcessor

# 创建处理器实例（默认使用云端 siliconflow 引擎）
processor = PDFOCRProcessor()

# 执行PDF OCR识别
result = processor.ocr_pdf('path/to/your/scanned.pdf')

# 获取识别结果
print(f"识别完成，共 {result['page_count']} 页")
print(f"使用引擎: {result['engine']}")
print(result['text'])
```

### 使用讯飞星辰 MaaS 引擎（PaddleOCR-VL-1.6）

```python
# 导入OCR处理器
from scripts.pdf_ocr_processor import PDFOCRProcessor

# 创建处理器实例，指定使用讯飞星辰 MaaS（支持中文别名「讯飞星辰」）
processor = PDFOCRProcessor(engine="xfyun")

# 执行PDF OCR识别
result = processor.ocr_pdf('path/to/your/scanned.pdf')

# 获取识别结果
print(f"识别完成，共 {result['page_count']} 页")
print(result['text'])
```

### 使用 OXR 引擎（文档解析，输出 markdown）

```python
# 导入OCR处理器
from scripts.pdf_ocr_processor import PDFOCRProcessor

# 指定 OXR（Free API 免鉴权；支持中文别名「文档解析」）
processor = PDFOCRProcessor(engine="oxr")

# 执行PDF OCR识别（PDF 走整份解析，超出 20 页/10MB 自动降级逐页）
result = processor.ocr_pdf('path/to/your/scanned.pdf')
print(f"识别完成，共 {result['page_count']} 页")
print(result['text'])   # markdown：标题带 #、表格为 markdown 表格

# 单图识别
result = processor.ocr_image_file('path/to/your/image.jpg')
```

### 识别图片文件

```python
# 导入OCR处理器
from scripts.pdf_ocr_processor import PDFOCRProcessor

# 创建处理器实例（默认 siliconflow；可换 engine="xfyun" 或 engine="rapid"）
processor = PDFOCRProcessor()  # 或 PDFOCRProcessor(engine="siliconflow")

# 执行图片OCR识别
result = processor.ocr_image_file('path/to/your/image.jpg')

# 获取识别结果
print(f"识别结果: {result['text']}")
```

### 命令行使用

```bash
# 使用默认引擎（云端 siliconflow）
python pdf_ocr_processor.py your_document.pdf

# 显式指定云端引擎
python pdf_ocr_processor.py your_document.pdf siliconflow

# 切换到讯飞星辰 MaaS（也可写中文「讯飞星辰」）
python pdf_ocr_processor.py your_document.pdf xfyun

# 切换到 OXR 文档解析（也可写中文「文档解析」）
python pdf_ocr_processor.py your_document.pdf oxr
```

## 进阶使用示例

### 批量处理多个PDF文件

```python
import os
from pdf_ocr_processor import PDFOCRProcessor

# 创建处理器实例
processor = PDFOCRProcessor()

# 批量处理目录中的所有PDF文件
pdf_dir = "path/to/pdf/files"
output_dir = "path/to/output"
os.makedirs(output_dir, exist_ok=True)

for pdf_file in os.listdir(pdf_dir):
    if pdf_file.endswith('.pdf'):
        pdf_path = os.path.join(pdf_dir, pdf_file)
        output_path = os.path.join(output_dir, f"{os.path.splitext(pdf_file)[0]}.txt")
        
        print(f"处理文件: {pdf_file}")
        try:
            result = processor.ocr_pdf(pdf_path)
            
            # 保存识别结果到文本文件
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(f"=== PDF OCR 识别结果 ===\n")
                f.write(f"文件名: {pdf_file}\n")
                f.write(f"页数: {result['page_count']}\n")
                f.write(f"使用引擎: {result['engine']}\n\n")
                f.write(result['text'])
            
            print(f"处理完成，结果已保存到: {output_path}")
        except Exception as e:
            print(f"处理失败: {e}")
```

### 混合使用两种引擎

```python
from pdf_ocr_processor import PDFOCRProcessor

def process_with_best_engine(pdf_path):
    """优先使用硅基流动云端引擎，识别效果不佳时回退到本地RapidOCR"""
    # 首先使用硅基流动云端引擎
    silicon_processor = PDFOCRProcessor(engine="siliconflow")
    silicon_result = silicon_processor.ocr_pdf(pdf_path)
    
    # 简单评估识别效果（例如：检查识别出的文本长度）
    text_length = len(silicon_result['text'])
    
    if text_length < 100:  # 如果识别出的文本太短，可能效果不佳
        print("硅基流动识别效果可能不佳，尝试使用RapidOCR本地引擎...")
        rapid_processor = PDFOCRProcessor(engine="rapid")
        rapid_result = rapid_processor.ocr_pdf(pdf_path)
        return rapid_result
    else:
        return silicon_result

# 使用示例
result = process_with_best_engine('path/to/your/document.pdf')
print(f"识别完成，使用引擎: {result['engine']}")
print(result['text'])
```

## 支持的文件格式

- **PDF文件**: .pdf
- **图片文件**: .jpg, .jpeg, .png, .bmp, .gif, .tiff, .webp

## 输出格式

```python
{
    "text": "识别的完整文本内容",
    "page_count": 页数,  # 图片文件始终为1
    "engine": "rapid" | "siliconflow" | "xfyun" | "oxr"  # 实际使用的OCR引擎
}
```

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
- **单段降级**：某段失败仅标注该段，其余段照常返回；
- **常规图片与 PDF 路径行为不变**。

| 环境变量 | 默认 | 说明 |
| --- | --- | --- |
| `OCR_LONG_RATIO` | 3.0 | 宽高比触发阈值 |
| `OCR_MAX_PIXELS` | 4000000 | 像素总量触发阈值 |
| `OCR_SEG_HEIGHT` | 2000 | 分段高度（px） |
| `OCR_SEG_OVERLAP` | 0.10 | 段间重叠比例 |
| `OCR_SEG_CONCURRENCY` | 讯飞星辰 4 / 硅基流动 2 / OXR 1 | 并发段数（设 1 为最稳串行） |

> 长图参数也可在 `config.yaml` 的 `long_image.*` 中设置（`first_seg_ratio` 仅配置文件支持）；
> 环境变量优先。全部配置项见「用户配置」一节。

**实测基线**（同一张 1220×8107 长图，5 段）：

| 引擎 | 耗时 | 内容覆盖 | 符号垃圾 |
| --- | --- | --- | --- |
| 硅基流动（并发 2） | 约 4.5 分钟 | 9/9 模块 | 0 |
| 讯飞星辰（并发 4） | **约 15 秒** | 9/9 模块 | 0 |
| OXR（串行） | 约 36 秒 | 9/9 模块 | 0 |
| 整图方案（对照） | 111 秒 | **0**（全是重复幻觉） | ☎ ×998 |

**已知限制**：若某段包含大面积图形/横幅，模型仍可能漏读该段局部文字；可减小 `OCR_SEG_HEIGHT` 或用更小首段缓解。不同引擎对同一区域的排版还原略有差异（如标签栏合并），可按需换引擎比读。

## 使用场景

- 处理扫描版合同、协议等文档
- 提取影印版书籍、报告中的文字
- 处理无法直接复制文字的PDF文件
- 批量处理扫描版PDF文档
- 识别截图、扫描件等图片中的文字
- 处理手写体或印刷体图片文字识别

## 注意事项

1. **硅基流动API引擎（默认）**：
   - 需要有效的API密钥（配置于 `.env`）
   - 会产生费用（按 token 计费，单页约数百 token）
   - 平台限额：RPM 1,000 / TPM 80,000
   - 识别速度取决于文件页数、图片大小和网络状况
   - 单页请求默认 300 秒超时、失败自动重试最多 3 次（超时/断网）；大批量文档请预留时间
   - 模型默认 `PaddlePaddle/PaddleOCR-VL-1.5`
   - 未检测到密钥时不会发起请求，直接返回配置指引

2. **讯飞星辰 MaaS 引擎（备选，免费额度）**：
   - 需要 `XFYUN_MAAS_API_KEY`（配置于 `.env`）
   - 模型 `xoppaddleocrv16`（PaddleOCR-VL-1.6），OpenAI 兼容接口
   - 平台默认并发 20、TPM 100 万，**长图分段识别明显更快**（实测 8107px 长图 5 段约 15 秒，硅基流动同图约 4.5 分钟）
   - 免费额度政策以平台为准；超限时接口可能返回错误
   - 未检测到密钥时不会发起请求，直接返回配置指引

3. **OXR 引擎（云端，免鉴权）**：
   - 不需要密钥（`OXR_API_KEY` 填任意值）；Free API 为团队自费维护，稳定性不作保证
   - 限制：单文件 ≤10MB、单次 ≤20 页；超出自动降级为逐页图片识别
   - 输出为 **markdown**（标题带 `#`、表格为 markdown 表格），版面结构更完整
   - 服务端排队处理，**突发并发易返回 429**——长图分段默认串行（并发 1）
   - 自部署 OXR 可改 `OXR_BASE_URL` 指向 `http://<host>:8000/v1`，无大小/页数限制

4. **RapidOCR引擎（可选，需手动安装）**：
   - 完全免费，无需网络连接
   - 需手动安装依赖后选用（`pip install rapidocr_onnxruntime`）
   - 首次使用会自动下载模型文件，识别速度取决于CPU性能
   - 对电脑配置要求较高

5. 对于复杂的扫描版PDF或图片，识别准确率可能会有所不同
6. 建议使用高清晰度的扫描版PDF或图片以获得更好的识别效果
7. 多页 PDF 逐页串行请求，页数越多耗时越长（每页通常数十秒）
8. 长图按段请求：耗时与费用随段数增长（例：8107px 长图约 5 段；硅基流动实测约 4.5 分钟，讯飞星辰约 15 秒，OXR 约 36 秒）

## 触发使用不同引擎的提示词

在与 AI IDE 中的助手交互时，您可以使用以下提示词来指定使用不同的 OCR 引擎。

### 📍 引擎口令速查（推荐用法）

| 口令 | 引擎标识 | 说明 |
| --- | --- | --- |
| **「用硅基流动模型 OCR 处理」** | `siliconflow` | 默认引擎，PaddleOCR-VL-1.5，按 token 计费 |
| **「用讯飞星辰模型 OCR 处理」** | `xfyun` | PaddleOCR-VL-1.6，免费额度、速度快 |
| **「用 OXR 解析」** | `oxr` | SoMark 开源文档解析，免鉴权，输出 markdown 结构 |
| **「用本地引擎处理」** | `rapid` | RapidOCR 离线，需手动装依赖 |

也支持简称与中英文混写：`siliconflow` / `sf` / `硅基流动`｜`xfyun` / `xf` / `讯飞星辰` / `讯飞`｜`oxr` / `somark` / `文档解析`｜`rapid` / `local` / `本地`。

### 📍 触发硅基流动 API（云端引擎，默认）的提示词
- "用硅基流动模型 OCR 处理"
- "使用硅基流动 API 处理这个 PDF"
- "用大模型 OCR 识别这个文件"
- "高精度识别这个文档"
- "处理复杂的扫描件"
- "用云端 OCR 引擎"
- "使用 AI 大模型识别"

### 📍 触发讯飞星辰 MaaS（云端引擎）的提示词
- "用讯飞星辰模型 OCR 处理"
- "用讯飞星辰 PaddleOCR-VL-1.6 识别这个文件"
- "用讯飞 MaaS 引擎处理这个长图"
- "换讯飞星辰引擎再识别一次"
- "xfyun 识别这个 PDF"

### 📍 触发 OXR（云端，文档解析）的提示词
- "用 OXR 解析这个文档"
- "用 OXR 模型 OCR 处理"
- "用 SoMark 的 OXR 引擎解析这份 PDF"
- "要 markdown 结构，用 OXR 解析"
- "oxr 解析这个扫描件"

### 📍 触发 RapidOCR（本地引擎）的提示词
- "使用本地 OCR 引擎处理这个 PDF"
- "用 RapidOCR 识别这个文件"
- "本地处理，不需要 API"
- "快速识别这个文档"
- "离线处理这个 PDF"
- "不使用硅基流动 API，用本地引擎"

### 📍 示例对话

**示例 1：使用云端引擎（默认）**
```
用户：这个 PDF 包含手写体，需要高精度识别，用硅基流动 API
助手：理解，我将使用硅基流动 API 大模型为您处理。请提供 PDF 文件路径；如尚未配置 API 密钥，我会先引导你完成配置。
```

**示例 2：使用讯飞星辰引擎（免费、速度快，适合长图）**
```
用户：用讯飞星辰模型 OCR 处理这张长图
助手：好的，改用讯飞星辰 MaaS 引擎（PaddleOCR-VL-1.6）。长图会自动切分为多段并并发识别，通常几十秒内完成。
```

**示例 3：使用本地引擎（依赖缺失时将自动回退云端）**
```
用户：帮我处理这个扫描版 PDF，用本地 OCR 引擎快速识别
助手：本地引擎依赖未安装，直接选择会失败并自动回退云端。请问是否改用云端识别（默认），或先安装本地依赖（pip install rapidocr_onnxruntime）？
```

**示例 4：使用 OXR 文档解析（输出 markdown 结构）**
```
用户：用 OXR 解析这份 PDF，我要保留标题和表格结构
助手：好的，改用 OXR（SoMark 开源文档解析）。整份 PDF 一次请求返回 markdown，标题层级与表格会保留；超过 20 页或 10MB 时自动降级为逐页识别。
```

**示例 5：自动选择**
```
用户：帮我识别这个 PDF，选择最合适的引擎
助手：我将默认使用云端 siliconflow 引擎（PaddleOCR-VL）为您处理。如涉及大文件或需要离线处理，请告知，我可改用本地引擎（需另行安装）。
```

### 🔧 技术实现

当 AI 助手接收到这些提示词时，会：

1. 解析用户意图，确定要使用的引擎；
2. 调用 `PDFOCRProcessor(engine="siliconflow" | "xfyun" | "rapid")`（也接受中文别名「硅基流动」「讯飞星辰」「本地」）；
3. 执行 OCR 识别并返回结果。

### 🎯 最佳实践

- **明确指定引擎**：如果您对引擎有特定要求，最好在提示词中明确说明；
- **长图优先讯飞星辰**：免费额度 + 默认并发 20，实测 8107px 长图约 15 秒（硅基流动约 4.5 分钟）；
- **提供上下文**：说明文档类型（如手写体、复杂格式等）有助于助手选择合适的引擎；
- **测试不同引擎**：对于重要文档，可以尝试两种云端引擎并比较结果。

通过使用这些提示词，您可以在与 AI IDE 交互时灵活控制 OCR 引擎的选择，获得最佳的识别效果

## 故障排除

### 常见问题及解决方案

1. **未检测到 SILICON_FLOW_API_KEY**
   - 问题：调用即失败，错误信息包含「未检测到 SILICON_FLOW_API_KEY」及完整配置指引
   - 说明：云端引擎为默认引擎，首次使用前需先配置硅基流动 API 密钥（脚本会做前置校验，未配置时不会发起请求）
   - 解决方案：按错误信息指引操作——前往官网注册并创建密钥（https://cloud.siliconflow.cn/i/xheBSplQ），复制 `assets/env.example` 为技能根目录下的 `.env` 并填入密钥；或在会话中直接把密钥发给助手代配

2. **硅基流动API 401错误**
   - 问题：`Unauthorized: 401 Client Error`
   - 说明：已配置密钥仍返回 401，通常是密钥无效、已过期或被删除
   - 解决方案：登录硅基流动后台重新生成 API 密钥，并更新 `.env` 中的 `SILICON_FLOW_API_KEY`

3. **未检测到 XFYUN_MAAS_API_KEY**
   - 问题：选择讯飞星辰引擎时报「未检测到 XFYUN_MAAS_API_KEY」
   - 解决方案：在 `.env` 中配置 `XFYUN_MAAS_API_KEY`（模板见 `assets/env.example`）；或改用默认硅基流动引擎

4. **讯飞星辰接口报错（401 / 403 / 429 / 500）**
   - 401/403：密钥无效或无权限——检查 `XFYUN_MAAS_API_KEY` 是否正确、账号是否已开通该模型
   - 429：超出平台限流（默认并发 20、TPM 100 万）——降低 `OCR_SEG_CONCURRENCY`（如设为 2）后重试
   - 500：平台瞬时故障，稍后重试；如持续出现可切换硅基流动引擎

5. **OXR 接口报错（429 / 1133 / 1137 / 文件超限）**
   - `429 Too Many Requests`：Free API 排队处理，并发或频率过高——已内置退避重试（8s/16s）；请将 `OCR_SEG_CONCURRENCY` 设为 1，或分批提交
   - `code=1133`：请求参数错误，确认 `element_formats` / `feature_config` 为 JSON 字符串、`output_formats` 不含 `zip`
   - `code=1137`：文档解析失败（文件损坏/格式不支持/内容无法解析）——换引擎重试
   - 文件超限：单文件 >10MB 或 >20 页 → PDF 自动降级逐页识别；图片请先压缩或切分
   - 服务不稳定：Free API 不保证可用性，关键场景切换硅基流动/讯飞星辰，或自部署 OXR 后改 `OXR_BASE_URL`

6. **云端请求超时（read timeout）**
   - 问题：`Read timed out`，或结果中出现【OCR识别失败: ...read timeout...】
   - 说明：云端大模型冷启动、服务排队或网络波动时可能发生；脚本默认 300 秒超时并自动重试最多 3 次。仍失败时可增大 `SILICON_FLOW_TIMEOUT` / `XFYUN_TIMEOUT` / `OXR_TIMEOUT` 或稍后重试
   - 排查：先确认网络可访问 `api.siliconflow.cn` / `maas-api.cn-huabei-1.xf-yun.com` / `free-oxr.somark.cn`；超大/超密 PDF 可考虑拆分页处理

7. **RapidOCR初始化失败**
   - 问题：`ModuleNotFoundError: No module named 'rapidocr_onnxruntime'`
   - 说明：默认使用云端引擎，出现该提示会自动回退云端（siliconflow）。如确实需要本地识别，手动安装：`pip install rapidocr_onnxruntime`

8. **PDF转图片失败**
   - 问题：`ImportError: No module named 'fitz'`
   - 解决方案：安装PyMuPDF依赖：`pip install pymupdf`

9. **识别结果为空**
   - 问题：识别结果文本长度为0
   - 解决方案：
     - 检查PDF是否为扫描版（非文本PDF）
     - 尝试切换另一个云端引擎（讯飞星辰 / OXR / 硅基流动）
     - 确保PDF或图片清晰可读

10. **改了 `config.yaml` 却没有生效**
   - 原因：环境变量（含技能根目录 `.env`）优先级高于 L1 配置，同名键会被覆盖
   - 排查：`python scripts/profile.py check` 看「双源冲突」；`python scripts/profile.py show` 看每项的「来源」列（default / file / env）
   - 解决：移走不再需要的 `.env`，或删掉 `.env` 中对应行

11. **启动即报「配置非法」**
   - 原因：`config.yaml` 或环境变量取值超出允许范围（如 `overlap=0.6`、`seg_height=100`）
   - 解决：按错误文案改值；`python scripts/profile.py check` 一次列出全部问题

## 变更记录

- **1.3.2**（2026-12-04）：内置版本更新自检（`scripts/check_update.py`，只读/静默/缓存 24h）+ 站点版本清单；
  文档按「L1 配置优先、`.env` 仅兼容」重排，`env.example` 定位为兼容模板
- **1.3.1**（2026-12-03）：OXR 自动均衡分块、逐页锚点（`## 第 N 页`）、跨页合并按需补页、表格字段可选抽取；
  `profile.py check` 增解释器自检
- **1.3.0**（2026-12-02）：引入用户级配置层与 `profile.py` 统一入口；引擎回退改为按引擎声明；提示词外置
- **1.2.0**（2026-11-xx）：新增讯飞星辰 MaaS 与 OXR 引擎、长图自动切分与拼接去重

## 许可证

MIT License - 详见 [LICENSE.txt](LICENSE.txt)
