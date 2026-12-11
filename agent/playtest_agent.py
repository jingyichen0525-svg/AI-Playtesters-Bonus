"""AI playtest agent: an OpenAI vision model plays each blinded game build and rates it.

How it works (one trial):
  1. Unzip the trial packet (Txx.zip) and open its PLAY.html in a fresh Chromium (Playwright),
     with empty browser storage, so no trial can see another.
  2. Loop: take a screenshot (with a faint coordinate grid) + the page's visible text, send them
     to the model with the trial's PROMPT.txt, and carry out the ONE action it returns
     (click, key press, scroll, wait, finish). Only these actions exist, so the agent cannot read
     source code, open other pages or use the address bar.
  3. When the agent finishes (or the action/time budget runs out), it gets its own notes and a
     final screenshot and writes the report the prompt asks for: a play log + a JSON block with
     the three 1-10 ratings and functionality pros/cons.
  4. The full exchange is saved to agent/logs/Txx.md (+ Txx.json, first/last screenshots) and the
     scores go into data/ai_scores.csv.

Setup (once):
    pip install -r requirements.txt
    python -m playwright install chromium
    set the OPENAI_API_KEY environment variable (never put the key in a file in this repo)

Run (from the repository root):
    python agent/playtest_agent.py --check                    # 1 cheap call: key + model work?
    python agent/playtest_agent.py --only T01 --headed        # one trial, watch it play
    python agent/playtest_agent.py --workers 4                # all remaining trials, 4 at a time

Trials that already have scores in data/ai_scores.csv are skipped (use --redo to rerun them).
"""
import argparse
import base64
import csv
import io
import json
import os
import random
import re
import shutil
import sys
import tempfile
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = "gpt-6.1-terra"
VIEW_W, VIEW_H = 1000, 800
KEYS_OK = {"ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Enter", "Space", "Escape", "Backspace", "Tab"}

HARNESS = """You are taking part in a playtest through a test harness that controls a real web browser for you.
The harness has already opened PLAY.html, so the game is on screen. Below are your playtest
instructions (verbatim), then how to act through the harness.

=== PLAYTEST INSTRUCTIONS ===
{prompt}
=== HOW TO ACT DURING PLAY ===
Every turn you get a screenshot of the browser window ({w}x{h} pixels; a faint grid is drawn every
100 px, labelled with x along the top and y down the left; origin is the top-left corner) plus the
page's visible text and your own recent notes. Reply with ONE JSON object for THIS turn only and nothing
else. Do not write actions or observations for later turns: you will see the result of this action on
the next turn, and only the first JSON object you write is carried out.
{{"observation": "what you see now, briefly", "plan": "what you will try next, briefly", "action": {{...}}}}
Allowed actions (exactly one per turn):
  {{"type": "click", "x": <int>, "y": <int>}}            click at that screen point
  {{"type": "key", "key": "ArrowLeft"}}                   one key: ArrowLeft/Right/Up/Down, Enter, Space,
                                                         Escape, Backspace, Tab, or a single letter/digit
  {{"type": "keys", "keys": ["ArrowLeft", "ArrowUp"]}}    up to 5 keys pressed one after another
  {{"type": "scroll", "dy": <int>, "x": <int>, "y": <int>}}  scroll what is under (x,y) (positive dy = down;
                                                         x,y optional, default: centre of the window)
  {{"type": "wait", "ms": <int up to 2000>}}
  {{"type": "finish"}}                                    stop playing (allowed after {min_actions} actions)
You cannot type URLs, open other pages or read source code. Play the game as a person would.
After you finish, the harness will ask for your final report in the REPLY FORMAT above."""

FINAL = """Play is over ({n} actions, {mins:.1f} minutes). Your notes from the session, in order:
{notes}

The last screenshot is attached. Now write your final report exactly as the REPLY FORMAT in your
playtest instructions says: a short play log (5-10 bullet points), then exactly one ```json block with
integer ratings from 1 to 10. Use minutes_played = {mins:.1f} and actions_taken = {n}."""


# ----------------------------------------------------------------------------- helpers
def load_trials(packets: Path):
    """Map trial id -> zip path (accepts the LLM_Trial_Packets folder, its trials/ folder, or its ZIP)."""
    if packets.suffix == ".zip":
        tmp = Path(tempfile.mkdtemp(prefix="llm_packets_"))
        with zipfile.ZipFile(packets) as z:
            z.extractall(tmp)
        packets = tmp
    cands = list(packets.rglob("T[0-9][0-9].zip"))
    if not cands:
        sys.exit(f"No trial ZIPs (T01.zip ...) found under {packets}")
    return {p.stem: p for p in cands}


def read_scores():
    with open(REPO / "data" / "ai_scores.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return rows


def write_score(result):
    path = REPO / "data" / "ai_scores.csv"
    rows = read_scores()
    fields = list(rows[0].keys())
    for r in rows:
        if r["trial_id"] == result["trial_id"]:
            r.update({k: v for k, v in result["csv"].items() if k in fields})
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def grid_jpeg(png_bytes: bytes) -> bytes:
    from PIL import Image, ImageDraw
    im = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
    over = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    for x in range(100, im.width, 100):
        d.line([(x, 0), (x, im.height)], fill=(255, 0, 255, 55), width=1)
        d.text((x + 2, 2), str(x), fill=(255, 0, 255, 200))
    for y in range(100, im.height, 100):
        d.line([(0, y), (im.width, y)], fill=(255, 0, 255, 55), width=1)
        d.text((2, y + 2), str(y), fill=(255, 0, 255, 200))
    out = io.BytesIO()
    Image.alpha_composite(im, over).convert("RGB").save(out, "JPEG", quality=75)
    return out.getvalue()


def parse_json(text: str):
    """First ```json block, else the last {...} object in the text; None if nothing parses."""
    m = re.search(r"```json\s*(\{.*?\})\s*```", text, re.S)
    cands = [m.group(1)] if m else []
    depth, start = 0, None
    for i, ch in enumerate(text):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
            if depth == 0:
                cands.append(text[start:i + 1])
    for c in (cands[:1] + cands[::-1]):
        try:
            return json.loads(c)
        except Exception:
            continue
    return None


class Model:
    """Thin wrapper over the Responses API (or a random mock for testing the harness offline)."""

    def __init__(self, name: str, mock: bool):
        self.name, self.mock = name, mock
        self.json_mode = True  # per-turn replies: the API returns exactly one JSON object
        self.tokens_in = self.tokens_out = 0
        if not mock:
            from openai import OpenAI
            if not os.environ.get("OPENAI_API_KEY"):
                sys.exit("OPENAI_API_KEY is not set. Set it as an environment variable (see README).")
            self.client = OpenAI()

    def ask(self, instructions: str, text: str, jpeg: bytes, final: bool = False) -> str:
        if self.mock:
            return self._mock(final)
        content = [{"type": "input_text", "text": text},
                   {"type": "input_image", "image_url": "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()}]
        last = None
        for attempt in range(5):
            try:
                kw = {}
                if self.json_mode and not final:
                    kw["text"] = {"format": {"type": "json_object"}}
                r = self.client.responses.create(model=self.name, instructions=instructions,
                                                 input=[{"role": "user", "content": content}], **kw)
                u = getattr(r, "usage", None)
                if u:
                    self.tokens_in += getattr(u, "input_tokens", 0) or 0
                    self.tokens_out += getattr(u, "output_tokens", 0) or 0
                return r.output_text or ""
            except Exception as e:  # rate limits, timeouts: back off; bad model/key: stop
                last = e
                msg = str(e)
                if any(s in msg for s in ("model_not_found", "does not exist", "invalid_api_key", "Incorrect API key")):
                    raise SystemExit(f"OpenAI API error: {msg}\nCheck OPENAI_API_KEY and --model.")
                if self.json_mode and not final and ("json_object" in msg or "response_format" in msg or "text.format" in msg):
                    self.json_mode = False  # model without JSON mode: fall back to plain replies
                    continue
                time.sleep(min(60, 3 * 2 ** attempt))
        raise RuntimeError(f"OpenAI API failed after retries: {last}")

    def _mock(self, final):
        if final:
            s = [random.randint(4, 9) for _ in range(3)]
            return ("- mock play log\n```json\n" + json.dumps({
                "engaging": s[0], "functionality": s[1], "continue": s[2],
                "functionality_pros": ["mock pro"], "functionality_cons": ["mock con"],
                "rationale": "mock rationale"}) + "\n```")
        a = random.choice([{"type": "click", "x": random.randint(50, 950), "y": random.randint(50, 750)},
                           {"type": "key", "key": random.choice(["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"])},
                           {"type": "keys", "keys": ["ArrowLeft", "ArrowUp"]}, {"type": "wait", "ms": 200}])
        return json.dumps({"observation": "mock", "plan": "mock", "action": a})


def do_action(page, a: dict, game_dir: str) -> str:
    t = (a or {}).get("type")
    try:
        if t == "click":
            x, y = int(a["x"]), int(a["y"])
            if not (0 <= x < VIEW_W and 0 <= y < VIEW_H):
                return f"click ({x},{y}) is outside the {VIEW_W}x{VIEW_H} window; nothing happened"
            page.mouse.click(x, y)
            res = f"clicked ({x},{y})"
        elif t in ("key", "keys"):
            keys = [a["key"]] if t == "key" else list(a.get("keys", []))[:5]
            done = []
            for k in keys:
                k = str(k)
                if k not in KEYS_OK and not (len(k) == 1 and k.isprintable()):
                    return f"key '{k}' is not allowed; pressed {done or 'nothing'}"
                page.keyboard.press(k)
                done.append(k)
                page.wait_for_timeout(120)
            res = "pressed " + ", ".join(done)
        elif t == "scroll":
            x = min(VIEW_W - 1, max(0, int(a.get("x", VIEW_W // 2))))
            y = min(VIEW_H - 1, max(0, int(a.get("y", VIEW_H // 2))))
            page.mouse.move(x, y)  # the wheel scrolls whatever is under the pointer
            page.mouse.wheel(0, int(a.get("dy", 300)))
            res = f"scrolled {int(a.get('dy', 300))} at ({x},{y})"
        elif t == "wait":
            page.wait_for_timeout(max(0, min(2000, int(a.get("ms", 500)))))
            res = "waited"
        elif t == "finish":
            return "finish"
        else:
            return f"unknown action {a!r}; nothing happened"
    except Exception as e:
        return f"action failed: {e}"
    page.wait_for_timeout(450)  # let animations settle
    if not page.url.startswith(game_dir):  # a footer link etc.: stay inside the game
        page.goto(game_dir + "index.html")
        page.wait_for_timeout(800)
        res += " (that left the game page, so the harness returned to the game)"
    return res


# ----------------------------------------------------------------------------- one trial
def run_trial(tid: str, zip_path: str, meta: dict, model_name: str, mock: bool, headed: bool,
              max_actions: int, min_actions: int, max_minutes: float) -> dict:
    from playwright.sync_api import sync_playwright
    logs = REPO / "agent" / "logs"
    (logs / "screens").mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=f"{tid}_"))
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(work)
    root = next(p for p in work.iterdir() if p.is_dir())
    prompt = (root / "PROMPT.txt").read_text(encoding="utf-8")
    instructions = HARNESS.format(prompt=prompt, w=VIEW_W, h=VIEW_H, min_actions=min_actions)
    game_dir = (root / "game").resolve().as_uri() + "/"
    model = Model(model_name, mock)
    steps, notes, dialogs = [], [], []
    t0 = time.time()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not headed)
        ctx = browser.new_context(viewport={"width": VIEW_W, "height": VIEW_H})  # fresh storage per trial
        page = ctx.new_page()
        page.on("dialog", lambda d: (dialogs.append(d.message), d.accept()))
        ctx.on("page", lambda pg: pg.close() if pg != page else None)  # no extra tabs
        page.goto((root / "PLAY.html").resolve().as_uri())
        page.wait_for_timeout(1800)
        first_shot = None
        last_result = "game opened"
        n_actions = 0
        while True:
            elapsed = (time.time() - t0) / 60
            jpeg = grid_jpeg(page.screenshot(type="png"))
            first_shot = first_shot or jpeg
            if n_actions >= max_actions or elapsed >= max_minutes:
                break
            try:
                vis = page.evaluate("document.body ? document.body.innerText : ''")[:1500]
            except Exception:
                vis = ""
            text = (f"Turn {n_actions + 1} (budget {max_actions} actions, {max_minutes:.0f} minutes). "
                    f"Elapsed: {elapsed:.1f} min.\nResult of your last action: {last_result}\n"
                    f"Your recent notes:\n" + ("\n".join(notes[-12:]) or "(none yet)") +
                    f"\n\nVisible page text:\n{vis or '(none)'}")
            reply = model.ask(instructions, text, jpeg)
            j = parse_json(reply) or {}
            a = j.get("action") if isinstance(j.get("action"), dict) else {"type": "wait", "ms": 300}
            if a.get("type") == "finish" and n_actions < min_actions:
                result = f"finish refused: play at least {min_actions} actions first ({n_actions} so far)"
            else:
                result = do_action(page, a, game_dir)
            if result == "finish":
                steps.append({"turn": n_actions + 1, "minute": round(elapsed, 2), "reply": reply, "action": a,
                              "result": "finished"})
                break
            n_actions += 1
            notes.append(f"{n_actions}. saw: {str(j.get('observation', ''))[:160]} | did: {json.dumps(a)} -> {result}")
            steps.append({"turn": n_actions, "minute": round(elapsed, 2), "reply": reply, "action": a, "result": result})
            last_result = result
        minutes = (time.time() - t0) / 60
        final_prompt = FINAL.format(n=n_actions, mins=minutes, notes="\n".join(notes) or "(none)")
        final_reply = model.ask(instructions, final_prompt, jpeg, final=True)
        browser.close()

    (logs / "screens" / f"{tid}_first.jpg").write_bytes(first_shot)
    (logs / "screens" / f"{tid}_last.jpg").write_bytes(jpeg)
    shutil.rmtree(work, ignore_errors=True)

    rep = parse_json(final_reply) or {}

    def score(k):
        try:
            v = int(rep.get(k))
            return v if 1 <= v <= 10 else ""
        except Exception:
            return ""
    ok = all(score(k) != "" for k in ("engaging", "functionality", "continue"))
    tool = "Mock agent (harness test)" if mock else "Custom Playwright agent (agent/playtest_agent.py) via OpenAI Responses API"
    csv_row = {"agent_tool": tool, "model": model.name if not mock else "mock", "session_date": date.today().isoformat(),
               "engagement": score("engaging"), "functionality": score("functionality"),
               "willingness_to_continue": score("continue"),
               "functionality_pros": "; ".join(map(str, rep.get("functionality_pros", []) or [])),
               "functionality_cons": "; ".join(map(str, rep.get("functionality_cons", []) or [])),
               "rationale": str(rep.get("rationale", "")), "log_file": f"agent/logs/{tid}.md"}

    # ---- logs
    (logs / f"{tid}.json").write_text(json.dumps({
        "trial_id": tid, "game": meta["game"], "version": meta["version"], "trial": meta["trial"],
        "model": csv_row["model"], "date": csv_row["session_date"], "actions": n_actions,
        "minutes": round(minutes, 2), "tokens_in": model.tokens_in, "tokens_out": model.tokens_out,
        "dialogs": dialogs, "instructions": instructions, "steps": steps,
        "final_request": final_prompt, "final_reply": final_reply, "parsed": rep}, indent=1), encoding="utf-8")
    md = [f"# Trial {tid}: {meta['game']}, {meta['version']} version ({meta['trial']})", "",
          f"- Agent: {tool}", f"- Model: {csv_row['model']}", f"- Date: {csv_row['session_date']}",
          f"- Actions: {n_actions}, minutes: {minutes:.1f}, tokens in/out: {model.tokens_in}/{model.tokens_out}",
          f"- The agent saw only blinded packet {tid}; it was not told which version this was.", "",
          "## Instructions given to the agent", "", "```text", instructions, "```", "",
          "## Play (one model reply per turn)", ""]
    for s in steps:
        md += [f"**Turn {s['turn']}** ({s['minute']} min)", "", "```json", s["reply"].strip(), "```",
               f"Harness: {s['result']}", ""]
    md += ["## Final report request", "", "```text", final_prompt, "```", "",
           "## Agent's final report", "", final_reply.strip(), ""]
    (logs / f"{tid}.md").write_text("\n".join(md), encoding="utf-8")
    return {"trial_id": tid, "csv": csv_row, "ok": ok, "actions": n_actions, "minutes": minutes,
            "tokens": (model.tokens_in, model.tokens_out)}


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--packets", default=str(REPO.parent / "LLM_Trial_Packets"),
                    help="LLM_Trial_Packets folder (or its ZIP). Default: next to this repository.")
    ap.add_argument("--model", default=os.environ.get("OPENAI_MODEL", DEFAULT_MODEL))
    ap.add_argument("--workers", type=int, default=1, help="trials run at the same time")
    ap.add_argument("--only", nargs="*", help="run just these trial IDs, e.g. --only T01 T02")
    ap.add_argument("--limit", type=int, help="run at most this many trials")
    ap.add_argument("--redo", action="store_true", help="rerun trials that already have scores")
    ap.add_argument("--headed", action="store_true", help="show the browser window while it plays")
    ap.add_argument("--max-actions", type=int, default=40)
    ap.add_argument("--min-actions", type=int, default=30)
    ap.add_argument("--max-minutes", type=float, default=8.0)
    ap.add_argument("--mock", action="store_true", help="random actions, no API calls (tests the harness)")
    ap.add_argument("--check", action="store_true", help="one tiny API call to test the key and model")
    a = ap.parse_args()

    if a.check:
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (200, 100), (40, 120, 220)).save(buf, "JPEG")
        m = Model(a.model, mock=False)
        print(f"Model {a.model} replied:", m.ask("Answer in a few words.", "What colour is this image?", buf.getvalue()))
        print(f"Tokens in/out: {m.tokens_in}/{m.tokens_out}. Key and model work.")
        return

    trials = load_trials(Path(a.packets))
    sched = {r["trial_id"]: r for r in csv.DictReader(open(REPO / "agent" / "trial_schedule.csv", encoding="utf-8"))}
    done = {r["trial_id"] for r in read_scores() if r.get("engagement")}
    todo = sorted(a.only or sched)
    todo = [t for t in todo if t in trials and (a.redo or t not in done)]
    if a.limit:
        todo = todo[:a.limit]
    if not todo:
        print("Nothing to run: every selected trial already has scores (use --redo to rerun).")
        return
    print(f"Running {len(todo)} trial(s) with {'MOCK' if a.mock else a.model}, {a.workers} at a time.")
    args = dict(model_name=a.model, mock=a.mock, headed=a.headed, max_actions=a.max_actions,
                min_actions=a.min_actions, max_minutes=a.max_minutes)
    tin = tout = 0
    with ProcessPoolExecutor(max_workers=max(1, a.workers)) as ex:
        futs = {ex.submit(run_trial, t, str(trials[t]), sched[t], **args): t for t in todo}
        for f in as_completed(futs):
            t = futs[f]
            try:
                r = f.result()
            except SystemExit as e:
                print(f"{t}: stopped: {e}")
                ex.shutdown(cancel_futures=True)
                raise
            except Exception as e:
                print(f"{t}: FAILED ({e}); rerun later, it will be picked up again")
                continue
            write_score(r)
            tin += r["tokens"][0]
            tout += r["tokens"][1]
            s = r["csv"]
            print(f"{t} {sched[t]['game']:<10} {sched[t]['trial']}: engagement {s['engagement']}, "
                  f"functionality {s['functionality']}, continue {s['willingness_to_continue']}  "
                  f"({r['actions']} actions, {r['minutes']:.1f} min)" + ("" if r["ok"] else "  <- ratings missing, check log"))
    print(f"Done. Tokens used this run: {tin:,} in / {tout:,} out. Scores are in data/ai_scores.csv.")


if __name__ == "__main__":
    main()
