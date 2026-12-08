"""Records the TrustChain demo video and captures deck screenshots from the running app.

Prereqs: backend on :8000, frontend on :5173, `pip install playwright && playwright install chromium`.
Usage: python submission/record_demo.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

APP = "http://localhost:5173"
API = "http://127.0.0.1:8000/api"
OUT = Path(__file__).resolve().parent
SHOTS = OUT / "shots"
CASE = "TC-0788"

CAPTION_JS = """
window.__cap = (html) => {
  let el = document.getElementById('__cap');
  if (!el) {
    el = document.createElement('div'); el.id = '__cap';
    Object.assign(el.style, {position:'fixed', left:'50%', bottom:'26px', transform:'translateX(-50%)', zIndex: 99999,
      background:'rgba(11,11,11,.94)', color:'#efefef', border:'1px solid #c9a24a', borderRadius:'12px',
      padding:'12px 24px', font:'500 21px Inter, system-ui, sans-serif', maxWidth:'1300px', textAlign:'center',
      boxShadow:'0 10px 40px rgba(0,0,0,.65)', pointerEvents:'none', transition:'opacity .35s'});
    document.body.appendChild(el);
  }
  el.innerHTML = html || ''; el.style.opacity = html ? 1 : 0;
};
window.__card = (html) => {
  let el = document.getElementById('__card');
  if (!html) { if (el) el.remove(); return; }
  if (!el) {
    el = document.createElement('div'); el.id = '__card';
    Object.assign(el.style, {position:'fixed', inset:0, zIndex:100000, display:'flex', flexDirection:'column',
      alignItems:'center', justifyContent:'center', textAlign:'center', color:'#efefef',
      background:'radial-gradient(ellipse at top, #1a1712 0%, #0b0b0b 60%)', font:'400 24px Inter, system-ui'});
    document.body.appendChild(el);
  }
  el.innerHTML = html;
};
"""

TITLE = """
<div style="font-size:72px">⚖️</div>
<div style="font:800 64px 'Playfair Display', Georgia, serif; margin-top:8px">Trust<span style="color:#c9a24a">Chain</span> AI</div>
<div style="font-size:28px; color:#9c9c9c; margin-top:10px">A self-auditing AI decision engine where every loan stands trial</div>
<div style="font-size:20px; color:#c9a24a; margin-top:34px; letter-spacing:.2em">SNH'26 · TRACK 1 (AI) · SNH-AI-05 · TUSHAR GHOSH</div>
"""
OUTRO = """
<div style="font:800 52px 'Playfair Display', Georgia, serif">Evidence. Debate. Doubt. Rules. <span style="color:#c9a24a">Accountability.</span></div>
<div style="font-size:24px; color:#9c9c9c; margin-top:18px; max-width:1100px; line-height:1.5">
Every decision ships with a tamper-evident, machine-readable trace.<br/>Every outcome is audited, so the next decision is better calibrated.</div>
<div style="font-size:22px; color:#c9a24a; margin-top:30px">github.com/tusharg007/trustchain-ai</div>
"""


def api_post(path: str, body: dict | None = None):
    req = urllib.request.Request(f"{API}{path}", data=json.dumps(body or {}).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())


def cap(page: Page, text: str, hold: float = 0.0):
    page.evaluate("t => window.__cap(t)", text)
    if hold:
        page.wait_for_timeout(int(hold * 1000))


def scroll_to(page: Page, y: int, wait: float = 1.2):
    page.evaluate("y => window.scrollTo({top: y, behavior: 'smooth'})", y)
    page.wait_for_timeout(int(wait * 1000))


def center(page: Page, selector: str, wait: float = 2.0):
    """Smoothly scroll so the element sits mid-screen."""
    page.locator(selector).first.evaluate("el => el.scrollIntoView({behavior: 'smooth', block: 'center'})")
    page.wait_for_timeout(int(wait * 1000))


def scroll_el(page: Page, selector: str, wait: float = 1.2):
    page.locator(selector).first.scroll_into_view_if_needed()
    page.wait_for_timeout(int(wait * 1000))


def shot(page: Page, name: str, full: bool = False):
    if page.evaluate("!!window.__cap"):
        page.evaluate("() => window.__cap('')")
        page.wait_for_timeout(400)
    page.screenshot(path=str(SHOTS / f"{name}.png"), full_page=full)


def courtroom_flow(page: Page, record: bool):
    c = (lambda t, h=0.0: cap(page, t, h)) if record else (lambda t, h=0.0: None)

    page.goto(APP)
    page.wait_for_selector(f"text={CASE}")
    if record:
        page.evaluate("h => window.__card(h)", TITLE)
        page.wait_for_timeout(5000)
        page.evaluate("() => window.__card('')")
    c("<b>The Docket:</b> 300 real applicants from UCI German Credit. Their repayment outcomes are <b>sealed</b>.", 5)
    c("Protected attributes (sex/marital status, age, nationality) are excluded and never reach the court.", 4)
    if not record:
        shot(page, "01_docket")

    page.locator(f"button:has-text('{CASE}')").first.click()
    page.wait_for_selector("text=Convene the court")
    c("Opening case TC-0788. Each document becomes a numbered <b>exhibit</b> with its source recorded.", 4)
    page.locator("text=Convene the court").click()
    c("A <span style='color:#eb6263'>Prosecutor</span> argues for denial, a <span style='color:#338ced'>Defender</span> for approval, and a <span style='color:#c9a24a'>Judge</span> must cite evidence.", 0)
    page.wait_for_selector(".stamp", timeout=60000)
    page.wait_for_timeout(1500)
    c("Verdict stamped. The Judge said DENY, but policy <b>POL-05</b> sent it to a human: confidence was below 60%.", 5)
    if not record:
        shot(page, "02_courtroom_top")
    c("Every argument cites exhibit ids; citations to evidence that doesn't exist are stripped by the self-audit.", 4)
    center(page, "text=Pricing the doubt")
    c("The <b>Confidence Engine</b> prices the doubt: model → trust-weighted → penalties for conflicts and gaps → calibrated.", 5)
    if not record:
        shot(page, "03_courtroom_mid")
    center(page, "text=Did the court behave?")
    c("<b>Policy Clerk</b> enforces hard rules. <b>Self-audit</b> strips hallucinated citations and verifies the trace hash.", 5)
    if not record:
        shot(page, "04_courtroom_audit")

    scroll_el(page, "text=Evidence Board", 1)
    page.locator("text=Evidence Board").click()
    page.wait_for_timeout(800)
    center(page, ".react-flow")
    c("The <b>Evidence Graph</b>: sources → exhibits → credit dimensions → arguments → verdict.", 5)
    if not record:
        shot(page, "05_evidence_board")
    page.locator("text=Decision Trace").click()
    page.wait_for_timeout(600)
    page.locator("summary:has-text('confidence')").first.click()
    center(page, "text=Copy JSON", 1.5)
    c("Machine-readable <b>Decision Trace</b> (schema trustchain.trace/1.0), SHA-256 hashed and tamper-evident.", 5)
    if not record:
        shot(page, "06_trace")

    scroll_to(page, 0, 1)
    page.locator("nav >> text=Docket").click()
    page.wait_for_selector("text=Decide next 50")
    c("Now the clerks decide 50 more cases with the offline agents (about 9 ms each)…", 0)
    page.locator("text=Decide next 50").click()
    page.wait_for_selector("text=Clerks are deciding", state="detached", timeout=120000)
    page.wait_for_timeout(1500)
    c("Decisions are on record, but nobody knows yet who will actually repay.", 3)

    page.locator("header >> text=Time Machine").click()
    page.wait_for_selector("text=Pull the lever")
    c("Enter the <b>Time Machine</b>: fast-forward 6 months and unseal the real outcomes.", 3)
    page.locator("text=Pull the lever").click()
    page.wait_for_selector("text=Outcomes revealed", timeout=60000)
    page.wait_for_timeout(1200)
    c("Predicted vs. actual: accuracy, Brier score, and referrals that saved us from a wrong auto-verdict.", 5)
    c("<b>Error attribution:</b> evidence misled, reasoning error, policy forced, or missing info. Trust in each source updates.", 5)
    if not record:
        shot(page, "07_time_machine")
    modal = page.locator("div.max-w-4xl")
    modal.hover()
    page.mouse.wheel(0, 700)
    page.wait_for_timeout(1500)
    c("Post-mortems name the exhibits that lied. The self-declared Application Form loses trust; the Bureau and Bank gain it.", 5)
    if not record:
        shot(page, "08_postmortems")
    page.keyboard.press("Escape")
    page.wait_for_timeout(600)

    page.locator("nav >> text=Learning Lab").click()
    page.wait_for_selector("text=Assumed vs. learned reliability")
    page.wait_for_timeout(1200)
    c("<b>Learning Lab:</b> assumed vs. learned source reliability, and the Judge's <b>overconfidence index</b>.", 5)
    if not record:
        shot(page, "09_lab_top")
    center(page, "text=Reliability diagram")
    c("Reliability diagram and trust by epoch: confidence is checked against reality, not taken on the model's word.", 5)
    if not record:
        shot(page, "10_lab_charts")

    scroll_to(page, 0, 1)
    page.locator("nav >> text=Courtroom").click()
    page.wait_for_selector("text=Re-try this case")
    c("Back to TC-0788. Same applicant, but the court has learned since then…", 2)
    page.locator("text=Re-try this case").click()
    page.wait_for_selector(".stamp", timeout=60000)
    page.wait_for_timeout(1500)
    center(page, "text=What actually happened")
    c("The re-trial uses <b>updated source trust</b>, and the post-mortem shows the real outcome and who was to blame.", 6)
    if not record:
        shot(page, "11_retrial_postmortem")

    if record:
        cap(page, "")
        page.evaluate("h => window.__card(h)", OUTRO)
        page.wait_for_timeout(6000)


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    vids = OUT / "_video_tmp"
    shutil.rmtree(vids, ignore_errors=True)

    with sync_playwright() as p:
        browser = p.chromium.launch()

        # Pass 1: crisp 2x screenshots for the deck
        api_post("/reset")
        ctx = browser.new_context(viewport={"width": 1600, "height": 900}, device_scale_factor=2)
        ctx.add_init_script(CAPTION_JS)
        page = ctx.new_page()
        courtroom_flow(page, record=False)
        ctx.close()

        # Pass 2: captioned screen recording
        api_post("/reset")
        ctx = browser.new_context(viewport={"width": 1600, "height": 900}, record_video_dir=str(vids),
                                  record_video_size={"width": 1600, "height": 900})
        ctx.add_init_script(CAPTION_JS)
        page = ctx.new_page()
        t0 = time.time()
        courtroom_flow(page, record=True)
        video_path = Path(page.video.path())
        ctx.close()
        browser.close()
        print(f"recorded {time.time() - t0:.0f}s")

    mp4 = OUT / "TrustChain_AI_demo.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video_path), "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart", str(mp4)], check=True)
    shutil.rmtree(vids, ignore_errors=True)
    print("video:", mp4)


if __name__ == "__main__":
    main()
