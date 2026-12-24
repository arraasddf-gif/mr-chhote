"""Voice Studio engine: free edge-tts, 4 ladies + 4 gents, style/tone presets."""
import asyncio, os, re, tempfile

VOICES = {
    # Ladies (4)
    "👩 Swara — Hindi (ladies)": "hi-IN-SwaraNeural",
    "👩 Neerja — Indian English/Hindi (ladies)": "en-IN-NeerjaNeural",
    "👩 Gul — Urdu/Hindi (ladies)": "ur-IN-GulNeural",
    "👩 Aarohi — Marathi/Hindi (ladies)": "mr-IN-AarohiNeural",
    # Gents (4)
    "👨 Madhur — Hindi (gents)": "hi-IN-MadhurNeural",
    "👨 Prabhat — Indian English/Hindi (gents)": "en-IN-PrabhatNeural",
    "👨 Salman — Urdu/Hindi (gents)": "ur-IN-SalmanNeural",
    "👨 Manohar — Marathi/Hindi (gents)": "mr-IN-ManoharNeural",
}

# style: rate %, pitch Hz offset
STYLES = {
    "🎙️ Storytelling (kahani)": {"rate": -8, "pitch": -4, "pause": 1.4},
    "📰 News (khabar)": {"rate": 4, "pitch": 2, "pause": 0.7},
    "📱 Normal Vlog": {"rate": 2, "pitch": 4, "pause": 0.8},
    "😢 Emotional": {"rate": -14, "pitch": -8, "pause": 1.8},
    "⚡ Energetic / Reel Hook": {"rate": 12, "pitch": 8, "pause": 0.5},
    "🤖 Auto — text ke matlab se": None,
}

NEWS_WORDS = ["khabar","samachar","breaking","sarkar","mantri","chunav","police","jila","pradesh","नमस्कार","खबर","सरकार","चुनाव","पुलिस","मंत्री","बुलेटिन"]
STORY_WORDS = ["ek tha","kahani","raja","gaon","एक था","कहानी","राजा","गाँव","जंगल","चिंटू","बच्चा"]
EMO_WORDS = ["dukh","rona","maa","sapna","mehnat","दुख","माँ","सपना","मेहनत","आँसू","हार","संघर्ष","emotional"]
VLOG_WORDS = ["dosto","hello guys","vlog","aaj hum","दोस्तों","आज हम","चैनल","subscribe"]

def detect_style(text):
    t = text.lower()
    scores = {"📰 News (khabar)":0,"🎙️ Storytelling (kahani)":0,"😢 Emotional":0,"📱 Normal Vlog":0}
    for w in NEWS_WORDS:
        if w in t: scores["📰 News (khabar)"] += 1
    for w in STORY_WORDS:
        if w in t: scores["🎙️ Storytelling (kahani)"] += 1
    for w in EMO_WORDS:
        if w in t: scores["😢 Emotional"] += 1
    for w in VLOG_WORDS:
        if w in t: scores["📱 Normal Vlog"] += 1
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "🎙️ Storytelling (kahani)"

def add_pauses(text, factor):
    """Sentence ke baad pause badao/chhota karo (style ke hisab se)."""
    if factor <= 0.8:
        return text
    return re.sub(r"([।.!?])\s+", r"\1 ... ", text)

async def _synth(text, voice, rate, pitch, out):
    import edge_tts
    rate_s = f"{rate:+d}%"; pitch_s = f"{pitch:+d}Hz"
    comm = edge_tts.Communicate(text, voice, rate=rate_s, pitch=pitch_s)
    await comm.save(out)

def _gtts_fallback(text, voice_label, rate, pitch, out):
    """edge-tts band ho to Google TTS + ffmpeg pitch/speed se alag awaaz."""
    import subprocess
    from gtts import gTTS
    raw = out + ".raw.mp3"
    gTTS(text, lang="hi").save(raw)
    base = 1.12 if "👩" in voice_label else 0.86  # ladies patli, gents bhaari
    factor = base * (1 + pitch / 100.0)
    tempo = max(0.6, min(1.6, 1 + rate / 100.0))
    # asetrate pitch badalta hai, atempo speed wapas theek karta hai
    subprocess.run(["ffmpeg","-y","-i",raw,"-filter:a",
                    f"asetrate=24000*{factor:.3f},aresample=24000,atempo={tempo/factor:.3f}",
                    out], check=True, capture_output=True)

def make_voice(text, voice_label, style_label, speed=0, pitch_adj=0):
    """MP3 bytes + used style return karta hai. speed/pitch user adjustment %/Hz."""
    text = (text or "").strip()
    if not text:
        raise ValueError("Text khali hai")
    if len(text) > 8000:
        text = text[:8000]
    used = detect_style(text) if STYLES.get(style_label) is None else style_label
    preset = STYLES[used]
    rate = max(-50, min(50, preset["rate"] + speed))
    pitch = max(-30, min(30, preset["pitch"] + pitch_adj))
    spoken = add_pauses(text, preset["pause"])
    voice = VOICES[voice_label]
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "voice.mp3")
        try:
            asyncio.run(_synth(spoken, voice, rate, pitch, out))
        except Exception:
            _gtts_fallback(spoken, voice_label, rate, pitch, out)
        data = open(out, "rb").read()
    if len(data) < 1000:
        raise RuntimeError("Voice nahi bani — internet check karo, text chhota karke try karo")
    return data, used
