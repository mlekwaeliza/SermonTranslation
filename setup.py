from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

with open("requirements.txt", "r", encoding="utf-8") as fh:
    requirements = [line.strip() for line in fh if line.strip() and not line.startswith("#")]

setup(
    name="swahili-dubbing-platform",
    version="0.1.0",
    author="Swahili Dubbing Team",
    description="AI-powered platform for translating and dubbing videos into Swahili",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/your-org/swahili-dubbing-platform",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "Intended Audience :: Education",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Topic :: Multimedia :: Video :: Conversion",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
    ],
    python_requires=">=3.10",
    install_requires=requirements,
    extras_require={
        "dev": [
            "pytest>=7.4.0",
            "black>=23.0.0",
            "flake8>=6.1.0",
            "mypy>=1.5.0",
        ],
        "lipsync": [
            "wav2lip @ git+https://github.com/Rudrabha/Wav2Lip.git",
        ],
    },
    entry_points={
        "console_scripts": [
            "swahili-dub=src.main:main",
        ],
    },
)
