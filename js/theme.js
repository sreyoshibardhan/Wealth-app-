/* App theme: reads the saved choice and marks the page, so theme.css can restyle it.
   Classic is the default and needs no mark. Every screen loads this file. */
(function () {
  var KEY = 'pf-theme';
  var THEMES = ['vault', 'ascend', 'noir'];
  var channel = null;

  function mark(t) {
    var d = document.documentElement;
    if (THEMES.indexOf(t) >= 0) d.setAttribute('data-theme', t);
    else d.removeAttribute('data-theme');
  }
  function saved() {
    try { return localStorage.getItem(KEY); } catch (e) { return null; }
  }

  mark(saved());

  try {
    channel = new BroadcastChannel('pf-theme');
    channel.onmessage = function (e) { mark(e.data); };
  } catch (e) {}

  window.addEventListener('storage', function (e) {
    if (!e || e.key === KEY || e.key === null) mark(saved());
  });

  /* Called by the theme dropdowns: saves the choice and repaints every open screen. */
  window.pfSetTheme = function (t) {
    try { localStorage.setItem(KEY, t); } catch (e) {}
    mark(t);
    try { if (channel) channel.postMessage(t); } catch (e) {}
  };
  window.pfTheme = function () { return saved() || 'classic'; };
})();
