# PDF OCR 助手（ZYS PDF OCR Tool）

> **版本说明（开源版）**：本仓库为**开源版**，采用 MIT 许可，可自由使用、修改与再分发。WorkBuddy 技能市场可能提供能力范围与支持方式不同的**付费版**；两者不承诺同步发布，本仓库内容不构成对付费版功能的承诺。
>
> 当前同步至 **v1.3.1**：四引擎（硅基流动 / 讯飞星辰 MaaS / OXR / RapidOCR）＋ 长图自动切分 ＋ 用户级配置（`config.yaml`）＋ OXR 自动分块与逐页锚点。

一个支持多种 OCR 引擎的 PDF / 图片文字提取技能，可从影印版 PDF 与 JPG、PNG 等图片中提取中英文文字（云端优先，默认硅基流动）。

## 作者

周永三 · <izhouyongsan@agent.qq.com> · https://zhouyongsan.cn

## 功能特性

- ✅ 支持影印版 PDF 文件的文字提取
- ✅ 支持多种图片格式的文字识别（JPG、PNG、BMP、GIF、TIFF、WEBP）
- ✅ **四引擎支持**：
  - **硅基流动 PaddleOCR-VL-1.5**（云端，默认）：AI 大模型高精度识别，需 API 密钥
  - **讯飞星辰 MaaS PaddleOCR-VL-1.6**（云端，可选）：免费额度、默认并发 20，长图识别明显更快，需 MaaS 密钥
  - **OXR**（云端，可选）：SoMark 开源文档解析模型（1.3B），Free API 免鉴权，输出 markdown 版面结构
  - **RapidOCR**（本地，可选）：无需密钥、完全离线，需手动安装依赖
- ✅ 支持中文和英文文字识别
- ✅ 保持文字的顺序和结构
- ✅ 自动将 PDF 页面转换为图片进行识别
- ✅ **长图自动切分**：超长截图按段识别、并发请求、拼接去重，避免整图退化
- ✅ **OXR 整份文档解析**：PDF 一次请求返回整份 markdown（含标题层级与表格），超限自动降级逐页
- ✅ 智能引擎回退：默认硅基流动；主动选择本地 RapidOCR 但依赖缺失时，自动回退云端

## 安装

### 依赖要求

```bash
pip install pymupdf pillow requests python-dotenv
```

### 可选依赖（RapidOCR 本地引擎）

安装 RapidOCR 可获得本地离线识别能力（默认走云端，无需安装）：

```bash
pip install rapidocr_onnxruntime
```

## 配置

> **配置分三层，优先级从高到低：环境变量（含 `.env`）→ `config.yaml` → 内置默认值。**
> 所有读取经 `scripts/profile.py` 单一入口；不创建 `config.yaml` 也能正常使用，存量 `.env` 用法完全不变。

### 用户配置 config.yaml（推荐）

需要把配置与技能目录分离时（换机不丢、密钥不进包、按账号调参），写入：

```
~/.workbuddy/skill-data/zys-pdf-ocr/config.yaml
```

统一用 `scripts/profile.py` 读写：

```bash
python scripts/profile.py check            # 开工第一步：依赖 + 配置 + 双源冲突
python scripts/profile.py show             # 全量配置 + 每项生效来源（default/file/env）
python scripts/profile.py set long_image.seg_height 1800
python scripts/profile.py init --from-env  # 由现有 .env 生成（默认 dry-run，不改文件）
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
| 提示词 | `prompts.{dir,single,segment,first_hint}` | 包内 `templates/prompts/` |

**引擎回退按引擎声明**：`engine.fallback.<engine>` 默认为空，即云端引擎初始化失败直接报错，
不会悄悄换成其他引擎。唯一默认回退是 `rapid → siliconflow`。需要跨引擎容错时显式配置：
`python scripts/profile.py set engine.fallback.xfyun siliconflow`。

⚠️ 迁移到 `config.yaml` 后**请移走 `.env`**：环境变量优先级更高，留着会让同名键静默失效；
`profile.py check` 会逐项列出双源冲突。

### 环境变量 / .env（兼容层，可选）

> 为存量用户保留，优先级**高于** `config.yaml`。`assets/env.example` 是这一层的**兼容模板**，
> 仅在需要以环境变量方式配置时才复制为 `.env`；新配置请优先用上一节的 `config.yaml`。

1. 复制 `assets/env.example` 为技能根目录下的 `.env`（未配置密钥时调用将直接失败，并返回包含注册链接的配置指引；也可在会话中直接把 API 密钥发给助手代配）
2. `.env` 已列在 `.gitignore` 中，不会被提交；**请勿把含真实密钥的 `.env` 提交到任何仓库**
3. 按需配置以下选项（未列出的项均有默认值，一般无需修改）：

```env
# OCR 引擎选择："siliconflow" | "xfyun" | "oxr" | "rapid"
OCR_ENGINE=siliconflow

# 硅基流动（默认云端引擎）
SILICON_FLOW_API_KEY=your_api_key_here
SILICON_FLOW_OCR_MODEL=PaddlePaddle/PaddleOCR-VL-1.5
SILICON_FLOW_TIMEOUT=300
SILICON_FLOW_MAX_ATTEMPTS=3

# 讯飞星辰 MaaS（云端，免费额度，OpenAI 兼容接口）
XFYUN_MAAS_API_KEY=your_xfyun_maas_key_here
XFYUN_OCR_MODEL=xoppaddleocrv16
XFYUN_MAAS_BASE_URL=https://maas-api.cn-huabei-1.xf-yun.com/v2/chat/completions
XFYUN_TIMEOUT=300
XFYUN_MAX_ATTEMPTS=3

# OXR 文档解析（Free API 免鉴权，api_key 填任意值）
OXR_API_KEY=dummy
OXR_BASE_URL=https://free-oxr.somark.cn/api/v1
OXR_MAX_FILE_MB=10
OXR_MAX_PAGES=20
OXR_TIMEOUT=300
OXR_MAX_ATTEMPTS=3

# 长图切分（默认值如下）
OCR_LONG_RATIO=3.0          # 宽高比 ≥ 此值即按长图处理
OCR_MAX_PIXELS=4000000      # 像素总量 > 此值即按长图处理
OCR_SEG_HEIGHT=2000         # 段高（px）
OCR_SEG_OVERLAP=0.10        # 段间重叠比例
# OCR_SEG_CONCURRENCY=4     # 并发段数；不设置则按引擎取默认（讯飞 4 / 硅基流动 2 / OXR 1）
#                            # 注意：不要留成空值，空字符串会导致解析失败
```

## 快速开始

### 使用默认引擎（云端 siliconflow）

```python
from scripts.pdf_ocr_processor import PDFOCRProcessor

# 创建处理器实例（默认使用云端 siliconflow 引擎）
processor = PDFOCRProcessor()

result = processor.ocr_pdf('path/to/your/scanned.pdf')

print(f"识别完成，共 {result['page_count']} 页")
print(f"使用引擎: {result['engine']}")
print(result['text'])
```

### 使用讯飞星辰 MaaS 引擎

```python
from scripts.pdf_ocr_processor import PDFOCRProcessor

# 支持中文别名「讯飞星辰」
processor = PDFOCRProcessor(engine="xfyun")
result = processor.ocr_pdf('path/to/your/scanned.pdf')
print(result['text'])
```

### 使用 OXR 引擎（输出 markdown）

```python
from scripts.pdf_ocr_processor import PDFOCRProcessor

processor = PDFOCRProcessor(engine="oxr")

# PDF 走整份解析；超出 20 页 / 10MB 自动降级逐页
result = processor.ocr_pdf('path/to/your/scanned.pdf')
print(result['text'])   # markdown：标题带 #、表格为 markdown 表格

# 单图识别
result = processor.ocr_image_file('path/to/your/image.jpg')
```

### 识别图片文件

```python
from scripts.pdf_ocr_processor import PDFOCRProcessor

processor = PDFOCRProcessor()  # 或 engine="xfyun" / "oxr" / "rapid"
result = processor.ocr_image_file('path/to/your/image.jpg')
print(f"识别结果: {result['text']}")
```

### 命令行使用

```bash
# 使用默认引擎（云端 siliconflow）
python pdf_ocr_processor.py your_document.pdf

# 显式指定引擎（也接受中文：硅基流动 / 讯飞星辰 / 文档解析 / 本地）
python pdf_ocr_processor.py your_document.pdf siliconflow
python pdf_ocr_processor.py your_document.pdf xfyun
python pdf_ocr_processor.py your_document.pdf oxr
```

## 详细使用示例

### 示例 1：批量处理多个 PDF 文件

```python
import os
from scripts.pdf_ocr_processor import PDFOCRProcessor

processor = PDFOCRProcessor()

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

            with open(output_path, 'w', encoding='utf-8') as f:
                f.write("=== PDF OCR 识别结果 ===\n")
                f.write(f"文件名: {pdf_file}\n")
                f.write(f"页数: {result['page_count']}\n")
                f.write(f"使用引擎: {result['engine']}\n\n")
                f.write(result['text'])

            print(f"处理完成，结果已保存到: {output_path}")
        except Exception as e:
            print(f"处理失败: {e}")
```

### 示例 2：识别效果不佳时换引擎比读

```python
from scripts.pdf_ocr_processor import PDFOCRProcessor

def process_with_fallback(pdf_path):
    """先云端硅基流动；结果过短（疑似漏读）时改用本地 RapidOCR"""
    result = PDFOCRProcessor(engine="siliconflow").ocr_pdf(pdf_path)

    if len(result['text']) < 100:
        print("硅基流动识别结果偏短，尝试本地 RapidOCR ...")
        try:
            return PDFOCRProcessor(engine="rapid").ocr_pdf(pdf_path)
        except Exception as e:
            print(f"本地引擎不可用，保留云端结果：{e}")
    return result

result = process_with_fallback('path/to/your/document.pdf')
print(f"识别完成，使用引擎: {result['engine']}")
print(result['text'])
```

### 示例 3：保存 PDF 转换的中间图片

```python
from scripts.pdf_ocr_processor import PDFOCRProcessor

processor = PDFOCRProcessor()
result = processor.ocr_pdf('path/to/your/scanned.pdf', save_images=True)

# 注意：当前实现中 save_images 仅对本地 RapidOCR 路径生效
if result.get('images_dir'):
    print(f"中间图片已保存到: {result['images_dir']}")
print(result['text'])
```

## 引擎对比

| 特性 | 硅基流动（云端，默认） | 讯飞星辰（云端） | OXR（云端） | RapidOCR（本地） |
| --- | --- | --- | --- | --- |
| **需要密钥** | ✅ | ✅ | ❌（免鉴权） | ❌ |
| **费用** | 按 token 计费 | 免费额度（以平台为准） | 免费（团队自费维护） | 免费 |
| **速度** | 较慢，长图分段串行/低并发 | 快，默认并发 20 | 中等，排队处理 | 取决于 CPU |
| **输出** | 纯文本 | 纯文本 | **markdown（含版面结构）** | 纯文本 |
| **网络依赖** | 需要 | 需要 | 需要 | 不需要 |
| **限制** | RPM 1000 / TPM 8 万 | 并发 20 / TPM 100 万 | 单文件 ≤10MB、≤20 页 | 需手动装依赖 |

**同图实测基线**（1220×8107 长截图，切 5 段）：

| 引擎 | 耗时 | 内容覆盖 | 符号垃圾 |
| --- | --- | --- | --- |
| 硅基流动（并发 2） | 约 4.5 分钟 | 9/9 模块 | 0 |
| 讯飞星辰（并发 4） | **约 15 秒** | 9/9 模块 | 0 |
| OXR（串行） | 约 36 秒 | 9/9 模块 | 0 |
| 整图不切分（对照） | 111 秒 | **0**（重复幻觉） | ☎ ×998 |

## 长图识别

超长截图整图直送模型会因长宽比极端而整体退化（实测输出 190 行重复幻觉、真实内容 0 命中）。脚本内置自动切分：

- **触发**：宽高比 ≥ `OCR_LONG_RATIO`（默认 3.0）**或** 像素总量 > `OCR_MAX_PIXELS`（默认 400 万）
- **切分**：首段取 60% 段高（顶部常是状态栏/横幅，首段过高会漏读正文），其余按 `OCR_SEG_HEIGHT` 切分；段间重叠 `OCR_SEG_OVERLAP` 防跨段断行
- **拼接**：按行级精确匹配去重叠（归一化后比较，去掉行首编号），不做模糊匹配（模板句跨小节相似，会误删正文）
- **清理**：折叠状态栏区域的符号长串（如 ☎ ☐）
- **降级**：某段失败仅标注该段，其余段照常返回

## OXR 自动分块与逐页锚点

OXR Free API 限制「单文件 ≤10MB、≤20 页」，超过时脚本自动分块，无需手工切：

- **均衡分块**：块数 = ⌈总页数 / `split_pages`⌉，每块页数尽量相等。63 页 → 16/16/16/15 四块（而不是 20/20/20/3，避免末块过小白付固定开销）；同一文件每次分块结果一致。
- **字节兜底**：某块仍超 `max_file_mb` 时按页二分，直到合规。
- **逐页锚点**：每块同时请求 `markdown + json`，用各页首块在 markdown 中顺序定位切分，输出按 `## 第 N 页` 分节；JSON 缺失时整块降级并标注页范围，不丢内容。
- **跨页合并**：某块首页带 `merge_content_from_pre_page` 标记时，自动回退一页重取并丢弃重叠页（`merge_overlap`）。

```bash
# 关掉页锚点，恢复整块 markdown（旧格式，供既有调用方兼容）
python scripts/profile.py set output.page_anchor false
# 从表格单元格附加抽取「标签:值」字段（默认关）
python scripts/profile.py set output.extract_pairs true
```

> 实测（63 页保单）：4 块、约 2.6 分钟；逐页字符量与 PDF 自带文本层的相关系数 0.73，比值中位 1.03。

## 支持的文件格式

- **PDF 文件**：.pdf
- **图片文件**：.jpg, .jpeg, .png, .bmp, .gif, .tiff, .webp

## 输出格式

```python
{
    "text": "识别的完整文本内容",
    "page_count": 页数,          # 图片文件始终为 1
    "engine": "siliconflow" | "xfyun" | "oxr" | "rapid",
    # 长图另含：
    "segment_count": 段数,
    "failed_segments": [失败的段号]  # 仅在有失败段时出现
}
```

## 使用场景

- 处理扫描版合同、协议等文档
- 提取影印版书籍、报告中的文字
- 处理无法直接复制文字的 PDF 文件
- 批量处理扫描版 PDF 文档
- 识别截图、扫描件等图片中的文字
- 识别手机长截图（自动切分）

## 注意事项

1. **硅基流动（默认）**：需 API 密钥；按 token 计费（单页约数百 token）；平台限额 RPM 1,000 / TPM 80,000；单页默认 300 秒超时、失败重试最多 3 次；未检测到密钥时不会发起请求，直接返回配置指引。
2. **讯飞星辰 MaaS**：需 `XFYUN_MAAS_API_KEY`；模型 `xoppaddleocrv16`，OpenAI 兼容接口；默认并发 20、TPM 100 万，长图分段明显更快；免费额度以平台为准。
3. **OXR**：免鉴权（`OXR_API_KEY` 填任意值）；Free API 为团队自费维护，稳定性不作保证；单文件 ≤10MB、单次 ≤20 页，超出自动降级逐页；服务端排队，突发并发易 429（长图默认串行）；自部署可改 `OXR_BASE_URL`。
4. **RapidOCR**：完全离线、免费；需 `pip install rapidocr_onnxruntime`；首次使用自动下载模型；速度取决于 CPU。
5. 复杂扫描件与图片的识别准确率会有差异；建议使用高清晰度原件。
6. 多页 PDF 逐页串行请求，页数越多耗时越长；长图耗时与费用随段数增长。
7. **已知限制**：逐页识别路径返回的 `engine` 字段可能回填为 `siliconflow`（不影响识别结果本身），将在后续版本修正。

## 触发使用不同引擎的提示词

在与 AI IDE 中的助手交互时，可用自然语言指定引擎：

| 口令 | 引擎标识 | 说明 |
| --- | --- | --- |
| 「用硅基流动模型 OCR 处理」 | `siliconflow` | 默认引擎，PaddleOCR-VL-1.5，按 token 计费 |
| 「用讯飞星辰模型 OCR 处理」 | `xfyun` | PaddleOCR-VL-1.6，免费额度、速度快 |
| 「用 OXR 解析」 | `oxr` | SoMark 开源文档解析，免鉴权，输出 markdown |
| 「用本地引擎处理」 | `rapid` | RapidOCR 离线，需手动装依赖 |

也支持简称与中英文混写：`siliconflow` / `sf` / `硅基流动`｜`xfyun` / `xf` / `讯飞星辰` / `讯飞`｜`oxr` / `somark` / `文档解析`｜`rapid` / `local` / `本地`。

### 示例对话

**示例 1：默认云端引擎**
```
用户：这个 PDF 包含手写体，需要高精度识别，用硅基流动 API
助手：理解，将使用硅基流动 PaddleOCR-VL 处理。请提供文件路径；如未配置密钥，我会先引导你完成配置。
```

**示例 2：长图优先讯飞星辰**
```
用户：用讯飞星辰模型 OCR 处理这张长图
助手：好的，改用讯飞星辰 MaaS（PaddleOCR-VL-1.6）。长图会自动切分为多段并发识别，通常几十秒内完成。
```

**示例 3：本地引擎（依赖缺失时回退云端）**
```
用户：用本地 OCR 引擎快速识别这个扫描版 PDF
助手：本地依赖未安装时会自动回退云端。要我现在改用云端识别，还是先安装本地依赖（pip install rapidocr_onnxruntime）？
```

## 故障排除

1. **未检测到 SILICON_FLOW_API_KEY**
   - 调用即失败，错误信息含完整配置指引
   - 解决：前往硅基流动注册并创建密钥（https://cloud.siliconflow.cn/i/xheBSplQ），复制 `assets/env.example` 为 `.env` 填入密钥；或在会话中把密钥发给助手代配
2. **硅基流动 401**：密钥无效/过期/被删——重新生成并更新 `.env`
3. **未检测到 XFYUN_MAAS_API_KEY / 讯飞接口 4xx**：检查密钥与模型开通状态；429 为限流，降低 `OCR_SEG_CONCURRENCY`（如 2）后重试
4. **OXR 429 / 1133 / 1137 / 文件超限**：429 为排队限流，已内置 8s/16s 退避，建议将 `OCR_SEG_CONCURRENCY` 设为 1；1133 为参数错误；1137 为文档解析失败，换引擎重试；超限请降级或自部署
5. **云端请求超时**：增大对应 `*_TIMEOUT` 或稍后重试；先确认可访问对应域名，超大 PDF 可拆分处理
6. **RapidOCR 初始化失败**：`ModuleNotFoundError`——`pip install rapidocr_onnxruntime`（默认会自动回退云端）
7. **PDF 转图片失败**：`No module named 'fitz'`——`pip install pymupdf`
8. **识别结果为空**：确认是扫描版；换另一个引擎比读；确认原件清晰度
9. **改了 `config.yaml` 却没生效**：环境变量（含 `.env`）优先级更高——`profile.py check` 看双源冲突，或移走 `.env`
10. **启动即报「配置非法」**：取值超出允许范围（如 `overlap=0.6`），按提示改值；`profile.py check` 一次列全

## 版本记录

- **v1.3.2**：加入版本更新管理——内置 `scripts/check_update.py`（只读、5 秒超时、静默失败、缓存 24 小时，
  按安装来源提示市场更新或 GitHub 更新），配套站点版本清单 `skills/zys-pdf-ocr/latest.json`；
  文档按「L1 配置优先、`.env` 仅兼容」重排，`env.example` 明确为兼容模板
- **v1.3.1**：OXR 通道新增自动均衡分块（超限自动切、字节兜底）、逐页锚点（`## 第 N 页`）、
  跨页合并按需补页、表格「标签:值」可选抽取；`profile.py check` 增加解释器自检（打印当前解释器、
  site-packages 与精确修复命令）；修复 OXR 仅返回 markdown 时输出为空的问题
- **v1.3.0**：新增用户级配置层（`~/.workbuddy/skill-data/zys-pdf-ocr/config.yaml`）与 `scripts/profile.py`
  统一入口；21 个配置项全部收口（新增硅基流动 `base_url`、`temperature`、`max_tokens`、退避基数可配）；
  引擎回退改为按引擎声明（云端引擎失败即报错，不再静默换引擎）；提示词外置到 `templates/prompts/`；
  修正逐页识别返回的 `engine` 字段（此前固定写 `siliconflow`）
- **v1.2.0**：新增讯飞星辰 MaaS 与 OXR 引擎、长图自动切分与拼接去重、OXR 整份文档解析与超限降级
- **v1.0.0 → v1.2.0 之间**：环境配置模板随包分发（`assets/env.example`）、依赖缺失自动安装（未单独变更版本号）
- **v1.0.0**：首个版本，硅基流动 + RapidOCR 双引擎

## 许可证

MIT License - 详见 [LICENSE.txt](LICENSE.txt)
