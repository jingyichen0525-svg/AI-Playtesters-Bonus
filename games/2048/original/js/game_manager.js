function GameManager(size, InputManager, Actuator, StorageManager) {
  this.size = size;
  this.inputManager = new InputManager();
  this.storageManager = new StorageManager();
  this.actuator = new Actuator();
  this.achievementsManager = new AchievementsManager(this.storageManager);
  this.statsManager = new StatsManager(this.storageManager);
  this.dailyChallenge = new DailyChallenge(this.storageManager);
  this.startTiles = 2;
  this.paused = false;
  window.gameManager = this;

  this.inputManager.on("move", function (direction) {
    this.aiPlayer.stop();
    this.move(direction);
  }.bind(this));
  this.inputManager.on("restart", function () {
    if (this.ui) this.ui.requestRestart();
    else this.restart();
  }.bind(this));
  this.inputManager.on("keepPlaying", this.continuePlaying.bind(this));
  this.inputManager.on("undo", this.undo.bind(this));
  this.inputManager.on("ai", function () { this.aiPlayer.toggle(); }.bind(this));

  this.aiPlayer = new AIPlayer(this);
  this.setup();
  window.addEventListener("resize", function () { this.gridSizer.apply(); }.bind(this));
  document.addEventListener("visibilitychange", function () {
    if (document.hidden) this.aiPlayer.stop();
    this.syncClock();
    this.persist();
  }.bind(this));
  window.addEventListener("pagehide", function () {
    this.aiPlayer.stop();
    this.freezeClock();
    this.persist();
  }.bind(this));
  window.addEventListener("pageshow", this.syncClock.bind(this));
  this.timerInterval = setInterval(function () {
    this.syncClock();
    this.actuator.updateTimer(this.getElapsedTime());
    if (this.actuator.updateDailyScore) this.actuator.updateDailyScore(this.dailyChallenge.getBestScore());
  }.bind(this), 1000);
}

GameManager.prototype.undo = function () {
  if (!this.undoState || this.over || this.paused) return;
  this.aiPlayer.stop();
  var state = this.undoState;
  this.grid = new Grid(state.grid.size, state.grid.cells);
  ["score", "over", "won", "keepPlaying", "moveCount", "mergeCount", "maxMergeValue", "winMoveCount"].forEach(function (key) {
    this[key] = state[key];
  }, this);
  this.undoUsed = true;
  this.undoState = null;
  this.recalculateMaxTile();
  this.actuator.continueGame();
  this.actuate();
};

GameManager.prototype.restart = function () {
  this.aiPlayer.stop();
  this.recordGame();
  this.storageManager.clearGameState();
  this.actuator.continueGame();
  this.setup();
};

GameManager.prototype.setGridSize = function (size) {
  if ([3, 4, 5].indexOf(size) === -1 || size === this.size) return;
  this.aiPlayer.stop();
  this.recordGame();
  this.size = size;
  this.storageManager.clearGameState();
  this.actuator.continueGame();
  this.setup();
};

GameManager.prototype.freezeClock = function () {
  if (this.activeSince !== null) {
    this.elapsedMilliseconds += Math.max(0, Date.now() - this.activeSince);
    this.activeSince = null;
  }
};

GameManager.prototype.syncClock = function () {
  if (document.hidden || this.paused || this.isGameTerminated()) this.freezeClock();
  else if (this.activeSince === null) this.activeSince = Date.now();
};

GameManager.prototype.getElapsedTime = function () {
  var active = this.activeSince === null ? 0 : Math.max(0, Date.now() - this.activeSince);
  return Math.floor((this.elapsedMilliseconds + active) / 1000);
};

GameManager.prototype.setPaused = function (paused) {
  this.paused = paused;
  if (paused) this.aiPlayer.stop();
  this.syncClock();
  this.persist();
};

GameManager.prototype.recalculateMaxTile = function () {
  var max = 0;
  this.grid.eachCell(function (x, y, tile) {
    if (tile) max = Math.max(max, tile.value);
  });
  this.maxTile = max;
};

GameManager.prototype.continuePlaying = function () {
  if (!this.won || this.over) return;
  this.keepPlaying = true;
  this.actuator.continueGame();
  this.actuate();
  if (this.ui) this.ui.focusBoard();
};

GameManager.prototype.isGameTerminated = function () {
  return this.over || (this.won && !this.keepPlaying);
};

GameManager.prototype.setup = function () {
  var state = this.storageManager.getGameState();
  this.undoState = null;
  this.size = state ? state.grid.size : this.size;
  this.gridSizer = new GridSizer(this.size);
  this.gridSizer.apply();
  this.gridSizer.rebuildGridHTML();
  this.grid = new Grid(this.size, state && state.grid.cells);
  this.score = state ? state.score : 0;
  this.over = state ? state.over : false;
  this.won = state ? state.won : false;
  this.keepPlaying = state ? state.keepPlaying : false;
  this.moveCount = state ? state.moveCount : 0;
  this.mergeCount = state ? state.mergeCount : 0;
  this.maxMergeValue = state ? state.maxMergeValue : 0;
  this.undoUsed = state ? state.undoUsed : false;
  this.aiUsed = state ? !!state.aiUsed : false;
  this.winMoveCount = state ? state.winMoveCount || 0 : 0;
  this.gameRecorded = state ? state.gameRecorded : false;
  this.elapsedMilliseconds = state ? (state.elapsedTime || 0) * 1000 : 0;
  this.activeSince = null;
  this.maxTile = 0;
  if (!state) this.addStartTiles();
  this.recalculateMaxTile();
  this.over = !this.movesAvailable();
  this.won = this.maxTile >= 2048;
  this.keepPlaying = this.won && this.keepPlaying;
  this.actuate();
};

GameManager.prototype.addStartTiles = function () {
  for (var i = 0; i < this.startTiles; i++) this.addRandomTile();
};

GameManager.prototype.addRandomTile = function () {
  if (!this.grid.cellsAvailable()) return;
  var value = Math.random() < 0.9 ? 2 : 4;
  this.grid.insertTile(new Tile(this.grid.randomAvailableCell(), value));
  this.maxTile = Math.max(this.maxTile, value);
};

GameManager.prototype.recordGame = function () {
  if (this.gameRecorded || !this.moveCount) return;
  this.statsManager.recordGame(this.score, this.maxTile, this.moveCount,
    this.getElapsedTime(), this.won, this.size, this.aiUsed || this.undoUsed);
  this.gameRecorded = true;
};

GameManager.prototype.persist = function () {
  if (this.suspendPersistence) return;
  if (this.over) this.storageManager.clearGameState();
  else this.storageManager.setGameState(this.serialize());
};

GameManager.prototype.actuate = function () {
  this.syncClock();
  if (this.score > this.storageManager.getBestScore()) this.storageManager.setBestScore(this.score);
  var bestMoves = this.storageManager.getBestMoves(this.size);
  if (this.won && this.winMoveCount && (!bestMoves || this.winMoveCount < bestMoves)) {
    this.storageManager.setBestMoves(this.winMoveCount, this.size);
  }
  this.achievementsManager.checkGameEnd(this.won, this.moveCount, this.undoUsed, this.winMoveCount, this.aiUsed);
  if (this.over) this.recordGame();
  this.persist();
  this.render();
};

GameManager.prototype.render = function () {
  this.actuator.actuate(this.grid, {
    score: this.score,
    over: this.over,
    won: this.won,
    bestScore: this.storageManager.getBestScore(),
    bestMoves: this.storageManager.getBestMoves(this.size),
    terminated: this.isGameTerminated(),
    moveCount: this.moveCount,
    elapsedTime: this.getElapsedTime(),
    undoAvailable: !!this.undoState && !this.over,
    maxTile: this.maxTile,
    mergeCount: this.mergeCount,
    maxMergeValue: this.maxMergeValue,
    dailyScore: this.dailyChallenge.getBestScore(),
    size: this.size
  });
};

GameManager.prototype.serialize = function () {
  return {
    grid: this.grid.serialize(),
    score: this.score,
    over: this.over,
    won: this.won,
    keepPlaying: this.keepPlaying,
    moveCount: this.moveCount,
    elapsedTime: this.getElapsedTime(),
    mergeCount: this.mergeCount,
    maxTile: this.maxTile,
    maxMergeValue: this.maxMergeValue,
    undoUsed: this.undoUsed,
    aiUsed: this.aiUsed,
    winMoveCount: this.winMoveCount,
    gameRecorded: this.gameRecorded
  };
};

// Save all tile positions and remove merger info
GameManager.prototype.prepareTiles = function () {
  this.grid.eachCell(function (x, y, tile) {
    if (tile) {
      tile.mergedFrom = null;
      tile.savePosition();
    }
  });
};

// Move a tile and its representation
GameManager.prototype.moveTile = function (tile, cell) {
  this.grid.cells[tile.x][tile.y] = null;
  this.grid.cells[cell.x][cell.y] = tile;
  tile.updatePosition(cell);
};

// Move tiles on the grid in the specified direction
GameManager.prototype.move = function (direction) {
  // 0: up, 1: right, 2: down, 3: left
  var self = this;

  if (this.isGameTerminated() || this.paused || document.hidden || !this.getVector(direction)) return;

  // Save state before move for undo
  var undoState = this.serialize();

  var cell, tile;

  var vector     = this.getVector(direction);
  var traversals = this.buildTraversals(vector);
  var moved      = false;

  // Save the current tile positions and remove merger information
  this.prepareTiles();

  // Traverse the grid in the right direction and move tiles
  traversals.x.forEach(function (x) {
    traversals.y.forEach(function (y) {
      cell = { x: x, y: y };
      tile = self.grid.cellContent(cell);

      if (tile) {
        var positions = self.findFarthestPosition(cell, vector);
        var next      = self.grid.cellContent(positions.next);

        // Only one merger per row traversal?
        if (next && next.value === tile.value && !next.mergedFrom) {
          var merged = new Tile(positions.next, tile.value * 2);
          merged.mergedFrom = [tile, next];

          self.grid.insertTile(merged);
          self.grid.removeTile(tile);

          // Converge the two tiles' positions
          tile.updatePosition(positions.next);

          // Update the score
          self.score += merged.value;

          // Track stats, combo and achievements
          self.mergeCount++;
          if (merged.value > self.maxMergeValue) self.maxMergeValue = merged.value;
          if (merged.value > self.maxTile) self.maxTile = merged.value;

          self.achievementsManager.checkMerge(merged.value);

          // The mighty 2048 tile
          if (merged.value === 2048) self.won = true;
        } else {
          self.moveTile(tile, positions.farthest);
        }

        if (!self.positionsEqual(cell, tile)) {
          moved = true; // The tile moved from its original cell!
        }
      }
    });
  });

  if (moved) {
    this.moveCount++;
    this.dailyChallenge.saveBestScore(this.score);
    this.undoState = undoState;
    if (this.won && !this.winMoveCount) this.winMoveCount = this.moveCount;

    this.addRandomTile();

    if (!this.movesAvailable()) {
      this.over = true; // Game over!
    }

    this.actuate();
  }
};

// Get the vector representing the chosen direction
GameManager.prototype.getVector = function (direction) {
  // Vectors representing tile movement
  var map = {
    0: { x: 0,  y: -1 }, // Up
    1: { x: 1,  y: 0 },  // Right
    2: { x: 0,  y: 1 },  // Down
    3: { x: -1, y: 0 }   // Left
  };

  return map[direction];
};

// Build a list of positions to traverse in the right order
GameManager.prototype.buildTraversals = function (vector) {
  var traversals = { x: [], y: [] };

  for (var pos = 0; pos < this.size; pos++) {
    traversals.x.push(pos);
    traversals.y.push(pos);
  }

  // Always traverse from the farthest cell in the chosen direction
  if (vector.x === 1) traversals.x = traversals.x.reverse();
  if (vector.y === 1) traversals.y = traversals.y.reverse();

  return traversals;
};

GameManager.prototype.findFarthestPosition = function (cell, vector) {
  var previous;

  // Progress towards the vector direction until an obstacle is found
  do {
    previous = cell;
    cell     = { x: previous.x + vector.x, y: previous.y + vector.y };
  } while (this.grid.withinBounds(cell) &&
           this.grid.cellAvailable(cell));

  return {
    farthest: previous,
    next: cell // Used to check if a merge is required
  };
};

GameManager.prototype.movesAvailable = function () {
  return this.grid.cellsAvailable() || this.tileMatchesAvailable();
};

// Check for available matches between tiles (more expensive check)
GameManager.prototype.tileMatchesAvailable = function () {
  var self = this;

  var tile;

  for (var x = 0; x < this.size; x++) {
    for (var y = 0; y < this.size; y++) {
      tile = this.grid.cellContent({ x: x, y: y });

      if (tile) {
        for (var direction = 0; direction < 4; direction++) {
          var vector = self.getVector(direction);
          var cell   = { x: x + vector.x, y: y + vector.y };

          var other  = self.grid.cellContent(cell);

          if (other && other.value === tile.value) {
            return true; // These two tiles can be merged
          }
        }
      }
    }
  }

  return false;
};

GameManager.prototype.positionsEqual = function (first, second) {
  return first.x === second.x && first.y === second.y;
};
