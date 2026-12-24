"""Video Reader core: frames + audio + Gemini analysis.
Free: Gemini key env/secrets se. Whisper optional (faster-whisper ho to transcript).
"""
import os, re, subprocess, tempfile, base64, json, requests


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

def duration(path):
    out = subprocess.check_output(["ffprobe","-v","error","-show_entries",
        "format=duration","-of","csv=p=0",path], text=True)
    return float(out.strip() or 0)

def extract_frames(path, outdir, every=5, max_frames=24):
    """Har `every` second par ek frame, zyada se zyada max_frames."""
    dur = duration(path)
    if dur > every * max_frames:
        every = max(every, int(dur // max_frames))
    pat = os.path.join(outdir, "frame_%03d.jpg")
    subprocess.run(["ffmpeg","-y","-i",path,"-vf",f"fps=1/{every},scale=640:-2",
                    "-frames:v",str(max_frames),pat],
                   check=True, capture_output=True, text=True)
    frames = sorted(os.path.join(outdir,f) for f in os.listdir(outdir)
                    if f.startswith("frame_"))
    return [(i*every, f) for i, f in enumerate(frames)], dur

def extract_audio(path, outdir):
    wav = os.path.join(outdir, "audio.wav")
    r = subprocess.run(["ffmpeg","-y","-i",path,"-vn","-ac","1","-ar","16000",wav],
                       capture_output=True, text=True)
    return wav if r.returncode == 0 and os.path.exists(wav) else None

def transcribe(wav):
    """faster-whisper ho to transcript with timestamps, warna note."""
    if not wav:
        return "", "Audio nahi mila."
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return "", ("Whisper install nahi hai — transcript skip. "
                    "pip install faster-whisper karne se awaaz ka text milega.")
    model = WhisperModel("tiny", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(wav)
    lines = [f"[{int(s.start//60):02d}:{int(s.start%60):02d}] {s.text.strip()}"
             for s in segments]
    return "\n".join(lines), "Whisper (tiny) transcript."

def download_youtube(url, outdir):
    """yt-dlp se video download (free)."""
    try:
        import yt_dlp
    except ImportError:
        raise RuntimeError("yt-dlp install nahi hai: pip install yt-dlp")
    opts = {"outtmpl": os.path.join(outdir, "yt.%(ext)s"),
            "format": "mp4[height<=480]/best[height<=480]/best", "quiet": True}
    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info(url, download=True)
        path = y.prepare_filename(info)
    return path, info.get("title","")

def _gemini(parts):
    key = _clean_key()
    if not key:
        return "GEMINI_API_KEY set nahi hai. README dekho."
    last = ""
    for model in MODELS:
        try:
            r = _SESSION.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": key, "Content-Type":"application/json"},
                json={"contents":[{"parts":parts}]}, timeout=(3, 60))
            if r.status_code == 429:
                last = f"{model} limit khatm"; continue
            r.raise_for_status()
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]
        except Exception as e:
            last = f"{model}: {_safe_error(e, key)}"; continue
    return f"Sab model fail/limit: {last}"

def analyze(frames, transcript, title=""):
    """Frames (tasveerein) + transcript Gemini ko bhej kar analysis."""
    parts = [{"text": (
        "Tum Video Reader ho. Neeche ek video ke frames hain (har frame ke saath "
        "uska time second me) aur awaaz ka transcript hai.\n"
        f"Video title: {title or 'pata nahi'}\n\n"
        "Hinglish me ye do:\n"
        "1. SUMMARY: video me kya ho raha hai, matlab kya hai (5-8 line)\n"
        "2. TIMELINE: time ke hisab se kya-kya hua [mm:ss] format me\n"
        "3. SCRIPT/TEXT: video me bola/dikhaya gaya main text saaf karke\n"
        "4. IMPORTANT BAATEIN: naam, jagah, number, daava jo video me aaya\n"
        "Jo frame/transcript me nahi dikha, wo mat banao. Pakka na ho to 'lagta hai' likho.\n\n"
        f"TRANSCRIPT:\n{transcript[:8000] or '(transcript nahi mila)'}")}]
    for sec, path in frames:
        parts.append({"text": f"Frame time {sec} second:"})
        parts.append({"inline_data": {"mime_type":"image/jpeg",
            "data": base64.b64encode(open(path,"rb").read()).decode()}})
    return _gemini(parts)

def engagement(frames, transcript, title=""):
    """Engagement analysis: hook, retention, viral, bore, sudhar."""
    parts = [{"text": (
        "Tum video engagement expert ho. Neeche video ke frames (time second me) "
        "aur transcript hai. Hinglish me ye do:\n"
        f"Video title: {title or 'pata nahi'}\n\n"
        "1. HOOK (pehle 3 second): kitna mazboot, viewer rukega ya scroll karega, kyun. Score /10\n"
        "2. RETENTION: viewer kahan tak dekhega, kahan chhodne ka khatra [mm:ss]\n"
        "3. VIRAL POINTS: kaunsi baat/scene share, comment, save layegi\n"
        "4. BORE POINTS: kahan bore hoga, kahan dheema hai [mm:ss], kyun\n"
        "5. SUDHAR: hook, speed, bada text, music, lambai, thumbnail/title me "
        "kya badle to video behtar hoga — practical list\n"
        "Jo dikha nahi wo mat banao.\n\n"
        f"TRANSCRIPT:\n{transcript[:8000] or '(transcript nahi mila)'}")}]
    for sec, path in frames:
        parts.append({"text": f"Frame time {sec} second:"})
        parts.append({"inline_data": {"mime_type":"image/jpeg",
            "data": base64.b64encode(open(path,"rb").read()).decode()}})
    return _gemini(parts)

def read_video(path, title="", every=5):
    """Poora kaam: frames + audio + transcript + analysis. Dict return."""
    with tempfile.TemporaryDirectory() as td:
        frames, dur = extract_frames(path, td, every=every)
        wav = extract_audio(path, td)
        transcript, note = transcribe(wav)
        analysis = analyze(frames, transcript, title)
        engage = engagement(frames, transcript, title)
        frame_imgs = [(sec, open(p,"rb").read()) for sec, p in frames]
    return {"duration": dur, "frames": frame_imgs, "transcript": transcript,
            "transcript_note": note, "analysis": analysis, "engagement": engage}
