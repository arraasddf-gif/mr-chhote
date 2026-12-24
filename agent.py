"""Free agent core: Gemini rotation + memory. No secrets in code - key from env."""
import os, sqlite3, requests, datetime

MODELS = ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemma-4-31b-it"]  # smart -> lite -> gemma
DB = os.path.join(os.path.dirname(__file__), "memory.db")

def db():
    c = sqlite3.connect(DB)
    c.execute("CREATE TABLE IF NOT EXISTS memory(id INTEGER PRIMARY KEY, ts TEXT, role TEXT, text TEXT)")
    return c

def remember(role, text):
    c = db(); c.execute("INSERT INTO memory(ts,role,text) VALUES(?,?,?)",
                        (datetime.datetime.now().isoformat(), role, text)); c.commit(); c.close()

def recall(limit=20):
    c = db(); rows = c.execute("SELECT role,text FROM memory ORDER BY id DESC LIMIT ?", (limit,)).fetchall(); c.close()
    return list(reversed(rows))

def ask(prompt, system="Tum Mr Chhote, Abdul ke helper agent ho. Hinglish me short jawab do."):
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        return "GEMINI_API_KEY set nahi hai. README dekho."
    history = "\n".join(f"{r}: {t}" for r, t in recall(10))
    full = f"{system}\n\nPichli baat:\n{history}\n\nUser: {prompt}"
    last_err = ""
    for model in MODELS:  # ek ki limit khatm (429) to dusra model
        try:
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                json={"contents": [{"parts": [{"text": full}]}]}, timeout=60)
            if r.status_code == 429:
                last_err = f"{model} limit khatm"; continue
            r.raise_for_status()
            text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            remember("user", prompt); remember("agent", text)
            return f"[{model}]\n{text}"
        except Exception as e:
            last_err = f"{model}: {e}"; continue
    return f"Sab model fail/limit: {last_err}. Kal phir try karo ya paid key lo."

def script(topic, minutes=5):
    words = minutes * 130
    return ask(f"'{topic}' par {minutes} minute ki Hindi news storytelling script likho, "
               f"lagbhag {words} shabd, hook se shuru, beech me suspense, aakhir me subscribe line. "
               f"Har hisse ke aage [PHOTO: kya photo lagegi] likho taaki photo narration se match ho.")
