"""Browser Agent engine: Playwright browser + Gemini dimaag + user takeover.

Kaise chalta hai:
- Background thread me asli Chromium browser khulta hai (Playwright).
- Har step: screenshot + elements -> Gemini agla action decide karta hai
  -> click/type/scroll/goto hota hai -> naya screenshot right side dikhta hai.
- Captcha/OTP/Password aaye: agent RUKTA hai (state=need_user),
  user takeover karke khud bharta hai, phir Resume dabata hai.
  Local PC par browser dikhta hai (HEADLESS=0) — asli mouse se takeover.
  Cloud par manual panel se takeover (element number click / text type).
- Submit/Payment/Delete/Send click se pehle: state=need_approval,
  user Haan dabaye tabhi click hoga.
- Password field me agent kabhi type nahi karta. OTP bhi nahi.
"""
import os
import subprocess
import sys
import threading
import time

import gemini_brain as gemini
import guardrails

MAX_STEPS = 30
VIEWPORT = {"width": 1280, "height": 800}

# Page ke interactive elements ko number do, taaki Gemini id se chun sake
_SNAPSHOT_JS = """
() => {
  const els = [...document.querySelectorAll(
    'a, button, input, select, textarea, [role=button], [onclick]')];
  const out = [];
  let id = 0;
  for (const el of els) {
    const r = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    if (r.width === 0 || r.height === 0 || style.visibility === 'hidden'
        || style.display === 'none') continue;
    el.setAttribute('data-agent-id', id);
    out.push({
      id: id,
      tag: el.tagName.toLowerCase(),
      type: (el.getAttribute('type') || ''),
      text: (el.innerText || el.value || el.getAttribute('aria-label') || '').slice(0, 120),
      placeholder: (el.getAttribute('placeholder') || ''),
    });
    id++;
    if (id >= 120) break;
  }
  return out;
}
"""


class AgentState:
    """UI aur engine ke beech shared state (thread-safe)."""

    def __init__(self):
        self.lock = threading.Lock()
        self.status = "idle"   # idle|running|need_user|need_approval|done|error|stopped
        self.task = ""
        self.screenshot = None        # jpeg bytes
        self.url = ""
        self.title = ""
        self.elements = []
        self.log = []                 # Hinglish step lines
        self.chat = []                # (role, text)
        self.pending_action = None    # approval ke liye ruka hua action
        self.pending_reason = ""
        self.manual_queue = []        # takeover me user ke manual command
        self._resume = threading.Event()
        self._approval = None         # True/False/None
        self._stop = False

    def say(self, role, text):
        with self.lock:
            self.chat.append((role, text))

    def note(self, text):
        with self.lock:
            self.log.append(text)

    def snapshot(self):
        with self.lock:
            return {
                "status": self.status, "task": self.task,
                "screenshot": self.screenshot, "url": self.url,
                "title": self.title, "elements": list(self.elements),
                "log": list(self.log), "chat": list(self.chat),
                "pending_reason": self.pending_reason,
            }


STATE = AgentState()
_thread = None


def _ensure_chromium():
    """Chromium na mile to ek baar install try karo (cloud par kaam aata hai)."""
    try:
        subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"],
                       check=False, timeout=300, capture_output=True)
    except Exception:
        pass


class BrowserAgent:
    def __init__(self, state: AgentState):
        self.s = state
        self.pw = None
        self.browser = None
        self.page = None

    # ---------- browser kholo / band karo ----------
    def open_browser(self):
        from playwright.sync_api import sync_playwright
        headless = os.environ.get("HEADLESS", "1") != "0"
        self.pw = sync_playwright().start()
        try:
            self.browser = self.pw.chromium.launch(headless=headless)
        except Exception:
            self.s.note("Chromium nahi mila, install try kar raha hoon (ek baar, time lagega)...")
            _ensure_chromium()
            self.browser = self.pw.chromium.launch(headless=headless)
        ctx = self.browser.new_context(viewport=VIEWPORT)
        self.page = ctx.new_page()
        self.page.goto("about:blank")
        self.refresh()

    def close(self):
        try:
            if self.browser:
                self.browser.close()
            if self.pw:
                self.pw.stop()
        except Exception:
            pass

    # ---------- page ki haalat UI ko do ----------
    def refresh(self):
        try:
            self.s.screenshot = self.page.screenshot(type="jpeg", quality=55)
            self.s.url = self.page.url
            self.s.title = self.page.title()
            self.s.elements = self.page.evaluate(_SNAPSHOT_JS)
        except Exception as e:
            self.s.note(f"Screenshot/elements nahi mile: {e}")

    def page_text(self):
        try:
            return self.page.inner_text("body")[:4000]
        except Exception:
            return ""

    # ---------- ek action chalao ----------
    def do_action(self, action: dict) -> str:
        kind = action.get("action")
        eid = action.get("element_id")
        if kind == "goto" and action.get("url"):
            self.page.goto(action["url"], timeout=60000)
            self.page.wait_for_timeout(1500)
            return f"Site kholi: {action['url']}"
        if kind == "scroll":
            self.page.mouse.wheel(0, 700)
            self.page.wait_for_timeout(800)
            return "Neeche scroll kiya"
        if kind == "wait":
            self.page.wait_for_timeout(3000)
            return "Thoda ruka (page load hone diya)"
        if kind in ("click", "type") and eid is not None:
            loc = self.page.locator(f'[data-agent-id="{eid}"]').first
            el = next((e for e in self.s.elements if e["id"] == eid), {})
            if kind == "type":
                if (el.get("type") or "").lower() == "password":
                    raise PermissionError("password-field")
                loc.click(timeout=10000)
                loc.fill(action.get("text") or "", timeout=10000)
                return f"[{eid}] me likha: {action.get('text','')[:60]}"
            loc.click(timeout=10000)
            self.page.wait_for_timeout(1500)
            return f"[{eid}] click kiya: {(el.get('text') or '')[:60]}"
        return f"Action samajh nahi aaya: {kind}"

    def manual_command(self, cmd: dict) -> str:
        """Takeover me user ka manual command (cloud par asli mouse nahi milta)."""
        kind = cmd.get("kind")
        if kind == "goto":
            return self.do_action({"action": "goto", "url": cmd["url"]})
        if kind == "click":
            return self.do_action({"action": "click", "element_id": cmd["element_id"]})
        if kind == "type":
            # User khud type kar raha hai takeover me — password/OTP bhi chalega,
            # kyunki ye user ka apna haath hai, agent ka nahi.
            loc = self.page.locator(f'[data-agent-id="{cmd["element_id"]}"]').first
            loc.click(timeout=10000)
            loc.fill(cmd.get("text") or "", timeout=10000)
            return f"User ne [{cmd['element_id']}] me khud likha"
        if kind == "key":
            self.page.keyboard.press(cmd.get("key") or "Enter")
            self.page.wait_for_timeout(1200)
            return f"User ne key dabayi: {cmd.get('key')}"
        if kind == "scroll":
            return self.do_action({"action": "scroll"})
        return "Manual command samajh nahi aaya"

    # ---------- rukna: user takeover / approval ----------
    def wait_for_user(self, reason: str):
        self.s.status = "need_user"
        self.s.pending_reason = reason
        self.s.say("assistant",
                   f"⏸️ Ruk gaya bhai — {reason} "
                   "Browser ka control aapke paas hai. Captcha/OTP/login khud bhar do, "
                   "phir **Resume** dabao, main aage badhunga.")
        self.refresh()
        self.s._resume.clear()
        while not self.s._resume.wait(timeout=1):
            # Takeover ke dauran user ke manual command chalao
            while self.s.manual_queue:
                cmd = self.s.manual_queue.pop(0)
                try:
                    self.s.note("👤 " + self.manual_command(cmd))
                except Exception as e:
                    self.s.note(f"Manual command fail: {e}")
                self.refresh()
            if self.s._stop:
                return
        self.s.status = "running"
        self.s.pending_reason = ""
        self.s.say("assistant", "▶️ Control wapas mil gaya, aage badh raha hoon.")
        self.refresh()

    def wait_for_approval(self, action: dict, element_text: str) -> bool:
        self.s.status = "need_approval"
        self.s.pending_action = action
        self.s.pending_reason = (
            f"Final wala button hai: “{element_text[:80]}”. "
            "Ye dabane se submit/payment ho sakta hai.")
        self.s.say("assistant",
                   f"✋ Approval chahiye bhai — {self.s.pending_reason} "
                   "Haan dabao to hi click karunga.")
        self.refresh()
        self.s._approval = None
        self.s._resume.clear()
        while not self.s._resume.wait(timeout=1):
            if self.s._stop:
                return False
        approved = bool(self.s._approval)
        self.s.status = "running"
        self.s.pending_action = None
        self.s.pending_reason = ""
        self.s.say("assistant", "✅ Approval mil gaya, click kar raha hoon."
                   if approved else "🚫 Theek hai, wo click nahi kiya. Dusra rasta dhundhta hoon.")
        return approved

    # ---------- main loop ----------
    def run_task(self, task: str):
        s = self.s
        ok, why = guardrails.check_task(task)
        if not ok:
            s.say("assistant", why)
            s.status = "done"
            return
        s.status = "running"
        s.task = task
        history = []
        try:
            if not self.page:
                self.open_browser()
            s.say("assistant", f"🤖 Task shuru: {task}")
            for step in range(1, MAX_STEPS + 1):
                if s._stop:
                    s.status = "stopped"
                    s.say("assistant", "🛑 Task rok diya.")
                    return
                self.refresh()

                # Captcha/OTP/password dikha? Pehle user ko do.
                needed, reason = guardrails.detect_user_needed(
                    s.url, self.page_text(), s.elements)
                if needed:
                    self.wait_for_user(reason)
                    if s._stop:
                        s.status = "stopped"
                        return
                    continue

                action = gemini.decide(task, history, s.url, s.title,
                                       s.elements, s.screenshot)
                kind = action.get("action")
                reason = action.get("reason") or ""
                s.note(f"Step {step}: {kind} — {reason}")

                if kind == "done":
                    s.status = "done"
                    s.say("assistant", f"✅ Ho gaya bhai! {reason}")
                    self.refresh()
                    return
                if kind == "ask_user":
                    self.wait_for_user(reason or "Mujhe aapki madad chahiye.")
                    history.append(f"User se madad li: {reason}")
                    continue

                # Approval gate: final button?
                if kind == "click" and action.get("element_id") is not None:
                    el = next((e for e in s.elements
                               if e["id"] == action["element_id"]), {})
                    label = el.get("text") or el.get("placeholder") or ""
                    if guardrails.needs_approval(label):
                        if not self.wait_for_approval(action, label):
                            history.append(
                                f"User ne '{label[:50]}' click karne se mana kiya, "
                                "dusra rasta lo ya done bolo.")
                            continue

                try:
                    result = self.do_action(action)
                    history.append(f"Step {step}: {result} ({reason})")
                    s.note("✔ " + result)
                except PermissionError:
                    self.wait_for_user("Password wala box hai — ye aap khud bharo.")
                    history.append("Password user ne khud bhara.")
                except Exception as e:
                    history.append(f"Step {step} fail: {e}")
                    s.note(f"⚠️ Step fail, phir try karunga: {e}")
                    self.page.wait_for_timeout(1500)
                self.refresh()
                time.sleep(0.6)

            s.status = "done"
            s.say("assistant",
                  f"⏱️ {MAX_STEPS} step ho gaye, task abhi pura nahi hua. "
                  "Batao aage kya karun, ya naya task do.")
        except Exception as e:
            s.status = "error"
            s.say("assistant", f"❌ Gadbad ho gayi: {e}")
        finally:
            self.refresh()


# ---------- UI se bulane wale function ----------
_agent = None


def start_task(task: str):
    global _thread, _agent
    if _thread and _thread.is_alive() and STATE.status in (
            "running", "need_user", "need_approval"):
        STATE.say("assistant", "Ek task pehle se chal raha hai bhai, pehle use pura/roko.")
        return
    STATE._stop = False
    STATE.say("user", task)
    if _agent is None:
        _agent = BrowserAgent(STATE)
    _thread = threading.Thread(target=_agent.run_task, args=(task,), daemon=True)
    _thread.start()


def resume():
    STATE._resume.set()


def approve(yes: bool):
    STATE._approval = yes
    STATE._resume.set()


def stop():
    STATE._stop = True
    STATE._resume.set()


def manual(cmd: dict):
    STATE.manual_queue.append(cmd)
