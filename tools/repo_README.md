# AI Agents as Playtesters: A/B testing four mini-games with humans and an LLM agent

Can an LLM agent stand in for human playtesters? Each of four browser mini-games was given **one design
change**. A modified and an original version of every game were then rated by **6 human players** (each
played both versions) and by an **LLM agent** in **5 independent sessions per version**. Both groups
used the same three 1–10 scales: engagement, functionality, and willingness to keep playing (total out
of 30).

| Game | Design element changed | Change |
|---|---|---|
| Water Sort | Visual design (selection feedback) | The selected tube gets a thick gold outline, a glow and a pulse, not just a faint grey outline |
| Gem Match | Difficulty / reward | 30 moves per board instead of 20 |
| 2048 | Instructions | The one-line "How to play" becomes 5 numbered rules plus a worked merge example |
| Retroban (Sokoban) | Instructions / tutorial | The welcome screen and help dialog teach the goal, a sprite legend and the push-only and corner rules |

Full details are in [`MODIFICATIONS.md`](MODIFICATIONS.md).

## Repository layout

```
games/<game>/original/        runnable original build (open index.html in Chrome)
games/<game>/modified/        runnable modified build; every change marked [MODIFIED]
games/<game>/changes.diff     exact source change (original -> modified)
agent/playtest_agent.py       the AI playtest agent (Playwright + OpenAI Responses API)
agent/PROMPT_TEMPLATE.txt     the prompt given to the agent
agent/prompts/T01-T40.txt     the exact prompt for each trial
agent/trial_schedule.csv      trial ID -> game, version, Trial 1-5
agent/logs/T01-T40.md         full agent logs (instructions + every model reply), plus .json and screenshots
human_study/play_order.csv    which version each participant (P01-P06) played first, per game
human_study/version_labels.csv  which blind label (A/B) was the original / modified build
data/human_scores.csv         all human ratings: participant, game, version, order, 3 ratings, total
data/ai_scores.csv            all agent ratings: game, version, Trial 1-5, 3 ratings, total, pros/cons
data/raw/human/               the rating files exactly as participants returned them (IDs only)
analysis/run_analysis.py      builds the score files, summary tables and figures
results/                      summary.md / .csv, preference.md / .csv, order_effect.csv, fig1, fig2
tools/                        build scripts for the playtest packets, and an offline smoke test
report/                       project report (PDF)
```

## Setup

Nothing needs installing to play: every build is static HTML/JS and runs from a local folder in
Google Chrome. The agent and the analysis need Python 3.9+ and `pip install -r requirements.txt`. The agent also needs
`python -m playwright install chromium` and an OpenAI API key in the `OPENAI_API_KEY` environment
variable. The repository holds **no API keys**.

## Reproducing the experiment

### 1. Game versions

The builds in `games/` are complete. To rebuild them, and the blinded packets, from the upstream
sources:

```bash
# build/original/{water-sort-repo,gem-match,2048,retroban} = upstream repos (links below)
# build/modified/...  = the same repos with games/<game>/changes.diff applied
python3 tools/build_packets.py build tools out {seed}
```

Seed `{seed}` fixes the A/B labels, the human play order and the trial shuffle. The build produces
`Human_Playtest_Packet.zip` (8 blinded builds plus `START.html`) and `LLM_Trial_Packets.zip` (40
single-build trial packets). `tools/check_packets.py` smoke-tests the packets in headless Chromium.

Upstream sources:
- Water Sort: https://github.com/mashukui/web-games
- Gem Match: https://github.com/gamelabz/html5-game-match-3
- 2048: https://github.com/Hanazar-Games/2048-Original (commit d5623620)
- Retroban: https://github.com/607011/Retroban

### 2. Human A/B test

- **Participants:** 6 people (not the author) who had not played either version, identified only as
  **P01–P06**.
- **Procedure:** each participant unzipped `Human_Playtest_Packet.zip` and opened `START.html`. They chose
  their ID, then played **both versions of all four games** in the order the page assigned. They played
  each version for about 5 minutes and rated it right after playing. The page exported
  `ratings_P0k.csv`, stored unchanged in `data/raw/human/`.
- **Order assignment:** for each game, 3 participants were randomly assigned to play the original first
  and 3 to play the modified version first (`human_study/play_order.csv`). Versions were shown only as
  "Version A" and "Version B".

### 3. AI agent A/B test

- **Agent:** a custom agent, [`agent/playtest_agent.py`](agent/playtest_agent.py). It drives Chromium on
  the local machine (Playwright) and is controlled by an OpenAI vision model through the Responses API.
- **Model:** `gpt-6.1-terra` by default; OpenAI describes it as a fast, efficient model for visual
  reasoning and computer use. The model actually used is recorded for every trial in
  `data/ai_scores.csv`.
- **Independence:** the game modifications were made with Claude (Anthropic). Every gameplay decision and
  rating in the AI test comes from the OpenAI model. The harness only takes screenshots and performs the
  actions the model chooses.
- **Trials:** 40 independent sessions: 4 games × 2 versions × 5 trials. Each trial unzips one blinded,
  single-version packet (`LLM_Trial_Packets/trials/Txx.zip`) and opens `PLAY.html` in a fresh browser with
  empty storage. The model is never told which version it is playing.
- **How the agent plays:** each turn, the model receives a screenshot of a 1000×800 window (with a faint
  100 px coordinate grid), the page's visible text, and its own recent notes. It replies with one JSON
  action: click, key press(es), scroll, wait or finish.
  - Those are the only actions available, so it cannot read source code or leave the game.
  - A trial lasts up to 40 actions or 8 minutes. The model may finish after 30 actions.
  - It then writes the final report the prompt asks for: a play log plus a JSON block with the three
    integer ratings from 1 to 10 and functionality pros and cons.
- **Prompt:** `agent/PROMPT_TEMPLATE.txt` (per trial: `agent/prompts/Txx.txt`). The harness wraps it with
  the action instructions shown at the top of each log.
- **Logs:** `agent/logs/Txx.md` holds the full instructions, every model reply and the final report.
  `Txx.json` holds the same data in machine-readable form, and `screens/` has each trial's first and last
  screenshot.

Run it from the repository root, with `LLM_Trial_Packets/` unzipped next to the repository folder:

```bash
pip install -r requirements.txt
python -m playwright install chromium
# API key as an environment variable only (never in a file in this repo):
#   macOS / Linux:             export OPENAI_API_KEY="sk-..."
#   Windows (Command Prompt):  setx OPENAI_API_KEY "sk-..."   then open a new terminal
python agent/playtest_agent.py --check                 # one tiny call: key and model work
python agent/playtest_agent.py --only T01 --headed     # one trial, watch it play
python agent/playtest_agent.py --workers 4             # all remaining trials, 4 at a time
```

The agent writes scores straight into `data/ai_scores.csv` and skips trials that already have them, so
it is safe to stop and restart. Other options:
- `--redo` reruns trials that already have scores.
- `--model <id>` or the `OPENAI_MODEL` environment variable uses another model.
- `--mock` runs random actions with no API calls, to test the harness.

### 4. Analysis

```bash
python analysis/run_analysis.py
```

The script:
- turns the raw human files into `data/human_scores.csv`, converting labels A/B to original/modified
  and dropping any name column
- adds `total_30` to both score files
- checks completeness (6 humans and 5 trials per game and version, integers 1–10) and that participants
  kept their assigned order
- writes the tables and figures in `results/`

## Data dictionary

**`data/human_scores.csv`:** `participant_id` (P01–P06), `game`, `version` (original / modified),
`play_order` (1 = played first), `played_first` (which version this participant played first in this
game), `engagement`, `functionality`, `willingness_to_continue` (1–10), `total_30`, `comments`.

**`data/ai_scores.csv`:** `game`, `version`, `trial` (Trial 1–5 within game × version), `trial_id`
(T01–T40, the shuffled packet ID), `agent_tool`, `model`, `session_date`, the three 1–10 ratings,
`total_30`, `functionality_pros`, `functionality_cons`, `rationale`, `log_file`.

## Licences

All four games are MIT-licensed by their authors; each game folder keeps its upstream `LICENSE`.
Retroban's C64 Pro Mono font is by Style (style64.org).
