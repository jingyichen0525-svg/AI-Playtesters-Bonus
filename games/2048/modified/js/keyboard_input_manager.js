function KeyboardInputManager() {
  this.events = {};
  this.listen();
}

KeyboardInputManager.prototype.on = function (event, callback) {
  (this.events[event] = this.events[event] || []).push(callback);
};

KeyboardInputManager.prototype.emit = function (event, data) {
  (this.events[event] || []).forEach(function (callback) { callback(data); });
};

KeyboardInputManager.prototype.listen = function () {
  var self = this;
  var directions = { ArrowUp: 0, ArrowRight: 1, ArrowDown: 2, ArrowLeft: 3, k: 0, l: 1, j: 2, h: 3, w: 0, d: 1, s: 2 };
  document.addEventListener("keydown", function (event) {
    if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey ||
        (window.gameManager && window.gameManager.paused) ||
        event.target.closest('input, textarea, select, [contenteditable="true"]')) return;
    var key = event.key.length === 1 ? event.key.toLowerCase() : event.key;
    if (Object.prototype.hasOwnProperty.call(directions, key)) {
      event.preventDefault();
      self.emit("move", directions[key]);
    } else if (!event.repeat) {
      var actions = { r: "restart", n: "restart", z: "undo", a: "ai" };
      if (actions[key]) { event.preventDefault(); self.emit(actions[key]); }
    }
  });
  [[".retry-button", "restart"], [".restart-button", "restart"], [".keep-playing-button", "keepPlaying"],
    [".undo-button", "undo"], [".ai-toggle", "ai"]].forEach(function (binding) {
    document.querySelector(binding[0]).addEventListener("click", function () { self.emit(binding[1]); });
  });

  var board = document.querySelector(".game-container");
  var start = null;
  board.addEventListener("touchstart", function (event) {
    start = null;
    if (event.touches.length !== 1 || event.target.closest("button")) return;
    start = { x: event.touches[0].clientX, y: event.touches[0].clientY };
    event.preventDefault();
  }, { passive: false });
  board.addEventListener("touchmove", function (event) {
    if (event.touches.length !== 1) start = null;
    if (start) event.preventDefault();
  }, { passive: false });
  board.addEventListener("touchcancel", function () { start = null; });
  board.addEventListener("touchend", function (event) {
    if (!start || event.touches.length || !event.changedTouches.length) { start = null; return; }
    var dx = event.changedTouches[0].clientX - start.x;
    var dy = event.changedTouches[0].clientY - start.y;
    start = null;
    if (Math.max(Math.abs(dx), Math.abs(dy)) > 25) {
      event.preventDefault();
      self.emit("move", Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 1 : 3) : (dy > 0 ? 2 : 0));
    }
  }, { passive: false });
};
