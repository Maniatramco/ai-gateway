# Lapi AI gateway: rules for agents

- This repo configures a pinned LiteLLM proxy. Do not fork or patch LiteLLM; change `gateway/config.yaml`,
  `gateway/entrypoint.py` or the pins in `gateway/requirements.txt`.
- Never write a key in this repo. Credentials are `os.environ/NAME` in the config and `NAME_SECRET_OCID` (OCI Vault) in
  the service environment. `scripts/check_config.py` fails on anything that looks like a key.
- Keep the aliases `chat`, `small`, `vision` and `embedding`. Lapi depends on these names; `embedding` stays at 1536
  dimensions unless a Lapi reindex is planned.
- Keep `num_retries: 0` and message logging off.
- Tests never call a paid model (Lapi's credit rule of 5 November 2026). Use `tests/fake_upstream.py`. A live check is at
  most 3 questions from Lapi on the "QA test (eval)" collection, with the token use stated before and reported after.
- Bump a pinned version only to a release at least two weeks old, and re-run the tests.
- Each release updates `VERSION` and `CHANGELOG.md`. Retired files go to `delete/` with their original paths.
- Never touch the nexnura-ai GitHub organisation; this repo belongs to Maniatramco.
