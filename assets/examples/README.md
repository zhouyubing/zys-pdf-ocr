# 示例文件（assets/examples）

| 文件 | 说明 |
| --- | --- |
| `demo.png` | 程序生成的 720×220 白底黑字示例图（英文三行，不含任何个人/业务信息） |
| `expected.txt` | 参考输出（以实际识别结果为准） |

## 可复跑命令

在技能根目录执行（默认引擎 OXR，无需密钥，需联网）：

```bash
python scripts/pdf_ocr_processor.py assets/examples/demo.png
```

指定引擎（OXR / 硅基流动 / 讯飞星辰 / 本地）：

```bash
python scripts/pdf_ocr_processor.py assets/examples/demo.png oxr
python scripts/pdf_ocr_processor.py assets/examples/demo.png siliconflow
python scripts/pdf_ocr_processor.py assets/examples/demo.png xfyun
python scripts/pdf_ocr_processor.py assets/examples/demo.png rapid
```

离线自测（不调用云端 API）：

```bash
python -m unittest discover -s scripts/tests -v
```
