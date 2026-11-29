# Changelog

## 0.2.0 (2026-11-29)

- Claude through the gateway: `claude-opus-5-5` and `claude-haiku-5-5` on Anthropic (`ANTHROPIC_API_KEY`, from OCI Vault
  as `ANTHROPIC_API_KEY_SECRET_OCID`). Lapi keeps speaking OpenAI's format; LiteLLM translates, tool calls included.
- Lapi's registered OpenAI models by name: `gpt-6.1-terra`, `gpt-4o-mini`, `text-embedding-3-small`. The aliases
  `chat`, `small`, `vision` and `embedding` stay as they were.
- Offline tests for Anthropic (plain, tool use, streaming with usage) against the fake provider.

## 0.1.0 (2026-11-29)

- First version: LiteLLM proxy 1.109.1 with the aliases `chat`, `small`, `vision` and `embedding` on OpenAI models,
  keys from OCI Vault through the instance principal, localhost only, no silent retries, no message logging.
- Offline tests against a fake provider, a config check, and CI that builds the image.
