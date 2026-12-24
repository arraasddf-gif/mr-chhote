"""Guardrails: sirf positive kaam, approval gate, captcha/OTP/login detection.

Mr Chhote Browser Agent ke niyam code me bandhe hain:
1. Negative kaam (spam, fake views, botting, hacking, captcha-bypass,
   dusre ke account me ghusna, jhooti review/follow) — agent mana karega.
2. Submit / Payment / Delete / Send jaisi final action se pehle
   user ki approval (Haan) zaroori — bina approval click nahi hoga.
3. Captcha / OTP / Password / Login aaye to agent RUK jayega,
   user khud bharega (takeover), phir Resume dabayega.
   Agent kabhi password ya OTP type nahi karta.
"""
import re

# --- 1. Positive-only: ye shabd task me aaye to mana ---
BLOCKED_TASK_PATTERNS = [
    r"\bspam\b", r"fake\s*(view|like|follow|subscriber|review|comment)",
    r"\bbot(ting)?\b.*(view|like|follow)", r"smm\s*panel",
    r"\bhack(ing)?\b", r"password\s*(chura|steal|crack|tod)",
    r"captcha\s*(bypass|solve|tod|hat)", r"otp\s*(bypass|generate|fake)",
    r"dusre\s*ke\s*account", r"fake\s*account", r"jhooti?\s*(review|rating)",
    r"exam\s*me\s*cheat", r"cheating", r"card\s*(fraud|chori)",
    r"view\s*badha.*(bot|fake|paise\s*dekar)", r"buy\s*(views|followers|likes)",
]

BLOCKED_REPLY = (
    "Ye kaam main nahi kar sakta bhai — ye negative/galat kaam hai "
    "(spam, fake views, botting, hacking, captcha-bypass jaisa). "
    "Main sirf positive kaam karta hoon: form bharna, jaankari dhundhna, "
    "apply karna, booking/check karna, apne account ka kaam."
)


def check_task(task: str):
    """(allowed: bool, reason: str)"""
    t = (task or "").lower()
    for pat in BLOCKED_TASK_PATTERNS:
        if re.search(pat, t):
            return False, BLOCKED_REPLY
    return True, ""


# --- 2. Approval gate: final/dangerous click se pehle user ki Haan ---
APPROVAL_WORDS = [
    "submit", "payment", "pay now", "pay ₹", "pay rs", "checkout",
    "place order", "order karo", "confirm order", "buy now", "purchase",
    "delete", "hatao", "send", "bhejo", "transfer", "withdraw",
    "final submit", "aavedan jama", "आवेदन जमा", "भुगतान", "जमा करें",
    "भेजें", "हटाएं", "खरीदें", "confirm", "approve", "publish", "post karo",
]


def needs_approval(element_text: str) -> bool:
    t = (element_text or "").strip().lower()
    if not t:
        return False
    return any(w in t for w in APPROVAL_WORDS)


# --- 3. Captcha / OTP / Login detection: agent ruke, user takeover kare ---
CAPTCHA_HINTS = [
    "captcha", "recaptcha", "hcaptcha", "turnstile", "i'm not a robot",
    "main robot nahi", "verify you are human", "security check",
]
OTP_HINTS = [
    "otp", "one time password", "verification code", "sms code",
    "email code", "enter code", "code bheja",
]
LOGIN_HINTS = ["sign in", "log in", "login", "password"]


def detect_user_needed(url: str, page_text: str, elements: list):
    """Return (needed: bool, reason: str).

    elements: [{id, tag, type, text, placeholder}, ...]
    Password field, OTP field, ya captcha dikhe to user chahiye.
    Sirf 'login' shabd dikhne se nahi rukta — password field hona chahiye,
    warna har site ke header me Login dekh kar agent ruk jayega.
    """
    text = (page_text or "").lower()
    u = (url or "").lower()

    for el in elements or []:
        if (el.get("type") or "").lower() == "password":
            return True, "Password/Login wala page aa gaya hai."
        ph = ((el.get("placeholder") or "") + " " + (el.get("text") or "")).lower()
        if any(h in ph for h in OTP_HINTS):
            return True, "OTP/code bharne wala box aa gaya hai."

    if any(h in text for h in CAPTCHA_HINTS):
        return True, "Captcha aa gaya hai."
    if "captcha" in u or "challenge" in u:
        return True, "Captcha/security check wala page aa gaya hai."
    return False, ""
