# Game modifications

Each game has exactly one design change. Everything else (rules, levels, art, sounds, scoring) is left
as it was, so any difference in ratings can be put down to that one change. Players and agents only
ever saw the two builds as **Version A** and **Version B**. Which letter was the modified build was drawn
at random for each game (seed `{seed}`). See `human_study/version_labels.csv`.

| Game | Design element | Original | Modified | Modified build is |
|---|---|---|---|---|
| Water Sort | Visual design / usability (selection feedback) | Selected tube lifts 10px and its outline turns light grey | Same lift, plus a thick gold outline, a gold tint, an outer glow and a slow pulse | Version {water-sort.modified} |
| Gem Match | Difficulty / reward (move budget) | 20 moves per board | 30 moves per board | Version {gem-match.modified} |
| 2048 | Instructions / tutorial | One sentence: "Use your arrow keys or swipe… tiles with the same number… merge into one!" | A "How to play" box in the same place, with 5 numbered rules (move, merge, new tile, score, goal and game over) and a two-step worked example drawn with real tile colours | Version {2048.modified} |
| Retroban (Sokoban) | Instructions / tutorial | Welcome screen says only "Welcome to Retroban! Click to start". Help (?, H) is a list of key bindings with one line of rules | Welcome screen shows the goal, a sprite legend (you, box, goal, box on goal, wall) and the key rules: push only, one box at a time, corner dead-ends, undo and restart. Help dialog is rewritten the same way and adds a legend for the toolbar buttons and grouped shortcuts | Version {retroban.modified} |

## Hypotheses

- **Water Sort:** clearer selection feedback cuts mis-taps and confusion, which should raise **functionality**
  most, and engagement less.
- **Gem Match:** 10 more moves mean longer, more rewarding boards and fewer abrupt endings, which should
  raise **engagement** and **willingness to continue**.
- **2048:** a precise explanation with an example helps first-time players learn the merge rules, which
  should raise **functionality** (clarity). Experienced players may notice little difference.
- **Retroban:** players learn the rules and the dead-end trap before they start, which should mean fewer
  stuck levels and less frustration, and higher **functionality** and **continue** scores.

## Exact changes

The unified diff for each game is `games/<game>/changes.diff`. The complete runnable builds are in
`games/<game>/original/` and `games/<game>/modified/`. In the modified builds, every change is marked
with a `[MODIFIED]` comment.

- `water-sort/index.html`: only the `.tube.sel` CSS rule changes, plus a `selPulse` keyframe and a
  reduced-motion override.
- `gem-match/game.js`: `moves = 20` becomes `30` in `newGame()`, and the HUD reset text changes to match.
  `gem-match/index.html`: the initial HUD value changes from 20 to 30.
- `2048/index.html`: the `<p class="game-explanation">` paragraph is replaced by a `<section
  class="game-explanation howto">` with its own scoped styles. No JavaScript changes.
- `retroban/index.html`: the `#splash-screen` and `#help-dialog` dialog contents are rewritten, and the
  `.howto` and `.spr` styles are added. No JavaScript changes. Each dialog still has its button first,
  so the game's own wiring is untouched.

## Packaging changes (applied identically to both versions of a game)

These changes only make the builds run offline from a folder. They are the same in A and B, so they
cannot explain a rating difference.

- **All games:** a one-line script prefixes the game's browser-storage keys with its build ID. Offline pages
  in Chrome share one storage area, so without this, version B would load version A's saved game, level
  or best score.
- **All games:** in the packets given to players and agents, the `[MODIFIED]` code comments were removed,
  so an agent reading the page source could not tell which version was which. This repository keeps them.
- **Water Sort:** the collection-wide `../i18n.js`, which adds the language switcher, a home button and an
  optional analytics loader, is replaced by `wg-lite.js`. This file supplies the same English strings and
  the same `t()` and `WG.onChange()` calls the game uses.
- **2048:** the web-app manifest link is dropped. On a local file, the offline service worker never
  registers in either version. The game itself shows a one-line "Offline play is unavailable" note in
  both versions.
- **Retroban:** `fetch()` cannot read local files, so 4 level packs (Novoban, the default; LearningSokoban;
  MicrobanArrange; Microban) and the 3 sounds are embedded in `offline-data.js`. The collection picker
  lists those 4 packs. App-icon and manifest links are dropped. The game's offline service worker fails
  to register on a local file, which logs a console error that does no harm.
