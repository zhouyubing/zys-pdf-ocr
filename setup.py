"""
PDF OCR Skill Setup（遗留打包脚本：正式分发走技能目录 / 渠道 zip，不用于 pip 安装）
"""

from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

with open("requirements.txt", "r", encoding="utf-8") as fh:
    requirements = [line.strip() for line in fh if line.strip() and not line.startswith("#")]

setup(
    name="zys-pdf-ocr",
    version="1.4.1",
    author="周永三",
    author_email="",
    description="PDF OCR助手 - 四引擎OCR（OXR 默认 / 硅基流动 / 讯飞星辰 / RapidOCR 本地）",
    long_description=long_description,
    long_description_content_type="text/markdown",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
    ],
    python_requires=">=3.8",
    install_requires=requirements,
    keywords="ocr pdf image recognition oxr siliconflow xfyun rapidocr local-ocr chinese english",
)
