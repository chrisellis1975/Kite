(function () {
  // Menu
  var menu = document.getElementById('menu');
  var openBtn = document.getElementById('menu-open');
  function setMenu(open) {
    if (!menu) return;
    menu.hidden = !open;
    if (openBtn) openBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    document.body.style.overflow = open ? 'hidden' : '';
    document.body.classList.toggle('menu-open', open);
  }
  if (openBtn) openBtn.addEventListener('click', function () { setMenu(true); });
  document.querySelectorAll('[data-close-menu]').forEach(function (el) {
    el.addEventListener('click', function () { setMenu(false); });
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && menu && !menu.hidden) setMenu(false);
  });

  // Waitlist form
  var form = document.getElementById('waitlist-form');
  if (!form) return;
  var btn = document.getElementById('join-btn');
  var err = document.getElementById('form-error');
  var joined = document.getElementById('joined');

  function showError(msg) { err.textContent = msg; err.hidden = false; }
  form.addEventListener('input', function () { err.hidden = true; });
  form.addEventListener('change', function () { err.hidden = true; });

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    err.hidden = true;
    var data = new FormData(form);
    var payload = {
      name: (data.get('name') || '').trim(),
      email: (data.get('email') || '').trim(),
      kid_age: data.get('kid_age') || '',
      worry: data.get('worry') || '',
      devices: data.getAll('devices'),
      website: data.get('website') || ''
    };
    if (!payload.name) return showError('Please add your first name.');
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(payload.email)) return showError('Please check your email address.');
    if (!payload.kid_age) return showError('Please choose your child’s age.');
    if (!payload.worry) return showError('Please choose your biggest worry.');
    if (!payload.devices.length) return showError('Please choose at least one device.');

    btn.disabled = true;
    btn.textContent = 'Joining…';
    fetch('/api/waitlist', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    }).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (body) {
        if (!res.ok) throw new Error(body.detail || 'Something went wrong. Please try again.');
      });
    }).then(function () {
      form.hidden = true;
      joined.hidden = false;
    }).catch(function (e2) {
      showError(typeof e2.message === 'string' ? e2.message : 'Something went wrong. Please try again.');
      btn.disabled = false;
      btn.textContent = 'Join the waitlist';
    });
  });
})();
