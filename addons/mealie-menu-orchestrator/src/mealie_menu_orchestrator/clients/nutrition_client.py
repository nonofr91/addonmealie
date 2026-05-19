"""Client for communicating with Nutrition Advisor API."""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

import httpx

logger = logging.getLogger(__name__)


class NutritionClient:
    """REST client for Nutrition Advisor API."""

    def __init__(self, base_url: str, api_key: Optional[str] = None, timeout: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["X-Addon-Key"] = api_key
        self._client = httpx.Client(timeout=timeout, headers=headers)
        self._cache: dict[str, Optional[dict]] = {}
        # Circuit breaker state
        self._failure_count = 0
        self._last_failure_time = 0.0
        self._circuit_open_until = 0.0
        self._max_failures = 3
        self._circuit_timeout = 60.0

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "NutritionClient":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def _is_circuit_open(self) -> bool:
        """Check if circuit breaker is open."""
        if time.time() < self._circuit_open_until:
            return True
        if self._circuit_open_until > 0:
            logger.info("Circuit breaker reset after timeout")
            self._circuit_open_until = 0
            self._failure_count = 0
        return False

    def _record_failure(self) -> None:
        """Record a failure and potentially open circuit."""
        self._failure_count += 1
        self._last_failure_time = time.time()
        if self._failure_count >= self._max_failures:
            self._circuit_open_until = time.time() + self._circuit_timeout
            logger.warning("Circuit breaker opened after %d failures", self._failure_count)

    def _record_success(self) -> None:
        """Record a success and reset circuit."""
        if self._failure_count > 0:
            logger.info("Circuit breaker reset after success")
        self._failure_count = 0
        self._circuit_open_until = 0

    def get_status(self) -> Optional[dict]:
        """Get nutrition advisor status."""
        if self._is_circuit_open():
            logger.warning("Circuit breaker open, skipping nutrition status check")
            return None
        try:
            resp = self._client.get(f"{self.base_url}/status")
            resp.raise_for_status()
            self._record_success()
            return resp.json()
        except (httpx.HTTPStatusError, httpx.TransportError, httpx.TimeoutException) as exc:
            self._record_failure()
            logger.warning("Failed to get nutrition status: %s", exc)
            return None

    def get_recipe_nutrition(self, slug: str) -> Optional[dict]:
        """Get nutrition data for a specific recipe."""
        if slug in self._cache:
            return self._cache[slug]
        if self._is_circuit_open():
            logger.warning("Circuit breaker open, skipping nutrition fetch for %s", slug)
            return None
        try:
            resp = self._client.post(f"{self.base_url}/nutrition/recipe/{slug}")
            resp.raise_for_status()
            result: Optional[dict] = resp.json()
            self._record_success()
        except (httpx.HTTPStatusError, httpx.TransportError, httpx.TimeoutException) as exc:
            self._record_failure()
            logger.warning("Failed to get nutrition for recipe %s: %s", slug, exc)
            result = None
        self._cache[slug] = result
        return result

    def scan_recipes(self) -> Optional[dict]:
        """Scan Mealie recipes for missing nutrition data."""
        if self._is_circuit_open():
            logger.warning("Circuit breaker open, skipping recipe scan")
            return None
        try:
            resp = self._client.get(f"{self.base_url}/nutrition/scan")
            resp.raise_for_status()
            self._record_success()
            return resp.json()
        except (httpx.HTTPStatusError, httpx.TransportError, httpx.TimeoutException) as exc:
            self._record_failure()
            logger.warning("Failed to scan recipes: %s", exc)
            return None

    def get_profiles(self) -> Optional[dict]:
        """Get household profiles."""
        if self._is_circuit_open():
            logger.warning("Circuit breaker open, skipping profiles fetch")
            return None
        try:
            resp = self._client.get(f"{self.base_url}/profiles")
            resp.raise_for_status()
            self._record_success()
            return resp.json()
        except (httpx.HTTPStatusError, httpx.TransportError, httpx.TimeoutException) as exc:
            self._record_failure()
            logger.warning("Failed to get profiles: %s", exc)
            return None
