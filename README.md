# Mr Chhote (मिस्टर छोटे) — Free Agent

Left side chatting, right side Script / Video. Gemini model switch:
Flash (20/din) → Flash-Lite (500/din) → Gemma (14,400/din).
Ek ki limit khatm to dusra khud chalega.

## Deploy — Streamlit Cloud + GitHub (free, card nahi)

1. **GitHub account** banao (github.com), naya repository `mr-chhote` banao.
2. Is folder ki saari file repo me upload karo
   (`.github/workflows/render-video.yml` bhi, folder ke saath).
3. **Gemini API key** lo: aistudio.google.com → Get API key.
   Key chat me mat bhejo.
4. **Streamlit Cloud**: share.streamlit.io → GitHub se login →
   New app → repo `mr-chhote`, main file `streamlit_app.py` → Deploy.
5. App ke **Settings → Secrets** me ye dalo:
   GEMINI_API_KEY = "yahan-apni-key"
6. App khulega — left chatting, right script/video.

## Video render — GitHub Actions (free bada CPU)

1. Repo ke `render_input/` folder me dalo: photos (01.jpg, 02.jpg...
   narration order me), `voice.mp3`, chaaho to `music.mp3`.
2. GitHub repo → **Actions** tab → "Mr Chhote Video Render" →
   **Run workflow** → headline likho → Run.
3. Khatm hone par neeche **Artifacts** se `mr-chhote-video` download karo.
   720p, 5 minute tak, transparent patti + patli white line + headline.

## Sach baat (limit)
- Streamlit free app 12 ghante bina use ke so jata hai, kholne par jag jata hai.
- Smart model sirf 20 request/din, phir Lite/Gemma (kam smart).
- Video render GitHub Actions se karo, Streamlit par slow hoga.
- Upload YouTube/Instagram API se hoga (`upload.py`), browser se nahi.
