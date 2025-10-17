"""Local TTS endpoint using macOS 'say' to generate audio.
"""

from __future__ import annotations

import os
import tempfile
import subprocess
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

router = APIRouter()


def _which(cmd: str) -> bool:
    try:
        return subprocess.call(["which", cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0
    except Exception:
        return False


@router.post("/api/local_tts")
def local_tts(body: dict) -> Response:
    text = (body or {}).get("input") or (body or {}).get("text")
    if not text or not isinstance(text, str):
        raise HTTPException(status_code=400, detail="Missing 'input' text")

    voice = (body or {}).get("voice") or "Samantha"
    speed = (body or {}).get("speed")
    wpm = 200
    if isinstance(speed, (int, float)):
        wpm = max(100, min(400, int(200 * float(speed))))

    if not _which("say"):
        raise HTTPException(status_code=500, detail="macOS 'say' not available on this host")

    with tempfile.TemporaryDirectory(prefix="vocalis_tts_") as td:
        aiff = os.path.join(td, "out.aiff")
        wav = os.path.join(td, "out.wav")
        try:
            subprocess.run(["say", "-v", voice, "-r", str(wpm), "-o", aiff, text], check=True)
        except subprocess.CalledProcessError as e:
            raise HTTPException(status_code=500, detail=f"'say' failed: {e}")

        converted = False
        if _which("afconvert"):
            try:
                subprocess.run(["afconvert", aiff, "-f", "WAVE", "-d", "LEI16", wav], check=True)
                converted = True
            except subprocess.CalledProcessError:
                converted = False

        if not converted and _which("ffmpeg"):
            try:
                subprocess.run(["ffmpeg", "-y", "-i", aiff, "-ar", "44100", "-ac", "1", wav], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                converted = True
            except subprocess.CalledProcessError:
                converted = False

        out_path = wav if converted else aiff
        with open(out_path, "rb") as f:
            data = f.read()
        return Response(content=data, media_type="application/octet-stream")

