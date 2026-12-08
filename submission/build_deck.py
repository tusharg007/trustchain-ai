"""Renders deck.html to TrustChain_AI_SNH26_deck.pdf (16:9, one slide per page)."""
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PROJECT_ID = "bt23csd043@iiitn.ac.in"

html = (HERE / "deck.html").read_text(encoding="utf-8").replace("{{PROJECT_ID}}", PROJECT_ID)
tmp = HERE / "_deck_render.html"
tmp.write_text(html, encoding="utf-8")

with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={"width": 1600, "height": 900})
    page.goto(tmp.as_uri(), wait_until="networkidle")
    page.evaluate("document.fonts.ready")
    page.pdf(path=str(HERE / "TrustChain_AI_SNH26_deck.pdf"), width="1600px", height="900px", print_background=True)
    for i, el in enumerate(page.locator("section.slide").all(), 1):
        if i in (1, 3, 4, 9):
            el.screenshot(path=str(HERE / f"_preview_{i}.png"))
    b.close()
tmp.unlink()
print("ok")
