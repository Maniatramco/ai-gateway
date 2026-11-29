"""Offline checks of gateway/config.yaml: the aliases Lapi needs exist, no key is written in the file,
no silent retries, and every provider credential comes from the environment."""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {'chat', 'small', 'vision', 'embedding'}
SECRET = re.compile(r'(sk-[A-Za-z0-9_-]{10,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{20,}|-----BEGIN)')


def problems(path=ROOT / 'gateway' / 'config.yaml'):
    text = path.read_text(encoding='utf-8')
    config = yaml.safe_load(text)
    found = []
    if SECRET.search(text):
        found.append('config.yaml contains what looks like a key; use os.environ/NAME instead')
    names = [m['model_name'] for m in config.get('model_list', [])]
    missing = REQUIRED - set(names)
    if missing:
        found.append('missing aliases: ' + ', '.join(sorted(missing)))
    for model in config.get('model_list', []):
        params = model.get('litellm_params', {})
        for key in ('api_key', 'aws_secret_access_key', 'vertex_credentials'):
            if key in params and not str(params[key]).startswith('os.environ/'):
                found.append(model['model_name'] + ': ' + key + ' must come from os.environ/')
    if (config.get('litellm_settings') or {}).get('num_retries', 0) != 0:
        found.append('num_retries must stay 0: a silent retry spends model credit')
    if not str((config.get('general_settings') or {}).get('master_key', '')).startswith('os.environ/'):
        found.append('general_settings.master_key must come from os.environ/')
    return found


if __name__ == '__main__':
    issues = problems()
    for issue in issues:
        print('FAIL', issue)
    print('config check: ' + ('failed' if issues else 'passed'))
    sys.exit(1 if issues else 0)
