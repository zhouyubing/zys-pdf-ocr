# CHANGELOG · PDF OCR 助手（zys-pdf-ocr）

> 版本语义：**major** = CLI 或产物契约不兼容变更；**minor** = 新增引擎／配置层／脚本／默认行为调整；**patch** = 缺陷修复与文档校准。
> **补建说明**：本文件于 **2026-12-04** 按 git 提交（`05-Projects/GitHub/zys-pdf-ocr`，公开仓库）、`SKILL.md` 变更记录与工作日志回溯补建。

---

## v1.4.2 · 2026-12-21

**性质**：patch——修复平台审核 / 上传阻断（开放平台因 SKILL.md 引用根 `requirements.txt` 驳回；SkillHub 拒收二进制 `demo.png`；ima 整包上传失败疑与根 `requirements.txt` 有关）。

### 变更

- **显式依赖命令（A1 方案）**：`SKILL.md` 安装段与排障、`README.md`、`scripts/profile.py check` 修复提示、`scripts/pdf_ocr_processor.py` 全部报错
  改为 `pip install pymupdf pillow requests python-dotenv pyyaml`（缺哪个单装哪个），**平台可见文件不再引用 `requirements.txt`**；
  仓库根 `requirements.txt` 保留给开发、`setup.py` 与工具链使用（不进平台包）。
- **平台包排除示例目录**：`edition.json` 为 `wbstore` / `skillhub` 增加 `exclude: ["assets/examples/*"]`（二进制 `demo.png` 被 SkillHub 拒收，`expected.txt` 随之孤立）；
  `scripts/tests/*` 暂保留在平台包（无二进制限制、SkillHub 1.4.1 已实收；`test_offline.py` 自建临时图不依赖示例）。
- **依赖清单一致性检查**：`scripts/tests/test_offline.py` 新增用例——校验根 `requirements.txt` 的每个依赖都出现在 `SKILL.md` 显式 `pip install` 命令中，
  且 `SKILL.md` / 平台可见脚本不引用 `requirements.txt`；平台包无根清单时自动跳过（不阻断平台内自测）。
- **ima 包**：不再携带根 `requirements.txt`（按 A1 平台包统一不带）。
- 版本号 1.4.2（SkillHub 线上已发布 1.4.1，按平台单调校验须升版）。

---

## v1.4.1 · 2026-12-20

**性质**：patch——修复数据目录绑定 WorkBuddy 宿主的问题（豆包工作宿主实测反馈）。

### 变更

- **宿主无关数据目录**：L1 默认由 `~/.workbuddy/skill-data/zys-pdf-ocr/config.yaml` 改为 `~/.zys-skills/zys-pdf-ocr/config.yaml`
  （`profile.py` 改为运行时动态解析，环境变量 `ZYS_PDF_OCR_L1_DIR` 仍优先）；更新缓存默认由
  `~/.workbuddy/.update-cache/` 改为 `~/.zys-skills/.update-cache/`（仍可用 `SKILL_UPDATE_CACHE_DIR` 覆盖）。
- **旧版兼容与迁移**：新路径无配置而旧版 `~/.workbuddy/skill-data/zys-pdf-ocr/config.yaml` 存在时只读兼容并告警；
  `profile.py set` 会读取旧配置并写入新位置；新增 `profile.py migrate`（复制旧配置到新位置，保留原文件，不覆盖已存在目标）；
  `profile.py check` / `show` 显示当前生效的 L1 文件路径；`profile.py path legacy` 可查旧路径。
- **同步**：`zys-skill-studio/templates/check_update.py` 模板同步为 `~/.zys-skills/.update-cache/`；
  SKILL.md / README.md / assets/env.example / edition.json 路径说明与版本号（1.4.1）同步。

---

## v1.4.0 · 2026-12-20

**性质**：minor——默认引擎切换为 OXR、安全与配置护栏收口、文档与代码口径统一。

### 变更

- **默认引擎改为 OXR**（免鉴权、无需密钥与额外依赖，仅需联网即可开工）；`engine.fallback.rapid` 由 `siliconflow` 改为 `oxr`；四引擎文案/代码顺序统一为：OXR → 硅基流动 PaddleOCR-VL-1.5 → 讯飞星辰 MaaS PaddleOCR-VL-1.6 → RapidOCR。
- **隐私提示**：SKILL.md / README / env.example 增加云端引擎外发提示（OXR / 硅基流动 / 讯飞星辰会把文档/图像上传第三方大模型；敏感资料先脱敏或改用 RapidOCR）。
- **安全与配置护栏**：
  - 运行时**不再自动 `pip install`**；缺依赖时抛出带 `pip install -r requirements.txt` 的提示；
  - 非法配置**启动即阻断**（`PDFOCRProcessor.__init__` 调用 `CFG.raise_if_invalid()`，与文档一致）；
  - 密钥配置引导改走 L1（`profile.py set`）并移除「把密钥发给助手」文案；`--reveal` 增加风险提示；
  - L1 目录名固定为 `zys-pdf-ocr`（不随安装目录名变化）；`check_update.py` 支持 `SKILL_UPDATE_CACHE_DIR`。
- **更新检查中性默认**：移除硬编码的作者站点域名（`DEFAULT_ENDPOINT = ""`）；GitHub 渠道优先走 GitHub，其余渠道仅在 `SKILL_UPDATE_ENDPOINT` 显式指定时联网检查站点清单。
- **返回契约**：新增 `ok`（bool）与 `errors`（list）字段，覆盖 OXR / 云端兼容 / RapidOCR / 长图分段；既有 `text` / `page_count` / `engine` 及失败标记文案保持向后兼容。
- **安装与文档**：安装章节改为 `pip install -r requirements.txt`（补 `pyyaml` 说明）；CLI 示例路径修正为 `scripts/pdf_ocr_processor.py`；输出格式与失败语义补全；README 版本号与「已知限制」口径校准；SKILL.md 去除大段重复（细节以 README 为准）。
- **测试与示例**：新增 `scripts/tests/test_offline.py`（17 项离线单测，不调用云端 API）与 `assets/examples/`（`demo.png`、`expected.txt`、可复跑命令）。
- **费用/邀请披露**：引擎对比费用行与注意事项统一为——OXR：免费（官方自费维护，注意变动）；硅基流动：按 Token 计费（新用户可领16元代金券）；讯飞星辰：0 元调用（平台限时免费，注意变动）；RapidOCR：免费，需本地部署。硅基流动邀请链接补披露说明。
- **仓库卫生**：安装态 `.gitignore` 补 `pdf_images/`（与仓库一致）；`setup.py` / `scripts/__init__.py` 版本号收敛（`__init__` 从 SKILL.md frontmatter 读取）；`edition.json` 注释更新为 L1 优先；去除 `LICENSE` / `LICENSE.txt` 双份并存（保留根 `LICENSE`，旧 `.txt` 已归档回收）；修正 CHANGELOG v1.3.2 的版本语义标注并清理与本技能无关的条目。

### 发布

- 版本号 `1.4.0`；GitHub 同步、提交与 tag 待确认后执行。

---

## v1.3.2 · 2026-12-04

**性质**：patch——更新管理 + 文档重排。

### 变更

- 构建默认注入 `scripts/check_update.py`（只读／5s 超时／静默／缓存 24h，`--json` 可查）；站点版本清单 `latest=1.3.2`。
- `SKILL.md` 配置章节按 **A 档**重排：用户级 `config.yaml`（推荐）→ 环境变量 `.env`（兼容层，可选）；`env.example` 明确定位为「兼容模板（可选）」；README 同步。
- 三渠道同版本（github / wbstore / skillhub），full zip 45,500 B。

### 发布

- 标签 `v1.3.2`（`ce14e15`）；站点部署线上自检 200；开放平台与 SkillHub 需人工上传／登录后提交。

---

## v1.3.1 · 2026-12-03

**性质**：minor——OXR 通道结构化。

- **自动均衡分块**：块数 = ⌈N/20⌉，块大小 = ⌈N/块数⌉（63 页 → 16/16/16/15）。
- **逐页锚点**（方案 A）：同时请求 `markdown + json`，markdown 作正文正本、json 作页锚点与页级指标；输出默认带 `## 第 N 页`（`output.page_anchor:false` 可关闭）。
- 跨页合并按需补页（重叠默认 0，走 `merge_content_from_pre_page`）；表格「标签:值」可选抽取（默认关）。
- `profile.py check` 增加解释器段自检。
- 修复：① 初版锚点用「每页首块」在重复页眉下切偏（第 62 页只剩 29 字）→ 改为「全篇唯一最长块」+ 切片量校验；② OXR 只回 markdown 无 json 时输出为空 → 整块降级并标注页范围。
- 验证：63 页全文档 4 块约 2.6 分钟，63 锚点连续、无空页、无失败页；逐页字符量与 PDF 文本层相关系数 0.73。
- 标签 `v1.3.1`（`e0aebed`）。

### 交付格式约定（同版本内，不升版）

- OXR 交付**默认用逐页锚点形态**；命名 `<原文件名>-OXR-OCR.md`，并存时加 `_v2`。
- `edition.json` 增 `editions.skillhub.rename`（`env.example` → `.txt`），不再需手工跑适配脚本。

---

## v1.3.0 · 2026-12-02

**性质**：minor——配置化改造。

- 新增 `scripts/profile.py`（618 行）与 `scripts/config_defaults.py`；提示词外置至 `templates/prompts/`×3。
- 主脚本 21 处 `os.getenv` 归零；引擎回退改为**按引擎声明**（不再靠全局默认）。
- 配置三层（用户级 config.yaml → 环境变量 → 内置默认）；README / SKILL 升 1.3.0，补「版本记录」「故障排除」。
- 校验：构建锁 15 条通过；开发态与 GitHub 版 8 个关键文件 sha256 全等；无 `.env` 落地；密钥扫描 0 命中。

---

## v1.2.0 · 2026-10-27

**性质**：minor——接入 OXR 文档解析引擎（第三家），成为四引擎技能。

- 新增 OXR（SoMark 文档解析）通道：Free API 限制 ≤20 页 / ≤10MB，需分块；实测 63 页保单 4 块、合计 143.6 秒、0 失败页。
- 长图自动切分：`OCR_SEG_HEIGHT` 可调，并发按引擎自适应（讯飞星辰 4 / 硅基流动 2，`OCR_SEG_CONCURRENCY` 覆盖）。
- 仓库同步：`7058c34` 起补齐 1.2.0 全部改动（此前仓库 HEAD 停在 1.0.0，落后两个次版本）。

---

## v1.1.0 · 2026-10-21

**性质**：minor——第二家云端引擎 + 长图识别。

- 接入讯飞星辰 MaaS（PaddleOCR-VL-1.6，免费、默认并发 20、TPM 100 万），自然语言口令切换；`ENGINE_ALIASES` 归一化（`siliconflow/sf/硅基流动`｜`xfyun/xf/xingchen/讯飞星辰/讯飞`｜`rapid/local/本地`）。
- 新增「长图识别（自动切分）」章节（含参数表与实测基线）；实测 9/9 模块、15 s。
- 预检 0 BLOCK / 1 已知 WARN / 0 敏感命中。

---

## v1.0.0 · 2026-10-11

**性质**：首版（基于开源包二改）。

- 自上游 skill 派生：`version: 2.2.0-zys.1 → 1.0.0`；包名 `pdf-ocr-skill` → `zys-pdf-ocr`；`setup.py` author 改「周永三」，删除指向原作者的 `url` / `project_urls`。
- frontmatter 补 `display_name: PDF OCR助手`、`slug: zys-pdf-ocr`。
- 三平台包：GitHub 版 10 文件、开放平台 / SkillHub 版各 3 文件，`zys-pdf-ocr_v1.0.0.zip` 10.9 KB，三处 sha256 逐文件一致；SkillHub dry-run 通过。
- 标签 `v1.0.0`（打在 2026-10-15 的 `e7c7548`，含 env 模板与依赖回退）。

---

## 文档与其他变更（不升版）

- **2026-11-25**：README 顶部增「开源版」声明（`0e79f98`）。
- **2026-12-04**：README 补作者信息段（`942477d`）。
- **2026-12-04**：frontmatter 增 `visibility: open`（`license: MIT` 不变）——开源许可 + 公开仓库，改为**显式声明**（此前依赖 `build_versions.py` 的「无字段→按 open」隐式推断）。不升版本号。
- **2026-12-04**：补建本 CHANGELOG。
- **2026-12-20**：发布前审查与 PRD 补齐（`03-想法与记录/zys-pdf-ocr-发布前审查报告-20261220.md`、`zys-pdf-ocr-PRD-v1.0-20261220.md`）。

---

## 已知限制与待办

- 硅基流动通道：页级退化（大面积留白 + 少量文字、密集小字表格）易触发重复幻觉，5xx 不重试（仅超时／连接错误退避）——见 2026-12-03 两份真实验收报告。
- 硅基流动 / 讯飞星辰通道对同一页为「整图一次请求」，超长页面仍依赖长图切分阈值。
- 仓库 About 描述仍写「双引擎」，待发布后在 GitHub 线上修改为四引擎（需人工/授权操作）。
- WorkBuddy 开放平台 / SkillHub 线上在架版本仍为 1.0.0；本版构建渠道包并上架需另行确认。
- Python 3.8–3.12 兼容性待 CI（GitHub Actions matrix）或本地 `uv` 实测确认。
