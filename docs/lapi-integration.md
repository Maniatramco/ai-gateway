# Using the gateway from Lapi

## 1. Run it on lapi-vm

Lapi's Terraform (`lapi_deploy/lapi_containers/vm.tf`, `compose_services`) writes the VM's `compose.yaml`. The gateway is
one more service there, on the host network like the API and worker:

```hcl
ai-gateway = {
  image        = local.ai_gateway_image          # lapi-ai-gateway:<version>, arm64, shipped like Lapi's own images
  network_mode = "host"
  restart      = "always"
  environment = {
    GATEWAY_HOST                    = "127.0.0.1"
    GATEWAY_PORT                    = "4000"
    LITELLM_MASTER_KEY_SECRET_OCID  = oci_vault_secret.ai_gateway_key.id
    OPENAI_API_KEY_SECRET_OCID      = var.ai_gateway_openai_key_secret_ocid
    ANTHROPIC_API_KEY_SECRET_OCID   = var.ai_gateway_anthropic_key_secret_ocid   # Claude models
  }
}
```

- The VM's dynamic group needs `read secret-bundles` on those two secrets (Lapi's `iam.tf` already grants this for its own
  secrets).
- Port 4000 is free on the VM (Lapi uses 3000, 3001, 7687, 8000, 8080, 8081 and 8180). Nothing in Caddy or the load
  balancer points at it.
- Measured footprint: about 330 MB of memory at rest, image about 1.75 GB.
- Images: `ship-images.ps1` already sends Lapi's arm64 images to the VM over SSH; the gateway image goes the same way
  (`docker buildx build --platform linux/arm64 -f gateway/Dockerfile -t lapi-ai-gateway:0.1.0 .`).

## 2. Point Lapi at it

Lapi's model endpoint rule (`lapi_models/validation.py`) accepts only HTTPS on port 443 with a DNS hostname, so the
local `http://127.0.0.1:4000/v1` is refused today. Lapi needs one small change: a server setting
`LAPI_AI_GATEWAY_URL=http://127.0.0.1:4000/v1` that the endpoint rule accepts for the `openai-compatible` protocol, and
only that exact URL. With that in place, register a model in Lapi as:

| Field | Value |
| --- | --- |
| Provider | Another OpenAI-compatible API |
| Endpoint | `http://127.0.0.1:4000/v1` |
| Key | the gateway's own key (`LITELLM_MASTER_KEY`), never a provider key |
| Model | an alias: `chat`, `small`, `vision` or `embedding`, or a model by name: `claude-opus-5-5`, `claude-haiku-5-5`, `gpt-6.1-terra`, `gpt-4o-mini`, `text-embedding-3-small` |

Later stages replace registration with a built-in gateway client (`ai_gateway.py`), as in Aegis.

## 3. One small live test

Per Lapi's credit rule: on the existing "QA test (eval)" collection, ask at most 3 questions through a dataset mapped to
the `chat` alias (about 15,000 to 30,000 tokens each, so 45,000 to 90,000 in total), then report the tokens from the
answer Details or `/api/admin/token-usage`. If the provider refuses (429, out of credit), stop and do not retry.
