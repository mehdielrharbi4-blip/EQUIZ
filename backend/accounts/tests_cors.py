from django.test import SimpleTestCase, override_settings


@override_settings(ALLOWED_HOSTS=["testserver"])
class CorsSecurityTests(SimpleTestCase):
    endpoint = "/api/auth/me/"

    def preflight(self, origin):
        return self.client.options(
            self.endpoint,
            HTTP_ORIGIN=origin,
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="GET",
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS=(
                "authorization,content-type"
            ),
        )

    def test_localhost(self):
        origin = "http://localhost:3000"
        response = self.preflight(origin)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get("Access-Control-Allow-Origin"),
            origin,
        )
        self.assertIn(
            "authorization",
            response.get(
                "Access-Control-Allow-Headers", ""
            ).lower(),
        )

    def test_loopback(self):
        origin = "http://127.0.0.1:3000"
        response = self.preflight(origin)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get("Access-Control-Allow-Origin"),
            origin,
        )

    def test_untrusted_origin(self):
        response = self.preflight(
            "https://untrusted.example"
        )

        self.assertNotIn(
            "Access-Control-Allow-Origin", response
        )

    def test_jwt_required(self):
        response = self.client.get(
            self.endpoint,
            HTTP_ORIGIN="http://127.0.0.1:3000",
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.get("Access-Control-Allow-Origin"),
            "http://127.0.0.1:3000",
        )
