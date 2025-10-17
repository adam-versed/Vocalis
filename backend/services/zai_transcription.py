"""Z.ai Speech-to-Text Transcription Service (OpenAI-compatible).
"""

from __future__ import annotations

import io
import logging
import time
from typing import Any, Dict, Tuple

import numpy as np
import requests

logger = logging.getLogger(__name__)


class ZaiTranscriber:
    def __init__(self, api_base: str, api_key: str, model: str, language: str = "en", timeout: int = 60) -> None:
        if not api_key:
            raise ValueError("ZaiTranscriber requires a Z.ai API key")
        self.api_base = api_base.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.language = language
        self.timeout = timeout
        self.is_processing = False

    def transcribe(self, audio: np.ndarray) -> Tuple[str, Dict[str, Any]]:
        start = time.time()
        self.is_processing = True
        try:
            audio_bytes = audio.tobytes()
            buffer = io.BytesIO(audio_bytes)
            files = {"file": ("audio.wav", buffer, "audio/wav")}
            data: Dict[str, Any] = {"model": self.model}
            if self.language:
                data["language"] = self.language
            r = requests.post(
                f"{self.api_base}/audio/transcriptions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                data=data,
                files=files,
                timeout=self.timeout,
            )
            r.raise_for_status()
            result = r.json()
            text = result.get("text", "")
            if not text and isinstance(result.get("data"), list):
                alts = result.get("data") or []
                if alts:
                    text = alts[0].get("text", "")
            return text, {
                "provider": "zai",
                "model": result.get("model", self.model),
                "processing_time": time.time() - start,
            }
        except requests.RequestException as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            msg = "rate limited or balance exhausted" if status == 429 else str(exc)
            logger.warning("Z.ai transcription error (%s): %s", status, msg)
            return "", {"error": msg, "status": status, "provider": "zai"}
        finally:
            self.is_processing = False

    def get_config(self) -> Dict[str, Any]:
        return {
            "provider": "zai",
            "api_base": self.api_base,
            "model": self.model,
            "language": self.language,
            "timeout": self.timeout,
        }

