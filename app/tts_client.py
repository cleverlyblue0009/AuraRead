# tts_client.py
import os
from pathlib import Path
import requests

AUDIO_DIR = Path("output/audio")
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

def synthesize_text_to_speech_azure(text: str, filename: str):
    key = os.getenv("AZURE_TTS_KEY")
    endpoint = os.getenv("AZURE_TTS_ENDPOINT")
    if not key or not endpoint:
        raise RuntimeError("AZURE_TTS_KEY and AZURE_TTS_ENDPOINT must be set for Azure TTS")

    ssml = f"""
    <speak version='1.0' xml:lang='en-US'>
      <voice name='en-US-JennyNeural'>{text}</voice>
    </speak>
    """.strip()

    url = f"{endpoint.rstrip('/')}/cognitiveservices/v1"
    headers = {
        "Ocp-Apim-Subscription-Key": key,
        "Content-Type": "application/ssml+xml",
        "X-Microsoft-OutputFormat": "audio-16khz-128kbitrate-mono-mp3"
    }
    r = requests.post(url, headers=headers, data=ssml.encode("utf-8"), timeout=30)
    if r.status_code not in (200,201):
        raise RuntimeError(f"Azure TTS failed: {r.status_code} {r.text}")
    out_path = AUDIO_DIR / filename
    with open(out_path, "wb") as f:
        f.write(r.content)
    return str(out_path)

def synthesize_text_to_speech_fallback(text: str, filename: str):
    # dev fallback using gTTS
    try:
        from gtts import gTTS
    except Exception as e:
        raise RuntimeError("gTTS not available: " + str(e))
    out_path = AUDIO_DIR / filename
    tts = gTTS(text)
    tts.save(str(out_path))
    return str(out_path)

def synthesize_text_to_speech(text: str, filename: str):
    provider = os.getenv("TTS_PROVIDER", "azure").lower()
    if provider == "azure":
        try:
            return synthesize_text_to_speech_azure(text, filename)
        except Exception as e:
            # log but fallback
            print("Azure TTS failed, falling back to gTTS:", e)
            return synthesize_text_to_speech_fallback(text, filename)
    else:
        return synthesize_text_to_speech_fallback(text, filename)
