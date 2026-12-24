"""Mr Chhote — public app, chat se saara kaam.

ChatGPT jaisa layout: left sidebar (chats + tools menu), beech me
centered chat, neeche bottom input. Tools sidebar menu se khulte hain:
Script | Video Reader | AI Video Editor | Voice Studio | Browser Agent | Upload

Purane software isme jode gaye hain:
- free-agent      -> Chat + Script + Upload + photo video (agent.py, upload.py, video.py)
- video-reader    -> Script/Matlab/Analysis/Engagement/Frames (video_reader.py)
- ai-video-editor -> Edit/Photo+Voice/AI/Thumbnail (editor.py, ai_helper.py)
- voice-studio    -> 4 ladies + 4 gents awaaz (voices.py)
- browser-agent   -> Browsing + takeover + approval (browser_agent.py,
                     gemini_brain.py, guardrails.py)

Secrets: Streamlit Cloud Settings > Secrets me GEMINI_API_KEY dalo.
Code me koi secret nahi hai. Bina key ke editing/voice chalegi,
AI wale kaam (chat/script/analysis/browser) key mangenge.
"""
import os
import re
import tempfile
import html
import time

import streamlit as st

def _safe_error(err):
    text = str(err)
    for _v in (os.environ.get("GEMINI_API_KEY",""),):
        _v = "".join(_v.split())
        if _v:
            text = text.replace(_v, "[key hidden]")
    text = re.sub(r"AIza[0-9A-Za-z_\-]{10,}", "[key hidden]", text)
    text = re.sub(r"AQ\.[0-9A-Za-z_\-]{10,}", "[key hidden]", text)
    text = re.sub(r"(?i)(x-goog-api-key|api[_-]?key|key)(\s*[:=]\s*)\S+", r"\1\2[key hidden]", text)
    return text

# st.secrets se saari key env me dalo (saare module env padhte hain)
for _k in ("GEMINI_API_KEY", "YT_CLIENT_ID", "YT_CLIENT_SECRET",
           "YT_REFRESH_TOKEN", "IG_USER_ID", "IG_ACCESS_TOKEN"):
    try:
        if _k in st.secrets:
            os.environ[_k] = "".join(str(st.secrets[_k]).split())
    except Exception:
        pass

for _k in ("GEMINI_API_KEY", "YT_CLIENT_ID", "YT_CLIENT_SECRET",
           "YT_REFRESH_TOKEN", "IG_USER_ID", "IG_ACCESS_TOKEN"):
    if os.environ.get(_k):
        os.environ[_k] = "".join(os.environ[_k].split())

# Chat memory (permanent) — DATABASE_URL / Supabase, jo mile
for _k in ("DATABASE_URL", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY",
           "SUPABASE_KEY", "MEMORY_DB_PATH", "DATA_DIR"):
    try:
        if _k in st.secrets and not os.environ.get(_k):
            os.environ[_k] = str(st.secrets[_k]).strip()
    except Exception:
        pass

import agent
import ai_helper
import memory as chat_memory

st.set_page_config(page_title="Mr Chhote", page_icon="🤖", layout="wide",
                   initial_sidebar_state="expanded")


def save_upload(upload, td, name):
    ext = os.path.splitext(upload.name)[1] or ".bin"
    path = os.path.join(td, name + ext)
    with open(path, "wb") as f:
        f.write(upload.getbuffer())
    return path


def show_video_download(data, filename="mr-chhote-video.mp4"):
    st.video(data)
    st.download_button("⬇️ Video download karo", data, filename,
                       mime="video/mp4", type="primary",
                       key=f"dl_{filename}_{len(data)}")

# ============================================================ ChatGPT-style UI
TOOLS = [("💬", "Chat", "chat"), ("📝", "Script", "script"),
         ("📖", "Video Reader", "reader"), ("🎬", "AI Video Editor", "editor"),
         ("🎤", "Voice Studio", "voice"), ("🌐", "Browser Agent", "browser"),
         ("⬆️", "Upload", "upload")]

if "page" not in st.session_state:
    st.session_state.page = "chat"
if "dark" not in st.session_state:
    st.session_state.dark = True
# --- Chat memory: har user ki apni chat, save/load ke saath ---
# Bina login public app hai, isliye pehchan link me rehti hai (?uid=...).
# Wahi link bookmark karo to refresh/redeploy ke baad bhi chat wapas
# milegi (DATABASE_URL laga ho tab permanent; warna server file tak).
def _user_id():
    try:
        uid = st.query_params.get("uid") or ""
    except Exception:
        uid = ""
    uid = re.sub(r"[^A-Za-z0-9_-]", "", str(uid))[:64]
    if not uid:
        uid = chat_memory.new_id()[:16]
        try:
            st.query_params["uid"] = uid
        except Exception:
            pass
    return uid

if "uid" not in st.session_state:
    st.session_state.uid = _user_id()
if "chats" not in st.session_state:
    try:
        _loaded = chat_memory.get_store().load_chats(st.session_state.uid)
    except Exception:
        _loaded = []
    st.session_state.chats = _loaded or [
        {"id": chat_memory.new_id(), "title": "Nayi chat", "msgs": []}]
if "active_chat" not in st.session_state:
    st.session_state.active_chat = 0


def _persist(fn, *args):
    """Memory save — fail ho to chat ruke nahi, sirf session me rahe."""
    try:
        fn(st.session_state.uid, *args)
    except Exception:
        pass


def apply_theme(dark, wide_page):
    if dark:
        bg, side, text, muted = "#212121", "#171717", "#ececec", "#b4b4b4"
        bubble, inp, hover, border = "#2f2f2f", "#2f2f2f", "#2a2a2a", "#4a4a4a"
        btn_bg, btn_hover = "#2f2f2f", "#3d3d3d"
        primary_bg, primary_text = "#ececec", "#0d0d0d"
    else:
        bg, side, text, muted = "#ffffff", "#f9f9f9", "#0d0d0d", "#5d5d5d"
        bubble, inp, hover, border = "#f4f4f4", "#ffffff", "#ececec", "#d9d9d9"
        btn_bg, btn_hover = "#f4f4f4", "#e8e8e8"
        primary_bg, primary_text = "#0d0d0d", "#ffffff"
    maxw = "980px" if wide_page else "768px"
    st.markdown(f"""
    <style>
    #MainMenu, header[data-testid="stHeader"], footer {{visibility: hidden;}}
    [data-testid="stAppViewContainer"], [data-testid="stApp"],
    .main, [data-testid="stMain"] {{background: {bg} !important; color: {text} !important;}}
    [data-testid="stSidebar"] {{background: {side} !important; border-right: 1px solid {border};}}
    [data-testid="stSidebar"] * {{color: {text} !important;}}
    .block-container {{max-width: {maxw}; padding-top: 1.2rem;
                       padding-bottom: 9rem; margin: 0 auto;}}
    /* ---- Text har jagah saaf dikhe ---- */
    [data-testid="stMarkdownContainer"], [data-testid="stMarkdownContainer"] *,
    [data-testid="stText"], label, [data-testid="stWidgetLabel"] *,
    [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] *,
    h1, h2, h3, h4, p, li {{color: {text} !important;}}
    [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] *
    {{color: {muted} !important;}}
    /* ---- Buttons: bg + text dono theme ke hisab se (chips bhi) ---- */
    .stButton button, [data-testid="stDownloadButton"] button,
    [data-testid="stFormSubmitButton"] button {{
        background: {btn_bg} !important; color: {text} !important;
        border: 1px solid {border} !important; border-radius: 999px;
        font-size: 15px;}}
    .stButton button *, [data-testid="stDownloadButton"] button *
    {{color: {text} !important;}}
    .stButton button:hover, [data-testid="stDownloadButton"] button:hover
    {{background: {btn_hover} !important; color: {text} !important;
      border-color: {muted} !important;}}
    .stButton button[kind="primary"],
    [data-testid="stDownloadButton"] button[kind="primary"] {{
        background: {primary_bg} !important; color: {primary_text} !important;
        border-color: {primary_bg} !important; font-weight: 600;}}
    .stButton button[kind="primary"] *,
    [data-testid="stDownloadButton"] button[kind="primary"] *
    {{color: {primary_text} !important;}}
    .stButton button:disabled {{opacity: .45;}}
    [data-testid="stSidebar"] .stButton button {{
        background: transparent !important; border: none !important;
        text-align: left; justify-content: flex-start;
        border-radius: 10px; padding: 6px 10px; font-size: 14px; width: 100%;}}
    [data-testid="stSidebar"] .stButton button:hover {{background: {hover} !important;}}
    [data-testid="stSidebar"] .stButton button[kind="primary"] {{
        background: {hover} !important; color: {text} !important; font-weight: 600;}}
    [data-testid="stSidebar"] .stButton button[kind="primary"] *
    {{color: {text} !important;}}
    .mc-logo {{font-size: 20px; font-weight: 700; padding: 4px 10px 10px;
               color: {text} !important;}}
    .mc-sec {{font-size: 12px; color: {muted} !important; padding: 14px 10px 4px;
              font-weight: 600;}}
    .mc-empty {{text-align: center; margin-top: 16vh;}}
    .mc-empty h1 {{font-size: 34px; font-weight: 600; color: {text} !important;}}
    .mc-user {{display: flex; justify-content: flex-end; margin: 14px 0;}}
    .mc-user div {{background: {bubble}; color: {text} !important; border-radius: 22px;
                   padding: 10px 18px; max-width: 75%; font-size: 16px;
                   line-height: 1.55; white-space: pre-wrap; word-break: break-word;}}
    .mc-asst {{margin: 14px 0; font-size: 16px; line-height: 1.7; color: {text} !important;}}
    /* ---- Chat input: likha hua saaf dikhe (dark + light dono) ---- */
    [data-testid="stBottom"], [data-testid="stBottom"] > div
    {{background: {bg} !important;}}
    [data-testid="stChatInput"] {{background: {inp} !important;
        border: 1px solid {border}; border-radius: 28px;
        box-shadow: 0 2px 12px rgba(0,0,0,.18);}}
    [data-testid="stChatInput"] > div {{background: transparent !important;}}
    [data-testid="stChatInput"] textarea {{
        background: transparent !important; color: {text} !important;
        -webkit-text-fill-color: {text} !important; caret-color: {text};
        font-size: 16px;}}
    [data-testid="stChatInput"] textarea::placeholder
    {{color: {muted} !important; -webkit-text-fill-color: {muted} !important;
      opacity: 1;}}
    [data-testid="stChatInput"] button {{color: {text} !important;}}
    [data-testid="stChatInput"] button svg {{fill: {text} !important;
        color: {text} !important;}}
    /* ---- Baaki saare input (text/number/textarea/select) ---- */
    input, textarea, [data-baseweb="input"] input,
    [data-baseweb="textarea"] textarea, [data-baseweb="select"] * {{
        background: {inp} !important; color: {text} !important;
        -webkit-text-fill-color: {text} !important; caret-color: {text};}}
    input::placeholder, textarea::placeholder
    {{color: {muted} !important; -webkit-text-fill-color: {muted} !important;
      opacity: 1;}}
    [data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="select"] > div
    {{background: {inp} !important; border-color: {border} !important;}}
    [data-baseweb="popover"], [data-baseweb="menu"], [role="listbox"]
    {{background: {inp} !important;}}
    [role="option"], [role="option"] * {{color: {text} !important;
        background: transparent !important;}}
    [data-testid="stFileUploader"] section
    {{background: {inp} !important; border-color: {border} !important;}}
    [data-testid="stFileUploader"] * {{color: {text} !important;}}
    [data-testid="stExpander"] {{background: {side} !important;
        border-color: {border} !important;}}
    [data-testid="stExpander"] * {{color: {text} !important;}}
    [data-testid="stTabs"] button {{color: {muted} !important;}}
    [data-testid="stTabs"] button[aria-selected="true"]
    {{color: {text} !important;}}
    [data-testid="stChatMessage"] {{background: transparent !important;
        color: {text} !important;}}
    [data-testid="stChatMessage"] * {{color: {text} !important;}}
    </style>""", unsafe_allow_html=True)

def sidebar():
    with st.sidebar:
        st.markdown('<div class="mc-logo">🤖 Mr Chhote</div>',
                    unsafe_allow_html=True)
        if st.button("✏️  Nayi chat", key="sb_new", use_container_width=True):
            st.session_state.chats.insert(0, {"id": chat_memory.new_id(),
                                          "title": "Nayi chat", "msgs": []})
            st.session_state.active_chat = 0
            st.session_state.page = "chat"
            st.rerun()
        for _icon, _label, _page in (("🎬", "Video Editing", "editor"),
                                     ("🌐", "Browsing", "browser")):
            if st.button(f"{_icon}  {_label}", key=f"sb_main_{_page}",
                         use_container_width=True,
                         type="primary" if st.session_state.page == _page
                         else "secondary"):
                st.session_state.page = _page
                st.rerun()
        with st.expander("☰  Menu", expanded=False):
            for icon, label, page in TOOLS[1:]:
                if st.button(f"{icon}  {label}", key=f"sb_tool_{page}",
                             use_container_width=True,
                             type="primary" if st.session_state.page == page
                             else "secondary"):
                    st.session_state.page = page
                    st.rerun()
            st.session_state.dark = st.toggle("🌙 Dark mode",
                                              value=st.session_state.dark,
                                              key="sb_dark")
            if not "".join(os.environ.get("GEMINI_API_KEY", "").split()):
                st.caption("⚠️ GEMINI_API_KEY set nahi hai — chat ke liye "
                           "key lagao.")
            _mname, _mperm, _mnote = chat_memory.status()
            st.caption(("🧠 Yaad: " if _mperm else "⚠️ Yaad: ") + _mnote)
            st.caption("Tumhara memory code (dusre phone par purani chat "
                       "ke liye):")
            st.code(st.session_state.uid, language=None)
            _code = st.text_input("Purana memory code dalo",
                                  key="sb_mem_code")
            if st.button("Purani chat lao", key="sb_mem_load",
                         use_container_width=True):
                _code = re.sub(r"[^A-Za-z0-9_-]", "", _code or "")[:64]
                if _code and _code != st.session_state.uid:
                    st.session_state.uid = _code
                    try:
                        st.query_params["uid"] = _code
                    except Exception:
                        pass
                    try:
                        _loaded = chat_memory.get_store().load_chats(_code)
                    except Exception:
                        _loaded = []
                    st.session_state.chats = _loaded or [
                        {"id": chat_memory.new_id(), "title": "Nayi chat",
                         "msgs": []}]
                    st.session_state.active_chat = 0
                    st.session_state.page = "chat"
                    st.rerun()
        st.markdown('<div class="mc-sec">Chats</div>', unsafe_allow_html=True)
        for i, chat in enumerate(st.session_state.chats[:30]):
            if st.button(chat["title"][:38] or "Nayi chat", key=f"sb_chat_{i}",
                         use_container_width=True,
                         type="primary" if (st.session_state.page == "chat"
                                            and i == st.session_state.active_chat)
                         else "secondary"):
                st.session_state.active_chat = i
                st.session_state.page = "chat"
                st.rerun()


def _clean_reply(text):
    # Purani chat me laga "[gemini-...]" prefix dikhana nahi hai
    return re.sub(r"^\[(?:gemini|gemma)[^\]]*\]\s*", "", text or "")


# ============================================================ Chat = kaam
# Chat sirf baat nahi karegi: bolo "video edit karo / channel idea do /
# channel analyse karo / script banao / awaaz banao / browsing karo" aur
# neeche + button se photo/video/audio lagao — kaam yahin hoga.
# Saare purane software chat se jude hain: Video Editor, Video Reader,
# Script/Hook/Caption, Voice Studio, Browser Agent, Upload, Thumbnail,
# Photo+Voice video. Sidebar menu me bhi sab options hain.

_VIDEO_EXT = {".mp4", ".mov", ".webm", ".mkv", ".avi"}
_PHOTO_EXT = {".jpg", ".jpeg", ".png", ".webp"}
_AUDIO_EXT = {".mp3", ".wav", ".m4a"}


def _file_kind(name):
    ext = os.path.splitext(name or "")[1].lower()
    if ext in _VIDEO_EXT:
        return "video"
    if ext in _PHOTO_EXT:
        return "photo"
    if ext in _AUDIO_EXT:
        return "audio"
    if ext == ".txt":
        return "text"
    return "other"


def _read_files(files):
    out = []
    for f in files or []:
        try:
            data = f.getvalue()
        except Exception:
            data = f.read()
        out.append({"name": f.name, "data": data, "kind": _file_kind(f.name)})
    return out


def detect_intent(text, kinds=()):
    """User kya karwana chahta hai — Hinglish/English/Hindi shabdon se."""
    t = (text or "").lower()
    has = lambda *words: any(w in t for w in words)
    if has("browsing", "browser", "website kholo", "site kholo",
           "google par", "web par", "online check", "internet par"):
        return "browser"
    if has("youtube par upload", "youtube upload", "instagram par publish",
           "instagram publish", "reel publish", "video publish karo"):
        return "upload"
    if has("thumbnail"):
        return "thumbnail"
    if "channel" in t and has("analyse", "analyze", "analysis", "grow",
                               "views kam", "views nahi", "check karo"):
        return "channel_analysis"
    if has("channel idea", "content idea", "video idea", "niche",
           "channel banana", "channel banao", "idea do", "ideas do"):
        return "channel_idea"
    if has("analyse", "analyze", "analysis", "engagement", "video padho",
           "script nikalo", "matlab batao", "viral hoga", "retention",
           "hook check", "video check"):
        return "analyse"
    if has("photo se video", "photos se video", "photo video",
           "tasveer se video"):
        return "photo_video"
    if has("awaaz banao", "awaz banao", "voice banao", "voiceover",
           "voice over", "bolkar sunao", "audio banao"):
        return "voice"
    if has("editing plan", "edit plan"):
        return "edit_plan"
    if has("hook do", "hook banao", "hooks"):
        return "hook"
    if has("caption", "hashtag", "title do", "title banao"):
        return "caption"
    if has("script likho", "script banao", "script chahiye", "script do"):
        return "script"
    if has("video edit", "edit karo", "editing karo", "trim", "cut karo",
           "zoom karo", "caption lagao", "headline lagao", "patti lagao",
           "reel banao", "shorts banao", "9:16", "blur", "music lagao"):
        return "edit"
    if "video" in kinds:
        return "video_choice"
    if "photo" in kinds and "audio" in kinds:
        return "photo_video"
    if "photo" in kinds:
        return "photo_choice"
    return "chat"


def _clean_topic(text):
    """Command wale shabd hata kar asli topic nikalo."""
    t = (text or "").strip()
    if ":" in t:
        head, tail = t.split(":", 1)
        if len(head) < 40 and tail.strip():
            return tail.strip()
    for phrase in ("channel idea do", "channel ke liye idea do", "idea do",
                   "ideas do", "channel analyse karo", "channel analyze karo",
                   "channel analysis karo", "script banao", "script likho",
                   "script do", "hook do", "hook banao", "caption banao",
                   "caption do", "editing plan do", "video idea do",
                   "awaaz banao", "awaz banao", "voice banao", "voiceover banao",
                   "browsing karo", "browser me", "par", "ke liye", "mujhe",
                   "please", "bhai", "karo", "do"):
        t = re.sub(r"(?i)\b" + re.escape(phrase) + r"\b", " ", t)
    return " ".join(t.split()).strip(" :-")


def _add_msg(chat, role, text, result=None):
    msg = {"role": role, "text": text or ""}
    if result:
        rid = f"r{int(time.time()*1000)}_{len(st.session_state.get('chat_results', {}))}"
        st.session_state.setdefault("chat_results", {})[rid] = result
        msg["result"] = rid
    chat["msgs"].append(msg)
    if not chat.get("id"):
        chat["id"] = chat_memory.new_id()
    _persist(chat_memory.get_store().add_message, chat, role, msg["text"])
    return msg


def _msg_parts(m):
    if isinstance(m, dict):
        return m.get("role", "assistant"), m.get("text", ""), m.get("result")
    return m[0], m[1], None


def _render_result(rid):
    r = st.session_state.get("chat_results", {}).get(rid)
    if not r:
        return
    if r["kind"] == "video":
        st.video(r["data"])
        st.download_button("⬇️ Video download karo", r["data"],
                           r.get("filename", "mr-chhote-video.mp4"),
                           mime="video/mp4", type="primary",
                           key=f"dl_{rid}")
    elif r["kind"] == "audio":
        st.audio(r["data"], format="audio/mp3")
        st.download_button("⬇️ MP3 download karo", r["data"],
                           r.get("filename", "mr-chhote-voice.mp3"),
                           mime="audio/mpeg", type="primary", key=f"dl_{rid}")
    elif r["kind"] == "image":
        st.image(r["data"])
        st.download_button("⬇️ Photo download karo", r["data"],
                           r.get("filename", "thumbnail.jpg"),
                           mime="image/jpeg", type="primary", key=f"dl_{rid}")
    elif r["kind"] == "text":
        st.download_button("⬇️ Download (.txt)", r["data"],
                           r.get("filename", "mr-chhote.txt"),
                           mime="text/plain", key=f"dl_{rid}")


def _save_bytes(td, item, name):
    ext = os.path.splitext(item["name"])[1] or ".bin"
    path = os.path.join(td, name + ext)
    with open(path, "wb") as f:
        f.write(item["data"])
    return path


def _parse_edit(text):
    t = (text or "").lower()
    if "16:9" in t or "youtube" in t or "lambi video" in t:
        fmt = "16:9 YouTube (1920x1080)" if "1080" in t else "16:9 Halka (1280x720)"
    elif "1:1" in t or "square" in t:
        fmt = "1:1 Square (1080x1080)"
    else:
        fmt = "9:16 Reel/Shorts (1080x1920)" if "1080" in t else "9:16 Chhota/Reel halka (720x1280)"
    trim_start, trim_end = 0.0, None
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:se|-|to)\s*(\d+(?:\.\d+)?)\s*(?:second|sec|s\b)", t)
    if m:
        trim_start, trim_end = float(m.group(1)), float(m.group(2))
    else:
        m = re.search(r"(?:pehle|first)\s*(\d+(?:\.\d+)?)\s*(?:second|sec)", t)
        if m:
            trim_end = float(m.group(1))
    zoom = 1.3 if "zoom" in t else 1.0
    headline = ""
    m = re.search(r'["“]([^"”]{2,60})["”]', text or "")
    if m:
        headline = m.group(1)
    else:
        m = re.search(r"(?i)(?:headline|patti(?:\s*text)?)\s*[:\-]\s*(.+)", text or "")
        if m:
            headline = m.group(1).strip().splitlines()[0][:60]
    captions = []
    m = re.search(r"(?is)captions?\s*[:\-]\s*(.+)", text or "")
    if m:
        captions = [ln.strip() for ln in m.group(1).splitlines() if ln.strip()]
    return {"fmt": fmt, "trim_start": trim_start, "trim_end": trim_end,
            "zoom": zoom, "headline": headline, "captions": captions,
            "blur": "blur" in t}


def _do_edit(chat, text, files):
    import editor
    video = next(f for f in files if f["kind"] == "video")
    music = next((f for f in files if f["kind"] == "audio"), None)
    opt = _parse_edit(text)
    with tempfile.TemporaryDirectory() as td:
        vp = _save_bytes(td, video, "input")
        mp = _save_bytes(td, music, "music") if music else None
        out = os.path.join(td, "edited.mp4")
        editor.edit_video(vp, out, fmt=opt["fmt"],
                          trim_start=opt["trim_start"],
                          trim_end=opt["trim_end"], zoom=opt["zoom"],
                          headline=opt["headline"],
                          caption_lines=opt["captions"], music_path=mp,
                          blur_bg=opt["blur"])
        data = open(out, "rb").read()
    _add_msg(chat, "assistant",
             f"Ho gaya! Video edit kar di ({opt['fmt']}). "
             "Neeche dekho aur download kar lo. "
             "Aur badlav chahiye to bolo — jaise: trim 5 se 20 second, "
             "zoom karo, headline: \"mera text\", 16:9 karo.",
             {"kind": "video", "data": data, "filename": "edited-video.mp4"})


def _do_analyse(chat, text, files):
    import video_reader as vr
    video = next((f for f in files if f["kind"] == "video"), None)
    url = re.search(r"https?://\S+", text or "")
    with tempfile.TemporaryDirectory() as td:
        if video:
            path, title = _save_bytes(td, video, "input"), video["name"]
        elif url:
            path, title = vr.download_youtube(url.group(0), td)
        else:
            _add_msg(chat, "assistant",
                     "Video analyse karne ke liye neeche **+ button** se "
                     "video lagao, ya YouTube link bhejo. Phir main script, "
                     "matlab, engagement — sab bataunga.")
            st.session_state["pending_intent"] = "analyse"
            return
        r = vr.read_video(path, title)
    full = (f"## Video Analysis\n\n{r['analysis']}\n\n"
            f"## Engagement\n\n{r.get('engagement', '')}\n\n"
            f"## Script / Transcript\n{r['transcript_note']}\n\n"
            f"{r['transcript'] or '(awaaz ka text nahi mila)'}")
    _add_msg(chat, "assistant",
             f"Video padh liya — lambai "
             f"{int(r['duration']//60)}:{int(r['duration']%60):02d} minute.\n\n"
             + full,
             {"kind": "text", "data": full, "filename": "video-analysis.txt"})


def _do_thumbnail(chat, text, files):
    import editor
    video = next((f for f in files if f["kind"] == "video"), None)
    if not video:
        _add_msg(chat, "assistant",
                 "Thumbnail ke liye **+ button** se video lagao aur bolo "
                 "thumbnail par kya likhna hai — jaise: thumbnail banao "
                 "\"bada text\".")
        st.session_state["pending_intent"] = "thumbnail"
        return
    opt = _parse_edit(text)
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:second|sec)", (text or "").lower())
    with tempfile.TemporaryDirectory() as td:
        vp = _save_bytes(td, video, "input")
        out = os.path.join(td, "thumbnail.jpg")
        editor.make_thumbnail(vp, out,
                              at_second=float(m.group(1)) if m else 1.0,
                              headline=opt["headline"])
        data = open(out, "rb").read()
    _add_msg(chat, "assistant", "Thumbnail ready hai! Neeche se download kar lo.",
             {"kind": "image", "data": data, "filename": "thumbnail.jpg"})


def _do_voice(chat, text, files):
    import voices
    spoken = ""
    txt_file = next((f for f in files if f["kind"] == "text"), None)
    if txt_file:
        spoken = txt_file["data"].decode("utf-8", "ignore").strip()
    if not spoken:
        spoken = _clean_topic(text)
    if len(spoken) < 4:
        _add_msg(chat, "assistant",
                 "Awaaz ke liye text bhejo — jaise: awaaz banao: "
                 "नमस्कार दोस्तों, आज हम बात करेंगे... "
                 "(ladies/gents bhi bol sakte ho)")
        st.session_state["pending_intent"] = "voice"
        return
    t = (text or "").lower()
    label = ("👨 Madhur — Hindi (gents)" if any(
        w in t for w in ("gents", "mard", "ladka", "male"))
        else "👩 Swara — Hindi (ladies)")
    data, used = voices.make_voice(spoken, label, "🤖 Auto — text ke matlab se")
    _add_msg(chat, "assistant",
             f"Awaaz ban gayi ({label}, style: {used}). Suno aur download kar lo.",
             {"kind": "audio", "data": data, "filename": "mr-chhote-voice.mp3"})


def _do_photo_video(chat, text, files):
    import editor
    photos = [f for f in files if f["kind"] == "photo"]
    audio = next((f for f in files if f["kind"] == "audio"), None)
    if not photos:
        _add_msg(chat, "assistant",
                 "Photo se video ke liye **+ button** se photo lagao. "
                 "Saath me awaaz (MP3) lagao, ya script likh do — "
                 "awaaz main bana dunga.")
        st.session_state["pending_intent"] = "photo_video"
        return
    with tempfile.TemporaryDirectory() as td:
        pp = [_save_bytes(td, p, f"photo{i:02d}") for i, p in enumerate(photos)]
        if audio:
            vp = _save_bytes(td, audio, "voice")
        else:
            script = _clean_topic(text)
            if len(script) < 10:
                _add_msg(chat, "assistant",
                         "Photo mil gayi. Ab script likh do (awaaz main "
                         "banaunga) ya MP3 awaaz lagao — phir video banega.")
                st.session_state["pending_files"] = files
                st.session_state["pending_intent"] = "photo_video"
                return
            import voices
            data, _used = voices.make_voice(
                script, "👩 Swara — Hindi (ladies)",
                "🤖 Auto — text ke matlab se")
            vp = os.path.join(td, "voice.mp3")
            open(vp, "wb").write(data)
        opt = _parse_edit(text)
        out = os.path.join(td, "photo-video.mp4")
        editor.photos_to_video(pp, vp, out, fmt=opt["fmt"],
                               headline=opt["headline"],
                               caption_lines=opt["captions"])
        data = open(out, "rb").read()
    _add_msg(chat, "assistant",
             "Photo video ready hai! Neeche dekho aur download kar lo.",
             {"kind": "video", "data": data, "filename": "photo-video.mp4"})


def _run_task(chat, text, files):
    """Chat ka kaam karo. True = kaam ho gaya (rerun karo), False = aam chat."""
    kinds = [f["kind"] for f in files]
    pending = st.session_state.get("pending_intent")
    intent = detect_intent(text, kinds)
    if pending and intent == "chat":
        intent = pending
    if files or intent != "chat":
        st.session_state["pending_intent"] = None
    topic = _clean_topic(text)

    if intent == "browser":
        task = topic if len(topic) > 3 else ""
        if not task:
            _add_msg(chat, "assistant",
                     "Browsing ke liye batao kya karna hai — jaise: "
                     "google par aaj ka mausam check karo. "
                     "Captcha/OTP aaya to main rukunga, aap bharoge, "
                     "phir Resume.")
            st.session_state["pending_intent"] = "browser"
            return True
        import browser_agent as ba
        ba.start_task(task)
        _add_msg(chat, "assistant",
                 f"Browsing shuru kar di: {task}\n"
                 "Live browsing wale page par le ja raha hoon.")
        st.session_state.page = "browser"
        return True
    if intent == "upload":
        _add_msg(chat, "assistant",
                 "Upload page khol raha hoon — wahan video, title, "
                 "description bharo aur Haan tick karke upload karo.")
        st.session_state.page = "upload"
        return True
    if intent == "channel_idea":
        _add_msg(chat, "assistant", ai_helper.channel_ideas(topic))
        return True
    if intent == "channel_analysis":
        if len(topic) < 3:
            _add_msg(chat, "assistant",
                     "Channel analyse ke liye channel ka naam/topic bhejo — "
                     "jaise: channel analyse karo: comedy shorts channel")
            st.session_state["pending_intent"] = "channel_analysis"
            return True
        _add_msg(chat, "assistant", ai_helper.channel_analysis(topic))
        return True
    if intent in ("script", "hook", "caption", "edit_plan"):
        if len(topic) < 3:
            _add_msg(chat, "assistant",
                     "Topic batao — jaise: script banao: gaon ki kahani")
            st.session_state["pending_intent"] = intent
            return True
        fn = {"script": lambda: ai_helper.script(topic, 1, "Reel/Shorts"),
              "hook": lambda: ai_helper.hooks(topic),
              "caption": lambda: ai_helper.caption_hashtags(topic),
              "edit_plan": lambda: ai_helper.edit_plan(topic, 30)}[intent]
        out = fn()
        _add_msg(chat, "assistant", out,
                 {"kind": "text", "data": out, "filename": f"{intent}.txt"})
        return True
    if intent == "voice":
        _do_voice(chat, text, files)
        return True
    if intent == "analyse":
        _do_analyse(chat, text, files)
        return True
    if intent == "thumbnail":
        _do_thumbnail(chat, text, files)
        return True
    if intent == "photo_video":
        _do_photo_video(chat, text, files)
        return True
    if intent == "edit":
        if "video" not in kinds:
            _add_msg(chat, "assistant",
                     "Video edit ke liye neeche **+ button** se video lagao. "
                     "Saath me bolo kaisa edit chahiye — jaise: 9:16 reel "
                     "banao, trim 5 se 20 second, zoom karo, "
                     "headline: \"mera text\". Music MP3 bhi laga sakte ho.")
            st.session_state["pending_intent"] = "edit"
            st.session_state["pending_text"] = text
            return True
        _do_edit(chat, text, files)
        return True
    if intent == "video_choice":
        st.session_state["pending_files"] = files
        _add_msg(chat, "assistant",
                 "Video mil gaya. Kya karna hai? Neeche option chuno, ya "
                 "likh kar bolo — edit karo / analyse karo / thumbnail banao.")
        return True
    if intent == "photo_choice":
        if any(w in (text or "").lower() for w in
               ("kya hai", "batao", "analyse", "analyze", "dekho")):
            photo = next(f for f in files if f["kind"] == "photo")
            ext = os.path.splitext(photo["name"])[1].lower()
            mime = "image/png" if ext == ".png" else "image/jpeg"
            _add_msg(chat, "assistant",
                     ai_helper.describe_image(photo["data"], mime, text))
            return True
        st.session_state["pending_files"] = files
        _add_msg(chat, "assistant",
                 "Photo mil gayi. Kya karna hai? Neeche option chuno — "
                 "photo se video banao (script likhna hoga), ya photo "
                 "analyse karo.")
        return True
    if files and "text" in kinds:
        txt = next(f for f in files if f["kind"] == "text")
        body = txt["data"].decode("utf-8", "ignore")[:6000]
        _add_msg(chat, "assistant",
                 agent.ask(f"Is file ka matlab/summary Hinglish me batao:\n{body}",
                           history=[]))
        return True
    return False


def _stream_reply(chat, prompt):
    """Jawab streaming me dikhao — pehla shabd turant, intezaar nahi.

    Isi chat ki pichli saari baat context me jati hai, isliye Mr Chhote
    ko yaad rehta hai pehle kya bola tha."""
    history = [{"role": _msg_parts(m)[0], "text": _msg_parts(m)[1]}
               for m in chat["msgs"]]
    try:
        reply = st.write_stream(agent.ask_stream(prompt, history=history))
    except Exception:
        reply = agent.ask(prompt, history=history)
        st.markdown(_clean_reply(reply))
    _add_msg(chat, "assistant", _clean_reply(reply or ""))


def _handle_message(chat, text, files):
    """Ek message: file + kaam ho to tool chalao, warna aam chat."""
    if st.session_state.get("pending_files") and not files:
        # Pehle lagi photo/video ke saath ab script/hukm aaya hai
        files = st.session_state.pop("pending_files")
    names = ", ".join(f["name"] for f in files)
    shown = text or (f"📎 {names}" if names else "")
    if names and text:
        shown = f"{text}\n📎 {names}"
    _add_msg(chat, "user", shown)
    if len(chat["msgs"]) == 1:
        chat["title"] = (text or names or "Nayi chat")[:38]
        _persist(chat_memory.get_store().save_chat, chat)
    try:
        with st.spinner("Mr Chhote kaam kar raha hai..."):
            done = _run_task(chat, text, files)
    except Exception as e:
        _add_msg(chat, "assistant",
                 f"Ye kaam nahi hua: {_safe_error(e)}\n"
                 "File chhoti karke ya dusri tarah bol kar phir try karo.")
        done = True
    if done:
        st.rerun()
    _stream_reply(chat, text)


def page_chat():
    chat = st.session_state.chats[st.session_state.active_chat]
    if not chat["msgs"]:
        st.markdown('<div class="mc-empty"><h1>Aaj kya karna hai?</h1>'
                    '</div>', unsafe_allow_html=True)
        chips = ["🎬 Video edit karo", "📖 Video analyse karo",
                 "💡 Channel idea do", "📝 Script banao",
                 "🎤 Awaaz banao", "🌐 Browsing karo"]
        cols = st.columns(3)
        for i, chip in enumerate(chips):
            if cols[i % 3].button(chip, key=f"chip_{i}",
                                  use_container_width=True):
                _handle_message(chat, chip[2:], [])
    for m in chat["msgs"][-40:]:
        role, text, rid = _msg_parts(m)
        if role == "user":
            st.markdown(
                f'<div class="mc-user"><div>{html.escape(text)}</div></div>',
                unsafe_allow_html=True)
        else:
            st.markdown(_clean_reply(text))
            if rid:
                _render_result(rid)
    # Lagi hui video/photo ke option button
    pending_files = st.session_state.get("pending_files") or []
    kinds = [f["kind"] for f in pending_files]
    if "video" in kinds:
        c1, c2, c3 = st.columns(3)
        if c1.button("🎬 Video edit karo", key="pf_edit",
                     use_container_width=True):
            files = st.session_state.pop("pending_files")
            _handle_message(chat, "video edit karo 9:16 reel banao", files)
        if c2.button("📖 Video analyse karo", key="pf_analyse",
                     use_container_width=True):
            files = st.session_state.pop("pending_files")
            _handle_message(chat, "video analyse karo", files)
        if c3.button("🖼️ Thumbnail banao", key="pf_thumb",
                     use_container_width=True):
            files = st.session_state.pop("pending_files")
            _handle_message(chat, "thumbnail banao", files)
    elif "photo" in kinds:
        c1, c2 = st.columns(2)
        if c1.button("🎞️ Photo se video banao", key="pf_pvideo",
                     use_container_width=True):
            st.session_state["pending_intent"] = "photo_video"
            _add_msg(chat, "assistant",
                     "Script likh do — awaaz main bana kar photo video "
                     "bana dunga. Ya MP3 awaaz + button se lagao.")
            st.rerun()
        if c2.button("🔍 Photo analyse karo", key="pf_panalyse",
                     use_container_width=True):
            files = st.session_state.pop("pending_files")
            _handle_message(chat, "photo analyse karo, kya hai batao", files)
    # + button ke saath chat input (photo/video/audio lagao)
    submission = None
    try:
        submission = st.chat_input(
            "Mr Chhote se bolo... (+ se photo/video lagao)",
            accept_file="multiple",
            file_type=["mp4", "mov", "webm", "mkv", "jpg", "jpeg", "png",
                       "webp", "mp3", "wav", "m4a", "txt"])
    except TypeError:
        with st.expander("➕ Photo / Video / Audio lagao", expanded=False):
            up = st.file_uploader(
                "File chuno", accept_multiple_files=True,
                type=["mp4", "mov", "webm", "mkv", "jpg", "jpeg", "png",
                      "webp", "mp3", "wav", "m4a", "txt"],
                key="chat_up_fallback")
            st.session_state["chat_fallback_files"] = _read_files(up)
        submission = st.chat_input("Mr Chhote se bolo...")
    if submission:
        if isinstance(submission, str):
            text, files = submission, st.session_state.pop(
                "chat_fallback_files", [])
        else:
            text = getattr(submission, "text", "") or ""
            files = _read_files(getattr(submission, "files", []))
        if text or files:
            _handle_message(chat, text, files)
    if chat["msgs"] and st.button("🗑️ Ye chat saaf karo", key="chat_clear"):
        chat["msgs"] = []
        chat["title"] = "Nayi chat"
        if chat.get("id"):
            _persist(chat_memory.get_store().clear_chat, chat)
        st.session_state.pop("pending_files", None)
        st.session_state.pop("pending_intent", None)
        st.rerun()


def page_script():
    st.subheader("Script / Hook / Caption banao")
    topic = st.text_input("Topic", placeholder="Iqra Hasan ki kahani",
                          key="sc_topic")
    c1, c2 = st.columns(2)
    minutes = c1.slider("Script kitne minute ki", 0.5, 5.0, 5.0, 0.5,
                        key="sc_min")
    style = c2.selectbox("Style", ["News documentary", "Reel/Shorts",
                                   "YouTube long video"], key="sc_style")
    b1, b2, b3, b4 = st.columns(4)
    action = None
    if b1.button("📝 Script", key="sc_b1"):
        action = lambda: ai_helper.script(topic, minutes, style)
    if b2.button("🪝 Hook", key="sc_b2"):
        action = lambda: ai_helper.hooks(topic)
    if b3.button("💬 Caption/Title", key="sc_b3"):
        action = lambda: ai_helper.caption_hashtags(topic)
    if b4.button("✂️ Editing plan", key="sc_b4"):
        action = lambda: ai_helper.edit_plan(topic, int(minutes * 60))
    if action:
        if not topic.strip():
            st.error("Pehle topic likho.")
        else:
            with st.spinner("Script ban rahi hai..."):
                st.session_state["script_out"] = action()
    if st.session_state.get("script_out"):
        st.text_area("Script / Jawab (copy karke Voice Studio me lagao)",
                     st.session_state["script_out"], height=420,
                     key="sc_out")
        st.download_button("⬇️ Download (.txt)",
                           st.session_state["script_out"], "script.txt",
                           key="sc_dl")

def page_reader():
    import video_reader as vr
    st.subheader("Video padho — script, matlab, analysis, engagement")
    up = st.file_uploader("Video upload karo",
                          type=["mp4", "mov", "mkv", "webm", "avi"],
                          key="vr_up")
    url = st.text_input("Ya YouTube URL dalo",
                        placeholder="https://www.youtube.com/watch?v=...",
                        key="vr_url")
    every = st.slider("Har kitne second par frame lo", 2, 15, 5,
                      key="vr_every")
    if st.button("📖 Video Padho", type="primary", key="vr_go") and (up or url):
        with tempfile.TemporaryDirectory() as td:
            title = ""
            if up:
                path = save_upload(up, td, "input")
                title = up.name
            else:
                with st.spinner("YouTube se video aa raha hai..."):
                    try:
                        path, title = vr.download_youtube(url, td)
                    except Exception as e:
                        st.error(f"YouTube video nahi aaya: {_safe_error(e)}")
                        path = None
            if path:
                with st.spinner("Frames + awaaz + analysis ho raha hai..."):
                    try:
                        st.session_state["vr_result"] = vr.read_video(
                            path, title, every)
                    except Exception as e:
                        st.error(f"Video nahi padha gaya: {_safe_error(e)}")
    r = st.session_state.get("vr_result")
    if r:
        st.success(f"Video padh liya — lambai "
                   f"{int(r['duration']//60)}:{int(r['duration']%60):02d} "
                   f"minute, {len(r['frames'])} frames dekhe.")
        t1, t2, t3, t4, t5 = st.tabs(
            ["📝 Script Nikalna", "💡 Matlab Samajhna",
             "🔍 Analysis Nikalna", "🚀 Engagement Analysis", "🖼️ Frames"])
        with t1:
            st.caption(r["transcript_note"])
            script = r["transcript"] or (
                "(Awaaz ka text nahi mila — Whisper install karo ya "
                "Analysis tab dekho.)")
            st.text_area("Video ki Script / Text", script, height=360,
                         key="vr_script")
            st.download_button("Script download (.txt)", script,
                               "video-script.txt", key="vr_dl1")
        with t2:
            st.markdown(r["analysis"])
            st.download_button("Matlab download (.txt)", r["analysis"],
                               "video-matlab.txt", key="vr_dl2")
        with t3:
            st.markdown(r["analysis"])
            st.download_button("Analysis download (.txt)", r["analysis"],
                               "video-analysis.txt", key="vr_dl3")
        with t4:
            st.markdown(r.get("engagement", ""))
            st.download_button("Engagement download (.txt)",
                               r.get("engagement", ""),
                               "video-engagement.txt", key="vr_dl4")
        with t5:
            cols = st.columns(4)
            for i, (sec, img) in enumerate(r["frames"]):
                with cols[i % 4]:
                    st.image(img, caption=f"{int(sec//60):02d}:{int(sec%60):02d}")

def page_editor():
    import editor
    e1, e2, e3 = st.tabs(["🎬 Video Edit", "🖼️ Photo + Voice Video",
                           "🖼️ Thumbnail"])
    with e1:
        video = st.file_uploader("Video upload karo (MP4/MOV/WEBM)",
                                 type=["mp4", "mov", "webm", "mkv"],
                                 key="ed_up")
        c1, c2, c3 = st.columns(3)
        fmt = c1.selectbox("Format", list(editor.FORMATS), key="ed_fmt")
        trim_start = c2.number_input("Trim shuru (second)", 0.0, step=0.5,
                                     key="ed_ts")
        trim_end = c3.number_input("Trim khatm (second, 0 = poori video)",
                                   0.0, step=0.5, key="ed_te")
        c4, c5, c6 = st.columns(3)
        zoom = c4.slider("Zoom (beech se bada)", 1.0, 2.5, 1.0, 0.05,
                         key="ed_zoom")
        blur_bg = c5.checkbox("Blur background (Reel style)", key="ed_blur")
        orig_vol = c6.slider("Video ki awaaz", 0.0, 1.5, 1.0, 0.05,
                             key="ed_ovol")
        headline = st.text_input("Headline / patti text (khaali = nahi)",
                                 placeholder="इक़रा हसन", key="ed_head")
        headline_pos = st.radio("Patti kahan", ["neeche", "upar"],
                                horizontal=True, key="ed_hpos")
        captions = st.text_area(
            "Captions (har line ek caption, video par burn honge)",
            height=100, key="ed_cap")
        music = st.file_uploader("Background music (optional MP3/WAV)",
                                 type=["mp3", "wav", "m4a"], key="ed_music")
        music_vol = st.slider("Music ki awaaz", 0.0, 1.0, 0.15, 0.01,
                              key="ed_mvol")
        if st.button("✂️ Video edit karo", type="primary", key="ed_go"):
            if not video:
                st.error("Pehle video upload karo.")
            else:
                with tempfile.TemporaryDirectory() as td:
                    try:
                        vp = save_upload(video, td, "input")
                        mp = save_upload(music, td, "music") if music else None
                        out = os.path.join(td, "edited.mp4")
                        with st.spinner("Editing ho rahi hai..."):
                            editor.edit_video(
                                vp, out, fmt=fmt, trim_start=trim_start,
                                trim_end=trim_end or None, zoom=zoom,
                                headline=headline,
                                headline_pos=headline_pos,
                                caption_lines=captions.splitlines(),
                                music_path=mp, music_volume=music_vol,
                                original_volume=orig_vol, blur_bg=blur_bg)
                        st.session_state["ed_video"] = open(out, "rb").read()
                        st.success("Video ready hai!")
                    except Exception as e:
                        st.error(f"Video nahi bani: {_safe_error(e)}")
        if st.session_state.get("ed_video"):
            show_video_download(st.session_state["ed_video"],
                                "edited-video.mp4")
    with e2:
        st.info("Photos narration order me do, voice jitni lambi video "
                "utni lambi (max 5 minute, 40 photo). Photo zoom hogi. "
                "Badi video ke liye GitHub Actions render bhi hai "
                "(README dekho).")
        photos = st.file_uploader("Photos (order me)",
                                  type=["jpg", "jpeg", "png", "webp"],
                                  accept_multiple_files=True,
                                  key="ed_photos")
        voice = st.file_uploader("Voice MP3/WAV (Voice Studio se bani "
                                 "MP3 yahan lagao)",
                                 type=["mp3", "wav", "m4a"], key="ed_voice")
        c1, c2 = st.columns(2)
        p_fmt = c1.selectbox("Format", list(editor.FORMATS), index=1,
                             key="ed_pfmt")
        p_zoom = c2.checkbox("Zoom effect", value=True, key="ed_pzoom")
        p_head = st.text_input("Headline / patti text",
                               placeholder="इक़रा हसन", key="ed_phead")
        p_cap = st.text_area("Captions (har line ek caption)", height=100,
                             key="ed_pcap")
        p_music = st.file_uploader("Background music (optional)",
                                   type=["mp3", "wav", "m4a"],
                                   key="ed_pmusic")
        p_mvol = st.slider("Music ki awaaz", 0.0, 1.0, 0.12, 0.01,
                           key="ed_pmvol")
        if st.button("🎞️ Photo video banao", type="primary", key="ed_pgo"):
            if not photos or not voice:
                st.error("Photos aur voice dono do.")
            else:
                with tempfile.TemporaryDirectory() as td:
                    try:
                        pp = [save_upload(p, td, f"photo{i:02d}")
                              for i, p in enumerate(photos)]
                        vp = save_upload(voice, td, "voice")
                        mp = (save_upload(p_music, td, "music")
                              if p_music else None)
                        out = os.path.join(td, "photo-video.mp4")
                        with st.spinner("Video ban rahi hai..."):
                            editor.photos_to_video(
                                pp, vp, out, fmt=p_fmt, music_path=mp,
                                music_volume=p_mvol, headline=p_head,
                                caption_lines=p_cap.splitlines(),
                                zoom_effect=p_zoom)
                        st.session_state["ed_pvideo"] = open(out, "rb").read()
                        st.success("Video ready hai!")
                    except Exception as e:
                        st.error(f"Video nahi bani: {_safe_error(e)}")
        if st.session_state.get("ed_pvideo"):
            show_video_download(st.session_state["ed_pvideo"],
                                "photo-video.mp4")
    with e3:
        t_video = st.file_uploader("Video upload karo",
                                   type=["mp4", "mov", "webm"], key="ed_tup")
        c1, c2 = st.columns(2)
        at_sec = c1.number_input("Kaun se second ka frame", 0.0, step=0.5,
                                 value=1.0, key="ed_tat")
        t_fmt = c2.selectbox("Format", list(editor.FORMATS), index=1,
                             key="ed_tfmt")
        t_head = st.text_input("Thumbnail par bada text",
                               placeholder="इक़रा का संसद तक का सफ़र",
                               key="ed_thead")
        if st.button("🖼️ Thumbnail banao", type="primary", key="ed_tgo"):
            if not t_video:
                st.error("Pehle video upload karo.")
            else:
                with tempfile.TemporaryDirectory() as td:
                    try:
                        vp = save_upload(t_video, td, "input")
                        out = os.path.join(td, "thumbnail.jpg")
                        editor.make_thumbnail(vp, out, at_second=at_sec,
                                              fmt=t_fmt, headline=t_head)
                        st.session_state["ed_thumb"] = open(out, "rb").read()
                    except Exception as e:
                        st.error(f"Thumbnail nahi bana: {_safe_error(e)}")
        if st.session_state.get("ed_thumb"):
            st.image(st.session_state["ed_thumb"])
            st.download_button("⬇️ Thumbnail download (JPG)",
                               st.session_state["ed_thumb"],
                               "thumbnail.jpg", mime="image/jpeg",
                               type="primary", key="ed_tdl")

def page_voice():
    import voices
    st.subheader("Text se Voice — 4 ladies + 4 gents")
    text = st.text_area("Text likho (Hindi Devanagari best chalega)",
                        placeholder="नमस्कार, आप देख रहे हैं रियल बुलेटिन...",
                        height=180, key="vs_text")
    up_txt = st.file_uploader("Ya .txt file upload karo", type=["txt"],
                              key="vs_up")
    if up_txt:
        text = up_txt.read().decode("utf-8", "ignore")
        st.info(f"File se {len(text)} akshar liye")
    st.caption(f"{len(text)} akshar • lagbhag "
               f"{max(1, len(text.split()) // 130)} minute ki awaaz")
    gender = st.radio("Awaaz chuno", ["👩 Ladies (4)", "👨 Gents (4)"],
                      horizontal=True, key="vs_gender")
    opts = [k for k in voices.VOICES if ("👩" in k) == ("Ladies" in gender)]
    voice = st.selectbox("Voice", opts, key="vs_voice")
    style = st.selectbox("Style / Tone", list(voices.STYLES.keys()),
                         help="Auto = text ke matlab se khud chune ga",
                         key="vs_style")
    c1, c2 = st.columns(2)
    speed = c1.slider("Speed", -30, 30, 0, key="vs_speed")
    pitch = c2.slider("Pitch (awaaz patli/bhaari)", -20, 20, 0,
                      key="vs_pitch")
    if st.button("🔊 Voice Banao", type="primary", key="vs_go"):
        if not text.strip():
            st.error("Pehle text likho")
        else:
            with st.spinner("Awaaz ban rahi hai..."):
                try:
                    data, used = voices.make_voice(
                        text, voice, style, speed, pitch)
                    st.session_state["vs_audio"] = data
                    st.session_state["vs_used"] = used
                except Exception as e:
                    st.error(f"Voice nahi bani: {_safe_error(e)}")
    if st.session_state.get("vs_audio"):
        st.success(f"Style use hua: {st.session_state.get('vs_used')}")
        st.audio(st.session_state["vs_audio"], format="audio/mp3")
        st.download_button("⬇️ MP3 Download",
                           st.session_state["vs_audio"],
                           "mr-chhote-voice.mp3", "audio/mpeg",
                           key="vs_dl")

def page_browser():
    import browser_agent as ba
    st.subheader("Browser Agent — browsing yahan live dikhegi")
    st.caption("Captcha/OTP/login aaye to agent rukega, aap takeover "
               "panel se bharoge, phir Resume. Submit/payment se pehle "
               "aapki Haan zaroori. Sirf positive kaam.")
    snap = ba.STATE.snapshot()
    status = snap["status"]
    STATUS_HI = {
        "idle": "⚪ Taiyaar hai — task do",
        "running": "🟢 Browsing chal rahi hai...",
        "need_user": "⏸️ Ruka hai — aapka takeover chahiye (captcha/OTP/login)",
        "need_approval": "✋ Ruka hai — submit/payment approval chahiye",
        "done": "✅ Task khatm",
        "error": "❌ Gadbad ho gayi",
        "stopped": "🛑 Roka gaya",
    }
    st.write(STATUS_HI.get(status, status))
    task = st.text_input("Task bolo... jaise: google par mausam check karo",
                         key="ba_task")
    if st.button("▶️ Task shuru karo", type="primary", key="ba_go") and task:
        ba.start_task(task)
        st.rerun()
    for role, text in snap["chat"][-15:]:
        with st.chat_message(role):
            st.write(text)
    c1, c2, c3 = st.columns(3)
    if c1.button("▶️ Resume", disabled=status != "need_user", key="ba_resume"):
        ba.resume()
        st.rerun()
    if c2.button("🛑 Roko",
                 disabled=status not in ("running", "need_user",
                                         "need_approval"),
                 key="ba_stop"):
        ba.stop()
        st.rerun()
    if c3.button("🔄 Refresh", key="ba_refresh"):
        st.rerun()
    if status == "need_approval":
        st.warning(snap["pending_reason"])
        a1, a2 = st.columns(2)
        if a1.button("✅ Haan, click karo", key="ba_yes"):
            ba.approve(True)
            st.rerun()
        if a2.button("🚫 Nahi, mat karo", key="ba_no"):
            ba.approve(False)
            st.rerun()
    if snap["url"]:
        st.caption(f"{snap['title']} — {snap['url']}")
    if snap["screenshot"]:
        st.image(snap["screenshot"], use_container_width=True)
    else:
        st.info("Task doge to browser khulega aur yahan live dikhega.")
    with st.expander("👤 Takeover panel — khud chalao (captcha/OTP ke time)",
                     expanded=status == "need_user"):
        st.caption("Agent ruka ho tab yahan se khud click/type karo, "
                   "phir Resume dabao. PC par HEADLESS=0 chalao to asli "
                   "mouse se bhi takeover hoga (README dekho).")
        m_url = st.text_input("Site kholo (URL)",
                              placeholder="https://example.com",
                              key="ba_murl")
        if st.button("🌐 Ye site kholo", key="ba_mgoto") and m_url:
            ba.manual({"kind": "goto", "url": m_url})
            time.sleep(2)
            st.rerun()
        elements = snap["elements"]
        if elements:
            labels = [f"[{e['id']}] {e['tag']} {e.get('type', '')} — "
                      f"{(e.get('text') or e.get('placeholder') or '')[:60]}"
                      for e in elements]
            pick = st.selectbox("Element chuno", labels, key="ba_pick")
            eid = elements[labels.index(pick)]["id"]
            m_text = st.text_input(
                "Isme likho (OTP/password bhi yahi se, khud ka haath)",
                key="ba_mtext")
            b1, b2, b3, b4 = st.columns(4)
            if b1.button("🖱️ Click", key="ba_mclick"):
                ba.manual({"kind": "click", "element_id": eid})
                time.sleep(2)
                st.rerun()
            if b2.button("⌨️ Likho", key="ba_mtype"):
                ba.manual({"kind": "type", "element_id": eid,
                           "text": m_text})
                time.sleep(1)
                st.rerun()
            if b3.button("⏎ Enter", key="ba_menter"):
                ba.manual({"kind": "key", "key": "Enter"})
                time.sleep(2)
                st.rerun()
            if b4.button("⬇️ Scroll", key="ba_mscroll"):
                ba.manual({"kind": "scroll"})
                time.sleep(1)
                st.rerun()
        else:
            st.write("Abhi koi element nahi — pehle task/site kholo.")
    with st.expander("📜 Step log"):
        for line in snap["log"][-40:]:
            st.write(line)
    if status == "running":
        time.sleep(2)
        st.rerun()

def page_upload():
    import upload as uploader
    st.subheader("Video upload karo — YouTube / Instagram")
    st.caption("Upload API se hota hai (browser se nahi). Token Secrets "
               "me dalo — README dekho. Token na ho to video download "
               "karke manual upload karo.")
    u1, u2 = st.tabs(["▶️ YouTube", "📸 Instagram Reel"])
    with u1:
        yt_video = st.file_uploader("Video file (MP4)",
                                    type=["mp4", "mov", "webm"],
                                    key="up_yt_video")
        yt_title = st.text_input("Title", key="up_yt_title")
        yt_desc = st.text_area("Description", height=100, key="up_yt_desc")
        yt_ok = st.checkbox("Haan, ye video public upload karna hai",
                            key="up_yt_ok")
        if st.button("⬆️ YouTube par upload karo", type="primary",
                     key="up_yt_go"):
            if not yt_video or not yt_title.strip():
                st.error("Video aur title dono do.")
            elif not yt_ok:
                st.error("Pehle upar Haan wala box tick karo.")
            else:
                with tempfile.TemporaryDirectory() as td:
                    vp = save_upload(yt_video, td, "upload")
                    with st.spinner("Upload ho raha hai..."):
                        try:
                            st.success(uploader.upload_youtube(
                                vp, yt_title, yt_desc))
                        except Exception as e:
                            st.error(f"Upload nahi hua: {_safe_error(e)}")
    with u2:
        st.info("Instagram ko video ka public URL chahiye (file nahi). "
                "Account Business/Creator + Facebook Page linked ho.")
        ig_url = st.text_input("Video ka public URL", key="up_ig_url")
        ig_caption = st.text_area("Caption", height=100, key="up_ig_cap")
        ig_ok = st.checkbox("Haan, ye Reel publish karna hai",
                            key="up_ig_ok")
        if st.button("⬆️ Instagram par publish karo", type="primary",
                     key="up_ig_go"):
            if not ig_url.strip():
                st.error("Pehle video URL do.")
            elif not ig_ok:
                st.error("Pehle upar Haan wala box tick karo.")
            else:
                with st.spinner("Publish ho raha hai..."):
                    try:
                        st.success(uploader.upload_instagram(
                            ig_url, ig_caption))
                    except Exception as e:
                        st.error(f"Publish nahi hua: {_safe_error(e)}")


# ============================================================ Router
apply_theme(st.session_state.dark, st.session_state.page != "chat")
sidebar()
_PAGES = {"chat": page_chat, "script": page_script, "reader": page_reader,
          "editor": page_editor, "voice": page_voice,
          "browser": page_browser, "upload": page_upload}
_PAGES[st.session_state.page]()
