"""FASHN engine: request shape, polling, error mapping, and a full job through the API (no network)."""
import base64
from unittest import mock

from django.test import TestCase

from apps.catalog.testing import make_category, make_product
from apps.core.testing import tryon_settings

from .models import TryOnJob
from .providers import ProviderError, TryOnRequest, _load
from .providers.fashn import FashnProvider
from .tests import FakeClock, FakeSession, TryOnTestBase

JPEG = b"\xff\xd8\xff\xe0person"
PNG = b"\x89PNG\r\n\x1a\ngarment"
RESULT = b"\xff\xd8\xff\xe0result"
RESULT_URI = "data:image/jpeg;base64," + base64.b64encode(RESULT).decode()
FASHN = dict(FASHN_API_KEY="fa-key", FASHN_POLL_INTERVAL_SECONDS=2, PROVIDER_TIMEOUT_SECONDS=20)


class Resp:
    def __init__(self, status_code=200, payload=None, headers=None):
        self.status_code, self._payload, self.headers = status_code, payload, headers or {}
        self.text = str(payload)

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


def done(**extra):
    return Resp(200, {"id": "p1", "status": "completed", "output": [RESULT_URI], "error": None},
                headers={"x-fashn-credits-used": "1", **extra})


@tryon_settings(**FASHN)
class FashnProviderTests(TestCase):
    def setUp(self):
        self.clock = FakeClock()

    def provider(self, responses):
        self.session = FakeSession(responses)
        return FashnProvider(session=self.session, sleep=self.clock.sleep, clock=self.clock.time)

    def run_ok(self, category):
        provider = self.provider([Resp(200, {"id": "p1", "error": None}),
                                  Resp(200, {"id": "p1", "status": "in_queue", "error": None}),
                                  done()])
        return provider.generate(TryOnRequest(JPEG, PNG, category, "j1"))

    def test_clothes_use_v16_with_base64_in_and_out(self):
        result = self.run_ok("dresses")
        self.assertEqual((result.image, result.extension), (RESULT, "jpg"))
        self.assertEqual(result.meta, {"fashn_id": "p1", "model": "tryon-v1.6", "credits_used": "1"})

        method, url, kwargs = self.session.calls[0]
        self.assertEqual((method, url), ("POST", "https://api.fashn.ai/v1/run"))
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer fa-key")
        body = kwargs["json"]
        self.assertEqual(body["model_name"], "tryon-v1.6")
        inputs = body["inputs"]
        self.assertEqual(inputs["category"], "one-pieces")  # manto = one-piece
        self.assertTrue(inputs["model_image"].startswith("data:image/jpeg;base64,"))
        self.assertTrue(inputs["garment_image"].startswith("data:image/png;base64,"))
        self.assertTrue(inputs["return_base64"])  # privacy: output kept 60 min only
        self.assertEqual(self.session.calls[1][1], "https://api.fashn.ai/v1/status/p1")

    def test_category_mapping(self):
        for ours, theirs in (("upper_body", "tops"), ("lower_body", "bottoms")):
            self.run_ok(ours)
            self.assertEqual(self.session.calls[0][2]["json"]["inputs"]["category"], theirs)

    def test_shoes_use_try_on_max(self):
        self.run_ok("shoes")
        body = self.session.calls[0][2]["json"]
        self.assertEqual(body["model_name"], "tryon-max")
        self.assertEqual((body["inputs"]["generation_mode"], body["inputs"]["resolution"]), ("fast", "1k"))
        self.assertIn("product_image", body["inputs"])
        self.assertNotIn("category", body["inputs"])

    def test_bad_photo_is_not_retried(self):
        for name in ("PoseError", "ContentModerationError", "ImageLoadError"):
            provider = self.provider([Resp(200, {"id": "p1"}),
                                      Resp(200, {"id": "p1", "status": "failed", "error": {"name": name, "message": "x"}})])
            with self.assertRaises(ProviderError) as ctx:
                provider.generate(TryOnRequest(JPEG, PNG, "upper_body", "j1"))
            self.assertFalse(ctx.exception.retryable, name)

    def test_service_trouble_is_retried(self):
        provider = self.provider([Resp(200, {"id": "p1"}),
                                  Resp(200, {"id": "p1", "status": "failed", "error": {"name": "UnavailableError"}})])
        with self.assertRaises(ProviderError) as ctx:
            provider.generate(TryOnRequest(JPEG, PNG, "upper_body", "j1"))
        self.assertTrue(ctx.exception.retryable)
        for resp in (Resp(500, None), Resp(429, {"error": "ConcurrencyLimitExceeded"})):
            with self.assertRaises(ProviderError) as ctx:
                self.provider([resp]).generate(TryOnRequest(JPEG, PNG, "upper_body", "j1"))
            self.assertTrue(ctx.exception.retryable)

    def test_out_of_credits_and_bad_key_stop_immediately(self):
        with self.assertLogs("apps.tryon.providers.fashn", "CRITICAL"):
            with self.assertRaises(ProviderError) as ctx:
                self.provider([Resp(429, {"error": "OutOfCredits", "message": "m"})]).generate(TryOnRequest(JPEG, PNG, "dresses", "j"))
        self.assertFalse(ctx.exception.retryable)
        with self.assertRaises(ProviderError) as ctx:
            self.provider([Resp(401, {"error": "UnauthorizedAccess"})]).generate(TryOnRequest(JPEG, PNG, "dresses", "j"))
        self.assertFalse(ctx.exception.retryable)

    def test_timeout_is_retryable(self):
        provider = self.provider([Resp(200, {"id": "p1"})] + [Resp(200, {"id": "p1", "status": "processing"})] * 20)
        with self.assertRaises(ProviderError) as ctx:
            provider.generate(TryOnRequest(JPEG, PNG, "dresses", "j"))
        self.assertTrue(ctx.exception.retryable)
        self.assertLessEqual(len(self.session.calls), 12)  # 20 s / 2 s polling

    def test_missing_key_and_unknown_category_never_call_the_api(self):
        for overrides, category in (({"FASHN_API_KEY": ""}, "dresses"), ({}, "none")):
            with tryon_settings(**overrides):
                provider = self.provider([])
                with self.assertRaises(ProviderError) as ctx:
                    provider.generate(TryOnRequest(JPEG, PNG, category, "j"))
            self.assertFalse(ctx.exception.retryable)
            self.assertEqual(self.session.calls, [])


@tryon_settings(PROVIDER="apps.tryon.providers.fashn.FashnProvider", **FASHN)
class FashnEndToEndTests(TryOnTestBase):
    """A customer tries on shoes through the real API endpoints; only FASHN's HTTP is faked."""

    def setUp(self):
        super().setUp()
        _load.cache_clear()
        self.addCleanup(_load.cache_clear)

    def test_shoes_try_on_through_the_api(self):
        shoes = make_product(name="کتانی", category=make_category(name="کفش", tryon_type="shoes"))
        session = FakeSession([Resp(200, {"id": "p9"}), done()])
        with mock.patch("apps.tryon.providers.fashn.requests.Session", return_value=session), \
             mock.patch("apps.tryon.providers.fashn.time.sleep"):
            job = self.start_job(self.upload_photo(), product=shoes)
        self.assertEqual(job.data["status"], "completed", job.data)
        saved = TryOnJob.objects.get(pk=job.data["id"])
        self.assertEqual(saved.provider, "fashn")
        self.assertEqual(saved.provider_meta["model"], "tryon-max")
        self.assertEqual(saved.provider_meta["credits_used"], "1")
        self.assertEqual(session.calls[0][2]["json"]["model_name"], "tryon-max")
