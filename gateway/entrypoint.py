"""Start the Lapi AI gateway: fill provider keys from OCI Vault, then run the LiteLLM proxy.

For every environment variable NAME_SECRET_OCID (for example OPENAI_API_KEY_SECRET_OCID), the secret's
current value is read from OCI Vault with the VM's instance principal and exported as NAME. Nothing
is written to disk, and no key is kept in Terraform, compose.yaml or Git. A variable that is already
set directly (local runs, tests) is left as it is.

The proxy listens on 127.0.0.1 only (GATEWAY_HOST / GATEWAY_PORT); it is never exposed by Caddy or the
load balancer.
"""
import base64
import os
import sys

SUFFIX = '_SECRET_OCID'


def vault_reader():
    """A function OCID -> secret text, using the instance principal (imported only when needed)."""
    import oci
    signer = oci.auth.signers.InstancePrincipalsSecurityTokenSigner()
    client = oci.secrets.SecretsClient(config={}, signer=signer)

    def read(ocid):
        bundle = client.get_secret_bundle(ocid).data
        return base64.b64decode(bundle.secret_bundle_content.content).decode('utf-8').strip()
    return read


def resolve_secrets(environ, reader=None):
    """Export NAME for each NAME_SECRET_OCID in ``environ``; returns the names it filled."""
    filled = []
    for key in sorted(environ):
        if not key.endswith(SUFFIX) or not environ[key].strip():
            continue
        name = key[:-len(SUFFIX)]
        if environ.get(name):
            continue
        reader = reader or vault_reader()
        value = reader(environ[key].strip())
        if not value:
            raise SystemExit('The Vault secret for ' + name + ' is empty.')
        environ[name] = value
        filled.append(name)
    return filled


def command(environ):
    return ['litellm', '--config', environ.get('GATEWAY_CONFIG', '/app/config.yaml'),
            '--host', environ.get('GATEWAY_HOST', '127.0.0.1'), '--port', environ.get('GATEWAY_PORT', '4000'),
            '--num_workers', environ.get('GATEWAY_WORKERS', '1')]


def main():
    environ = os.environ
    filled = resolve_secrets(environ)
    if not environ.get('LITELLM_MASTER_KEY'):
        raise SystemExit('LITELLM_MASTER_KEY is not set (directly or through LITELLM_MASTER_KEY_SECRET_OCID).')
    print('ai-gateway: keys from Vault: ' + (', '.join(filled) or 'none'), file=sys.stderr, flush=True)
    args = command(environ)
    os.execvp(args[0], args)


if __name__ == '__main__':
    main()
