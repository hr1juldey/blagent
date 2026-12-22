import json

from blagent.llm.client import LlmConfig, load_config


def _flat(tmp_path):
    p = tmp_path / "cfg.json"
    p.write_text(json.dumps({"endpoint": "https://example.invalid", "model": "m",
                             "key": "sk-SECRET-123", "max_tokens": 4096}))
    return p


def test_flat_config_reads_and_hides_key(tmp_path):
    c = load_config(str(_flat(tmp_path)))
    assert c.endpoint == "https://example.invalid"
    assert c.model == "m"
    assert c.max_tokens == 4096
    assert "sk-SECRET-123" not in repr(c)
    assert "sk-SECRET-123" not in c.asdict()["key"] or not c.asdict().get("key")


def test_env_wrapped_config_reads(tmp_path):
    p = tmp_path / "cfg.json"
    p.write_text(json.dumps({"env": {"ANTHROPIC_BASE_URL": "https://opus.example",
                                     "ANTHROPIC_AUTH_TOKEN": "ak-TOK", "ANTHROPIC_MODEL": "fable"}}))
    c = load_config(str(p))
    assert c.model == "fable" and c.key == "ak-TOK" and c.endpoint == "https://opus.example"
    assert "ak-TOK" not in repr(c)
