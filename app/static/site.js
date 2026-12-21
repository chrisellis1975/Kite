(function () {
  var LANG = (document.documentElement.lang || 'en').slice(0, 2) === 'es' ? 'es' : 'en';
  var T = {
    en: {
      name: 'Please add your first name.',
      email: 'Please check your email address.',
      age: 'Please choose each child’s age.',
      addKid: '+ Add another child',
      shareTitle: 'Kite',
      shareText: 'I just joined the founding families for Kite, an AI keyboard that coaches children as they type online. Thought you might like it too:',
      removeKid: 'Remove this child',
      worry: 'Please choose your biggest worry.',
      language: 'Please choose your preferred language.',
      devices: 'Please choose at least one device.',
      joining: 'Joining…',
      sending: 'Sending…',
      join: 'Join the founding families',
      error: 'Something went wrong. Please try again.'
    },
    es: {
      name: 'Escribe tu nombre.',
      email: 'Revisa tu correo electrónico.',
      age: 'Elige la edad de cada hijo.',
      addKid: '+ Añadir otro hijo',
      shareTitle: 'Kite',
      shareText: 'Acabo de unirme a las familias fundadoras de Kite, un teclado con IA que guía a los niños mientras escriben en internet. Creo que te puede interesar:',
      removeKid: 'Quitar este hijo',
      worry: 'Elige tu mayor preocupación.',
      language: 'Elige tu idioma preferido.',
      devices: 'Elige al menos un dispositivo.',
      joining: 'Enviando…',
      sending: 'Enviando…',
      join: 'Únete a las familias fundadoras',
      error: 'Algo salió mal. Inténtalo de nuevo.'
    }
  }[LANG];

  // Hand-drawn underlines that draw themselves when scrolled into view
  var marks = document.querySelectorAll('.scribble');
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('drawn'); io.unobserve(e.target); } });
    }, { threshold: 1, rootMargin: '0px 0px -15% 0px' });
    marks.forEach(function (m) { io.observe(m); });
  } else {
    marks.forEach(function (m) { m.classList.add('drawn'); });
  }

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
  var floatBtn = document.getElementById('menu-float');
  if (floatBtn) {
    floatBtn.addEventListener('click', function () { setMenu(true); });
    var showFloat = function (on) {
      floatBtn.classList.toggle('show', on);
      floatBtn.tabIndex = on ? 0 : -1;
    };
    if (openBtn && 'IntersectionObserver' in window) {
      new IntersectionObserver(function (entries) {
        showFloat(!entries[0].isIntersecting);
      }).observe(openBtn);
    } else {
      window.addEventListener('scroll', function () { showFloat(window.scrollY > 120); }, { passive: true });
    }
  }
  document.querySelectorAll('[data-close-menu]').forEach(function (el) {
    el.addEventListener('click', function () { setMenu(false); });
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && menu && !menu.hidden) setMenu(false);
  });

  // Visibility dial: switch the parent app preview
  var lvls = document.querySelectorAll('.lvl');
  function pickLevel(el) {
    var lv = el.getAttribute('data-level');
    lvls.forEach(function (c) {
      var on = c === el;
      c.classList.toggle('on', on);
      c.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    document.querySelectorAll('.pv, .pv-badge').forEach(function (p) {
      p.classList.toggle('on', p.getAttribute('data-level') === lv);
    });
    var phone = document.querySelector('.pv-phone');
    if (phone && window.matchMedia('(max-width: 900px)').matches) {
      var r = phone.getBoundingClientRect();
      if (r.top > window.innerHeight * 0.6) phone.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }
  lvls.forEach(function (c) {
    c.addEventListener('click', function () { pickLevel(c); });
    c.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pickLevel(c); }
    });
  });

  // Anonymous visit counts: which step people reach, and where they came from.
  // No cookies; nothing is stored in the browser beyond this browsing session.
  var land = { ref: document.referrer || '', q: location.search || '' };
  try {
    var saved = sessionStorage.getItem('kite_land');
    if (saved) land = JSON.parse(saved); else sessionStorage.setItem('kite_land', JSON.stringify(land));
  } catch (e) {}
  var sent = {};
  function track(ev) {
    if (sent[ev]) return;
    sent[ev] = true;
    var body = JSON.stringify({ e: ev, ref: land.ref, q: land.q });
    try {
      if (navigator.sendBeacon) navigator.sendBeacon('/api/visit', new Blob([body], { type: 'application/json' }));
      else fetch('/api/visit', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: body, keepalive: true });
    } catch (e) {}
  }
  track('view');

  // ?go=waitlist scrolls to that section, for in-app browsers that drop the #anchor
  try {
    var go = new URLSearchParams(location.search).get('go');
    var target = go && /^[a-z0-9_-]+$/.test(go) && document.getElementById(go);
    if (target) {
      var jump = function () { target.scrollIntoView({ block: 'start' }); };
      if (document.readyState === 'complete') setTimeout(jump, 50);
      else window.addEventListener('load', function () { setTimeout(jump, 50); });
    }
  } catch (e) {}

  // Waitlist form
  var form = document.getElementById('waitlist-form');
  if (!form) return;
  var btn = document.getElementById('join-btn');
  var err = document.getElementById('form-error');
  var joined = document.getElementById('joined');

  // Children's ages: one select per child, up to 6
  var kidList = document.getElementById('kid-list');
  var addKid = document.getElementById('add-kid');
  var MAX_KIDS = 6;
  function syncKids() {
    var rows = kidList.querySelectorAll('.kid-row');
    addKid.hidden = rows.length >= MAX_KIDS;
  }
  if (kidList && addKid) {
    addKid.textContent = T.addKid;
    addKid.addEventListener('click', function () {
      var first = kidList.querySelector('.kid-row');
      var row = first.cloneNode(true);
      var sel = row.querySelector('select');
      sel.value = '';
      sel.required = false;
      var x = document.createElement('button');
      x.type = 'button';
      x.className = 'kid-x';
      x.setAttribute('aria-label', T.removeKid);
      x.textContent = '×';
      x.addEventListener('click', function () { row.remove(); syncKids(); });
      row.appendChild(x);
      kidList.appendChild(row);
      sel.focus();
      syncKids();
    });
  }

  // Referrals: remember who shared the link, and let new families share their own
  var incomingRef = '';
  try {
    var r = new URLSearchParams(location.search).get('r') || sessionStorage.getItem('kite_ref') || '';
    if (/^[a-z2-7]{8}$/.test(r)) { incomingRef = r; sessionStorage.setItem('kite_ref', r); }
  } catch (e) {}

  function setupShare(ref) {
    var shareBtn = document.getElementById('share-btn');
    var copyBtn = document.getElementById('copy-btn');
    var note = document.getElementById('share-note');
    if (!shareBtn) return;
    var url = location.origin + (LANG === 'es' ? '/es' : '/') + (ref ? '?r=' + ref : '');
    function copy() {
      var done = function () { note.hidden = false; };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(done, function () { window.prompt('', url); });
      } else { window.prompt('', url); }
    }
    shareBtn.addEventListener('click', function () {
      if (navigator.share) {
        navigator.share({ title: T.shareTitle, text: T.shareText, url: url }).catch(function () {});
      } else { copy(); }
    });
    copyBtn.addEventListener('click', copy);
  }

  if ('IntersectionObserver' in window) {
    var seen = new IntersectionObserver(function (es) {
      es.forEach(function (en) { if (en.isIntersecting) { track('form_seen'); seen.disconnect(); } });
    }, { threshold: 0.3 });
    seen.observe(form);
  }
  form.addEventListener('focusin', function () { track('form_start'); });

  function showError(msg) { err.textContent = msg; err.hidden = false; }

  // Optional questions after joining: worry, language, devices
  function setupMore(token) {
    var more = document.getElementById('more-form');
    if (!more) return;
    if (!token) { more.hidden = true; return; }
    more.addEventListener('submit', function (e) {
      e.preventDefault();
      var d = new FormData(more), b = document.getElementById('more-btn');
      b.disabled = true; b.textContent = T.sending;
      fetch('/api/waitlist/more', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token: token, worry: d.get('worry') || '', language: d.get('language') || '',
                               devices: d.getAll('devices'), lang: LANG })
      }).then(function () {
        more.hidden = true;
        document.getElementById('more-done').hidden = false;
      }).catch(function () { b.disabled = false; b.textContent = T.error; });
    });
  }
  form.addEventListener('input', function () { err.hidden = true; });
  form.addEventListener('change', function () { err.hidden = true; });

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    err.hidden = true;
    var data = new FormData(form);
    var payload = {
      name: (data.get('name') || '').trim(),
      email: (data.get('email') || '').trim(),
      kid_ages: data.getAll('kid_age').filter(function (a) { return a; }),
      website: data.get('website') || '',
      ref: incomingRef,
      land_ref: land.ref,
      land_q: land.q,
      lang: LANG
    };
    if (!payload.name) return showError(T.name);
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(payload.email)) return showError(T.email);
    if (!payload.kid_ages.length || payload.kid_ages.length !== data.getAll('kid_age').length) return showError(T.age);

    btn.disabled = true;
    btn.textContent = T.joining;
    fetch('/api/waitlist', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    }).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (body) {
        if (!res.ok) throw new Error(body.detail || T.error);
        return body;
      });
    }).then(function (body) {
      form.hidden = true;
      joined.hidden = false;
      setupShare(body && body.ref);
      setupMore(body && body.more);
    }).catch(function (e2) {
      showError(typeof e2.message === 'string' ? e2.message : T.error);
      btn.disabled = false;
      btn.textContent = T.join;
    });
  });
})();
