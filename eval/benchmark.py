# eval/benchmark.py
"""Local CPU speed benchmark: embedding model and Ollama LLMs, for Linux / WSL.

Writes benchmark.md next to this file. A model that does not fit in memory is
skipped, and a model that gets killed is recorded without stopping the run.

    python eval/benchmark.py            run what fits
    python eval/benchmark.py --force    try models even if memory looks too small
    python eval/benchmark.py --init     only write benchmark.md, measure nothing
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

REQUESTED_LLMS = ["qwen3.5:4b", "qwen3.5:2b", "gemma4:e4b"]  # the models of task R1
SMALL_LLMS = ["qwen3.5:0.8b"]  # extra small model, listed only if downloaded
EMBED_MODEL = "intfloat/multilingual-e5-small"
OVERHEAD_GB = 0.5  # context and runtime, on top of the model file
EMBED_TIMEOUT = 1800
MEMORY_WAIT_S = 60  # how long a model waits for the previous one to give its memory back
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
REPORT_PATH = Path(__file__).with_name("benchmark.md")
NOTES_MARKER = "<!-- manual notes -->"  # everything below it is kept between runs
# also matches the longer marker written by the first version of this script
NOTES_PATTERN = re.compile(r"<!--\s*manual notes[^>]*-->")
OOM_HINTS = ("signal: killed", "more system memory", "out of memory", "cannot allocate",
             "unexpectedly stopped")

CONTEXT = "يحق لرئيس القسم الموافقة على مشتريات حتى 3,000 دينار أردني."
RULE = "جاوب بالعربي من النص فقط. إذا المعلومة مش بالنص اكتب: ما لقيت."
PROMPTS = [
    {"id": "explain", "prompt": "اشرح بجملتين شو يعني إجراء المشتريات."},
    {"id": "grounded", "expect": "3000",
     "prompt": f"{RULE}\nالنص: {CONTEXT}\nالسؤال: قديش بقدر رئيس القسم يوافق عالمشتريات؟"},
    {"id": "missing", "expect": "ما لقيت",
     "prompt": f"{RULE}\nالنص: {CONTEXT}\nالسؤال: قديش راتب مدير المشتريات؟"},
]
EMBED_QUERY = "قديش بقدر رئيس القسم يوافق عالمشتريات؟"
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "0123456789" * 2)

SETUP = """## Setup (Linux / WSL, Python 3.11 or 3.12)

Run from the repository root. Check the memory WSL really has with `free -h`
(by default WSL gets only about half of the Windows RAM).

System tools (Poppler, and Tesseract with Arabic and osd):

```bash
sudo apt update
sudo apt install -y curl zstd python3-venv poppler-utils \\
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
"""


def check_model_name(name: str) -> str:
    if "cloud" in name.lower():
        raise ValueError(f"cloud models are not allowed: {name}")
    return name


def check_local_url(url: str) -> str:
    if urlparse(url).hostname not in LOCAL_HOSTS:
        raise ValueError("Ollama URL must point to this machine")
    return url.rstrip("/")


def scrub(error: object) -> str:
    """Short one-line error text with no user folder names in it."""
    text = str(error).replace(str(Path.home()), "~")
    text = re.sub(r"/(home|Users)/[^/\s]+", "~", text)
    return " ".join(text.split())[:160].replace("|", "/")


def describe(error: object) -> str:
    text = scrub(error)
    if any(hint in text.lower() for hint in OOM_HINTS):
        return "killed or stopped, most likely not enough RAM: " + text
    return "failed: " + text


def meminfo_gb(field: str) -> float | None:
    """MemTotal / MemAvailable in GB. Swap is left out on purpose."""
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith(field + ":"):
                return int(line.split()[1]) * 1024 / 1e9
    except OSError:
        pass
    return None


def cpu_name() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.machine()


# ---- embeddings (in a child process, so an OOM kill does not take the run down) ----

def make_chunks(count: int = 100, size: int = 1000) -> list[str]:
    """Deterministic fake Arabic chunks."""
    departments = ["المشتريات", "المالية", "الموارد البشرية", "التدريب", "البرامج"]
    chunks = []
    for i in range(count):
        sentence = (f"المادة {i + 1}: يقدم قسم {departments[i % len(departments)]} تقريرا رقم "
                    f"{1000 + i} خلال {i % 30 + 1} يوما، ويعتمده رئيس القسم قبل الأرشفة. ")
        chunks.append((sentence * (size // len(sentence) + 1))[:size])
    return chunks


def bench_embedding(name: str, loader=None) -> dict:
    check_model_name(name)
    if loader is None:
        from sentence_transformers import SentenceTransformer

        def loader(model_name):
            return SentenceTransformer(model_name, device="cpu")

    passage, query = ("passage: ", "query: ") if "e5" in name.lower() else ("", "")
    start = time.perf_counter()
    model = loader(name)
    load_s = time.perf_counter() - start

    model.encode([query + EMBED_QUERY], normalize_embeddings=True)  # warm-up, not timed
    start = time.perf_counter()
    vectors = model.encode([passage + c for c in make_chunks()], batch_size=8,
                           normalize_embeddings=True)
    chunks_s = time.perf_counter() - start

    query_times = []
    for _ in range(5):
        start = time.perf_counter()
        model.encode([query + EMBED_QUERY], normalize_embeddings=True)
        query_times.append((time.perf_counter() - start) * 1000)
    return {"dim": len(vectors[0]), "load_s": load_s, "chunks_s": chunks_s,
            "query_ms": statistics.median(query_times)}


def run_isolated(command: list[str], timeout: int = EMBED_TIMEOUT) -> dict:
    """Run a child that prints one JSON line; report a kill instead of crashing."""
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"error": f"timed out after {timeout} s"}
    if done.returncode in (-9, 137):
        return {"error": "killed (signal 9), most likely not enough RAM"}
    if done.returncode != 0:
        return {"error": describe((done.stderr.strip().splitlines() or ["unknown error"])[-1])}
    try:
        return json.loads(done.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return {"error": "failed: the child process returned no result"}


def run_embedding(name: str) -> dict:
    return run_isolated([sys.executable, str(Path(__file__).resolve()), "--child-embed", name])


# ---- LLMs ----

class Ollama:
    def __init__(self, url: str, timeout: float = 900):
        self.url = check_local_url(url)
        self.timeout = timeout
        # No proxy: requests to Ollama must never leave the machine.
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def open(self, path: str, payload: dict | None = None):
        data = None if payload is None else json.dumps(payload).encode()
        request = urllib.request.Request(self.url + path, data, {"Content-Type": "application/json"})
        try:
            return self.opener.open(request, timeout=self.timeout)
        except urllib.error.HTTPError as error:
            raise RuntimeError(error.read().decode(errors="replace")) from None

    def get(self, path: str) -> dict:
        with self.open(path) as response:
            return json.load(response)

    def installed(self) -> dict[str, float]:
        """{model name: size in GB}"""
        return {m["name"]: m.get("size", 0) / 1e9 for m in self.get("/api/tags").get("models", [])}

    def generate(self, model: str, prompt: str, gpu: bool = False) -> dict:
        options = {"temperature": 0, "seed": 42, "num_predict": 200, "num_ctx": 2048}
        if not gpu:
            options["num_gpu"] = 0
        payload = {"model": model, "prompt": prompt, "stream": True,
                   "think": False, "keep_alive": "5m", "options": options}
        answer, first, final = [], None, {}
        start = time.perf_counter()
        with self.open("/api/generate", payload) as response:
            for line in response:
                part = json.loads(line)
                if "error" in part:
                    raise RuntimeError(part["error"])
                if part.get("response"):
                    first = first or time.perf_counter() - start
                    answer.append(part["response"])
                if part.get("done"):
                    final = part
        if not final.get("eval_count") or not final.get("eval_duration"):
            raise RuntimeError("the answer stopped before Ollama sent timing data")
        return {"answer": "".join(answer).strip(), "first_s": first,
                "tps": final["eval_count"] / (final["eval_duration"] / 1e9),
                "load_s": final.get("load_duration", 0) / 1e9}

    def memory_gb(self, model: str) -> float:
        for item in self.get("/api/ps").get("models", []):
            if item.get("name") == model:
                return item.get("size", 0) / 1e9
        return 0.0

    def unload(self, model: str) -> None:
        with self.open("/api/generate", {"model": model, "keep_alive": 0}) as response:
            response.read()


def arabic_ratio(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    return sum("\u0600" <= c <= "\u06ff" for c in letters) / len(letters) if letters else 0.0


def passes(answer: str, expect: str) -> bool:
    cleaned = answer.translate(DIGITS).replace(",", "").replace("\u066c", "")
    return expect in cleaned


def bench_llm(client: Ollama, model: str, gpu: bool = False) -> dict:
    try:
        load_s = client.generate(model, "مرحبا", gpu)["load_s"]  # loads the model
        runs = [{**p, **client.generate(model, p["prompt"], gpu)} for p in PROMPTS]
        used_gb = client.memory_gb(model)
    finally:
        try:
            client.unload(model)  # free memory before the next model
        except Exception:
            pass  # the server may be gone after an OOM kill
    firsts = [r["first_s"] for r in runs if r["first_s"] is not None]
    by_id = {r["id"]: r for r in runs}
    return {"status": "ok", "tps": statistics.median(r["tps"] for r in runs),
            "first_s": statistics.median(firsts) if firsts else None,
            "load_s": load_s, "used_gb": used_gb,
            "arabic": statistics.mean(arabic_ratio(r["answer"]) for r in runs),
            "grounded": passes(by_id["grounded"]["answer"], by_id["grounded"]["expect"]),
            "no_invent": passes(by_id["missing"]["answer"], by_id["missing"]["expect"]),
            "runs": runs}


def wait_for_memory(need: float, wait: float = MEMORY_WAIT_S, step: float = 3.0) -> float | None:
    """MemAvailable once `need` GB are free, or after `wait` seconds of waiting.

    The model that just ran can still be leaving memory when the next one is
    checked, which made a model look too big when it was not.
    """
    free = meminfo_gb("MemAvailable")
    waited = 0.0
    while free is not None and free < need and waited < wait:
        time.sleep(step)
        waited += step
        free = meminfo_gb("MemAvailable")
    return free


def llm_result(client: Ollama, model: str, installed: dict, force: bool, gpu: bool) -> dict:
    if model not in installed:
        return {"status": "not downloaded"}
    need = installed[model] + OVERHEAD_GB
    free = meminfo_gb("MemAvailable") if force else wait_for_memory(need)
    if not force and free is not None and need > free:
        return {"status": f"skipped: needs about {need:.1f} GB, {free:.1f} GB free"}
    try:
        return bench_llm(client, model, gpu)
    except Exception as error:  # record it and go on with the next model
        return {"status": describe(error)}


# ---- environment and report ----

def tool_output(*command: str) -> str | None:
    if not shutil.which(command[0]):
        return None
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout + done.stderr


def environment(client: Ollama) -> list[tuple[str, str]]:
    langs = tool_output("tesseract", "--list-langs")
    if langs is None:
        tesseract = "missing"
    else:
        found = set(langs.split())
        tesseract = ", ".join(f"{x}: {'yes' if x in found else 'NO'}" for x in ("ara", "eng", "osd"))
    poppler = ", ".join(f"{t}: {'yes' if shutil.which(t) else 'NO'}"
                        for t in ("pdftotext", "pdfimages", "pdftoppm"))
    try:
        ollama = client.get("/api/version")["version"]
    except Exception:
        ollama = "not reachable"
    return [("Python", platform.python_version()), ("Tesseract", tesseract),
            ("Poppler", poppler), ("Ollama", ollama)]


def previous_notes(path: Path, models: list[str]) -> str:
    """Everything below the marker. A report without a marker is backed up, not lost."""
    if path.exists():
        parts = NOTES_PATTERN.split(path.read_text(encoding="utf-8"), maxsplit=1)
        if len(parts) == 2:
            return parts[1].strip("\n")
        shutil.copyfile(path, path.with_name(path.name + ".bak"))
    return "\n".join(["### Notes (ملاحظاتي بعد قراءة الأجوبة)", ""] + [f"- {m}: " for m in models])


def write_report(path: Path, text: str) -> None:
    """Replace the file in one step, so a killed run cannot leave half a report."""
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def render(notes: str, info: dict | None = None, env=(), embeds=(), llms=()) -> str:
    out = ["<!-- eval/benchmark.md -->", "# Task 1: environment setup and speed benchmark", "",
           SETUP, "## Results", ""]
    if info is None:
        out.append("Not measured yet. Run `python eval/benchmark.py`.")
    else:
        out += [f"- Date: {info['date']}",
                f"- CPU: {info['cpu']} ({info['cores']} logical cores)",
                f"- RAM: {info['ram']}",
                f"- LLM mode: {info['mode']}"]
        out += ["", "### Environment check", "", "| Item | Status |", "|---|---|"]
        out += [f"| {name} | {status} |" for name, status in env]
        out += ["", "### Embeddings (100 chunks of 1000 characters, fake data, CPU)", "",
                "| Model | Status | Dim | Load (s) | 100 chunks (s) | 1 query (ms) |",
                "|---|---|---|---|---|---|"]
        for r in embeds:
            if "dim" in r:
                out.append(f"| {r['model']} | ok | {r['dim']} | {r['load_s']:.1f} | "
                           f"{r['chunks_s']:.1f} | {r['query_ms']:.0f} |")
            else:
                out.append(f"| {r['model']} | {r['error']} | | | | |")
        out += ["", "### LLMs (Ollama)", "",
                "| Model | Status | tokens/s | First word (s) | Load (s) | Memory (GB) |",
                "|---|---|---|---|---|---|"]
        for r in llms:
            if r["status"] != "ok":
                out.append(f"| {r['model']} | {r['status']} | | | | |")
                continue
            first = "-" if r["first_s"] is None else f"{r['first_s']:.1f}"
            out.append(f"| {r['model']} | ok | {r['tps']:.1f} | {first} | "
                       f"{r['load_s']:.1f} | {r['used_gb']:.1f} |")
    out += ["", "## Arabic quality", "",
            "Three fixed prompts per model. The automatic checks are only hints: "
            "read the answers and write your own judgement in the notes."]
    answered = [r for r in llms if r.get("status") == "ok"]
    if answered:
        out += ["", "| Model | Arabic letters | Correct number (3,000) | Says ما لقيت if missing |",
                "|---|---|---|---|"]
        out += [f"| {r['model']} | {r['arabic']:.0%} | {'yes' if r['grounded'] else 'NO'} | "
                f"{'yes' if r['no_invent'] else 'NO, read the answer'} |" for r in answered]
        for r in answered:
            for run in r["runs"]:
                answer = run["answer"].replace("\n", "\n> ") or "(empty answer)"
                out += ["", f"**{r['model']}** · {run['prompt'].splitlines()[-1]}", "",
                        f"> {answer}"]
    return "\n".join(out + ["", NOTES_MARKER, notes]) + "\n"


def main(argv=None, report: Path = REPORT_PATH, embed_runner=run_embedding) -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--llms", nargs="*", help="default: requested models plus small ones found")
    parser.add_argument("--embeds", nargs="*", default=[EMBED_MODEL])
    parser.add_argument("--force", action="store_true", help="skip the free-memory check")
    parser.add_argument("--gpu", action="store_true", help="allow Ollama to use a GPU")
    parser.add_argument("--init", action="store_true", help="write benchmark.md without measuring")
    parser.add_argument("--ollama-url", default=os.getenv("OLLAMA_URL", "http://127.0.0.1:11434"))
    parser.add_argument("--child-embed", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    if args.child_embed:
        try:  # if memory runs out, let the kernel kill this child first
            Path("/proc/self/oom_score_adj").write_text("1000")
        except OSError:
            pass
        print(json.dumps(bench_embedding(args.child_embed)))
        return

    for name in (args.llms or []) + args.embeds:
        check_model_name(name)
    if args.init:
        notes = previous_notes(report, SMALL_LLMS + REQUESTED_LLMS)
        write_report(report, render(notes))
        return

    client = Ollama(args.ollama_url)
    try:
        installed, server_error = client.installed(), None
    except Exception as error:
        installed, server_error = {}, "Ollama is not running: " + scrub(error)
    models = args.llms or [m for m in SMALL_LLMS if m in installed] + REQUESTED_LLMS

    total, free = meminfo_gb("MemTotal"), meminfo_gb("MemAvailable")
    info = {"date": datetime.now().strftime("%Y-%m-%d %H:%M"), "cpu": cpu_name(),
            "cores": os.cpu_count(),
            "ram": f"{total:.1f} GB total, {free:.1f} GB free at start" if total and free else "unknown",
            "mode": "GPU allowed" if args.gpu else "CPU only"}
    env = environment(client)
    notes = previous_notes(report, models)
    embeds, llms = [], []

    def save():
        write_report(report, render(notes, info, env, embeds, llms))

    unfinished = "started but not finished (if this line stays, the whole run was killed)"
    for name in args.embeds:
        print(f"embedding: {name} ...", flush=True)
        embeds.append({"model": name, "error": unfinished})
        save()
        embeds[-1] = {"model": name, **embed_runner(name)}
        save()
    for name in models:
        print(f"llm: {name} ...", flush=True)
        llms.append({"model": name, "status": unfinished})
        save()
        if server_error:
            llms[-1] = {"model": name, "status": server_error}
        else:
            llms[-1] = {"model": name, **llm_result(client, name, installed, args.force, args.gpu)}
        print("   ", llms[-1]["status"])
        save()
    save()
    print(f"done: {report.name}")


if __name__ == "__main__":
    main()