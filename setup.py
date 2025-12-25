#!/usr/bin/env python3
"""Setup script for SilverGuard - Enhanced Phone Agent with Senior-Friendly Features."""

from setuptools import find_packages, setup

with open("README_OpenAutoGLM.md", "r", encoding="utf-8") as f:
    long_description = f.read()

setup(
    name="silverguard",
    version="1.0.0",
    author="Zhipu AI & SilverGuard Team",
    author_email="contact@zhipuai.cn",
    description="Enhanced AI-powered phone automation framework with senior-friendly features and multi-platform support",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/zhipuai/silverguard",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: Apache Software License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
        "Topic :: Multimedia :: Sound/Audio :: Speech",
        "Topic :: System :: Hardware :: Hardware Drivers",
    ],
    python_requires=">=3.10",
    install_requires=[
        # Core dependencies (from Official Open-AutoGLM)
        "Pillow>=12.0.0",
        "openai>=2.9.0",
        # For iOS Support (from Official Open-AutoGLM)
        "requests>=2.31.0",
        # Voice processing (from Silver Agent)
        "pyttsx3>=2.90",
        "sounddevice>=0.5.3",
        "numpy>=1.21.0",
        # Async and networking (from Silver Agent)
        "aiohttp>=3.8.0",
        "tenacity>=8.0.0",
        # Testing dependencies
        "hypothesis>=6.0.0",
        "pytest>=7.0.0",
    ],
    extras_require={
        "dev": [
            "pre-commit>=4.5.0",
            "black>=23.0.0",
            "mypy>=1.0.0",
            "ruff>=0.1.0",
        ],
        "model": [
            "sglang>=0.5.6.post1",
            "vllm>=0.12.0", 
            "transformers>=5.0.0rc0",
        ],
    },
    entry_points={
        "console_scripts": [
            "silverguard=main:main",
            "silverguard-ios=ios:main",
            "phone-agent=main_official:main",
        ],
    },
)