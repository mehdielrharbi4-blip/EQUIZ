
from django.test import SimpleTestCase


class HealthAPITests(SimpleTestCase):

    def test_health_returns_success(self):
        response = self.client.get(
            "/api/health/",
            HTTP_ACCEPT="application/json",
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(response.json(), {
            "status": "ok",
            "service": "E-QUIZ API",
            "version": "0.1.0",
        })

    def test_health_rejects_post(self):
        response = self.client.post("/api/health/")

        self.assertEqual(response.status_code, 405)
