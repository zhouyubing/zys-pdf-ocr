#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""zys-pdf-ocr 离线单元测试（不调用任何云端 API，不写入用户配置）

运行：
    python -m unittest discover -s scripts/tests -v

覆盖：默认引擎/回退链、非法配置阻断、长图切分与拼接去重、OXR 均衡分块与页锚点、
      返回契约（ok/errors）、更新检查中性默认。
"""
import importlib
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

_ISOLATED_KEYS = [
    "OCR_ENGINE", "OCR_SEG_OVERLAP", "OCR_SEG_HEIGHT", "OCR_LONG_RATIO",
    "OCR_MAX_PIXELS", "OCR_SEG_CONCURRENCY",
    "SILICON_FLOW_API_KEY", "XFYUN_MAAS_API_KEY", "OXR_API_KEY",
    "ZYS_PDF_OCR_L1_DIR", "SKILL_UPDATE_ENDPOINT", "SKILL_UPDATE_CACHE_DIR",
]


class _EnvGuard:
    """临时清空/设置环境变量并在退出时恢复"""

    def __init__(self):
        self._saved = {}

    def clear(self, keys):
        for k in keys:
            self._saved.setdefault(k, os.environ.get(k))
            os.environ.pop(k, None)

    def set(self, key, value):
        self._saved.setdefault(key, os.environ.get(key))
        os.environ[key] = value

    def restore(self):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self._saved.clear()


class TestDefaults(unittest.TestCase):
    def test_default_engine_is_oxr(self):
        import config_defaults as cd
        self.assertEqual(cd.DEFAULTS["engine"]["default"], "oxr")

    def test_rapid_fallback_is_oxr(self):
        import config_defaults as cd
        self.assertEqual(cd.DEFAULTS["engine"]["fallback"]["rapid"], ["oxr"])
        self.assertEqual(cd.DEFAULTS["engine"]["fallback"]["oxr"], [])

    def test_engine_alias_order_contract(self):
        import config_defaults as cd
        self.assertEqual(cd.ENGINE_ALIASES["文档解析"], "oxr")
        self.assertEqual(cd.ENGINE_ALIASES["硅基流动"], "siliconflow")
        self.assertEqual(cd.ENGINE_ALIASES["讯飞星辰"], "xfyun")
        self.assertEqual(cd.ENGINE_ALIASES["本地"], "rapid")


class TestConfigValidation(unittest.TestCase):
    def setUp(self):
        self.env = _EnvGuard()
        self.env.clear(_ISOLATED_KEYS)
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["ZYS_PDF_OCR_L1_DIR"] = self.tmp.name
        import profile
        profile.reset_cache()

    def tearDown(self):
        import profile
        profile.reset_cache()
        self.tmp.cleanup()
        self.env.restore()

    def test_valid_defaults(self):
        import profile
        cfg = profile.Config()
        self.assertEqual(cfg.errors(), [])
        self.assertEqual(cfg.get("engine.default"), "oxr")
        self.assertEqual(cfg.engine_chain("rapid"), ["rapid", "oxr"])
        self.assertEqual(cfg.engine_chain("oxr"), ["oxr"])
        self.assertEqual(cfg.get("long_image.concurrency.oxr"), 1)

    def test_invalid_overlap_is_reported(self):
        import profile
        os.environ["OCR_SEG_OVERLAP"] = "0.6"
        profile.reset_cache()
        cfg = profile.Config()
        errs = cfg.errors()
        self.assertTrue(any(k == "long_image.overlap" for k, _, _ in errs))
        with self.assertRaises(ValueError) as ctx:
            cfg.raise_if_invalid()
        self.assertIn("long_image.overlap", str(ctx.exception))

    def test_processor_blocks_invalid_config_on_start(self):
        import pdf_ocr_processor as poc
        os.environ["OCR_SEG_OVERLAP"] = "0.6"
        import profile
        profile.reset_cache()
        importlib.reload(poc)
        try:
            with self.assertRaises(ValueError):
                poc.PDFOCRProcessor()
        finally:
            os.environ.pop("OCR_SEG_OVERLAP", None)
            profile.reset_cache()
            importlib.reload(poc)


class TestHelpers(unittest.TestCase):
    def test_long_image_segments(self):
        from pdf_ocr_processor import _long_image_segments
        boxes = _long_image_segments(1220, 8107, 2000, 0.10, first_h=1200)
        self.assertEqual(len(boxes), 5)
        self.assertEqual(boxes[0], (0, 1200))
        self.assertEqual(boxes[-1][1], 8107)
        for (_, b1), (t2, _) in zip(boxes, boxes[1:]):
            self.assertLess(t2, b1)   # 存在重叠，防跨段断行

    def test_merge_segment_texts_dedupes_overlap(self):
        from pdf_ocr_processor import _merge_segment_texts
        overlap_a = "第二段重叠句子需要足够长以通过判定"
        overlap_b = "第三段重叠句子同样需要足够长以通过判定"
        merged = _merge_segment_texts([
            "第一段开头正文内容\n" + overlap_a + "\n" + overlap_b,
            overlap_a + "\n" + overlap_b + "\n第四段结尾内容",
        ])
        self.assertEqual(merged.count(overlap_a), 1)
        self.assertEqual(merged.count(overlap_b), 1)
        self.assertIn("第一段开头正文内容", merged)
        self.assertIn("第四段结尾内容", merged)

    def test_clean_ocr_text_collapses_icon_noise(self):
        from pdf_ocr_processor import _clean_ocr_text
        noisy = "标题\n" + "☎" * 50 + "\n正文"
        cleaned = _clean_ocr_text(noisy)
        self.assertIn("标题", cleaned)
        self.assertIn("正文", cleaned)
        self.assertLess(cleaned.count("☎"), 10)

    def test_plan_balanced(self):
        from pdf_ocr_processor import _plan_balanced
        self.assertEqual(_plan_balanced(63, 20),
                         [(1, 16), (17, 32), (33, 48), (49, 63)])
        self.assertEqual(_plan_balanced(20, 20), [(1, 20)])
        self.assertEqual(_plan_balanced(0, 20), [])

    def test_page_texts_anchor_split(self):
        from pdf_ocr_processor import _page_texts
        md = "第一页正文内容 Alpha\n\n第二页正文内容 Beta"
        pages = [
            {"page_num": 1, "blocks": [{"type": "Text", "content": "第一页正文内容 Alpha"}]},
            {"page_num": 2, "blocks": [{"type": "Text", "content": "第二页正文内容 Beta"}]},
        ]
        out = _page_texts(md, pages)
        self.assertEqual(len(out), 2)
        self.assertIn("Alpha", out[0][1])
        self.assertIn("Beta", out[1][1])
        self.assertNotIn("Beta", out[0][1])


class TestProcessorContract(unittest.TestCase):
    def setUp(self):
        self.env = _EnvGuard()
        self.env.clear(_ISOLATED_KEYS)
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["ZYS_PDF_OCR_L1_DIR"] = self.tmp.name
        import profile
        profile.reset_cache()

    def tearDown(self):
        import profile
        profile.reset_cache()
        self.tmp.cleanup()
        self.env.restore()

    def _make_png(self, size=(40, 20), color=(255, 255, 255)):
        from PIL import Image
        path = os.path.join(self.tmp.name, "sample.png")
        Image.new("RGB", size, color).save(path, "PNG")
        return path

    def test_default_processor_uses_oxr_engine(self):
        import pdf_ocr_processor as poc
        p = poc.PDFOCRProcessor()
        self.assertEqual(p.engine_type, "oxr")
        self.assertEqual(type(p.cloud_engine).__name__, "OxrOCREngine")

    def test_image_success_contract(self):
        import pdf_ocr_processor as poc
        p = poc.PDFOCRProcessor(engine="oxr")
        p.cloud_engine.recognize = lambda *a, **k: "hello ocr"
        res = p.ocr_image_file(self._make_png())
        self.assertTrue(res["ok"])
        self.assertEqual(res["errors"], [])
        self.assertIn("hello ocr", res["text"])
        self.assertEqual(res["page_count"], 1)

    def test_image_failure_contract(self):
        import pdf_ocr_processor as poc
        p = poc.PDFOCRProcessor(engine="oxr")
        p.cloud_engine.recognize = lambda *a, **k: "【OCR识别失败: boom】"
        res = p.ocr_image_file(self._make_png())
        self.assertFalse(res["ok"])
        self.assertTrue(res["errors"])
        self.assertIn("boom", res["text"])

    def test_long_image_mocked_segments(self):
        import pdf_ocr_processor as poc
        p = poc.PDFOCRProcessor(engine="oxr")
        calls = []

        def fake(b64, page_num=1, seg_index=0, seg_total=0, mime="image/png"):
            calls.append((seg_index, seg_total))
            return f"段{seg_index}文字"

        p.cloud_engine.recognize = fake
        res = p.ocr_image_file(self._make_png(size=(100, 400)))  # 4:1 触发长图
        self.assertTrue(res["ok"])
        self.assertGreaterEqual(res["segment_count"], 1)
        self.assertTrue(calls)

    def test_long_image_segment_failure_recorded(self):
        import pdf_ocr_processor as poc
        p = poc.PDFOCRProcessor(engine="oxr")

        def boom(*a, **k):
            raise RuntimeError("segment down")

        p.cloud_engine.recognize = boom
        res = p.ocr_image_file(self._make_png(size=(100, 400)))
        self.assertFalse(res["ok"])
        self.assertTrue(res["errors"])
        self.assertIn("failed_segments", res)


class TestHostNeutralPaths(unittest.TestCase):
    """宿主无关数据目录（1.4.1）：默认 ~/.zys-skills/zys-pdf-ocr，不写入 ~/.workbuddy；旧路径只读兼容 + migrate"""

    def setUp(self):
        self.env = _EnvGuard()
        self.env.clear(_ISOLATED_KEYS)
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        import profile
        self.profile = profile
        self._orig_home = profile._home
        profile._home = lambda: self.home
        profile.reset_cache()

    def tearDown(self):
        self.profile._home = self._orig_home
        self.profile.reset_cache()
        self.tmp.cleanup()
        self.env.restore()

    def test_default_l1_dir_is_host_neutral(self):
        p = self.profile
        self.assertEqual(p._l1_dir(), self.home / ".zys-skills" / "zys-pdf-ocr")
        self.assertEqual(p._l1_file(), self.home / ".zys-skills" / "zys-pdf-ocr" / "config.yaml")
        self.assertNotIn(".workbuddy", str(p._l1_file()))

    def test_env_override_still_wins(self):
        custom = self.home / "custom-cfg"
        os.environ["ZYS_PDF_OCR_L1_DIR"] = str(custom)
        self.assertEqual(self.profile._l1_dir(), custom)

    def _write_legacy(self):
        legacy = self.home / ".workbuddy" / "skill-data" / "zys-pdf-ocr" / "config.yaml"
        legacy.parent.mkdir(parents=True, exist_ok=True)
        legacy.write_text(
            "engine:\n  default: oxr\nproviders:\n  siliconflow:\n    api_key: legacy-key\n",
            encoding="utf-8")
        return legacy

    def test_legacy_file_is_read_with_warning(self):
        legacy = self._write_legacy()
        cfg = self.profile.Config()
        self.assertEqual(cfg.file_path, legacy)
        self.assertEqual(cfg.get("providers.siliconflow.api_key"), "legacy-key")
        self.assertTrue(any("旧版" in w for w in cfg.warnings))

    def test_set_migrates_content_to_new_path(self):
        legacy = self._write_legacy()
        rc = self.profile.main(["set", "long_image.seg_height", "1800"])
        self.assertEqual(rc, 0)
        import yaml
        new_file = self.home / ".zys-skills" / "zys-pdf-ocr" / "config.yaml"
        self.assertTrue(new_file.is_file())
        data = yaml.safe_load(new_file.read_text(encoding="utf-8"))
        self.assertEqual(data["long_image"]["seg_height"], 1800)
        self.assertEqual(data["providers"]["siliconflow"]["api_key"], "legacy-key")
        self.assertEqual(data["engine"]["default"], "oxr")
        self.assertTrue(legacy.is_file())  # 原文件保留

    def test_migrate_command(self):
        legacy = self._write_legacy()
        self.assertEqual(self.profile.main(["migrate"]), 0)
        new_file = self.home / ".zys-skills" / "zys-pdf-ocr" / "config.yaml"
        self.assertEqual(new_file.read_text(encoding="utf-8"),
                         legacy.read_text(encoding="utf-8"))
        # 目标已存在 → 不覆盖，返回 2
        self.assertEqual(self.profile.main(["migrate"]), 2)

    def test_legacy_absent_migrate_noop(self):
        self.assertEqual(self.profile.main(["migrate"]), 0)


class TestDependencyManifestConsistency(unittest.TestCase):
    """依赖清单一致性（A1）：根 requirements.txt ↔ SKILL.md 显式安装命令；平台可见文件不引用根清单"""

    def test_manifest_matches_skill_install_command(self):
        manifest = ROOT / "requirements.txt"
        if not manifest.is_file():
            self.skipTest("根依赖清单不在平台包内（仅仓库/开发态校验，跳过）")
        names = []
        for line in manifest.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            name = re.split(r"[<>=!~;\[\s]", s, maxsplit=1)[0].strip().lower()
            if name:
                names.append(name)
        self.assertTrue(names, "requirements.txt 中未解析到依赖")

        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("requirements.txt", skill,
                         "SKILL.md 不得再引用根 requirements.txt（平台包不含该文件）")
        install_lines = [ln.strip() for ln in skill.splitlines()
                         if ln.strip().lower().startswith("pip install ")]
        joined = "\n".join(install_lines).lower()
        for name in names:
            self.assertIn(name, joined,
                          f"SKILL.md 的显式 pip install 命令缺少依赖：{name}")

    def test_platform_visible_files_do_not_reference_manifest(self):
        for rel in ("SKILL.md", "scripts/__init__.py", "scripts/check_update.py",
                    "scripts/config_defaults.py", "scripts/pdf_ocr_processor.py",
                    "scripts/profile.py"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("requirements.txt", text,
                             f"{rel} 不应引用根 requirements.txt（平台包不含该文件）")


class TestUpdateCheck(unittest.TestCase):
    def test_neutral_cache_root(self):
        import check_update
        root = str(check_update.default_cache_root())
        self.assertIn(".zys-skills", root)
        self.assertNotIn("workbuddy", root)
    def test_neutral_endpoint_default(self):
        import check_update
        env = _EnvGuard()
        env.clear(["SKILL_UPDATE_ENDPOINT", "SKILL_UPDATE_CACHE_DIR"])
        try:
            self.assertEqual(check_update.DEFAULT_ENDPOINT, "")
            self.assertEqual(check_update.endpoint_for("zys-pdf-ocr"), "")
            env.set("SKILL_UPDATE_ENDPOINT", "https://example.com/skills/{id}/latest.json")
            self.assertEqual(check_update.endpoint_for("zys-pdf-ocr"),
                             "https://example.com/skills/zys-pdf-ocr/latest.json")
            env.set("SKILL_UPDATE_CACHE_DIR", str(Path(tempfile.gettempdir()) / "zys-cache"))
            self.assertTrue(str(check_update.cache_path("x")).startswith(tempfile.gettempdir()))
        finally:
            env.restore()


if __name__ == "__main__":
    unittest.main()
