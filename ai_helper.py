"""AI madad: Gemini rotation (Flash-Lite tez pehle -> Flash -> Gemma).
Key sirf env / st.secrets se aati hai, code me koi secret nahi.
Key na ho to editing phir bhi chalegi, sirf AI suggestion nahi milega.
"""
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


def ask(prompt, system="Tum Mr Chhote ho, sabke video/content helper. User ka naam mat lo jab tak wo khud na bataye. Hinglish me short, kaam ki baat likho.",
        timeout=30, max_tokens=2048):
    key = _clean_key()
    if not key:
        return ("GEMINI_API_KEY set nahi hai, isliye AI suggestion nahi mila. "
                "Video editing bina key ke bhi chalegi. README dekho.")
    last_err = ""
    for model in MODELS:  # ek ki limit khatm (429) to dusra model
        try:
            r = _SESSION.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                json={"contents": [{"parts": [{"text": f"{system}\n\n{prompt}"}]}],
                      "generationConfig": {"maxOutputTokens": max_tokens}},
                timeout=(3, timeout))
            if r.status_code == 429:
                last_err = f"{model} limit khatm"
                continue
            r.raise_for_status()
            text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            return text
        except Exception as e:
            last_err = f"{model}: {_safe_error(e, key)}"
            continue
    return f"Sab model fail/limit: {last_err}. Thodi der baad phir try karo."


def script(topic, minutes=1, style="Reel/Shorts"):
    words = max(40, int(minutes * 130))
    return ask(
        f"'{topic}' par {style} ke liye lagbhag {words} shabd ki Hindi script likho. "
        "Pehli 2 second me zor-daar hook, beech me suspense/kaam ki baat, aakhir me "
        "comment/follow ki line. Har hisse ke aage [PHOTO/VIDEO: kya dikhega] aur "
        "[CAPTION: screen par bada text] likho taaki editing aasan ho.",
        timeout=60, max_tokens=4096)


def hooks(topic):
    return ask(
        f"'{topic}' video ke liye 7 hook line do. Har hook 8 shabd se chhota, "
        "pehli 2 second me rokne wala, jhootha daava bilkul nahi. Number laga kar do.")


def caption_hashtags(topic, platform="Instagram Reels"):
    return ask(
        f"'{topic}' par {platform} ke liye: 1) 3 title option, 2) ek caption "
        "(2-3 line, Hinglish), 3) 10 hashtag, 4) thumbnail par likhne ke liye "
        "2-4 shabd ke 3 option. Jhoothe number/daave mat likho.")


def edit_plan(topic, seconds=30):
    return ask(
        f"'{topic}' ki {seconds} second video ki editing plan do: second-by-second "
        "kya dikhe, kahan zoom/cut/caption aaye, hook kahan, music kaisa, "
        "aakhir me kya. Table jaisi saaf list me do.")


def channel_ideas(topic=""):
    """Channel/content ke liye practical idea list (chat se seedha)."""
    return ask(
        f"Ek naye creator ke liye channel/content ideas do. Topic/niche: "
        f"'{topic or 'jo abhi chal raha hai, kam budget me ho sake'}'. Hinglish me do:\n"
        "1. 5 channel idea — naam, kiske liye, kyun chalega\n"
        "2. Har idea ke pehle 5 video ke title\n"
        "3. Kaunsa idea sabse aasan aur jaldi grow karega, kyun\n"
        "4. Pehle 7 din ka simple plan\n"
        "Jhoothe number/income ke daave bilkul nahi, practical baat karo.",
        timeout=45, max_tokens=3000)


def channel_analysis(topic=""):
    """Channel ka analysis + sudhar plan (chat se seedha)."""
    return ask(
        f"Is channel/topic ka analysis karo: '{topic}'. Hinglish me do:\n"
        "1. Channel kis baare me lagta hai, audience kaun hai\n"
        "2. Mazboot baatein (kya sahi chal raha hoga)\n"
        "3. Kamzor baatein (views kyun ruk sakte hain)\n"
        "4. Title/thumbnail/hook me sudhar — example ke saath\n"
        "5. Agle 10 video ke idea\n"
        "6. 30 din ka growth plan (roz/hafte kya post kare)\n"
        "Jo jaankari nahi di gayi, use pakka mat bolo — 'agar aisa hai to' karke likho. "
        "Jhoothe number/daave nahi.",
        timeout=45, max_tokens=3000)


def describe_image(data, mime="image/jpeg", question=""):
    """Photo dekho aur batao (chat me photo lagane par)."""
    import base64
    key = _clean_key()
    if not key:
        return "GEMINI_API_KEY set nahi hai, photo analysis nahi hoga."
    prompt = question or "Is photo me kya hai? Hinglish me batao, aur is photo se video/thumbnail ka idea bhi do."
    parts = [{"text": prompt},
             {"inline_data": {"mime_type": mime,
                              "data": base64.b64encode(data).decode()}}]
    last_err = ""
    for model in MODELS:
        try:
            r = _SESSION.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                json={"contents": [{"parts": parts}]}, timeout=(3, 45))
            if r.status_code == 429:
                last_err = f"{model} limit khatm"; continue
            r.raise_for_status()
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]
        except Exception as e:
            last_err = f"{model}: {_safe_error(e, key)}"; continue
    return f"Sab model fail/limit: {last_err}. Thodi der baad phir try karo."
