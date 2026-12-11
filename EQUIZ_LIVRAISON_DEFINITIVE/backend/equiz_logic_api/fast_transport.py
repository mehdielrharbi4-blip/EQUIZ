"""FAST gateway routing: local desktop or a pinned private Tailscale Serve URL."""
import os
import re
from urllib.parse import urlsplit


class TransportConfigurationError(ValueError):
    pass


def transport_config(env=None):
    env = os.environ if env is None else env
    raw = env.get('EQUIZ_FAST_GATEWAY_URL', '')
    if not raw or raw != raw.strip():
        raise TransportConfigurationError('private_gateway_required')
    try:
        url = urlsplit(raw)
        host, port = url.hostname, url.port
    except ValueError:
        raise TransportConfigurationError('private_gateway_required') from None
    if url.username is not None or url.password is not None or url.query or url.fragment or url.path not in ('/v1', '/v1/'):
        raise TransportConfigurationError('private_gateway_required')
    if host in ('127.0.0.1', 'localhost') and url.scheme == 'http' and port == 31415:
        if url.netloc not in ('127.0.0.1:31415', 'localhost:31415'):
            raise TransportConfigurationError('private_gateway_required')
        return raw.rstrip('/'), None
    # The proxy is deliberately fixed to a local tailscaled process. No generic
    # proxy override or broad .ts.net allowlist. TLS verification remains on.
    pinned = env.get('EQUIZ_FAST_TAILSCALE_HOST', '')
    if (url.scheme == 'https' and host == pinned and
            re.fullmatch(r'[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.ts\.net', pinned)
            and port in (None, 443) and url.netloc in (pinned, pinned + ':443')):
        return raw.rstrip('/'), 'http://127.0.0.1:1055'
    raise TransportConfigurationError('private_gateway_required')


def http_options(proxy):
    options = dict(trust_env=False, follow_redirects=False, verify=True)
    if proxy is not None:
        options['proxy'] = proxy
    return options
