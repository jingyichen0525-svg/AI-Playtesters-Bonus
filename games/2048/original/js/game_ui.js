function GameUI(gameManager) {
  this.game = gameManager;
  this.storage = gameManager.storageManager;
  this.panel = null;
  this.overlay = document.getElementById("panel-overlay");
  this.status = document.getElementById("ui-status");
  var savedTheme = this.storage.getItem("hanazar_theme");
  this.theme = this.storage.validValue("hanazar_theme", savedTheme) ? savedTheme :
    (window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark");
  this.applyTheme();
  this.updateEmoji();
  this.bind("theme-toggle", function () {
    this.theme = this.theme === "dark" ? "light" : "dark";
    this.storage.setItem("hanazar_theme", this.theme);
    this.applyTheme();
  });
  this.bind("emoji-toggle", function () {
    this.storage.setItem("hanazar_emoji", String(this.storage.getItem("hanazar_emoji") !== "true"));
    this.updateEmoji();
    this.game.render();
  });
  this.bind("share-button", function () {
    this.copy("Hanazar 2048 — Score: " + this.game.score + " | Board: " + this.game.size + "×" + this.game.size +
      " | Moves: " + this.game.moveCount + " | Time: " + this.game.statsManager.formatTime(this.game.getElapsedTime()) +
      " | Play at " + window.location.href, "Score");
  });
  this.bind("achievements-toggle", this.showAchievements);
  this.bind("achievements-close", this.closePanel);
  this.bind("stats-toggle", function () { this.game.actuator.showStatsPanel(); });
  this.bind("leaderboard-toggle", function () { this.game.actuator.showLeaderboard(); });
  this.bind("export-toggle", function () {
    this.game.persist();
    this.copy(JSON.stringify(this.storage.exportData(), null, 2), "Save data");
  });
  this.bind("import-toggle", this.importData);
  this.bind("reset-toggle", function () {
    if (this.confirm("Reset this game's saved scores, progress, achievements and settings? This cannot be undone.")) {
      try {
        this.storage.reset();
        this.game.suspendPersistence = true;
        this.game.paused = true;
        window.location.reload();
      } catch (error) { this.notify(error.message); }
    }
  });
  document.querySelectorAll(".grid-size-btn").forEach(function (button) {
    button.addEventListener("click", function () {
      var size = Number(button.dataset.size);
      if (size === this.game.size) return;
      if (this.game.moveCount && !this.game.over && !this.confirm("Finish this game and start a " + size + "×" + size + " board?")) return;
      this.game.setGridSize(size);
      this.syncSize();
      this.focusBoard();
    }.bind(this));
  }, this);
  this.overlay.addEventListener("click", this.closePanel.bind(this));
  document.addEventListener("keydown", this.handlePanelKey.bind(this));
  this.syncSize();
  if (!this.storage.storage) this.notify("Browser storage is unavailable. Progress is kept for this tab only.");
}

GameUI.prototype.bind = function (id, callback) {
  document.getElementById(id).addEventListener("click", callback.bind(this));
};

GameUI.prototype.applyTheme = function () {
  document.body.classList.toggle("dark-theme", this.theme === "dark");
  document.body.classList.toggle("light-theme", this.theme === "light");
  var button = document.getElementById("theme-toggle");
  button.textContent = this.theme === "dark" ? "☀ Light theme" : "☾ Dark theme";
  button.setAttribute("aria-pressed", String(this.theme === "dark"));
  document.querySelector('meta[name="theme-color"]').content = this.theme === "dark" ? "#1a1a2e" : "#faf8ef";
};

GameUI.prototype.updateEmoji = function () {
  var enabled = this.storage.getItem("hanazar_emoji") === "true";
  var button = document.getElementById("emoji-toggle");
  button.textContent = enabled ? "123 Numbers" : "😀 Emoji";
  button.setAttribute("aria-pressed", String(enabled));
};

GameUI.prototype.syncSize = function () {
  document.querySelectorAll(".grid-size-btn").forEach(function (button) {
    var selected = Number(button.dataset.size) === this.game.size;
    button.classList.toggle("active", selected);
    button.setAttribute("aria-pressed", String(selected));
  }, this);
};

GameUI.prototype.focusBoard = function () { document.querySelector(".game-container").focus(); };
GameUI.prototype.notify = function (message) { this.status.textContent = message; };

GameUI.prototype.confirm = function (message) {
  var paused = this.game.paused;
  this.game.setPaused(true);
  try { return window.confirm(message); }
  finally { this.game.setPaused(paused); }
};

GameUI.prototype.requestRestart = function () {
  if (this.game.moveCount && !this.game.over && !this.confirm("Finish this game and start a new one?")) return;
  this.game.restart();
  this.focusBoard();
};

GameUI.prototype.copy = function (text, label) {
  var self = this;
  function fallback() {
    var paused = self.game.paused;
    self.game.setPaused(true);
    try { window.prompt("Copy " + label.toLowerCase() + ":", text); }
    finally { self.game.setPaused(paused); }
    self.notify("Use the copy dialog to save " + label.toLowerCase() + ".");
  }
  if (!navigator.clipboard || !navigator.clipboard.writeText) return fallback();
  navigator.clipboard.writeText(text).then(function () { self.notify(label + " copied."); }, fallback);
};

GameUI.prototype.importData = function () {
  var imported = false;
  this.game.setPaused(true);
  try {
    var raw = window.prompt("Paste a Hanazar 2048 export. Import replaces this game's saved data.");
    if (!raw) return;
    var backup;
    try { backup = JSON.parse(raw); }
    catch (e) { throw new Error("Invalid JSON. Paste the complete exported save."); }
    this.storage.importData(backup);
    imported = true;
    this.game.suspendPersistence = true;
    window.location.reload();
  } catch (error) { this.notify(error.message); }
  finally {
    if (!imported) {
      this.game.paused = false;
      this.game.syncClock();
    }
  }
};

GameUI.prototype.showAchievements = function () {
  var manager = this.game.achievementsManager;
  var list = document.getElementById("achievements-list");
  list.textContent = "";
  var count = document.createElement("p");
  count.className = "panel-note";
  count.textContent = manager.getUnlockedCount() + " / " + Object.keys(manager.achievements).length + " unlocked";
  list.appendChild(count);
  Object.keys(manager.achievements).forEach(function (key) {
    var achievement = manager.achievements[key];
    var item = document.createElement("div");
    item.className = "achievement-item" + (achievement.unlocked ? " unlocked" : "");
    var title = document.createElement("strong");
    title.textContent = achievement.icon + " " + achievement.name + (achievement.unlocked ? " ✓" : " · Locked");
    var description = document.createElement("p");
    description.textContent = achievement.desc;
    item.appendChild(title);
    item.appendChild(description);
    list.appendChild(item);
  });
  this.openPanel(document.getElementById("achievements-panel"));
};

GameUI.prototype.openPanel = function (panel) {
  if (this.panel) this.closePanel();
  this.previousFocus = document.activeElement;
  this.panel = panel;
  panel.classList.add("panel-open");
  panel.setAttribute("aria-hidden", "false");
  this.overlay.hidden = false;
  document.body.classList.add("panel-visible");
  this.game.setPaused(true);
  panel.querySelector("button").focus();
  Array.from(document.querySelector(".container").children).forEach(function (element) {
    element.inert = element !== panel;
  });
};

GameUI.prototype.closePanel = function () {
  if (!this.panel) return;
  Array.from(document.querySelector(".container").children).forEach(function (element) { element.inert = false; });
  this.panel.classList.remove("panel-open");
  this.panel.setAttribute("aria-hidden", "true");
  this.panel = null;
  this.overlay.hidden = true;
  document.body.classList.remove("panel-visible");
  this.game.setPaused(false);
  if (this.previousFocus) this.previousFocus.focus();
};

GameUI.prototype.handlePanelKey = function (event) {
  if (!this.panel) return;
  if (event.key === "Escape") {
    event.preventDefault();
    this.closePanel();
  } else if (event.key === "Tab") {
    var controls = this.panel.querySelectorAll('button:not(:disabled), a[href], input, textarea, [tabindex="0"]');
    var first = controls[0], last = controls[controls.length - 1];
    if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
    else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
  }
};
