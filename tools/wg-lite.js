/*
 * wg-lite.js — English-only stand-in for the web-games collection's shared i18n.js,
 * used ONLY for hosting Water Sort as a single standalone page.
 * It is loaded identically by BOTH versions (A and B), so it is not part of the
 * experimental manipulation. It exposes the two things water-sort/index.html uses:
 *   t(key, vars)      -> English string with {placeholders} filled
 *   WG.onChange(fn)   -> registers a language-change hook (never fires here)
 * The original i18n.js also injected a language picker, a home button and an
 * optional analytics loader; those are omitted from both versions.
 */
(function (global) {
  'use strict';
  var EN = {
    'common.start': 'START',
    'common.shareScore': 'SHARE SCORE',
    'common.copied': '✅ Copied!',
    'common.newRecord': '🏆 NEW RECORD!',
    'common.toggleSound': 'Toggle sound',
    'common.madeBy': 'Made by',
    'common.moreGames': '🎮 More games',
    'common.freeVideo': '— free online video downloader',
    'common.bestLabel': 'Best: {n}',
    'waterSort.docTitle': 'Water Sort — Free Online Liquid Sorting Puzzle',
    'waterSort.final': 'Level {n} cleared in <b>{m}</b> moves',
    'waterSort.first': 'No record yet — clear a level!',
    'waterSort.hudBest': 'BEST',
    'waterSort.hudLevel': 'LEVEL',
    'waterSort.hudMoves': 'MOVES',
    'waterSort.next': 'NEXT LEVEL',
    'waterSort.over': 'CLEARED!',
    'waterSort.restart': 'RESTART',
    'waterSort.share': 'I cleared level {n} of Water Sort 🧪 in {m} moves. Can you do better? {url}',
    'waterSort.stuck': 'No moves left — undo or restart',
    'waterSort.tip': 'Tap a tube, then tap another to pour.<br>You can only pour onto the <b>same colour</b> or into an empty tube.<br>Every deal is verified solvable.',
    'waterSort.title': 'WATER SORT',
    'waterSort.undo': 'UNDO'
  };
  function t(key, vars) {
    var out = EN[key];
    if (out === undefined) return key;
    if (vars) {
      out = out.replace(/\{(\w+)\}/g, function (m, k) {
        return vars[k] === undefined || vars[k] === null ? m : String(vars[k]);
      });
    }
    return out;
  }
  var listeners = [];
  global.t = t;
  global.WG = {
    t: t,
    onChange: function (fn) { if (typeof fn === 'function') { listeners.push(fn); return fn; } return null; },
    current: function () { return 'en'; }
  };
})(window);
