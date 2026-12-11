function HTMLActuator() {
  this.tileContainer    = document.querySelector(".tile-container");
  this.scoreContainer   = document.querySelector(".score-container");
  this.bestContainer    = document.querySelector(".best-container");
  this.messageContainer = document.querySelector(".game-message");
  this.movesContainer   = document.querySelector(".moves-container");
  this.timerContainer   = document.querySelector(".timer-container");
  this.bestMovesContainer = document.querySelector(".best-moves-container");
  this.efficiencyContainer = document.querySelector(".efficiency-container");
  this.undoButton       = document.querySelector(".undo-button");
  this.statsContainer   = document.querySelector(".game-stats");
  this.achievementsPanel = document.querySelector(".achievements-panel");
  this.statsPanel       = document.querySelector(".stats-panel");
  this.leaderboardPanel  = document.querySelector(".leaderboard-panel");

  this.score = 0;

  // Emoji mode mapping
  this.emojiMap = {
    2: "🥚", 4: "🐣", 8: "🐥", 16: "🐓", 32: "🦅",
    64: "🐉", 128: "👑", 256: "💎", 512: "🔥",
    1024: "⚡", 2048: "🌟"
  };

}

HTMLActuator.prototype.actuate = function (grid, metadata) {
  this.clearContainer(this.tileContainer);
  this.emojiMode = window.gameManager.storageManager.getItem("hanazar_emoji") === "true";
  grid.eachCell(function (x, y, tile) { if (tile) this.addTile(tile); }.bind(this));
  this.updateScore(metadata.score);
  this.updateBestScore(metadata.bestScore);
  this.updateMoves(metadata.moveCount);
  this.updateTimer(metadata.elapsedTime);
  this.updateBestMoves(metadata.bestMoves);
  this.updateEfficiency(metadata.score, metadata.moveCount);
  this.updateUndoButton(metadata.undoAvailable);
  this.updateDailyScore(metadata.dailyScore);
  this.clearMessage();
  this.hideGameStats();
  if (metadata.terminated) {
    this.message(!metadata.over && metadata.won);
    this.showGameStats(metadata);
  }
  this.bestMovesContainer.title = "Fewest moves to 2048 on a " + metadata.size + "×" + metadata.size + " board";
};

HTMLActuator.prototype.updateDailyScore = function (score) {
  var element = document.getElementById("daily-score");
  if (element) element.textContent = "Best today: " + (score || 0);
};

// Continues the game (both restart and keep playing)
HTMLActuator.prototype.continueGame = function () {
  this.clearMessage();
  this.hideGameStats();
};

HTMLActuator.prototype.clearContainer = function (container) {
  while (container.firstChild) {
    container.removeChild(container.firstChild);
  }
};

HTMLActuator.prototype.addTile = function (tile) {
  var wrapper = document.createElement("div");
  var inner = document.createElement("div");
  wrapper.className = "tile tile-" + tile.value + " " + this.positionClass(tile);
  if (tile.value > 2048) wrapper.classList.add("tile-super");
  inner.className = "tile-inner";
  var emoji = this.emojiMode && this.emojiMap[tile.value];
  inner.textContent = emoji || tile.value;
  if (emoji) inner.setAttribute("aria-label", String(tile.value));
  wrapper.appendChild(inner);
  this.tileContainer.appendChild(wrapper);
};

HTMLActuator.prototype.normalizePosition = function (position) {
  return { x: position.x + 1, y: position.y + 1 };
};

HTMLActuator.prototype.positionClass = function (position) {
  position = this.normalizePosition(position);
  return "tile-position-" + position.x + "-" + position.y;
};

HTMLActuator.prototype.updateScore = function (score) {
  this.score = score;
  this.scoreContainer.textContent = score;
};

HTMLActuator.prototype.updateBestScore = function (bestScore) {
  this.bestContainer.textContent = bestScore;
};

HTMLActuator.prototype.updateMoves = function (moveCount) {
  this.movesContainer.textContent = moveCount || 0;
};

HTMLActuator.prototype.updateTimer = function (seconds) {
  if (!this.timerContainer) return;
  var m = Math.floor(seconds / 60);
  var s = seconds % 60;
  this.timerContainer.textContent = (m < 10 ? "0" + m : m) + ":" + (s < 10 ? "0" + s : s);
};

HTMLActuator.prototype.updateBestMoves = function (bestMoves) {
  if (!this.bestMovesContainer) return;
  this.bestMovesContainer.textContent = bestMoves || "—";
};

HTMLActuator.prototype.updateEfficiency = function (score, moveCount) {
  if (!this.efficiencyContainer) return;
  var eff = moveCount > 0 ? Math.floor(score / moveCount) : 0;
  this.efficiencyContainer.textContent = eff;
};

HTMLActuator.prototype.updateUndoButton = function (available) {
  if (!this.undoButton) return;
  this.undoButton.disabled = !available;
  if (available) {
    this.undoButton.classList.remove("undo-disabled");
    this.undoButton.textContent = "Undo (Z)";
  } else {
    this.undoButton.classList.add("undo-disabled");
    this.undoButton.textContent = "Undo";
  }
};

HTMLActuator.prototype.showGameStats = function (metadata) {
  if (!this.statsContainer) return;
  var maxTile = metadata.maxTile || 0;
  var mergeCount = metadata.mergeCount || 0;
  var maxMerge = metadata.maxMergeValue || 0;
  var score = metadata.score || 0;
  var moves = metadata.moveCount || 0;
  var efficiency = moves > 0 ? Math.floor(score / moves) : 0;

  this.statsContainer.innerHTML =
    '<div class="stats-title">📊 Game Stats</div>' +
    '<div class="stats-grid">' +
    '<div class="stat-item"><span class="stat-val">' + maxTile + '</span><span class="stat-label">Max Tile</span></div>' +
    '<div class="stat-item"><span class="stat-val">' + mergeCount + '</span><span class="stat-label">Merges</span></div>' +
    '<div class="stat-item"><span class="stat-val">' + maxMerge + '</span><span class="stat-label">Best Merge</span></div>' +
    '<div class="stat-item"><span class="stat-val">' + efficiency + '</span><span class="stat-label">Pts/Move</span></div>' +
    '</div>';
  this.statsContainer.classList.add("stats-visible");
};

HTMLActuator.prototype.hideGameStats = function () {
  if (this.statsContainer) {
    this.statsContainer.classList.remove("stats-visible");
  }
};

HTMLActuator.prototype.message = function (won) {
  this.messageContainer.classList.add(won ? "game-won" : "game-over");
  this.messageContainer.querySelector("p").textContent = won ? "You reached 2048!" : "Game over";
};

HTMLActuator.prototype.clearMessage = function () {
  // IE only takes one value to remove at a time.
  this.messageContainer.classList.remove("game-won");
  this.messageContainer.classList.remove("game-over");
};

HTMLActuator.prototype.closePanel = function () {
  window.gameManager.ui.closePanel();
};

HTMLActuator.prototype.showStatsPanel = function () {
  if (!window.gameManager || !window.gameManager.statsManager) return;
  var mgr = window.gameManager.statsManager;
  var stats = mgr.getStats();
  var panel = this.statsPanel;
  if (!panel) return;

  var avgScore = stats.totalGames > 0 ? Math.floor(stats.totalScore / stats.totalGames) : 0;
  var winRate = stats.totalGames > 0 ? Math.floor((stats.wins2048 / stats.totalGames) * 100) : 0;

  panel.innerHTML =
    '<div class="panel-header">' +
    '<span class="panel-title">📈 Lifetime Stats</span>' +
    '<button type="button" class="panel-close" aria-label="Close stats panel">✕</button>' +
    '</div>' +
    '<div class="panel-body">' +
    '<div class="stats-row"><span>Finished Games</span><strong>' + stats.totalGames + '</strong></div>' +
    '<div class="stats-row"><span>Total Score</span><strong>' + stats.totalScore + '</strong></div>' +
    '<div class="stats-row"><span>Avg Score</span><strong>' + avgScore + '</strong></div>' +
    '<div class="stats-row"><span>Highest Score</span><strong>' + stats.highestScore + '</strong></div>' +
    '<div class="stats-row"><span>Highest Tile</span><strong>' + stats.highestTile + '</strong></div>' +
    '<div class="stats-row"><span>2048 Wins</span><strong>' + stats.wins2048 + '</strong></div>' +
    '<div class="stats-row"><span>Win Rate</span><strong>' + winRate + '%</strong></div>' +
    '<div class="stats-row"><span>Best Efficiency</span><strong>' + stats.bestEfficiency + ' pts/move</strong></div>' +
    '<div class="stats-row"><span>Total Time</span><strong>' + mgr.formatTime(stats.totalTime) + '</strong></div>' +
    '</div><p class="panel-note">Games are recorded when they end or you start a new game.</p>';
  var self = this;
  var close = panel.querySelector(".panel-close");
  if (close) close.addEventListener("click", function () {
    self.closePanel();
  });
  window.gameManager.ui.openPanel(panel);
};

HTMLActuator.prototype.showLeaderboard = function () {
  if (!window.gameManager || !window.gameManager.statsManager) return;
  var mgr = window.gameManager.statsManager;
  var board = mgr.getLeaderboard();
  var panel = this.leaderboardPanel;
  if (!panel) return;

  var html =
    '<div class="panel-header">' +
    '<span class="panel-title">🏆 Top 10 Scores</span>' +
    '<button type="button" class="panel-close" aria-label="Close leaderboard panel">✕</button>' +
    '</div>' +
    '<div class="panel-body">';

  if (board.length === 0) {
    html += '<div class="panel-note">No games recorded yet. Play your first!</div>';
  } else {
    html += '<div class="leaderboard-header"><span>#</span><span>Score</span><span>Max</span><span>Moves</span></div>';
    board.forEach(function (entry, i) {
      var crown = i === 0 ? '👑 ' : '';
      html += '<article class="leaderboard-entry"><div class="leaderboard-row' + (i === 0 ? ' first-place' : '') + '">' +
              '<span>' + crown + (i + 1) + '</span>' +
              '<span><strong>' + entry.score + '</strong></span>' +
              '<span>' + entry.maxTile + '</span>' +
              '<span>' + entry.moves + '</span>' +
              '</div><p class="leaderboard-context">' + entry.size + '×' + entry.size + ' · ' +
              (entry.assisted ? 'AI / Undo' : 'Unassisted') + ' · ' + entry.date + '</p></article>';
    });
  }
  html += '</div>';
  panel.innerHTML = html;
  var self = this;
  var close = panel.querySelector(".panel-close");
  if (close) close.addEventListener("click", function () {
    self.closePanel();
  });
  window.gameManager.ui.openPanel(panel);
};
