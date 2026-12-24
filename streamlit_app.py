"""Mr Chhote (मिस्टर छोटे) — SAB software ek jagah, ek hi app.

Left side: Chatting (hamesha).
Right side tabs: Script | Video Reader | AI Video Editor | Voice Studio |
                 Browser Agent | Upload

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

import agent
import ai_helper

st.set_page_config(page_title="Mr Chhote", layout="wide")
st.title("🤖 Mr Chhote (मिस्टर छोटे) — Sab Software Ek Jagah")
st.caption("Left chatting • Right: Script, Video Reader, AI Video Editor, "
           "Voice Studio, Browser Agent, Upload — sab free.")
if not "".join(os.environ.get("GEMINI_API_KEY", "").split()):
    st.warning("GEMINI_API_KEY set nahi hai — Chat/Script/Analysis/Browser "
               "Agent ke liye README dekh kar key lagao. Editing aur Voice "
               "bina key ke bhi chalegi.")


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


left, right = st.columns([1, 1.6])

# ============================================================ LEFT: CHAT
with left:
    st.subheader("💬 Chatting")
    if "chat" not in st.session_state:
        st.session_state.chat = []
    for role, text in st.session_state.chat[-30:]:
        with st.chat_message(role):
            st.write(text)
    msg = st.chat_input("Mr Chhote se bolo...")
    if msg:
        st.session_state.chat.append(("user", msg))
        with st.spinner("Mr Chhote soch raha hai..."):
            reply = agent.ask(msg)
        st.session_state.chat.append(("assistant", reply))
        st.rerun()
    if st.button("🗑️ Chat saaf karo", key="chat_clear"):
        st.session_state.chat = []
        st.rerun()

# ============================================================ RIGHT: TABS
with right:
    (tab_script, tab_reader, tab_editor, tab_voice,
     tab_browser, tab_upload) = st.tabs(
        ["📝 Script", "📖 Video Reader", "🎬 AI Video Editor",
         "🎤 Voice Studio", "🌐 Browser Agent", "⬆️ Upload"])

    # -------------------------------------------------------- Script
    with tab_script:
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

    # -------------------------------------------------------- Video Reader
    with tab_reader:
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

    # -------------------------------------------------------- AI Video Editor
    with tab_editor:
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

    # -------------------------------------------------------- Voice Studio
    with tab_voice:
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

    # -------------------------------------------------------- Browser Agent
    with tab_browser:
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

    # -------------------------------------------------------- Upload
    with tab_upload:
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
