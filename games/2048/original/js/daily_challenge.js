function DailyChallenge(storageManager) {
  this.storage = storageManager;
}

DailyChallenge.prototype.getTodayString = function () {
  var d = new Date();
  return d.getFullYear() + '-' + (d.getMonth() + 1) + '-' + d.getDate();
};

DailyChallenge.prototype.getBestScore = function () {
  try {
    var data = this.storage.getJSON('hanazar_daily', {});
    if (data.date === this.getTodayString()) return data.score || 0;
  } catch (e) {}
  return 0;
};

DailyChallenge.prototype.saveBestScore = function (score) {
  var current = this.getBestScore();
  if (score > current) {
    this.storage.setItem('hanazar_daily', JSON.stringify({
      date: this.getTodayString(),
      score: score
    }));
    return true;
  }
  return false;
};
