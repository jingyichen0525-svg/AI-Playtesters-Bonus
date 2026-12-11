function GridSizer(size) {
  this.size = size || 4;
}

GridSizer.prototype.apply = function () {
  var isMobile = window.innerWidth <= 520;
  var padding = isMobile ? 10 : 15;
  var gap = isMobile ? 10 : 15;
  var containerW = Math.min(isMobile ? 280 : 500, document.querySelector('.container').clientWidth);
  var available = containerW - padding * 2;
  var tileSize = Math.floor(((available - (this.size - 1) * gap) / this.size) * 100) / 100;

  // Remove old dynamic style
  var old = document.getElementById('dynamic-grid-css');
  if (old) old.parentNode.removeChild(old);

  var css = this.generateCSS(tileSize, gap, padding, containerW, isMobile);
  var style = document.createElement('style');
  style.id = 'dynamic-grid-css';
  style.textContent = css;
  document.head.appendChild(style);
};

GridSizer.prototype.generateCSS = function (tileSize, gap, padding, containerW, isMobile) {
  var css = '';
  var containerH = containerW;
  var boardSize = containerW - padding * 2;

  // Game container size
  css += '.game-container { width: ' + containerW + 'px; height: ' + containerH + 'px; padding: ' + padding + 'px; }\n';
  css += '.grid-container, .tile-container { top: ' + padding + 'px; left: ' + padding + 'px; width: ' + boardSize + 'px; height: ' + boardSize + 'px; }\n';

  // Grid cell
  css += '.grid-cell { width: ' + tileSize + 'px; height: ' + tileSize + 'px; margin-right: ' + gap + 'px; }\n';
  css += '.grid-row { margin-bottom: ' + gap + 'px; }\n';

  // Tile
  css += '.tile, .tile .tile-inner { width: ' + tileSize + 'px; height: ' + tileSize + 'px; line-height: ' + tileSize + 'px; }\n';

  // Tile positions
  for (var x = 0; x < this.size; x++) {
    for (var y = 0; y < this.size; y++) {
      var tx = Math.floor(x * (tileSize + gap) * 100) / 100;
      var ty = Math.floor(y * (tileSize + gap) * 100) / 100;
      css += '.tile.tile-position-' + (x + 1) + '-' + (y + 1) + ' { -webkit-transform: translate(' + tx + 'px, ' + ty + 'px); -moz-transform: translate(' + tx + 'px, ' + ty + 'px); -ms-transform: translate(' + tx + 'px, ' + ty + 'px); transform: translate(' + tx + 'px, ' + ty + 'px); }\n';
    }
  }

  // Tile font sizes scale with grid size
  css += '.tile .tile-inner { font-size: ' + Math.floor(tileSize * 0.5) + 'px; }\n';
  css += '.tile.tile-128 .tile-inner, .tile.tile-256 .tile-inner, .tile.tile-512 .tile-inner { font-size: ' + Math.floor(tileSize * 0.4) + 'px; }\n';
  css += '.tile.tile-1024 .tile-inner, .tile.tile-2048 .tile-inner { font-size: ' + Math.floor(tileSize * 0.3) + 'px; }\n';
  css += '.tile.tile-super .tile-inner { font-size: ' + Math.floor(tileSize * 0.22) + 'px; }\n';

  // Grid HTML structure: need to regenerate grid cells
  return css;
};

GridSizer.prototype.rebuildGridHTML = function () {
  var gridContainer = document.querySelector('.grid-container');
  var tileContainer = document.querySelector('.tile-container');
  if (!gridContainer) return;

  // Clear existing grid cells
  gridContainer.innerHTML = '';
  if (tileContainer) tileContainer.innerHTML = '';

  // Build new grid rows
  for (var y = 0; y < this.size; y++) {
    var row = document.createElement('div');
    row.className = 'grid-row';
    for (var x = 0; x < this.size; x++) {
      var cell = document.createElement('div');
      cell.className = 'grid-cell';
      row.appendChild(cell);
    }
    gridContainer.appendChild(row);
  }
};
