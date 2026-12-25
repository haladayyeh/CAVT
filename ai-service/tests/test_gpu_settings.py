"""The small-GPU settings (GPU_HALF, LLM_NUM_GPU) change nothing when they are not set."""
from app import config


def test_nothing_extra_when_not_set(monkeypatch):
    monkeypatch.setattr(config, "GPU_HALF", False)
    monkeypatch.setattr(config, "LLM_NUM_GPU", "")
    assert config.model_kwargs() == {}
    assert config.llm_gpu_options() == {}


def test_half_precision_only_on_a_gpu(monkeypatch):
    monkeypatch.setattr(config, "GPU_HALF", True)
    monkeypatch.setattr(config, "device", lambda: "cpu")
    assert config.model_kwargs() == {}


def test_llm_layers_passed_to_ollama(monkeypatch):
    monkeypatch.setattr(config, "LLM_NUM_GPU", "0")
    assert config.llm_gpu_options() == {"num_gpu": 0}
