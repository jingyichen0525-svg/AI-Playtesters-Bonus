"""Offline (file://) smoke test of the built packets in headless Chromium.

usage: python3 check_packets.py <unzipped Human_Playtest_Packet dir> <unzipped trial dir> <screenshot dir>
Checks: every build loads and responds to input with no page errors; A and B of a game do not share
saved state; START.html renders a schedule, records ratings and exports a CSV; a trial's PLAY.html
reaches its game.
"""
import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

HP, TRIAL, SHOTS = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
SHOTS.mkdir(parents=True, exist_ok=True)
res = {}


def url(p: Path) -> str:
    return p.resolve().as_uri()


def play(page, game):
    info = {}
    if game == "water-sort":
        page.click("#btn-start")
        page.locator(".tube").nth(0).click()
        info["selected"] = page.locator(".tube.sel").count()
    elif game == "gem-match":
        info["moves_start"] = page.text_content("#moves")
        box = page.locator("#game").bounding_box(); t = box["width"] / 8
        for r in range(8):
            for c in range(7):
                before = page.text_content("#moves")
                page.mouse.click(box["x"] + (c + .5) * t, box["y"] + (r + .5) * t)
                page.mouse.click(box["x"] + (c + 1.5) * t, box["y"] + (r + .5) * t)
                if page.text_content("#moves") != before:
                    info["moves_after"] = page.text_content("#moves"); return info
    elif game == "2048":
        page.wait_for_function("window.gameManager && window.gameManager.ui", timeout=8000)
        page.locator(".game-container").focus()
        for k in ["ArrowLeft", "ArrowUp", "ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp"]:
            page.keyboard.press(k)
        info["moves"] = page.text_content(".moves-container")
    elif game == "retroban":
        page.click("#splash-screen button")
        page.wait_for_timeout(600)
        for k in ["ArrowLeft", "ArrowUp", "ArrowRight", "ArrowDown", "ArrowLeft"]:
            page.keyboard.press(k)
        page.wait_for_timeout(200)
        info["moves"] = page.evaluate("document.querySelector('sokoban-game').shadowRoot.querySelector('.move-count').textContent")
        info["collection"] = page.evaluate("document.querySelector('sokoban-game').shadowRoot.querySelector('.titlebar div div').textContent")
        info["sounds_loaded"] = page.evaluate("Object.values(document.querySelector('sokoban-game')._sounds).every(s => !!s.buffer)")
    return info


with sync_playwright() as p:
    b = p.chromium.launch()
    # One persistent context for all builds: mimics one person's Chrome, so shared file:// storage is real.
    ctx = b.new_context(viewport={"width": 1000, "height": 1000}, accept_downloads=True)
    for game in ["water-sort", "gem-match", "2048", "retroban"]:
        for v in "AB":
            page = ctx.new_page(); errs = []
            page.on("pageerror", lambda e, errs=errs: errs.append(str(e)))
            page.on("console", lambda m, errs=errs: errs.append("console: " + m.text) if m.type == "error" else None)
            page.goto(url(HP / "games" / f"{game}-{v}" / "index.html"))
            page.wait_for_timeout(900)
            info = play(page, game)
            page.wait_for_timeout(300)
            page.screenshot(path=str(SHOTS / f"{game}-{v}.png"))
            info["errors"] = errs
            res[f"{game}-{v}"] = info
            page.close()
    # Storage isolation: A's 2048 game is saved; B must start fresh (0 moves) after A was played.
    page = ctx.new_page()
    page.goto(url(HP / "games" / "2048-A" / "index.html"))
    page.wait_for_function("window.gameManager && window.gameManager.ui", timeout=8000)
    res["isolation_2048_A_resumes_own_game"] = page.text_content(".moves-container")
    page.close()
    keys = ctx.new_page(); keys.goto(url(HP / "START.html"))
    res["storage_keys_sample"] = keys.evaluate("Object.keys(localStorage).sort().slice(0,40)")
    keys.close()

    # START.html: pick a code, fill every rating, export CSV.
    page = ctx.new_page(); errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(url(HP / "START.html"))
    page.select_option("#code", "P03")
    page.wait_for_timeout(200)
    radios = page.locator(".scale")
    n = radios.count()
    for i in range(n):
        radios.nth(i).locator("label").nth((i * 3) % 10).click()
    page.locator("textarea[data-note]").first.fill('Liked it, but "undo" was hidden, sort of')
    res["start_status"] = page.text_content("#status")
    res["start_first_game_order"] = page.locator(".ver h3").first.inner_text()
    with page.expect_download() as dl:
        page.click("#dl")
    d = dl.value; path = SHOTS / d.suggested_filename; d.save_as(str(path))
    res["csv_file"] = d.suggested_filename
    res["csv_head"] = path.read_text().splitlines()[:3]
    res["csv_rows"] = len(path.read_text().strip().splitlines())
    page.screenshot(path=str(SHOTS / "START.png"), full_page=True)
    page.reload(); page.wait_for_timeout(300)
    res["start_persists_after_reload"] = page.locator(".ver.done").count()
    res["start_errors"] = errs
    page.close()

    # A trial packet.
    page = ctx.new_page()
    page.goto(url(TRIAL / "PLAY.html")); page.wait_for_timeout(1500)
    res["trial_landed_on"] = page.url.split("/")[-2:]
    page.close()
    b.close()
print(json.dumps(res, indent=1))
