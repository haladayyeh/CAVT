<!-- eval/benchmark.md -->
# Task 1: environment setup and speed benchmark

## Setup (Linux / WSL, Python 3.11 or 3.12)

Run from the repository root. Check the memory WSL really has with `free -h`
(by default WSL gets only about half of the Windows RAM).

System tools (Poppler, and Tesseract with Arabic and osd):

```bash
sudo apt update
sudo apt install -y curl zstd python3-venv poppler-utils \
    tesseract-ocr tesseract-ocr-ara tesseract-ocr-osd
tesseract --list-langs    # must show ara, eng, osd
```

Python packages. A new environment is made only if none is active. Install the CPU
build of torch first, to avoid the much larger GPU build:

```bash
[ -n "$VIRTUAL_ENV" ] || { [ -d ~/cavt-test ] || python3 -m venv ~/cavt-test; . ~/cavt-test/bin/activate; }
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r eval/requirements-benchmark.txt
```

Ollama:

```bash
curl -fsSL https://ollama.com/install.sh -o /tmp/ollama-install.sh
sh /tmp/ollama-install.sh
ollama -v                 # if it cannot connect, run `ollama serve` in a second terminal
ollama pull qwen3.5:0.8b  # 1 GB, safest on a 4 GB machine
ollama pull qwen3.5:2b    # 2.7 GB
```

Only on a machine with more RAM:

```bash
ollama pull qwen3.5:4b    # 3.4 GB
ollama pull gemma4:e4b    # about 7-10 GB
```

Test and run:

```bash
python -m pytest eval/test_benchmark.py
python eval/benchmark.py
```

## Results

- Date: 2026-12-19 00:36
- CPU: 12th Gen Intel(R) Core(TM) i5-12450H (12 logical cores)
- RAM: 6.2 GB total, 4.6 GB free at start
- LLM mode: CPU only

### Environment check

| Item | Status |
|---|---|
| Python | 3.12.3 |
| Tesseract | ara: yes, eng: yes, osd: yes |
| Poppler | pdftotext: yes, pdfimages: yes, pdftoppm: yes |
| Ollama | 0.40.23 |

### Embeddings (100 chunks of 1000 characters, fake data, CPU)

| Model | Status | Dim | Load (s) | 100 chunks (s) | 1 query (ms) |
|---|---|---|---|---|---|
| intfloat/multilingual-e5-small | ok | 384 | 3.7 | 8.1 | 16 |

### LLMs (Ollama)

| Model | Status | tokens/s | First word (s) | Load (s) | Memory (GB) |
|---|---|---|---|---|---|
| qwen3.5:0.8b | ok | 12.5 | 1.1 | 17.1 | 0.5 |

## Arabic quality

Three fixed prompts per model. The automatic checks are only hints: read the answers and write your own judgement in the notes.

| Model | Arabic letters | Correct number (3,000) | Says ما لقيت if missing |
|---|---|---|---|
| qwen3.5:0.8b | 100% | yes | NO, read the answer |

**qwen3.5:0.8b** · اشرح بجملتين شو يعني إجراء المشتريات.

> إجراء المشتريات هو عملية شراء أو بيع السلع والخدمات من قبل شخص أو شركة، وتتمثل في تحديد سعر المنتج المناسب، واختيار المورد المناسب، والتحقق من الجودة والموثوقية قبل الدفع.

**qwen3.5:0.8b** · السؤال: قديش بقدر رئيس القسم يوافق عالمشتريات؟

> لا يوجد في النص أي معلومات تتعلق بقدر رئيس القسم يوافق المشتريات، بل النص يذكر الحد الأقصى المسموح به وهو 3,000 دينار أردني.

**qwen3.5:0.8b** · السؤال: قديش راتب مدير المشتريات؟

> ما لم يقبله.

<!-- manual notes -->
### Notes (ملاحظاتي بعد قراءة الأجوبة)

- qwen3.5:0.8b: 
- qwen3.5:2b: 
- qwen3.5:4b: 
- gemma4:e4b: 
