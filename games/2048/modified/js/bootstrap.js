(async function () {
  var status = document.getElementById('ui-status');
  status.textContent = 'Loading game…';
  var offlineAvailable = false;
  if ('serviceWorker' in navigator && /^https?:$/.test(location.protocol)) {
    var previousController = navigator.serviceWorker.controller;
    navigator.serviceWorker.addEventListener('controllerchange', function () {
      if (previousController && previousController !== navigator.serviceWorker.controller) location.reload();
    });
    var deadline;
    try {
      await Promise.race([navigator.serviceWorker.register('sw.js?v=2.8.0', { updateViaCache: 'none' }).then(function (registration) {
        var worker = registration.installing || registration.waiting || registration.active;
        if (!worker) throw new Error('Offline worker unavailable');
        return new Promise(function (resolve, reject) {
          function check() {
            if (worker.state === 'activated' || worker.state === 'redundant') worker.removeEventListener('statechange', check);
            if (worker.state === 'activated') resolve();
            if (worker.state === 'redundant') reject(new Error('Offline update failed'));
          }
          worker.addEventListener('statechange', check);
          check();
        });
      }), new Promise(function (_, reject) {
        deadline = setTimeout(function () { reject(new Error('Offline update timed out')); }, 4000);
      })]);
      offlineAvailable = true;
      if (previousController && previousController !== navigator.serviceWorker.controller) {
        location.reload();
        return;
      }
    } catch (error) {
      offlineAvailable = !!(navigator.serviceWorker.controller && navigator.serviceWorker.controller.state === 'activated');
    } finally { clearTimeout(deadline); }
  }
  var scripts = ['bind_polyfill', 'classlist_polyfill', 'animframe_polyfill',
    'keyboard_input_manager', 'html_actuator', 'grid', 'tile', 'local_storage_manager',
    'achievements', 'stats_manager', 'daily_challenge', 'grid_sizer', 'ai_player',
    'game_manager', 'game_ui', 'application'];
  try {
    for (var name of scripts) {
      await new Promise(function (resolve, reject) {
        var script = document.createElement('script');
        script.src = 'js/' + name + '.js?v=2.8.0';
        script.onload = resolve;
        script.onerror = reject;
        document.body.appendChild(script);
      });
    }
    if (!window.gameManager || !window.gameManager.ui) throw new Error('Game initialization failed');
    if (status.textContent === 'Loading game…') status.textContent = '';
    if (!offlineAvailable && !status.textContent) window.gameManager.ui.notify('Offline play is unavailable. Online play still works.');
  } catch (error) {
    status.textContent = 'The game could not load. Reconnect and reload the page.';
  }
})();
