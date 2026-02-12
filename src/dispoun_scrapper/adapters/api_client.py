from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class APIClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        *,
        timeout: int = 300,
        max_retries: int = 3,
        user_agent: str = "DispoUn-Scrapper/1.0",
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries
        self.client = httpx.Client(
            base_url=self.base_url,
            headers={
                "X-API-KEY": self.api_key,
                "User-Agent": user_agent,
            },
            timeout=httpx.Timeout(timeout),
            follow_redirects=True,
        )

    def close(self) -> None:
        self.client.close()

    def _request_with_retry(self, method: str, url: str, **kwargs) -> httpx.Response:
        retry_statuses = {429, 500, 502, 503, 504}
        last_exc: Exception | None = None

        for attempt in range(1, self.max_retries + 1):
            try:
                resp = self.client.request(method, url, **kwargs)

                if resp.status_code in retry_statuses and attempt < self.max_retries:
                    backoff = min(2 ** (attempt - 1), 8)
                    logger.warning(
                        f"Reintento {attempt}/{self.max_retries} por status {resp.status_code}"
                    )
                    time.sleep(backoff)
                    continue

                resp.raise_for_status()
                return resp
            except (httpx.TimeoutException, httpx.NetworkError, httpx.HTTPStatusError) as e:
                last_exc = e
                if attempt >= self.max_retries:
                    raise
                backoff = min(2 ** (attempt - 1), 8)
                logger.warning(f"Reintento {attempt}/{self.max_retries} por error: {e}")
                time.sleep(backoff)

        assert last_exc is not None
        raise last_exc

    def actualizar_horarios(self, horarios: list[dict[str, Any]]) -> dict[str, Any]:
        url = "/scrapper/horarios/actualizar"
        logger.info(f"Enviando {len(horarios)} horarios a {self.base_url}{url}")
        resp = self._request_with_retry("POST", url, json=horarios)
        return resp.json()

    def upload_log(self, log_path: Path) -> dict[str, Any]:
        url = "/scrapper/upload-file"
        with log_path.open("rb") as f:
            files = {"file": (log_path.name, f, "text/plain")}
            resp = self._request_with_retry("POST", url, files=files)
        return resp.json()

    def health_check(self) -> dict[str, Any]:
        resp = self._request_with_retry("GET", "/scrapper/health", timeout=10.0)
        return resp.json()
