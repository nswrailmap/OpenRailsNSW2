/* Shared theme application for the map and settings pages. */
(function () {
  'use strict';

  const PRESETS = {
    lime: '#d8f36a',
    blue: '#6fc3ff',
    amber: '#f5c451',
    violet: '#c9a3ff'
  };

  function isHexColour(value) {
    return /^#[0-9a-f]{6}$/i.test(String(value || ''));
  }

  function darken(hex) {
    return '#' + hex.slice(1).match(/.{2}/g)
      .map((channel) => Math.round(parseInt(channel, 16) * 0.82).toString(16).padStart(2, '0'))
      .join('');
  }

  function textColour(hex) {
    const channels = hex.slice(1).match(/.{2}/g).map((channel) => {
      const value = parseInt(channel, 16) / 255;
      return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
    });
    const luminance = 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
    return luminance > 0.179 ? '#17210a' : '#ffffff';
  }

  function apply(settings) {
    const theme = settings.theme || 'dark';
    const resolvedTheme = theme === 'system'
      ? (window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark')
      : (theme === 'light' ? 'light' : 'dark');
    const preset = PRESETS[settings.accent] ? settings.accent : 'lime';
    const custom = settings.accent === 'custom' && isHexColour(settings.accentColor);
    const accent = custom ? settings.accentColor.toLowerCase() : PRESETS[preset];
    const root = document.documentElement;

    root.dataset.theme = resolvedTheme;
    root.dataset.accent = custom ? 'custom' : preset;
    root.dataset.motion = settings.motion === 'reduced' ? 'reduced' : 'normal';
    ['--accent', '--accent-strong', '--accent-ink'].forEach((property) => {
      root.style.removeProperty(property);
    });

    if (custom) {
      root.style.setProperty('--accent', accent);
      root.style.setProperty('--accent-strong', darken(accent));
      root.style.setProperty('--accent-ink', textColour(accent));
    }
  }

  window.OpenRailsTheme = { apply, isHexColour };
})();
