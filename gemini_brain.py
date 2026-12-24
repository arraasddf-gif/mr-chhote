"""Gemini dimaag: screenshot + element list dekh kar agla action decide karta hai.

Model rotation (free limit): Flash-Lite tez pehle -> Flash -> Gemma.
Ek ki limit khatm (429) to dusra khud chalega.
Key env GEMINI_API_KEY se — code me koi secret nahi.
"""
import base64
import json
import os
import re

import requests


def _clean_key():
    # Paste me aayi space/newline hatao (key kabhi print nahi karni)
    return "".join(os.environ.get("GEMINI_API_KEY", "").split())

def _safe_error(err, key=""):
    text = str(err)
    if key:
        text = text.replace(key, "[key hidden]")
    text = re.sub(r"AIza[0-9A-Za-z_\-]{10,}", "[key hidden]", text)
    text = re.sub(r"AQ\.[0-9A-Za-z_\-]{10,}", "[key hidden]", text)
    text = re.sub(r"(?i)(x-goog-api-key|api[_-]?key|key)(\s*[:=]\s*)\S+", r"\1\2[key hidden]", text)
    return text

MODELS = ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemma-4-31b-it"]
_SESSION = requests.Session()  # connection reuse = tez

SYSTEM = """Tum Mr Chhote Browser Agent ho. Tum ek asli browser chala rahe ho.
User ka task pura karna hai, ek-ek step me. Har step par tumhe page ka
screenshot aur clickable/typable elements ki numbered list milti hai.

Sirf JSON jawab do, is format me:
{"action": "click|type|scroll|goto|wait|done|ask_user",
 "element_id": <number ya null>,
 "text": "<type karne ka text ya null>",
 "url": "<goto ke liye pura URL ya null>",
 "reason": "<Hinglish me ek line: ye step kyun>"}

Niyam:
- Sirf positive, sahi kaam. Spam/fake/botting/hacking kabhi nahi.
- Password ya OTP kabhi type mat karo — wahan action "ask_user" do.
- Captcha dikhe to "ask_user" do, khud solve mat karo.
- Submit/Payment/Delete/Send wala final button dabane se pehle bhi tum
  click bol sakte ho, system user se approval lega.
- Element list me jo id hai wahi use karo, id invent mat karo.
- Task pura ho jaye to action "done" aur reason me result batao.
- Samajh na aaye ya jaankari kam ho to "ask_user" me reason me sawal likho.
- Ek baar me ek hi action."""


def _parse_action(raw: str) -> dict:
    """Model ke jawab se JSON action nikalo (code fence ho to bhi)."""
    raw = (raw or "").strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()
    m = re.search(r"\{.*\}", raw, flags=re.S)
    if not m:
        return {"action": "ask_user", "reason": f"Model ka jawab samajh nahi aaya: {raw[:200]}"}
    try:
        data = json.loads(m.group(0))
    except Exception:
        return {"action": "ask_user", "reason": f"Model ka JSON kharab tha: {raw[:200]}"}
    if data.get("action") not in ("click", "type", "scroll", "goto", "wait", "done", "ask_user"):
        data["action"] = "ask_user"
        data.setdefault("reason", "Model ne galat action diya.")
    return data


def decide(task: str, history: list, url: str, title: str,
           elements: list, screenshot_jpeg: bytes = None) -> dict:
    """Agla action decide karo. Key na ho to ask_user with saaf note."""
    key = _clean_key()
    if not key:
        return {"action": "ask_user",
                "reason": "GEMINI_API_KEY set nahi hai. README dekho — key dalo, phir task do."}

    el_lines = []
    for el in elements[:80]:
        label = (el.get("text") or el.get("placeholder") or "").strip().replace("\n", " ")[:80]
        el_lines.append(f"[{el['id']}] <{el['tag']} type={el.get('type','')}> {label}")
    prompt = (
        f"TASK: {task}\n\n"
        f"AB TAK KE STEP:\n" + ("\n".join(history[-10:]) or "(koi nahi)") + "\n\n"
        f"ABHI KA PAGE: {title}\nURL: {url}\n\n"
        f"ELEMENTS:\n" + ("\n".join(el_lines) or "(koi element nahi)") +
        "\n\nAgla ek action JSON me do."
    )

    parts = [{"text": SYSTEM + "\n\n" + prompt}]
    if screenshot_jpeg:
        parts.append({"inline_data": {
            "mime_type": "image/jpeg",
            "data": base64.b64encode(screenshot_jpeg).decode(),
        }})

    last_err = ""
    for model in MODELS:
        try:
            r = _SESSION.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                json={"contents": [{"parts": parts}],
                      "generationConfig": {"temperature": 0.2}},
                timeout=(3, 30),
            )
            if r.status_code == 429:
                last_err = f"{model} limit khatm"
                continue
            r.raise_for_status()
            text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            action = _parse_action(text)
            action["_model"] = model
            return action
        except Exception as e:
            last_err = f"{model}: {_safe_error(e, key)}"
            continue
    return {"action": "ask_user",
            "reason": f"Sab model fail/limit: {last_err}. Thodi der baad phir try karo."}
