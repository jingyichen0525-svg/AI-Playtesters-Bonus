# Agent logs

`agent/playtest_agent.py` writes one set per trial: `Txx.md` (full instructions, every model reply and the
final report), `Txx.json` (the same, machine-readable, with token counts) and `screens/Txx_first.jpg`,
`screens/Txx_last.jpg`. `../trial_schedule.csv` maps each trial ID to its game, version and Trial number.
