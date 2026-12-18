# eval/test_benchmark.py
"""python -m pytest eval/test_benchmark.py  (fake Ollama, no downloads)"""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

import benchmark

MODELS = {"qwen3.5:2b": 0.001, "qwen3.5:4b": 0.001, "gemma4:e4b": 100_000}  # size in GB


class FakeOllama(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, part, code=200):
        self.send_response(code)
        self.end_headers()
        self.wfile.write((json.dumps(part) + "\n").encode())

    def do_GET(self):
        if self.path == "/api/tags":
            self.reply({"models": [{"name": n, "size": gb * 1e9} for n, gb in MODELS.items()]})
        elif self.path == "/api/version":
            self.reply({"version": "test"})
        else:
            self.reply({"models": []})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        prompt = body.get("prompt", "")
        if body["model"] == "qwen3.5:4b" and prompt:  # behaves like a runner killed by the kernel
            return self.reply({"error": "llama runner process has terminated: signal: killed"}, 500)
        answer = "ما لقيت" if "راتب" in prompt else "حتى ٣٬٠٠٠ دينار"
        self.reply({"response": answer, "done": True, "eval_count": 20,
                    "eval_duration": 2e9, "load_duration": 1e9})


@pytest.fixture
def url():
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeOllama)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def fake_embedding(name):
    return {"dim": 384, "load_s": 1.0, "chunks_s": 2.0, "query_ms": 3.0}


def test_rejects_cloud_models_and_remote_hosts():
    with pytest.raises(ValueError):
        benchmark.check_model_name("some-model:cloud")
    with pytest.raises(ValueError):
        benchmark.Ollama("https://example.com")


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    """A model that does not fit waits up to a minute for memory: not in the tests."""
    monkeypatch.setattr(benchmark.time, "sleep", lambda seconds: None)


@pytest.mark.parametrize("free, force, runs", [
    (2.0, False, False),   # 3.4 GB model, not enough free RAM
    (8.0, False, True),
    (2.0, True, True),     # --force skips the check
    (None, False, True),   # no /proc/meminfo: try it
])
def test_ram_aware_skip(monkeypatch, free, force, runs):
    called = []
    monkeypatch.setattr(benchmark.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(benchmark, "meminfo_gb", lambda field: free)
    monkeypatch.setattr(benchmark, "bench_llm",
                        lambda client, model, gpu: called.append(model) or {"status": "ok"})
    result = benchmark.llm_result(None, "m:4b", {"m:4b": 3.4}, force, False)
    assert bool(called) is runs
    if not runs:
        assert result["status"].startswith("skipped: needs about 3.9 GB")


def test_model_waits_for_the_previous_one_to_free_memory(monkeypatch):
    readings = iter([1.6, 1.8, 4.6])  # the last model is still leaving memory
    monkeypatch.setattr(benchmark, "meminfo_gb", lambda field: next(readings))
    monkeypatch.setattr(benchmark, "bench_llm", lambda client, model, gpu: {"status": "ok"})
    result = benchmark.llm_result(None, "m:4b", {"m:4b": 3.4}, False, False)
    assert result["status"] == "ok"


def test_killed_child_is_recorded_not_raised():
    code = "import os, signal; os.kill(os.getpid(), signal.SIGKILL)"
    assert "not enough RAM" in benchmark.run_isolated([sys.executable, "-c", code])["error"]


def test_child_without_a_result_is_recorded():
    assert "no result" in benchmark.run_isolated([sys.executable, "-c", "pass"])["error"]


def test_embedding_numbers():
    class Model:
        def encode(self, texts, **kwargs):
            return [[0.0] * 384 for _ in texts]

    assert benchmark.bench_embedding("intfloat/multilingual-e5-small", lambda n: Model())["dim"] == 384


def test_report_covers_ok_killed_too_big_and_missing(url, tmp_path):
    report = tmp_path / "benchmark.md"
    benchmark.main(["--ollama-url", url], report, fake_embedding)
    text = report.read_text(encoding="utf-8")
    assert text.startswith("<!-- eval/benchmark.md -->")
    assert "| qwen3.5:2b | ok | 10.0 |" in text
    assert "| qwen3.5:4b | killed or stopped, most likely not enough RAM" in text
    assert "| gemma4:e4b | skipped: needs about" in text
    assert "| 384 | 1.0 | 2.0 | 3 |" in text


@pytest.mark.parametrize("marker", [
    "<!-- manual notes -->",
    "<!-- manual notes: everything below this line is kept between runs -->",  # older report
])
def test_manual_notes_are_preserved(url, tmp_path, marker):
    report = tmp_path / "benchmark.md"
    notes = "### ملاحظاتي\n\n- العربي منيح\n- | جدول | مني |"
    report.write_text(f"old results\n{marker}\n{notes}\n", encoding="utf-8")
    for args in (["--ollama-url", url], ["--init"], ["--ollama-url", url]):
        benchmark.main(args, report, fake_embedding)
    text = report.read_text(encoding="utf-8")
    assert text.endswith(f"<!-- manual notes -->\n{notes}\n")
    assert "old results" not in text


def test_report_without_marker_is_backed_up(tmp_path):
    report = tmp_path / "benchmark.md"
    report.write_text("my own text", encoding="utf-8")
    benchmark.main(["--init"], report)
    assert (tmp_path / "benchmark.md.bak").read_text(encoding="utf-8") == "my own text"