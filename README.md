# Lapi AI gateway

**Current version: `0.2.0`.** The one place Lapi reaches a language, embedding or OCR model. It is the
open-source [LiteLLM proxy](https://docs.litellm.ai/docs/simple_proxy) at a pinned version, configured for
Lapi, in the same role the NexNura AI gateway plays for Aegis.

| Part | What it does |
| --- | --- |
| Protocol | OpenAI-compatible `/v1`: `/chat/completions` (plain, streamed, tool calls, JSON schema), `/embeddings`, `/models` |
| Aliases | `chat`, `small`, `vision`, `embedding` (1536 dimensions). Lapi asks for an alias; [gateway/config.yaml](gateway/config.yaml) maps it to a provider model. |
| Keys | Provider keys and the gateway's own key live in OCI Vault. [gateway/entrypoint.py](gateway/entrypoint.py) reads each `NAME_SECRET_OCID` with the VM's instance principal at start. Nothing is written to disk or Git. |
| Network | Listens on `127.0.0.1:4000` only, on `lapi-vm`'s host network beside Lapi's API and worker. Never published by Caddy or the load balancer. |
| Spend | No silent retries (`num_retries: 0`), so a refusal costs one call. Budgets per caller come in a later version, with a database. |
| Logs | Prompts and answers are not logged (`turn_off_message_logging`). Docker keeps 3 x 10 MB. |

## Run it locally

```bash
cp .env.example .env          # set LITELLM_MASTER_KEY and a provider key
docker compose up --build
curl -s 127.0.0.1:4000/v1/models -H "Authorization: Bearer $LITELLM_MASTER_KEY"
```

## Test it (no paid model)

```bash
python -m venv .venv && .venv/bin/pip install -r requirements-test.txt
.venv/bin/python scripts/check_config.py
.venv/bin/python -m pytest -q tests
```

The tests start the real pinned proxy against a fake provider (`tests/fake_upstream.py`) and check the contract Lapi
relies on: aliases, key refusal, streaming with usage, tool calls, 1536-dimension embeddings and no silent retries.

## Use it from Lapi

See [docs/lapi-integration.md](docs/lapi-integration.md).

## Change a model or provider

Edit `gateway/config.yaml`, keep the alias names, add the provider key's Vault OCID to the service environment, run the
tests, and release a new version (`VERSION`, `CHANGELOG.md`). Changing `embedding` changes every vector in Lapi, so plan
a reindex first.
