/* Settings page behaviour. */
(function () {
  'use strict';

  const SETTINGS_KEY = 'orails.settings';
  const KEY_STORE = 'orails.tfnswKey';
  const TOKEN_STORE = 'orails.adminToken';

  const DEFAULTS = {
    theme: 'dark',
    accent: 'lime',
    ticker: true,
    autoOpen: true,
    tickerSpeed: 'normal',
    motion: 'normal'
  };

  const $ = (id) => document.getElementById(id);

  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, (c) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[c]));
  }

  function loadSettings() {
    try {
      return Object.assign({}, DEFAULTS, JSON.parse(localStorage.getItem(SETTINGS_KEY) || '{}'));
    } catch (err) {
      return Object.assign({}, DEFAULTS);
    }
  }

  let settings = loadSettings();

  function applyTheme(theme, accent, motion) {
    const resolved = theme === 'system'
      ? (window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark')
      : theme;
    document.documentElement.dataset.theme = resolved;
    document.documentElement.dataset.accent = accent;
    document.documentElement.dataset.motion = motion;
  }

  function syncControls() {
    document.querySelectorAll('[data-theme-choice]').forEach((button) => {
      const active = button.dataset.themeChoice === settings.theme;
      button.classList.toggle('active', active);
      button.setAttribute('aria-checked', active ? 'true' : 'false');
    });
    document.querySelectorAll('[data-accent-choice]').forEach((button) => {
      const active = button.dataset.accentChoice === settings.accent;
      button.classList.toggle('active', active);
      button.setAttribute('aria-checked', active ? 'true' : 'false');
    });
    $('tickerToggle').checked = settings.ticker !== false;
    $('autoOpenToggle').checked = settings.autoOpen !== false;
    $('tickerSpeed').value = settings.tickerSpeed || 'normal';
    $('motionChoice').value = settings.motion || 'normal';
  }

  function saveSettings(patch) {
    settings = Object.assign({}, settings, patch);
    try {
      localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings));
    } catch (err) {}
    applyTheme(settings.theme, settings.accent, settings.motion);
    syncControls();
  }

  applyTheme(settings.theme, settings.accent, settings.motion);
  syncControls();

  document.querySelectorAll('[data-theme-choice]').forEach((button) => {
    button.addEventListener('click', () => saveSettings({ theme: button.dataset.themeChoice }));
  });

  document.querySelectorAll('[data-accent-choice]').forEach((button) => {
    button.addEventListener('click', () => saveSettings({ accent: button.dataset.accentChoice }));
  });

  $('tickerToggle').addEventListener('change', (event) => {
    saveSettings({ ticker: event.target.checked });
    if (event.target.checked) {
      // Clear the per-session hide so the ticker can return on the map.
      try { sessionStorage.removeItem('orails.tickerHidden'); } catch (err) {}
    }
  });

  $('autoOpenToggle').addEventListener('change', (event) => saveSettings({ autoOpen: event.target.checked }));
  $('tickerSpeed').addEventListener('change', (event) => saveSettings({ tickerSpeed: event.target.value }));
  $('motionChoice').addEventListener('change', (event) => saveSettings({ motion: event.target.value }));

  if (window.matchMedia) {
    const query = window.matchMedia('(prefers-color-scheme: light)');
    const onChange = () => {
      if (settings.theme === 'system') applyTheme('system', settings.accent, settings.motion);
    };
    if (query.addEventListener) query.addEventListener('change', onChange);
    else if (query.addListener) query.addListener(onChange);
  }

  /* ---------------- Toast ---------------- */

  let toastTimer = null;
  function toast(message) {
    const el = $('toast');
    el.textContent = message;
    el.classList.add('show');
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => el.classList.remove('show'), 3200);
  }

  /* ---------------- API key tester ---------------- */

  const keyInput = $('apiKeyInput');
  const keyResult = $('apiKeyResult');

  try {
    const savedKey = localStorage.getItem(KEY_STORE);
    if (savedKey) {
      keyInput.value = savedKey;
      $('apiKeyRemember').checked = true;
    }
  } catch (err) {}

  $('apiKeyReveal').addEventListener('click', () => {
    const showing = keyInput.type === 'text';
    keyInput.type = showing ? 'password' : 'text';
    $('apiKeyReveal').textContent = showing ? 'Show' : 'Hide';
  });

  function setResult(el, message, kind) {
    el.hidden = false;
    el.className = 'result-line' + (kind ? ' ' + kind : '');
    el.textContent = message;
  }

  function persistKey() {
    try {
      if ($('apiKeyRemember').checked && keyInput.value.trim()) {
        localStorage.setItem(KEY_STORE, keyInput.value.trim());
      } else {
        localStorage.removeItem(KEY_STORE);
      }
    } catch (err) {}
  }

  $('apiKeyRemember').addEventListener('change', persistKey);
  keyInput.addEventListener('change', persistKey);

  $('apiKeyTest').addEventListener('click', async () => {
    const key = keyInput.value.trim();
    if (!key) {
      setResult(keyResult, 'Enter an API key to test.', 'error');
      return;
    }

    const button = $('apiKeyTest');
    button.disabled = true;
    button.textContent = 'Testing…';
    setResult(keyResult, 'Contacting Transport for NSW…', 'busy');
    persistKey();

    try {
      const response = await fetch('/api/key/test', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ key })
      });
      let data = null;
      try { data = await response.json(); } catch (err) {}
      if (!response.ok) {
        setResult(keyResult, (data && data.message) || `Server returned ${response.status}.`, 'error');
        return;
      }
      setResult(keyResult, (data && data.message) || 'Key tested.', data && data.ok ? 'ok' : 'error');
    } catch (err) {
      setResult(keyResult, 'Could not reach the server: ' + err.message, 'error');
    } finally {
      button.disabled = false;
      button.textContent = 'Test key';
    }
  });

  /* ---------------- Admin token ---------------- */

  const adminInput = $('adminToken');

  try {
    const savedToken = localStorage.getItem(TOKEN_STORE);
    if (savedToken) {
      adminInput.value = savedToken;
      $('adminRemember').checked = true;
    }
  } catch (err) {}

  function persistToken() {
    try {
      if ($('adminRemember').checked && adminInput.value.trim()) {
        localStorage.setItem(TOKEN_STORE, adminInput.value.trim());
      } else {
        localStorage.removeItem(TOKEN_STORE);
      }
    } catch (err) {}
  }

  $('adminRemember').addEventListener('change', persistToken);
  adminInput.addEventListener('change', () => {
    persistToken();
    if (adminInput.value.trim()) refreshEvents();
    else renderEvents([]);
  });

  $('adminReveal').addEventListener('click', () => {
    const showing = adminInput.type === 'text';
    adminInput.type = showing ? 'password' : 'text';
    $('adminReveal').textContent = showing ? 'Show' : 'Hide';
  });

  async function adminFetch(path, options) {
    const token = adminInput.value.trim();
    if (!token) throw new Error('Enter the admin token first.');
    const opts = Object.assign({}, options || {});
    opts.headers = Object.assign({}, opts.headers || {}, { 'X-Admin-Token': token });
    const response = await fetch(path, opts);
    let data = null;
    try { data = await response.json(); } catch (err) {}
    if (!response.ok) {
      throw new Error((data && data.message) || `Server returned ${response.status}.`);
    }
    return data;
  }

  /* ---------------- Draft submission ---------------- */

  let draft = null;
  const draftStatus = $('draftStatus');
  const draftBox = $('draftPreview');

  function showDraft() {
    if (!draft) {
      draftBox.hidden = true;
      return;
    }
    $('draftTitle').value = draft.title || '';
    $('draftBanner').value = draft.banner || '';
    $('draftSummary').value = draft.summary || '';
    $('draftAiBadge').hidden = !draft.ai;

    const meta = [];
    if (draft.date_text) meta.push('<span>📅 ' + esc(draft.date_text) + '</span>');
    if (draft.location) meta.push('<span>📍 ' + esc(draft.location) + '</span>');
    if (draft.source) meta.push('<span>🔗 ' + esc(draft.source) + '</span>');
    if (draft.category) meta.push('<span>' + esc(String(draft.category).toUpperCase()) + '</span>');
    $('draftMeta').innerHTML = meta.join('');

    draftBox.hidden = false;
    draftBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  $('eventDraftBtn').addEventListener('click', async () => {
    const url = $('eventLink').value.trim();
    if (!/^https?:\/\//i.test(url)) {
      setResult(draftStatus, 'Enter a full http or https link.', 'error');
      return;
    }
    persistToken();

    const button = $('eventDraftBtn');
    button.disabled = true;
    button.textContent = 'Summarising…';
    draft = null;
    draftBox.hidden = true;
    setResult(draftStatus, 'Fetching the article and generating a summary. Local AI can take up to a minute…', 'busy');

    try {
      const data = await adminFetch('/api/events/draft', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url })
      });
      draft = data.event;
      showDraft();
      const aiNote = draft.ai ? 'AI summary ready.' : 'AI was unavailable; using the page metadata.';
      setResult(draftStatus, aiNote + ' Review it, then publish or discard.', draft.ai ? 'ok' : 'busy');
    } catch (err) {
      setResult(draftStatus, err.message, 'error');
    } finally {
      button.disabled = false;
      button.textContent = 'Summarise link';
    }
  });

  $('draftPublish').addEventListener('click', async () => {
    if (!draft) return;
    const title = $('draftTitle').value.trim();
    const banner = $('draftBanner').value.trim();
    const summary = $('draftSummary').value.trim();
    if (!title || !summary) {
      setResult(draftStatus, 'A title and summary are required before publishing.', 'error');
      return;
    }
    const button = $('draftPublish');
    button.disabled = true;
    try {
      await adminFetch(`/api/events/${draft.id}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title, banner, summary })
      });
      await adminFetch(`/api/events/${draft.id}/publish`, { method: 'POST' });
      toast('Event published to the banner.');
      draft = null;
      draftBox.hidden = true;
      $('eventLink').value = '';
      setResult(draftStatus, 'Published. It will appear on the map banner within a minute.', 'ok');
      refreshEvents();
    } catch (err) {
      setResult(draftStatus, err.message, 'error');
    } finally {
      button.disabled = false;
    }
  });

  $('draftDiscard').addEventListener('click', async () => {
    if (!draft) return;
    const id = draft.id;
    const button = $('draftDiscard');
    button.disabled = true;
    try {
      await adminFetch(`/api/events/${id}`, { method: 'DELETE' });
      toast('Draft discarded.');
      draft = null;
      draftBox.hidden = true;
      draftStatus.hidden = true;
      refreshEvents();
    } catch (err) {
      setResult(draftStatus, err.message, 'error');
    } finally {
      button.disabled = false;
    }
  });

  /* ---------------- Recent events ---------------- */

  function when(stamp) {
    if (!stamp) return '';
    const date = new Date(Number(stamp) * 1000);
    return date.toLocaleString([], {
      day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit'
    });
  }

  function renderEvents(items) {
    const list = $('eventsList');
    if (!items.length) {
      list.innerHTML = '<div class="empty-note">No submissions yet. Drafts you create will appear here.</div>';
      return;
    }

    list.innerHTML = items.map((event) => {
      const actions = [];
      if (event.status === 'draft') {
        actions.push(`<button class="settings-btn small" data-action="publish" data-id="${esc(event.id)}" type="button">Publish</button>`);
      } else if (event.status === 'published') {
        actions.push(`<button class="settings-btn ghost small" data-action="archive" data-id="${esc(event.id)}" type="button">Archive</button>`);
      } else {
        actions.push(`<button class="settings-btn small" data-action="publish" data-id="${esc(event.id)}" type="button">Re-publish</button>`);
      }
      actions.push(`<button class="settings-btn danger small" data-action="delete" data-id="${esc(event.id)}" type="button">Delete</button>`);

      return `
        <div class="event-row">
          <span class="status-pill ${esc(event.status)}">${esc(event.status)}</span>
          <div class="event-row-main">
            <div class="event-row-title">${esc(event.title)}</div>
            <div class="event-row-meta">${esc(String(event.category || 'event').toUpperCase())}
              · ${esc(when(event.published_at || event.created_at))}
              ${event.source ? ' · ' + esc(event.source) : ''}</div>
          </div>
          <div class="event-row-actions">${actions.join('')}</div>
        </div>`;
    }).join('');
  }

  async function refreshEvents() {
    if (!adminInput.value.trim()) {
      renderEvents([]);
      return;
    }
    try {
      const data = await adminFetch('/api/events/admin');
      renderEvents(data.events || []);
    } catch (err) {
      $('eventsList').innerHTML = `<div class="empty-note">${esc(err.message)}</div>`;
    }
  }

  $('refreshEvents').addEventListener('click', refreshEvents);

  $('eventsList').addEventListener('click', async (event) => {
    const button = event.target.closest('[data-action]');
    if (!button) return;
    const id = button.dataset.id;
    const action = button.dataset.action;
    if (action === 'delete' && !window.confirm('Delete this event permanently?')) return;

    button.disabled = true;
    try {
      if (action === 'publish') {
        await adminFetch(`/api/events/${id}/publish`, { method: 'POST' });
        toast('Event published.');
      } else if (action === 'archive') {
        await adminFetch(`/api/events/${id}/archive`, { method: 'POST' });
        toast('Event archived.');
      } else if (action === 'delete') {
        await adminFetch(`/api/events/${id}`, { method: 'DELETE' });
        toast('Event deleted.');
      }
      refreshEvents();
    } catch (err) {
      toast(err.message);
      button.disabled = false;
    }
  });

  /* ---------------- About + reset ---------------- */

  fetch('/api/stats', { cache: 'no-store' })
    .then((response) => response.ok ? response.json() : null)
    .then((data) => {
      if (!data) return;
      $('aboutVersion').textContent = 'v' + (data.version || '0.4.0-alpha');
      const visitors = Number(data.visitors || 0);
      $('aboutVisitors').textContent = visitors.toLocaleString() + ' ' + (visitors === 1 ? 'visitor' : 'visitors');
    })
    .catch(() => {});

  $('resetSettings').addEventListener('click', () => {
    if (!window.confirm('Reset appearance, saved API key and admin token on this device?')) return;
    try {
      localStorage.removeItem(SETTINGS_KEY);
      localStorage.removeItem(KEY_STORE);
      localStorage.removeItem(TOKEN_STORE);
      sessionStorage.removeItem('orails.tickerHidden');
    } catch (err) {}
    settings = loadSettings();
    keyInput.value = '';
    adminInput.value = '';
    $('apiKeyRemember').checked = false;
    $('adminRemember').checked = false;
    $('apiKeyResult').hidden = true;
    draftStatus.hidden = true;
    draft = null;
    draftBox.hidden = true;
    applyTheme(settings.theme, settings.accent, settings.motion);
    syncControls();
    renderEvents([]);
    toast('Settings reset.');
  });

  /* ---------------- Initial load ---------------- */

  if (adminInput.value.trim()) refreshEvents();
})();
