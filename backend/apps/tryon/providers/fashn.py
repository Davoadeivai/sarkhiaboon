"""
FASHN API engine (ready-made, commercially licensed try-on service).
Docs: https://docs.fashn.ai  — POST /v1/run -> prediction id -> poll GET /v1/status/<id>.

Two FASHN models behind one account:
  * clothes (upper_body / lower_body / dresses) -> FASHN_CLOTHING_MODEL, default "tryon-v1.6"
  * shoes                                      -> FASHN_SHOES_MODEL,   default "tryon-max"
    (Try-On Max also dresses shoes, bags, hats and jewelry; it is in Preview.)

Privacy: both images are sent inline as base64 data URIs and the result is
requested as base64 (return_base64). FASHN then deletes the inputs as soon as
processing ends and keeps the output for at most 60 minutes; it does not
train on customer content (FASHN "Data retention & privacy", Nov 2026).

Billing: failed predictions cost nothing; the credits a prediction used are
recorded on the job (x-fashn-credits-used) so the real cost per try-on can be
reported.
"""
import base64
import binascii
import logging
import time

import requests
from django.conf import settings

from .base import ProviderError, TryOnProvider, TryOnRequest, TryOnResult

logger = logging.getLogger(__name__)

# Our try-on types -> FASHN v1.6 garment categories
CLOTHING_CATEGORIES = {"upper_body": "tops", "lower_body": "bottoms", "dresses": "one-pieces"}

# Runtime errors (status "failed"): the input itself is the problem -> do not retry
INPUT_ERRORS = {"ImageLoadError", "ContentModerationError", "InputValidationError", "PoseError"}
# 429 bodies that a retry a few seconds later can fix
RETRYABLE_429 = {"RateLimitExceeded", "ConcurrencyLimitExceeded"}


def _data_uri(image: bytes) -> str:
    if image[:8] == b"\x89PNG\r\n\x1a\n":
        mime = "image/png"
    elif image[:4] == b"RIFF" and image[8:12] == b"WEBP":
        mime = "image/webp"
    else:
        mime = "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(image).decode()}"


class FashnProvider(TryOnProvider):
    name = "fashn"
    supported_categories = ("upper_body", "lower_body", "dresses", "shoes")

    def __init__(self, session=None, sleep=time.sleep, clock=time.monotonic):
        cfg = settings.TRYON
        self.api_key = cfg["FASHN_API_KEY"]
        self.base_url = cfg["FASHN_BASE_URL"].rstrip("/")
        self.poll_interval = cfg["FASHN_POLL_INTERVAL_SECONDS"]
        self.timeout = cfg["PROVIDER_TIMEOUT_SECONDS"]
        self.cfg = cfg
        self.session = session or requests.Session()
        self._sleep = sleep
        self._clock = clock

    # -- HTTP -----------------------------------------------------------------
    def _call(self, method, path, **kwargs):
        try:
            response = self.session.request(
                method, f"{self.base_url}/{path}", timeout=30,
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                **kwargs,
            )
        except requests.RequestException as exc:
            raise ProviderError(f"FASHN network error: {exc}", retryable=True) from exc
        try:
            body = response.json()
        except ValueError:
            body = None
        error = body.get("error") if isinstance(body, dict) else None

        if response.status_code == 401:
            raise ProviderError("FASHN rejected the API key (FASHN_API_KEY).", retryable=False)
        if response.status_code == 429:
            if error == "OutOfCredits":
                # Every try-on will fail until someone tops up: make it loud in the logs.
                logger.critical("FASHN account is out of credits — try-ons are failing until it is recharged.")
                raise ProviderError("FASHN: out of credits.", retryable=False)
            raise ProviderError(f"FASHN busy ({error or 'HTTP 429'}).", retryable=error in RETRYABLE_429 or error is None)
        if response.status_code >= 500:
            raise ProviderError(f"FASHN HTTP {response.status_code}", retryable=True)
        if response.status_code >= 400:
            raise ProviderError(f"FASHN HTTP {response.status_code}: {error} {body}", retryable=False)
        if body is None:
            raise ProviderError("FASHN returned invalid JSON.", retryable=True)
        return body, getattr(response, "headers", {}) or {}

    # -- request body -----------------------------------------------------------
    def _payload(self, request: TryOnRequest):
        cfg = self.cfg
        person, garment = _data_uri(request.person_image), _data_uri(request.garment_image)
        if request.category == "shoes":
            model = cfg["FASHN_SHOES_MODEL"]
            inputs = {
                "model_image": person,
                "product_image": garment,
                "generation_mode": cfg["FASHN_MAX_MODE"],
                "resolution": cfg["FASHN_MAX_RESOLUTION"],
            }
        else:
            model = cfg["FASHN_CLOTHING_MODEL"]
            inputs = {
                "model_image": person,
                "garment_image": garment,
                "category": CLOTHING_CATEGORIES[request.category],
                "garment_photo_type": cfg["FASHN_GARMENT_PHOTO_TYPE"],
                "mode": cfg["FASHN_MODE"],
                "moderation_level": cfg["FASHN_MODERATION_LEVEL"],
            }
        inputs.update({"output_format": cfg["FASHN_OUTPUT_FORMAT"], "return_base64": True})
        return model, {"model_name": model, "inputs": inputs}

    def _decode_output(self, output):
        first = (output or [None])[0]
        if not isinstance(first, str):
            raise ProviderError("FASHN output is empty.", retryable=True)
        if first.startswith("data:"):
            header, _, data = first.partition(",")
            try:
                image = base64.b64decode(data, validate=True)
            except binascii.Error as exc:
                raise ProviderError("FASHN output is not valid base64.", retryable=True) from exc
            ext = header.split(";")[0].removeprefix("data:image/")
        else:  # a CDN URL (if base64 output is ever turned off)
            try:
                response = self.session.request("GET", first, timeout=30)
            except requests.RequestException as exc:
                raise ProviderError(f"Could not download FASHN output: {exc}", retryable=True) from exc
            if response.status_code != 200:
                raise ProviderError(f"FASHN output download HTTP {response.status_code}", retryable=True)
            image, ext = response.content, first.rsplit(".", 1)[-1].split("?")[0]
        return image, {"jpeg": "jpg"}.get(ext.lower(), ext.lower())

    # -- main entry point --------------------------------------------------------
    def generate(self, request: TryOnRequest) -> TryOnResult:
        if not self.api_key:
            raise ProviderError("FASHN_API_KEY is not configured.", retryable=False)
        if not self.supports(request.category):
            raise ProviderError(f"Category '{request.category}' is not supported by FASHN.", retryable=False)

        model, payload = self._payload(request)
        started = self._clock()
        submitted, _ = self._call("POST", "run", json=payload)
        prediction_id = submitted.get("id")
        if not prediction_id:
            raise ProviderError(f"FASHN did not return a prediction id: {submitted}", retryable=True)

        deadline = started + self.timeout
        while True:
            if self._clock() >= deadline:
                # FASHN has no cancel endpoint; the prediction finishes on their side.
                raise ProviderError(f"FASHN prediction {prediction_id} timed out after {self.timeout}s", retryable=True)
            self._sleep(self.poll_interval)
            status, headers = self._call("GET", f"status/{prediction_id}")
            state = status.get("status")
            if state == "completed":
                break
            if state == "failed":
                err = status.get("error") or {}
                name, message = err.get("name", "Unknown"), err.get("message", "")
                raise ProviderError(f"FASHN {name}: {message}", retryable=name not in INPUT_ERRORS)

        image, extension = self._decode_output(status.get("output"))
        credits = headers.get("x-fashn-credits-used")
        return TryOnResult(
            image=image,
            extension=extension,
            inference_seconds=round(self._clock() - started, 2),
            meta={"fashn_id": prediction_id, "model": model, "credits_used": credits},
        )
