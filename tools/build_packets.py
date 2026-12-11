"""Build the three deliverable ZIPs for the AI-playtester bonus project.

usage: python3 build_packets.py <build_root> <tools_dir> <out_dir> <seed>

<build_root>/original/<game>  and  <build_root>/modified/<game>  hold the two source trees.
Outputs in <out_dir>:
  Human_Playtest_Packet.zip   START.html + games/<game>-<A|B>/ (all 8 versions, blinded)
  LLM_Trial_Packets.zip       40 inner ZIPs (4 games x 2 versions x 5 trials), one version each
  Organizer_Kit.zip           blind key, schedules, patches, sources, templates, prompt, analysis
"""
import base64, csv, difflib, io, json, os, random, re, shutil, sys, zipfile
from pathlib import Path

ROOT, TOOLS, OUT, SEED = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4])
STAGE = OUT / "_stage"
shutil.rmtree(OUT, ignore_errors=True)
STAGE.mkdir(parents=True)
rng = random.Random(SEED)

GAMES = [
    # id, source folder, display name, neutral one-line description (identical for both versions)
    ("water-sort", "water-sort-repo", "Water Sort", "Pour coloured liquid between tubes until each tube holds one colour."),
    ("gem-match", "gem-match", "Gem Match", "Swap neighbouring gems to line up three or more of the same colour."),
    ("2048", "2048", "2048", "Slide numbered tiles; equal numbers merge. Aim for the 2048 tile."),
    ("retroban", "retroban", "Retroban (Sokoban)", "Push boxes around a warehouse onto the goal squares."),
]
RETRO_COLLECTIONS = ["Novoban", "LearningSokoban", "MicrobanArrange", "Microban"]
CODES = [f"P0{i}" for i in range(1, 7)]
TRIALS_PER_VERSION = 5


# ---------------------------------------------------------------- game builds
def storage_shim(ns: str) -> str:
    # Offline (file://) pages all share one localStorage in Chrome. Prefix every key with the
    # build's own namespace so version A and version B never see each other's saves.
    return ("<script>(function(){try{var N='" + ns + ":',S=Storage.prototype,g=S.getItem,s=S.setItem,r=S.removeItem;"
            "S.getItem=function(k){return g.call(this,N+k)};S.setItem=function(k,v){return s.call(this,N+k,v)};"
            "S.removeItem=function(k){return r.call(this,N+k)};}catch(e){}})();</script>")


def inject_head(html: str, snippet: str) -> str:
    out, n = re.subn(r"(<head[^>]*>)", r"\1\n" + snippet.replace("\\", "\\\\"), html, count=1)
    assert n == 1
    return out


def strip_markers(folder: Path):
    """Remove [MODIFIED] annotations so a build cannot be identified from its source."""
    pats = [re.compile(r"[ \t]*<!-- \[MODIFIED\].*?-->\n?", re.S),
            re.compile(r"[ \t]*/\* \[MODIFIED\].*?\*/\n?", re.S),
            re.compile(r"[ \t]*// \[MODIFIED\][^\n]*")]
    for f in folder.rglob("*"):
        if f.suffix in (".html", ".js", ".css"):
            t = f.read_text()
            for p in pats:
                t = p.sub("", t)
            f.write_text(t)
            assert "[MODIFIED]" not in t, f


def build_game(game: str, src: Path, dst: Path, ns: str):
    """Self-contained offline build: open index.html straight from disk in Chrome."""
    dst.mkdir(parents=True)
    if game == "water-sort":
        html = (src / "water-sort" / "index.html").read_text()
        # English-only stand-in for the collection-wide ../i18n.js (same file in both versions).
        html = html.replace('<script src="../i18n.js"></script>', '<script src="wg-lite.js"></script>')
        assert "wg-lite.js" in html
        shutil.copy(TOOLS / "wg-lite.js", dst / "wg-lite.js")
    elif game == "gem-match":
        for f in ["style.css", "game.js"]:
            shutil.copy(src / f, dst / f)
        html = (src / "index.html").read_text()
    elif game == "2048":
        shutil.copytree(src / "js", dst / "js")
        shutil.copytree(src / "style", dst / "style")
        for f in ["favicon.ico", "LICENSE.txt"]:
            shutil.copy(src / f, dst / f)
        html = (src / "index.html").read_text()
        html = html.replace('  <link rel="manifest" href="manifest.json">\n', "")
    elif game == "retroban":
        for d in ["js", "themes", "fonts", "sounds"]:
            shutil.copytree(src / d, dst / d)
        (dst / "images").mkdir()
        for f in ["tileset-colors-8x8.png", "favicon.svg"]:
            shutil.copy(src / "images" / f, dst / "images" / f)
        shutil.copy(src / "LICENSE", dst / "LICENSE")
        # fetch() cannot read local files from a file:// page, so the level packs and sounds the
        # game fetches are embedded in offline-data.js and served from memory (same in both versions).
        texts = {"puzzles/list.txt": "\n".join(RETRO_COLLECTIONS)}
        for c in RETRO_COLLECTIONS:
            texts[f"puzzles/xsb-concat/{c}.xsb"] = (src / "puzzles" / "xsb-concat" / f"{c}.xsb").read_text()
        bins = {f"sounds/{n}.mp3": base64.b64encode((src / "sounds" / f"{n}.mp3").read_bytes()).decode()
                for n in ["completed", "step", "push"]}
        (dst / "offline-data.js").write_text(
            "/* Level packs and sounds embedded so the game runs from a local folder (file://). */\n"
            "(function(){var T=" + json.dumps(texts) + ";var B=" + json.dumps(bins) + ";\n"
            "var of=window.fetch?window.fetch.bind(window):null;\n"
            "window.fetch=function(u,o){var k=String(u);\n"
            " if(Object.prototype.hasOwnProperty.call(T,k))return Promise.resolve(new Response(T[k],{headers:{'Content-Type':'text/plain'}}));\n"
            " if(Object.prototype.hasOwnProperty.call(B,k)){var s=atob(B[k]),a=new Uint8Array(s.length);for(var i=0;i<s.length;i++)a[i]=s.charCodeAt(i);"
            "return Promise.resolve(new Response(a,{headers:{'Content-Type':'audio/mpeg'}}));}\n"
            " return of?of(u,o):Promise.reject(new Error('fetch unavailable'));};})();\n")
        html = (src / "index.html").read_text()
        html = re.sub(r'\s*<link rel="(?:icon|apple-touch-icon)" sizes="[^"]+" href="images/app-icon-[^"]+" />', "", html)
        html = html.replace('<link rel="apple-touch-icon" href="images/favicon.svg" />', "")
        html = html.replace('<link rel="manifest" href="manifest.json" />', "")
        html = html.replace('<script src="js/game.js" defer></script>',
                            '<script src="offline-data.js"></script>\n    <script src="js/game.js" defer></script>')
        assert "offline-data.js" in html
    html = inject_head(html, storage_shim(ns))
    (dst / "index.html").write_text(html)


# Blind labels: which of A/B is the modified version, per game.
key = {}
for gid, *_ in GAMES:
    m = rng.choice("AB")
    key[gid] = {"modified": m, "original": "B" if m == "A" else "A"}

LIB = STAGE / "library"          # canonical builds, copied into the packets
for gid, folder, *_ in GAMES:
    for cond in ("original", "modified"):
        lab = key[gid][cond]
        build_game(gid, ROOT / cond / folder, LIB / f"{gid}-{lab}", ns=f"pt-{gid}-{lab}")
        if cond == "modified":
            strip_markers(LIB / f"{gid}-{lab}")

# ---------------------------------------------------------------- schedules
# Humans: per game, exactly 3 of the 6 codes play the ORIGINAL first, chosen at random.
human = {c: {} for c in CODES}
human_rows = []
for gid, *_ in GAMES:
    orig_first = set(rng.sample(CODES, 3))
    for c in CODES:
        o, m = key[gid]["original"], key[gid]["modified"]
        order = [o, m] if c in orig_first else [m, o]
        human[c][gid] = order
        human_rows.append([c, gid, order[0], order[1], "original" if c in orig_first else "modified"])

# LLM: 5 independent trials per version, trial ids shuffled so the id reveals nothing.
trial_specs = [(gid, cond) for gid, *_ in GAMES for cond in ("original", "modified") for _ in range(TRIALS_PER_VERSION)]
rng.shuffle(trial_specs)
trials = [(f"T{i + 1:02d}", gid, key[gid][cond], cond) for i, (gid, cond) in enumerate(trial_specs)]
_count = {}
trial_label = {}
for tid, gid, lab, cond in trials:
    _count[(gid, cond)] = _count.get((gid, cond), 0) + 1
    trial_label[tid] = f"Trial {_count[(gid, cond)]}"
names = {g[0]: g[2] for g in GAMES}
blurbs = {g[0]: g[3] for g in GAMES}


def write_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        csv.writer(f).writerows(rows)


def zip_dir(folder: Path, zpath: Path, arc_root: str):
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(folder.rglob("*")):
            if f.is_file():
                z.write(f, f"{arc_root}/{f.relative_to(folder).as_posix()}")


# ---------------------------------------------------------------- 1. human packet
HP = STAGE / "Human_Playtest_Packet"
(HP / "games").mkdir(parents=True)
for d in LIB.iterdir():
    shutil.copytree(d, HP / "games" / d.name)
data = {"codes": CODES, "schedule": human,
        "games": [{"id": g[0], "name": g[2], "blurb": g[3]} for g in GAMES]}
(HP / "START.html").write_text((TOOLS / "start_template.html").read_text().replace("__DATA__", json.dumps(data)))
(HP / "README.txt").write_text(f"""MINI-GAME PLAYTEST - instructions for players
=============================================

1. Unzip this whole folder (don't run it from inside the ZIP).
2. Open START.html in Google Chrome (double-click it, or drag it into a Chrome window).
3. Choose the participant ID the organizer gave you (P01-P06). Your name is not recorded.
4. For each of the 4 games, play the two versions in the order shown. Play each
   version for about 5 minutes (or until the game ends), then rate it right away:
     - How engaging it was (1-10)
     - How well it worked: controls, clarity, bugs (1-10)
     - How willing you are to keep playing (1-10)
5. At the bottom, click "Download ratings CSV" and send that file to the organizer.

Your answers are saved in the browser while you work, so you can close START.html
and come back. Please don't look inside the "games" folder or compare the files.
Thanks for playing!
""")
zip_dir(HP, OUT / "Human_Playtest_Packet.zip", "Human_Playtest_Packet")

# ---------------------------------------------------------------- 2. LLM trial packets
PROMPT = """You are a playtester. Evaluate one browser mini-game by actually playing it.
This is trial {tid}. Treat it as a completely fresh session: you have not seen this game,
any other version of it, or any earlier ratings.

GAME: {name} - {blurb}
HOW TO OPEN IT: {open_line}

WHAT TO DO
1. Play the game for real. Read whatever instructions the game shows, then interact with it
   for about 5 minutes (at least ~30 moves or actions). If a round or level ends, start the
   next one and keep going. Use the game's normal controls (mouse clicks or keyboard, as the
   page indicates).
2. Base your judgement only on what you experience while playing. Do NOT open or read the
   source code, do NOT edit anything, and do NOT use built-in "Watch AI", "Show solution" or
   autoplay features.
3. Keep short notes as you go: what you tried, what happened, what was clear or confusing,
   satisfying or frustrating, and any bugs.

RATINGS (integers 1-10, from your gameplay experience)
- engaging:      How engaging was it?                          1 = not at all, 10 = extremely
- functionality: How well did it work - controls, feedback,
                 clarity of rules, bugs? List the main pros
                 and cons.                                     1 = broken/confusing, 10 = works perfectly
- continue:      How willing would you be to keep playing?     1 = want to stop now, 10 = eager to continue

REPLY FORMAT
First a short play log (5-10 bullet points). Then exactly one JSON block:
```json
{{"trial_id": "{tid}", "game": "{gid}", "minutes_played": 0, "actions_taken": 0,
  "progress": "how far you got", "engaging": 0, "functionality": 0,
  "functionality_pros": ["..."], "functionality_cons": ["..."], "continue": 0,
  "rationale": "2-4 sentences explaining the three scores"}}
```
"""
LOCAL_OPEN = "open PLAY.html in this folder in a web browser (Chrome works best).\nIt takes you straight to the game."
SITE_URL = os.environ.get("SITE_URL", "").rstrip("/")


def web_open(tid):
    return (f"go to {SITE_URL}/play.html?t={tid} in your browser.\n"
            "It takes you straight to the game. Stay on that game page; do not visit other pages of the site.")


LT = STAGE / "LLM_Trial_Packets"
(LT / "trials").mkdir(parents=True)
for tid, gid, lab, cond in trials:
    t = STAGE / "trial_tmp" / tid
    shutil.copytree(LIB / f"{gid}-{lab}", t / "game")
    (t / "PLAY.html").write_text(
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Play</title>'
        '<meta http-equiv="refresh" content="0; url=game/index.html"></head>'
        '<body><p><a href="game/index.html">Open the game</a></p></body></html>\n')
    (t / "PROMPT.txt").write_text(PROMPT.format(tid=tid, gid=gid, name=names[gid], blurb=blurbs[gid], open_line=LOCAL_OPEN))
    zip_dir(t, LT / "trials" / f"{tid}.zip", tid)
(LT / "README.txt").write_text("""LLM TRIAL PACKETS - {n} independent agent sessions
==================================================

trials/T01.zip ... T{n:02d}.zip each hold ONE build of ONE game (5 trials per version,
4 games x 2 versions). The IDs are shuffled, so a trial ID says nothing about the version.

  1. Start a brand-new agent session (no memory, no earlier chats or ratings).
  2. Give the agent that trial's ZIP (or the unzipped folder) and paste in PROMPT.txt.
  3. The agent opens PLAY.html, plays about 5 minutes, and replies with a JSON block.
  4. Save the whole conversation as agent/logs/<trial>.md in the repo, and copy the
     scores into data/ai_scores.csv (the row with the same trial_id is already there).

If your agent can't open local files, put the unzipped trial folder on any static host
(e.g. a GitHub Pages repo) and give the agent the URL of PLAY.html instead.

Trials in this packet:
{lines}
""".format(n=len(trials), lines="\\n".join(f"  {tid}  {names[gid]}" for tid, gid, _, _ in trials)))
zip_dir(LT, OUT / "LLM_Trial_Packets.zip", "LLM_Trial_Packets")

# ---------------------------------------------------------------- 3. GitHub repository
REPO_NAME = "AI-Playtesters-Bonus"
R = STAGE / REPO_NAME
R.mkdir()

# games/<game>/{original,modified}: complete runnable builds, plainly named. The modified builds keep
# their [MODIFIED] comments so a reader can find each change.
CHANGED = {"water-sort": ["water-sort/index.html"], "gem-match": ["game.js", "index.html"],
           "2048": ["index.html"], "retroban": ["index.html"]}
for gid, folder, *_ in GAMES:
    for cond in ("original", "modified"):
        build_game(gid, ROOT / cond / folder, R / "games" / gid / cond, ns=f"repo-{gid}-{cond}")
    diff = []
    for rel in CHANGED[gid]:
        a = (ROOT / "original" / folder / rel).read_text().splitlines(keepends=True)
        b = (ROOT / "modified" / folder / rel).read_text().splitlines(keepends=True)
        diff += difflib.unified_diff(a, b, f"original/{rel}", f"modified/{rel}")
    (R / "games" / gid / "changes.diff").write_text("".join(diff))
    lic = next(f for f in ["LICENSE", "LICENSE.txt"] if (ROOT / "original" / folder / f).exists())
    shutil.copy(ROOT / "original" / folder / lic, R / "games" / gid / "LICENSE")

# agent/: the exact prompt for every trial, the schedule, and a folder for the conversation logs.
(R / "agent" / "prompts").mkdir(parents=True)
(R / "agent" / "logs").mkdir()
shutil.copy(TOOLS / "playtest_agent.py", R / "agent" / "playtest_agent.py")
(R / "requirements.txt").write_text("openai>=1.40\nplaywright>=1.45\npillow>=10\npandas>=2\nmatplotlib>=3.7\n")
all_prompts = []
(R / "agent" / "PROMPT_TEMPLATE.txt").write_text(
    PROMPT.format(tid="<TRIAL_ID>", gid="<game>", name="<Game name>", blurb="<one-line description>",
                  open_line=web_open("<TRIAL_ID>") if SITE_URL else LOCAL_OPEN))
for tid, gid, lab, cond in trials:
    txt = PROMPT.format(tid=tid, gid=gid, name=names[gid], blurb=blurbs[gid],
                        open_line=web_open(tid) if SITE_URL else LOCAL_OPEN)
    (R / "agent" / "prompts" / f"{tid}.txt").write_text(txt)
    all_prompts.append((tid, txt))
(OUT / "ALL_PROMPTS.txt").write_text(
    "40 AI trials. For EACH trial: new ChatGPT chat -> turn on agent mode -> paste everything between the lines.\n"
    "When it finishes: copy the whole conversation into AI-Playtesters-Bonus/agent/logs/<trial>.md\n\n"
    + "\n".join(f"{'=' * 30} {tid} {'=' * 30}\n{txt}" for tid, txt in sorted(all_prompts)))
write_csv(R / "agent" / "trial_schedule.csv",
          [["trial_id", "game", "version", "trial", "packet_label"]]
          + [[tid, gid, cond, trial_label[tid], lab] for tid, gid, lab, cond in
             sorted(trials, key=lambda t: ([g[0] for g in GAMES].index(t[1]), t[3] != "original", int(trial_label[t[0]].split()[1])))])
(R / "agent" / "logs" / "README.md").write_text(
    "# Agent logs\n\n"
    "`agent/playtest_agent.py` writes one set per trial: `Txx.md` (full instructions, every model reply and the\n"
    "final report), `Txx.json` (the same, machine-readable, with token counts) and `screens/Txx_first.jpg`,\n"
    "`screens/Txx_last.jpg`. `../trial_schedule.csv` maps each trial ID to its game, version and Trial number.\n")

# human_study/: assignment of participants to play order.
write_csv(R / "human_study" / "play_order.csv",
          [["participant_id", "game", "played_first", "played_second", "first_label", "second_label"]]
          + [[c, gid, f, "modified" if f == "original" else "original", a1, a2] for c, gid, a1, a2, f in human_rows])
write_csv(R / "human_study" / "version_labels.csv", [["game", "original_label", "modified_label"]]
          + [[g, key[g]["original"], key[g]["modified"]] for g, *_ in GAMES])

# data/: score files in the required shape (ratings blank until collected).
SCORE_COLS = ["engagement", "functionality", "willingness_to_continue", "total_30"]
hrows = []
for c in CODES:
    for gid, *_ in GAMES:
        for cond in ("original", "modified"):
            lab = key[gid][cond]
            pos = human[c][gid].index(lab) + 1
            first = "original" if human[c][gid][0] == key[gid]["original"] else "modified"
            hrows.append([c, gid, cond, pos, first, "", "", "", "", ""])
write_csv(R / "data" / "human_scores.csv",
          [["participant_id", "game", "version", "play_order", "played_first"] + SCORE_COLS + ["comments"]] + hrows)
arows = [[gid, cond, trial_label[tid], tid, "", "", "", "", "", "", "", "", "", "", f"agent/logs/{tid}.md"]
         for tid, gid, lab, cond in sorted(trials, key=lambda t: ([g[0] for g in GAMES].index(t[1]), t[3] != "original",
                                                                   int(trial_label[t[0]].split()[1])))]
write_csv(R / "data" / "ai_scores.csv",
          [["game", "version", "trial", "trial_id", "agent_tool", "model", "session_date"] + SCORE_COLS
           + ["functionality_pros", "functionality_cons", "rationale", "log_file"]]
          + [r[:4] + ["", "", ""] + ["", "", "", ""] + ["", "", "", r[-1]] for r in arows])
(R / "data" / "raw" / "human").mkdir(parents=True)
(R / "data" / "raw" / "human" / "README.md").write_text(
    "Put the six files the participants send back here: `ratings_P01.csv` … `ratings_P06.csv`.\n"
    "`analysis/run_analysis.py` reads them, checks them, converts the A/B labels to original/modified,\n"
    "and writes `data/human_scores.csv`. The files contain participant IDs only, never names.\n")

# analysis/, tools/, top-level docs.
(R / "analysis").mkdir()
shutil.copy(TOOLS / "run_analysis.py", R / "analysis" / "run_analysis.py")
(R / "tools").mkdir()
for f in ["build_packets.py", "wg-lite.js", "start_template.html", "check_packets.py", "run_analysis.py", "playtest_agent.py",
          "repo_README.md", "repo_MODIFICATIONS.md"]:
    shutil.copy(TOOLS / f, R / "tools" / f)
(R / "results").mkdir()
(R / "results" / "README.md").write_text("Generated by `python analysis/run_analysis.py`: summary tables (CSV + Markdown) and figures (PNG).\n")
(R / "report").mkdir()
(R / "report" / "README.md").write_text("Put the final report PDF here (e.g. `LastName_FirstName_Bonus_Report.pdf`).\n")
(R / ".gitignore").write_text(".DS_Store\n__pycache__/\n*.pyc\n.env\n*.key\n")
for f in ["README.md", "MODIFICATIONS.md"]:
    txt = (TOOLS / ("repo_" + f)).read_text()
    for g, *_ in GAMES:
        txt = txt.replace(f"{{{g}.modified}}", key[g]["modified"]).replace(f"{{{g}.original}}", key[g]["original"])
    (R / f).write_text(txt.replace("{seed}", str(SEED)))
zip_dir(R, OUT / f"{REPO_NAME}.zip", REPO_NAME)

(OUT / "build_summary.json").write_text(json.dumps({"seed": SEED, "key": key, "trials": trials,
                                                    "trial_label": trial_label, "human": human}, indent=1))
print(json.dumps({"key": key, "n_trials": len(trials)}, indent=1))
