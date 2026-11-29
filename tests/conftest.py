"""Starts a fake provider and the real LiteLLM proxy (pinned version) on localhost for the tests."""
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import fake_upstream  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MASTER_KEY = 'sk-test-master-key'


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


@pytest.fixture(scope='session')
def upstream():
    server = fake_upstream.start()
    yield 'http://127.0.0.1:%d/v1' % server.server_address[1]
    server.shutdown()


@pytest.fixture(scope='session')
def gateway(upstream, tmp_path_factory):
    port = free_port()
    log = tmp_path_factory.mktemp('gw') / 'gateway.log'
    env = {k: v for k, v in os.environ.items() if not k.startswith(('OPENAI', 'ANTHROPIC', 'LITELLM', 'DATABASE_URL'))}
    env.update(OPENAI_API_KEY=fake_upstream.KEY, OPENAI_API_BASE=upstream,
               ANTHROPIC_API_KEY=fake_upstream.ANTHROPIC_KEY, ANTHROPIC_API_BASE=upstream[:-len('/v1')], LITELLM_MASTER_KEY=MASTER_KEY,
               GATEWAY_CONFIG=str(ROOT / 'gateway' / 'config.yaml'), GATEWAY_PORT=str(port),
               LITELLM_TELEMETRY='False', NO_DOCS='True', LITELLM_LOCAL_MODEL_COST_MAP='True',
               PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ.get('PATH', ''))
    with open(log, 'w') as out:
        proc = subprocess.Popen([sys.executable, str(ROOT / 'gateway' / 'entrypoint.py')], env=env, stdout=out, stderr=subprocess.STDOUT)
        base = 'http://127.0.0.1:%d' % port
        deadline = time.time() + 120
        while time.time() < deadline:
            if proc.poll() is not None:
                raise RuntimeError('gateway exited:\n' + log.read_text())
            try:
                if httpx.get(base + '/health/liveliness', timeout=2).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(1)
        else:
            proc.kill()
            raise RuntimeError('gateway did not start:\n' + log.read_text())
        yield base
        proc.terminate()
        proc.wait(timeout=30)


@pytest.fixture
def client(gateway):
    with httpx.Client(base_url=gateway + '/v1', headers={'Authorization': 'Bearer ' + MASTER_KEY}, timeout=60) as c:
        yield c


@pytest.fixture(autouse=True)
def clear_requests():
    fake_upstream.REQUESTS.clear()
