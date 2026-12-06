import unittest
from unittest.mock import patch

from routers import vet


class FakeOllamaResponse:
    def raise_for_status(self):
        pass

    def json(self):
        return {"response": "A tailored response for this test."}


class FakeOllamaClient:
    last_timeout = None

    def __init__(self, *, timeout):
        self.__class__.last_timeout = timeout

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return None

    async def post(self, url, json):
        return FakeOllamaResponse()


class VetGuidanceTests(unittest.IsolatedAsyncioTestCase):
    async def test_generation_timeout_allows_local_model_cold_start(self):
        with patch("routers.vet.httpx.AsyncClient", FakeOllamaClient):
            text, source = await vet.get_ai_response("Cow has reduced appetite.")

        self.assertEqual(source, "local_model")
        self.assertEqual(text, "A tailored response for this test.")
        self.assertEqual(FakeOllamaClient.last_timeout.connect, 5.0)
        self.assertEqual(FakeOllamaClient.last_timeout.read, 120.0)


if __name__ == "__main__":
    unittest.main()
