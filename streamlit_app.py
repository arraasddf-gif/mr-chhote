"""Mr Chhote — Streamlit app. Left chat, right script/video tabs.
Secrets: Streamlit Cloud Settings > Secrets me GEMINI_API_KEY dalo.
"""
import os, tempfile
import streamlit as st
import agent

# st.secrets se key env me dalo (agent.py env padhta hai)
try:
    if "GEMINI_API_KEY" in st.secrets:
        os.environ["GEMINI_API_KEY"] = st.secrets["GEMINI_API_KEY"]
except Exception:
    pass

st.set_page_config(page_title="Mr Chhote", layout="wide")
st.title("Mr Chhote (मिस्टर छोटे)")

left, right = st.columns([1, 1])

with left:
    st.subheader("Chatting")
    if "chat" not in st.session_state:
        st.session_state.chat = []
    for role, text in st.session_state.chat:
        with st.chat_message(role):
            st.write(text)
    msg = st.chat_input("Mr Chhote se bolo...")
    if msg:
        st.session_state.chat.append(("user", msg))
        reply = agent.ask(msg)
        st.session_state.chat.append(("assistant", reply))
        st.rerun()

with right:
    tab1, tab2 = st.tabs(["Script", "Video"])
    with tab1:
        topic = st.text_input("Topic", placeholder="Iqra Hasan ki kahani")
        minutes = st.slider("Minute", 1, 5, 5)
        if st.button("Script banao") and topic:
            with st.spinner("Script ban rahi hai..."):
                st.session_state.script = agent.script(topic, minutes)
        if st.session_state.get("script"):
            st.text_area("Script", st.session_state.script, height=400)
            st.download_button("Script download", st.session_state.script, "script.txt")
    with tab2:
        st.info("Badi video ke liye GitHub Actions render use karo (README dekho). "
                "Yahan chhoti video try ho sakti hai agar ffmpeg ho.")
        headline = st.text_input("Headline", "Iqra Hasan")
        photos = st.file_uploader("Photos (narration order me)", type=["jpg", "png"],
                                  accept_multiple_files=True)
        voice = st.file_uploader("Voice MP3", type=["mp3", "wav"])
        music = st.file_uploader("Music MP3 (optional)", type=["mp3", "wav"])
        if st.button("Video banao") and photos and voice:
            import video as vid
            with tempfile.TemporaryDirectory() as td:
                pp = []
                for i, p in enumerate(photos):
                    path = os.path.join(td, f"p{i}.jpg")
                    open(path, "wb").write(p.getbuffer()); pp.append(path)
                vp = os.path.join(td, "voice.mp3"); open(vp, "wb").write(voice.getbuffer())
                mp = None
                if music:
                    mp = os.path.join(td, "music.mp3"); open(mp, "wb").write(music.getbuffer())
                out = os.path.join(td, "mr-chhote.mp4")
                try:
                    with st.spinner("Video ban rahi hai..."):
                        vid.build_video(pp, vp, mp, headline, out)
                    st.video(out)
                    st.download_button("Video download", open(out, "rb").read(), "mr-chhote.mp4")
                except Exception as e:
                    st.error(f"Video nahi bani: {e}. GitHub Actions se render karo.")
