function LocalStorageManager() {
  this.memory = Object.create(null);
  this.storage = null;
  try { this.storage = window.localStorage; } catch (e) {}
  this.keys = ["bestScore", "bestMoves", "gameState", "hanazar_achievements",
    "hanazar_stats", "hanazar_leaderboard", "hanazar_daily", "hanazar_theme",
    "hanazar_emoji"];
  this.keys.forEach(function (key) { this.getItem(key); }, this);
}

LocalStorageManager.prototype.getItem = function (key) {
  if (this.storage) {
    try {
      this.memory[key] = this.storage.getItem(key);
    } catch (e) { this.useMemory(); }
  }
  return this.memory[key] == null ? null : this.memory[key];
};

LocalStorageManager.prototype.setItem = function (key, value) {
  this.memory[key] = String(value);
  if (this.storage) {
    try { this.storage.setItem(key, String(value)); }
    catch (e) { this.useMemory(); }
  }
};

LocalStorageManager.prototype.removeItem = function (key) {
  delete this.memory[key];
  if (this.storage) {
    try { this.storage.removeItem(key); }
    catch (e) { this.useMemory(); }
  }
};

LocalStorageManager.prototype.useMemory = function () {
  this.storage = null;
  if (window.gameManager && window.gameManager.ui) {
    window.gameManager.ui.notify("Browser storage is unavailable. Export your progress before closing this tab.");
  }
};

LocalStorageManager.prototype.validValue = function (key, raw) {
  function number(value) { return Number.isSafeInteger(value) && value >= 0; }
  function object(value) { return value !== null && typeof value === "object" && !Array.isArray(value); }
  function tile(value) { return number(value) && value >= 2 && Math.pow(2, Math.round(Math.log2(value))) === value; }
  function size(value) { return [3, 4, 5].indexOf(value) !== -1; }
  if (typeof raw !== "string" || this.keys.indexOf(key) === -1) return false;
  if (key === "bestScore") return /^\d+$/.test(raw) && number(Number(raw));
  if (key === "hanazar_theme") return raw === "dark" || raw === "light";
  if (key === "hanazar_emoji") return raw === "true" || raw === "false";
  var value;
  try { value = JSON.parse(raw); } catch (e) { return false; }
  if (key === "bestMoves") return object(value) && Object.keys(value).every(function (s) {
    return size(Number(s)) && number(value[s]) && value[s] > 0;
  });
  if (key === "gameState") {
    if (!object(value) || !object(value.grid) || !size(value.grid.size)) return false;
    var cells = value.grid.cells;
    if (!Array.isArray(cells) || cells.length !== value.grid.size) return false;
    var occupied = 0;
    var valid = cells.every(function (column, x) {
      return Array.isArray(column) && column.length === value.grid.size && column.every(function (cell, y) {
        if (cell === null) return true;
        occupied++;
        return object(cell) && object(cell.position) && cell.position.x === x && cell.position.y === y && tile(cell.value);
      });
    });
    return valid && occupied > 0 && ["score", "moveCount", "mergeCount", "maxMergeValue"].every(function (field) {
      return number(value[field]);
    }) && ["over", "won", "keepPlaying", "undoUsed", "gameRecorded"].every(function (field) {
      return typeof value[field] === "boolean";
    }) && (value.elapsedTime === undefined || number(value.elapsedTime)) &&
      (value.winMoveCount === undefined || number(value.winMoveCount)) &&
      (value.aiUsed === undefined || typeof value.aiUsed === "boolean");
  }
  if (key === "hanazar_achievements") {
    var achievements = ["firstBlood", "centurion", "kilobyte", "victory", "beyond", "speedrunner", "purist", "marathon"];
    return object(value) && Object.keys(value).every(function (name) {
      return achievements.indexOf(name) !== -1 && typeof value[name] === "boolean";
    });
  }
  if (key === "hanazar_stats") {
    var fields = ["totalGames", "totalScore", "totalTime", "totalMoves", "highestScore", "highestTile", "wins2048", "bestEfficiency"];
    return object(value) && fields.every(function (field) { return number(value[field]); }) && value.wins2048 <= value.totalGames;
  }
  if (key === "hanazar_leaderboard") return Array.isArray(value) && value.length <= 10 && value.every(function (entry) {
    return object(entry) && number(entry.score) && tile(entry.maxTile) && number(entry.moves) &&
      number(entry.time) && typeof entry.won === "boolean" && size(entry.size) && typeof entry.assisted === "boolean" &&
      typeof entry.date === "string" && /^\d{4}-\d{2}-\d{2}$/.test(entry.date);
  });
  if (key === "hanazar_daily") return object(value) && number(value.score) &&
    typeof value.date === "string" && /^\d{4}-\d{1,2}-\d{1,2}$/.test(value.date);
  return false;
};

LocalStorageManager.prototype.getJSON = function (key, fallback) {
  var raw = this.getItem(key);
  return this.validValue(key, raw) ? JSON.parse(raw) : fallback;
};

LocalStorageManager.prototype.getBestScore = function () {
  var raw = this.getItem("bestScore");
  return this.validValue("bestScore", raw) ? Number(raw) : 0;
};
LocalStorageManager.prototype.setBestScore = function (score) { this.setItem("bestScore", score); };
LocalStorageManager.prototype.getBestMoves = function (size) { return this.getJSON("bestMoves", {})[size] || null; };
LocalStorageManager.prototype.setBestMoves = function (moves, size) {
  var best = this.getJSON("bestMoves", {});
  best[size] = moves;
  this.setItem("bestMoves", JSON.stringify(best));
};
LocalStorageManager.prototype.getGameState = function () { return this.getJSON("gameState", null); };
LocalStorageManager.prototype.setGameState = function (state) { this.setItem("gameState", JSON.stringify(state)); };
LocalStorageManager.prototype.clearGameState = function () { this.removeItem("gameState"); };
LocalStorageManager.prototype.getAchievements = function () { return this.getJSON("hanazar_achievements", {}); };
LocalStorageManager.prototype.setAchievements = function (data) { this.setItem("hanazar_achievements", JSON.stringify(data)); };

LocalStorageManager.prototype.exportData = function () {
  var data = {};
  this.keys.forEach(function (key) {
    var value = this.getItem(key);
    if (this.validValue(key, value)) data[key] = value;
  }, this);
  return { version: 1, data: data };
};

LocalStorageManager.prototype.importData = function (backup) {
  if (!backup || backup.version !== 1 || !backup.data || typeof backup.data !== "object" || Array.isArray(backup.data)) {
    throw new Error("Use a complete Hanazar 2048 export.");
  }
  var keys = Object.keys(backup.data);
  if (!keys.length || !keys.every(function (key) { return this.validValue(key, backup.data[key]); }, this)) {
    throw new Error("The save contains invalid or unsupported data. Nothing was imported.");
  }
  if (!this.storage) throw new Error("Browser storage is unavailable. Import cannot be saved.");
  var previous = {};
  this.keys.forEach(function (key) { previous[key] = this.getItem(key); }, this);
  try {
    this.keys.forEach(function (key) {
      if (Object.prototype.hasOwnProperty.call(backup.data, key)) this.storage.setItem(key, backup.data[key]);
      else this.storage.removeItem(key);
    }, this);
  } catch (error) {
    this.keys.forEach(function (key) {
      try {
        if (previous[key] === null) this.storage.removeItem(key);
        else this.storage.setItem(key, previous[key]);
      } catch (e) {}
    }, this);
    throw new Error("Import could not be saved. Check browser storage and try again.");
  }
  this.keys.forEach(function (key) { this.memory[key] = backup.data[key] || null; }, this);
};

LocalStorageManager.prototype.reset = function () {
  try {
    var storage = window.localStorage;
    this.keys.concat(["hanazar_muted", "hanazar_music", "hanazar_guide_seen"]).forEach(function (key) {
      storage.removeItem(key);
    });
    this.memory = Object.create(null);
    this.storage = storage;
  } catch (error) {
    throw new Error("Saved data could not be removed. Check browser storage and try again.");
  }
};
