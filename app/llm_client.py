# llm_client.py
import os
import requests
import json

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

def generate_insights_from_sections(sections, persona="", job=""):
    """
    sections: list of text snippets (strings)
    returns a dict with keys: key_insights, did_you_know, contradictions, connections
    """
    prompt = "You are a helpful summarizer. For the following sections, produce JSON with keys: key_insights (list), did_you_know (list), contradictions (list), connections (list). Keep each item short (1-2 sentences). Input sections:\n\n"
    for i, s in enumerate(sections, start=1):
        prompt += f"SECTION {i}:\n{s}\n\n"
    prompt += f"\nPersona: {persona}\nJob: {job}\n\nReturn valid JSON only."

    if GEMINI_API_KEY:
        url = os.getenv("GEMINI_ENDPOINT") or "https://api.example-gemini/v1/generate"  # replace if you have endpoint
        headers = {"Authorization": f"Bearer {GEMINI_API_KEY}", "Content-Type": "application/json"}
        body = {"prompt": prompt, "max_output_tokens": 800, "temperature": 0.2}
        try:
            r = requests.post(url, headers=headers, json=body, timeout=30)
            r.raise_for_status()
            txt = r.json().get("text") or r.text
            # try parse JSON
            try:
                return json.loads(txt)
            except Exception:
                return {"raw": txt}
        except Exception as e:
            return {"error": str(e)}
    else:
        # dev fallback
        return {
            "key_insights": ["(dev) no GEMINI_API_KEY set — enable to get real insights"],
            "did_you_know": [],
            "contradictions": [],
            "connections": []
        }
