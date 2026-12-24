"""Free agent core: Gemini rotation + memory. No secrets in code - key from env.

Speed ke liye:
- Sabse tez model (Flash-Lite) pehle, phir Flash, phir Gemma.
- Chat streaming (streamGenerateContent SSE) — jawab shabd-shabd aata hai,
  poora jawab banne ka intezaar nahi.
- Chhota timeout, taaki atka model jaldi chhod kar dusra try ho.
- 'hlo/hello' jaise simple salaam ka jawab bina API call, turant.
- Jawab me model ka naam nahi lagta.
"""
import os, re, json, sqlite3, requests, datetime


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

# Tez pehle: Flash-Lite (sabse fast) -> Flash -> Gemma
MODELS = ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemma-4-31b-it"]
DB = os.path.join(os.path.dirname(__file__), "memory.db")
_SESSION = requests.Session()  # connection reuse = har call tez

# Simple salaam — API call ki zaroorat hi nahi, turant jawab
_GREETINGS = {
    "hlo", "hello", "hi", "hey", "hii", "hiii", "helo", "namaste",
    "namaskar", "assalamualaikum", "assalamu alaikum", "salaam", "salam",
    "ram ram", "jai shree ram", "good morning", "good evening",
    "good afternoon", "kaise ho", "kese ho", "kya haal hai",
    "kya hal hai", "aur bhai", "bolo bhai",
}

def _instant_reply(prompt):
    """Simple salaam ho to turant jawab, warna None (API chalega)."""
    p = re.sub(r"[^a-z ]", "", (prompt or "").strip().lower())
    p = " ".join(p.split())
    if p in _GREETINGS:
        return "Hello! Main Mr Chhote hoon. Boliye kya karna hai — video edit, script, channel idea, ya awaaz?"
    return None

def db():
    c = sqlite3.connect(DB)
    c.execute("CREATE TABLE IF NOT EXISTS memory(id INTEGER PRIMARY KEY, ts TEXT, role TEXT, text TEXT)")
    return c

def remember(role, text):
    c = db(); c.execute("INSERT INTO memory(ts,role,text) VALUES(?,?,?)",
                        (datetime.datetime.now().isoformat(), role, text)); c.commit(); c.close()

def _remember(prompt, reply, history):
    # history diya gaya = chat app khud permanent save kar raha hai
    if history is None:
        remember("user", prompt); remember("agent", reply)

def recall(limit=20):
    c = db(); rows = c.execute("SELECT role,text FROM memory ORDER BY id DESC LIMIT ?", (limit,)).fetchall(); c.close()
    return list(reversed(rows))

def _contents(prompt, history):
    """Gemini ko poori pichli baat sahi role ke saath bhejo.

    history = [{"role": "user"/"assistant", "text": ...}, ...]
    (ya purane (role, text) tuple). Aakhri 20 message, har ek 2000 akshar.
    """
    msgs = []
    for m in (history or []):
        if isinstance(m, dict):
            role, text = m.get("role", "user"), m.get("text", "")
        else:
            role, text = m[0], m[1]
        text = (text or "").strip()
        if not text:
            continue
        role = "model" if role in ("assistant", "agent", "model") else "user"
        if msgs and msgs[-1][0] == role:  # lagatar ek hi role jod do
            msgs[-1] = (role, msgs[-1][1] + "\n" + text[:2000])
        else:
            msgs.append((role, text[:2000]))
    # Caller ne current prompt history me bhi dal diya ho to dohra mat bhejo
    if msgs and msgs[-1][0] == "user" and msgs[-1][1].strip() == (prompt or "").strip():
        msgs.pop()
    msgs = msgs[-20:]
    while msgs and msgs[0][0] != "user":  # baat user se shuru honi chahiye
        msgs.pop(0)
    contents = [{"role": r, "parts": [{"text": t}]} for r, t in msgs]
    contents.append({"role": "user", "parts": [{"text": prompt}]})
    return contents

def _payload(prompt, system, max_tokens, history=None):
    if history is None:  # purana tareeka: local memory.db se pichli baat
        history = [{"role": r, "text": t} for r, t in recall(10)]
    return {"systemInstruction": {"parts": [{"text": system}]},
            "contents": _contents(prompt, history),
            "generationConfig": {"maxOutputTokens": max_tokens,
                                 "temperature": 0.7}}

def ask_stream(prompt, history=None, system="Tum Mr Chhote ho, sabke dost aur helper. User ka naam mat lo jab tak wo khud na bataye. Hinglish me short, kaam ki baat karo. Video edit, channel idea/analysis, script, awaaz jaise kaam chat se hi hote hain — photo/video ke liye neeche + button se file lagane ko bolo."):
    """Streaming jawab: text ke tukde (chunks) yield karta hai.

    Pehla shabd jaldi dikhta hai, isliye speed tez lagti hai.
    Ek model fail/limit ho to dusra khud try hota hai (sirf tab,
    jab abhi tak kuch yield na hua ho).
    """
    instant = _instant_reply(prompt)
    if instant:  # salaam yaad rakhne ki zaroorat nahi — bilkul turant
        yield instant
        return
    key = _clean_key()
    if not key:
        yield "GEMINI_API_KEY set nahi hai. README dekho."
        return
    payload = _payload(prompt, system, 1024, history)
    last_err = ""
    for model in MODELS:  # tez pehle; limit khatm (429) to dusra model
        got = []
        try:
            r = _SESSION.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent",
                params={"alt": "sse"},
                headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                json=payload, timeout=(3, 20), stream=True)
            if r.status_code == 429:
                last_err = f"{model} limit khatm"; continue
            r.raise_for_status()
            for line in r.iter_lines(decode_unicode=True):
                if not line or not line.startswith("data:"):
                    continue
                try:
                    chunk = json.loads(line[5:].strip())
                    text = chunk["candidates"][0]["content"]["parts"][0]["text"]
                except Exception:
                    continue
                if text:
                    got.append(text)
                    yield text
            if got:
                _remember(prompt, "".join(got), history)
                return
            last_err = f"{model} khaali jawab"
        except Exception as e:
            if got:  # aadha jawab aa chuka — wahi rakho, dusra model mat chalao
                _remember(prompt, "".join(got), history)
                return
            last_err = f"{model}: {_safe_error(e, key)}"; continue
    yield f"Sab model fail/limit: {last_err}. Thodi der baad phir try karo."

def ask(prompt, history=None, system="Tum Mr Chhote ho, sabke dost aur helper. User ka naam mat lo jab tak wo khud na bataye. Hinglish me short, kaam ki baat karo. Video edit, channel idea/analysis, script, awaaz jaise kaam chat se hi hote hain — photo/video ke liye neeche + button se file lagane ko bolo.",
        timeout=25, max_tokens=1024):
    instant = _instant_reply(prompt)
    if instant:
        return instant
    key = _clean_key()
    if not key:
        return "GEMINI_API_KEY set nahi hai. README dekho."
    payload = _payload(prompt, system, max_tokens, history)
    last_err = ""
    for model in MODELS:  # tez pehle; limit khatm (429) to dusra model
        try:
            r = _SESSION.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                json=payload, timeout=(3, timeout))
            if r.status_code == 429:
                last_err = f"{model} limit khatm"; continue
            r.raise_for_status()
            text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            _remember(prompt, text, history)
            return text
        except Exception as e:
            last_err = f"{model}: {_safe_error(e, key)}"; continue
    return f"Sab model fail/limit: {last_err}. Thodi der baad phir try karo."

def script(topic, minutes=5):
    words = minutes * 130
    return ask(f"'{topic}' par {minutes} minute ki Hindi news storytelling script likho, "
               f"lagbhag {words} shabd, hook se shuru, beech me suspense, aakhir me subscribe line. "
               f"Har hisse ke aage [PHOTO: kya photo lagegi] likho taaki photo narration se match ho.",
               history=[], timeout=60, max_tokens=4096)
