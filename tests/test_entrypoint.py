import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'gateway'))
import entrypoint  # noqa: E402


def test_fills_keys_from_vault_ocids():
    env = {'OPENAI_API_KEY_SECRET_OCID': 'ocid1.vaultsecret.a', 'LITELLM_MASTER_KEY_SECRET_OCID': 'ocid1.vaultsecret.b'}
    seen = []
    filled = entrypoint.resolve_secrets(env, reader=lambda ocid: seen.append(ocid) or 'value-of-' + ocid[-1])
    assert filled == ['LITELLM_MASTER_KEY', 'OPENAI_API_KEY']
    assert env['OPENAI_API_KEY'] == 'value-of-a' and env['LITELLM_MASTER_KEY'] == 'value-of-b'


def test_a_key_set_directly_wins_and_vault_is_not_read():
    env = {'OPENAI_API_KEY': 'direct', 'OPENAI_API_KEY_SECRET_OCID': 'ocid1.vaultsecret.a'}
    assert entrypoint.resolve_secrets(env, reader=lambda ocid: pytest.fail('Vault read')) == []
    assert env['OPENAI_API_KEY'] == 'direct'


def test_an_empty_secret_stops_the_start():
    with pytest.raises(SystemExit):
        entrypoint.resolve_secrets({'OPENAI_API_KEY_SECRET_OCID': 'ocid1.x'}, reader=lambda ocid: '')


def test_listens_on_localhost_by_default():
    args = entrypoint.command({})
    assert args[args.index('--host') + 1] == '127.0.0.1'
    assert args[args.index('--port') + 1] == '4000'
