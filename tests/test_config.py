import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import check_config  # noqa: E402


def test_the_shipped_config_passes():
    assert check_config.problems() == []


def test_a_written_key_is_caught(tmp_path):
    bad = tmp_path / 'config.yaml'
    bad.write_text('model_list:\n  - model_name: chat\n    litellm_params: {model: openai/x, api_key: sk-abcdefghijklmnop}\n'
                   'litellm_settings: {num_retries: 2}\ngeneral_settings: {master_key: plain}\n')
    issues = check_config.problems(bad)
    assert any('looks like a key' in i for i in issues)
    assert any('missing aliases' in i for i in issues)
    assert any('num_retries' in i for i in issues)
    assert any('master_key' in i for i in issues)
