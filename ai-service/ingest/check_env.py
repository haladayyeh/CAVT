# ai-service/ingest/check_env.py
"""Is this computer ready?  Run from the ai-service folder:  python -m ingest.check_env

Checks the Python libraries, the programs (tesseract, poppler), the Arabic OCR
data and the two datasets, and prints the command that installs what is missing.
It installs nothing and reads no document.
"""
from __future__ import annotations

import importlib
import importlib.util
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIBRARIES = {  # import name: pip name
    "docx": "python-docx", "pymupdf": "pymupdf", "pytesseract": "pytesseract",
    "PIL": "pillow", "cv2": "opencv-python", "numpy": "numpy",
    "sentence_transformers": "sentence-transformers", "torch": "torch", "pytest": "pytest",
}
SLOW_TO_IMPORT = {"sentence_transformers", "torch"}  # only looked up, not loaded
PROGRAMS = {"tesseract": "tesseract-ocr", "pdftotext": "poppler-utils",
            "pdfimages": "poppler-utils"}
LANGUAGES = {"ara": "tesseract-ocr-ara", "eng": "tesseract-ocr-eng", "osd": "tesseract-ocr-osd"}
DATASETS = ("CAVT_Dummy_Dataset", "CAVT_Hard_Set")


def library_works(name: str) -> str | None:
    """None when the library can be used, else a short reason."""
    try:
        if name in SLOW_TO_IMPORT:
            return None if importlib.util.find_spec(name) else "not installed"
        importlib.import_module(name)
    except ImportError as error:  # also a missing system file, such as libGL for cv2
        return "not installed" if error.name == name else str(error).splitlines()[0][:80]
    return None


def tesseract_languages() -> set[str]:
    try:
        done = subprocess.run(["tesseract", "--list-langs"], capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return set()
    return set((done.stdout + done.stderr).decode("utf-8", "replace").split())


def free_ram_gb() -> float | None:
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) / 1024 ** 2
    except (OSError, ValueError, IndexError):
        pass
    return None


def check(root: Path = ROOT) -> tuple[list[str], list[str], list[str]]:
    """(report lines, pip names to install, system packages to install)."""
    lines, pip, system = [], [], []

    def report(good: bool, what: str, note: str = "") -> None:
        lines.append(f"{'OK  ' if good else 'MISS'}  {what}" + (f"  ({note})" if note else ""))

    report(sys.version_info >= (3, 11), f"Python {platform.python_version()}", platform.system())
    inside = sys.prefix != sys.base_prefix or bool(os.environ.get("CONDA_PREFIX"))
    report(inside, "virtual environment", "" if inside else "activate .venv first")
    for module, name in LIBRARIES.items():
        reason = library_works(module)
        report(reason is None, name, reason or "")
        if reason:
            pip.append(name)
    for program, package in PROGRAMS.items():
        found = shutil.which(program) is not None
        report(found, program)
        if not found and package not in system:
            system.append(package)
    if shutil.which("tesseract"):
        have = tesseract_languages()
        for language, package in LANGUAGES.items():
            report(language in have, f"tesseract language {language}")
            if language not in have:
                system.append(package)
    for name in DATASETS:
        report((root / name / "manifest.csv").is_file(), f"{name}/manifest.csv")
    lines.append("")
    ram = free_ram_gb()
    if ram is not None:
        lines.append(f"free memory: {ram:.1f} GB")
    lines.append("ollama (only for the benchmark): "
                 + ("found" if shutil.which("ollama") else "not found"))
    return lines, pip, system


def main() -> int:
    lines, pip, system = check()
    print("\n".join(lines))
    if system:
        if platform.system() == "Linux":
            print(f"\nrun:  sudo apt update && sudo apt install -y {' '.join(system)}")
        else:
            print(f"\ninstall and add to PATH: {', '.join(system)}")
    if pip:
        if "torch" in pip:
            print("\nrun:  python -m pip install torch --index-url "
                  "https://download.pytorch.org/whl/cpu")
        others = [name for name in pip if name != "torch"]
        if others:
            print(f"\nrun:  python -m pip install {' '.join(others)}")
    bad = sum(line.startswith("MISS") for line in lines)
    print(f"\n{'ready' if not bad else f'{bad} thing(s) to fix'}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
