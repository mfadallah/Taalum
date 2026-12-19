(function () {
  var btn = document.getElementById('theme-toggle');
  if (!btn) return;
  var root = document.documentElement;
  function label() {
    var dark = root.dataset.theme === 'dark';
    btn.textContent = dark ? '☀️ ' + btn.dataset.light : '🌙 ' + btn.dataset.dark;
  }
  btn.addEventListener('click', function () {
    var next = root.dataset.theme === 'dark' ? 'light' : 'dark';
    root.dataset.theme = next;
    try { localStorage.setItem('theme', next); } catch (e) {}
    label();
  });
  label();
})();
