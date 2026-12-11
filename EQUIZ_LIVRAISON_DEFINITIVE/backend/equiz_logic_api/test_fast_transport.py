import unittest
from fast_transport import transport_config, http_options, TransportConfigurationError


class TransportTests(unittest.TestCase):
    def test_local(self):
        self.assertEqual(transport_config({'EQUIZ_FAST_GATEWAY_URL':'http://127.0.0.1:31415/v1/'}), ('http://127.0.0.1:31415/v1', None))

    def test_cloud(self):
        host='equiz-pc.example-tailnet.ts.net'
        self.assertEqual(transport_config({'EQUIZ_FAST_GATEWAY_URL':f'https://{host}/v1','EQUIZ_FAST_TAILSCALE_HOST':host}), (f'https://{host}/v1','http://127.0.0.1:1055'))
        self.assertEqual(http_options('http://127.0.0.1:1055'),dict(trust_env=False, follow_redirects=False, verify=True, proxy='http://127.0.0.1:1055'))

    def test_reject_unpinned_and_invalid_urls(self):
        host='equiz-pc.example-tailnet.ts.net'
        for url in ('', 'http://freellmapi.railway.internal:3001/v1', 'https://example.com/v1',
                    f'http://{host}/v1', f'https://other.example-tailnet.ts.net/v1',
                    f'https://{host}.evil.com/v1', f'https://user@{host}/v1',
                    f'https://{host}/v1?secret=x',f'https://{host}/v1#x',f'https://{host}:8443/v1',
                    f'https://{host}/admin','http://127.0.0.1:80/v1','http://127.0.0.1:31415/v1/../admin'):
            with self.subTest(url=url), self.assertRaises(TransportConfigurationError):
                transport_config({'EQUIZ_FAST_GATEWAY_URL':url,'EQUIZ_FAST_TAILSCALE_HOST':host})

    def test_no_default_or_pinless_cloud(self):
        for env in ({}, {'EQUIZ_FAST_GATEWAY_URL':'https://equiz-pc.example-tailnet.ts.net/v1'}):
            with self.assertRaises(TransportConfigurationError):transport_config(env)

    def test_httpx_options_supported(self):
        import httpx
        with httpx.Client(**http_options('http://127.0.0.1:1055')):
            pass

if __name__=='__main__':unittest.main()
