# Mr Chhote

Public app hai — koi bhi use kar sakta hai. ChatGPT jaisi chat hai:
chat me hi bolo "video edit karo", "channel idea do", "channel analyse karo",
"script banao", "awaaz banao", aur neeche **+ button** se photo/video/audio
lagao. Kaam chat me hi hokar download milega. Baaki tools sidebar ke
☰ Menu me bhi hain.

## Kya-kya hai (tabs)

| Tab | Kaam |
|---|---|
| 💬 Chatting (left) | Mr Chhote se baat, permanent yaad (memory) ke saath — neeche wala hissa padho |
| 📝 Script | Topic se script, hook, caption/title/hashtag, editing plan |
| 📖 Video Reader | Video padho — Script Nikalna, Matlab Samajhna, Analysis, Engagement (hook/retention/viral/bore/sudhar), Frames |
| 🎬 AI Video Editor | Video edit (trim/zoom/caption/patti/music/9:16-16:9), Photo+Voice video, Thumbnail |
| 🎤 Voice Studio | Text se voice — 4 ladies + 4 gents, Storytelling/News/Vlog/Emotional/Auto tone |
| 🌐 Browser Agent | Browsing live dikhegi, click/type/scroll khud karega; captcha/OTP/login par rukega, aap takeover karke bharoge, phir Resume; submit/payment se pehle aapki Haan |
| ⬆️ Upload | YouTube / Instagram upload (API se, token lagana hoga) |

AI dimaag: Gemini model switch — Flash (20 request/din) → Flash-Lite
(500/din) → Gemma (14,400/din). Ek ki limit khatm to dusra khud chalega.

## Deploy — GitHub + Streamlit Cloud (free, card nahi)

1. **GitHub** (github.com) par naya repository banao, naam `mr-chhote`.
2. Is folder ki **saari file** repo me upload karo — `.github` folder,
   `packages.txt`, `requirements.txt`, `.streamlit` folder bhi.
   (`.gitignore` ki wajah se `secrets.toml` aur `memory.db` upload nahi honge,
   ye sahi hai.)
3. **Gemini API key** lo: aistudio.google.com → Get API key.
   **Key chat me ya GitHub me kabhi mat dalo.**
4. **Streamlit Cloud**: share.streamlit.io → GitHub se login → New app →
   repo `mr-chhote`, main file `streamlit_app.py` → Deploy.
5. App ke **Settings → Secrets** me ye dalo (apni asli key ke saath):

   ```
   GEMINI_API_KEY = "yahan-apni-key-dalo"
   ```

6. App khulega — left chatting, right saare tabs. Link bookmark kar lo.

## Chat yaad (memory) permanent karo — zaroor padho

Chat ab save/load hoti hai aur pichli baat Gemini ko context me jati hai,
isliye Mr Chhote ko yaad rehta hai pehle kya bola tha.

**Lekin ek sach baat:** Railway / Streamlit Cloud ki disk temporary hoti
hai. Wahan bina database ke chat sirf session bhar (ya server restart tak)
yaad rahegi — redeploy/restart par mit jayegi. Permanent yaad ke liye
ek free Postgres lagana hoga, 2 minute ka kaam hai:

### Tareeka 1 — Supabase free Postgres (sabse asaan, salah yahi hai)

1. supabase.com par free account banao → **New project** (koi bhi naam,
   database password khud banao aur sambhal kar rakho).
2. Project khulne par upar **Connect** button → **Connection string** →
   **URI** wala copy karo. Usme `[YOUR-PASSWORD]` ki jagah apna database
   password dalo.
3. Railway me: project → service `mr-chhote` → **Variables** →
   **New Variable** → naam `DATABASE_URL`, value me wahi poori line
   paste karo → **Add** → **Deploy**.
   (Streamlit Cloud par: Settings → Secrets me
   `DATABASE_URL = "postgresql://..."` dalo.)
4. Bas. Table app khud bana legi. Sidebar ke ☰ Menu me
   "🧠 Yaad: Chat permanent save ho rahi hai" dikhega.

**DATABASE_URL chat me ya GitHub me kabhi mat dalo** — usme password hai.
Sirf Railway Variables / Streamlit Secrets me dalo.

### Tareeka 2 — Supabase API key se

1. Supabase project → **SQL Editor** me `supabase_setup.sql` file ka
   poora text paste karke **Run** dabao (table banegi).
2. **Settings → API** se Project URL aur `service_role` key lo.
3. Railway Variables me `SUPABASE_URL` aur `SUPABASE_SERVICE_ROLE_KEY`
   dalo → Deploy. (Ye key bhi secret hai, chat/GitHub me mat dalo.)

### Bina database ke (sirf PC / local)

Kuch mat karo — chat `memory.db` file me save hogi. Apne PC par ye
permanent hai. Railway par ye file restart par mit jayegi.

### Meri chat dusre phone par kaise milegi?

Login nahi hai, isliye pehchan link me rehti hai (`?uid=...`).
Wahi link bookmark karke kholo to purani chat wapas milegi.
Sidebar ☰ Menu me **memory code** bhi dikhta hai — dusre phone par
app khol kar wahi code "Purana memory code dalo" me dalo,
purani chat aa jayegi. Code kisi aur ko mat do, usse tumhari chat
khul sakti hai.

## Apne PC par chalao (Browser Agent ke liye sabse best)

PC par browser dikhega aur captcha/OTP par **asli mouse se takeover** hoga.

```
pip install -r requirements.txt
playwright install chromium
```

Phir `.streamlit/secrets.toml.example` ko copy karke
`.streamlit/secrets.toml` banao aur usme apni key dalo. Phir:

- Windows: `run_local.bat` double-click karo
- Mac/Linux: `bash run_local.sh`

(FFmpeg bhi chahiye video ke liye — ffmpeg.org se lagao.)

## Badi video render — GitHub Actions (free bada CPU)

1. Repo ke `render_input/` folder me dalo: photos (`01.jpg`, `02.jpg`...
   narration order me), `voice.mp3`, chaaho to `music.mp3`.
2. GitHub repo → **Actions** tab → "Mr Chhote Video Render" →
   **Run workflow** → headline likho → Run.
3. Khatm hone par neeche **Artifacts** se `mr-chhote-video` download karo.
   720p, 5 minute tak, transparent patti + patli white line + headline.

## Upload tab ke token (optional, baad me)

- **YouTube**: Google Cloud Console → YouTube Data API v3 on → OAuth client
  → refresh token. Secrets me `YT_CLIENT_ID`, `YT_CLIENT_SECRET`,
  `YT_REFRESH_TOKEN` dalo. Free quota lagbhag 6 upload/din.
- **Instagram**: Business/Creator account + Facebook Page linked ho.
  Secrets me `IG_USER_ID`, `IG_ACCESS_TOKEN` dalo. Video ka public URL
  chahiye, file nahi chalegi.
- Token na ho to koi baat nahi — video download karke manual upload karo.

## Sach baat (limit, pehle se jaan lo)

- **Streamlit free app** 12 ghante bina use ke so jata hai, kholne par jag
  jata hai (1 minute lag sakta hai). RAM kam hai — **Browser Agent cloud par
  slow/crash ho sakta hai** aur wahan asli mouse takeover nahi milta,
  takeover panel se element chun kar click/type karna hoga. Browser Agent
  **PC par chalana best hai**.
- **Gemini free limit**: smart model sirf 20 request/din, phir Lite/Gemma
  (kam smart). Browser Agent ka har step = 1 request.
- **Video Reader**: awaaz ka transcript chahiye to `requirements.txt` me
  `faster-whisper` wali line ka `#` hatao (bada hai, free CPU par slow).
  Bina uske frames se matlab/analysis/engagement milega, boli script nahi.
  Ek video = 2 Gemini request (analysis + engagement).
- **Voice Studio**: free awaaz hai, koi key nahi chahiye. Hindi Devanagari
  text sabse saaf bolta hai. Ek baar me 8000 akshar tak.
- **Editing**: captions ka time barabar baantta hai, awaaz se khud match
  nahi karta. Free CPU par 1080p lambi video slow hogi — halka format ya
  GitHub Actions render use karo.
- **Browser Agent sirf positive kaam karega** — spam, fake views, botting,
  hacking, captcha-bypass par saaf mana karega. Password/OTP khud kabhi
  type nahi karta, captcha solve nahi karta — wahan aapko bharna hoga.
  Kuch site bot-browser rok deti hain, wahan login/captcha baar-baar aayega.
- Ye sab **free hai, lekin lifetime-free ki guarantee koi nahi deta** —
  free limit kal badal sakti hai.

## File kaunsi kis kaam ki

- `streamlit_app.py` — poori app (left chat + right tabs)
- `agent.py` — chat + script ka dimaag (pichli baat context me jati hai)
- `memory.py` — chat save/load (Postgres/Supabase permanent, sqlite fallback)
- `supabase_setup.sql` — Supabase API tareeke ke liye table banane ka SQL
- `ai_helper.py` — script/hook/caption/editing-plan
- `video_reader.py` — video padhna (frames + analysis + engagement)
- `editor.py` — FFmpeg editing engine
- `video.py` — GitHub Actions wala photo+voice video builder
- `voices.py` — 8 awaaz + style/tone
- `browser_agent.py` + `gemini_brain.py` + `guardrails.py` — browser agent
- `upload.py` — YouTube/Instagram upload
- `requirements.txt` / `packages.txt` — Streamlit Cloud ke liye
