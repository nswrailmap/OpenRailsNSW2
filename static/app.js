
const compactViewport = window.matchMedia('(max-width: 760px)');
const map = L.map('map', {
  zoomControl: false,
  fadeAnimation: !compactViewport.matches,
  zoomAnimation: !compactViewport.matches,
  markerZoomAnimation: !compactViewport.matches
}).setView([-33.8688, 151.2093], 12);

L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
  attribution: '&copy; OpenStreetMap contributors',
  maxZoom: 19
}).addTo(map);

// At city-wide zoom levels the run-number labels would overlap, so the
// markers collapse to small coloured dots until the user zooms in.
function syncMarkerZoom() {
  document.body.classList.toggle('markers-far', map.getZoom() <= 10);
}

map.on('zoomend', syncMarkerZoom);
syncMarkerZoom();

const markers = new Map();
let selectedId = null;
let selectedFilter = 'all';
let selectedCarriages = 'all';
let tripVehicleIds = new Map();
let carriageOptionsKey = '';
let vehicleListKey = '';
let vehicleLoadInFlight = false;
let vehicleLoadController = null;

const $ = id => document.getElementById(id);

function esc(value) {
  return String(value ?? '—').replace(/[&<>"']/g, c => ({
    '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
  }[c]));
}



function normalizeColour(value) {
  const raw = String(value ?? '').trim().replace(/^#/, '');
  return /^[0-9a-f]{6}$/i.test(raw) ? `#${raw.toUpperCase()}` : null;
}

function lineColour(v) {
  return normalizeColour(v.route_color) || '#6F818E';
}

function lineTextColour(value) {
  const colour = normalizeColour(value) || '#6F818E';
  const r = parseInt(colour.slice(1, 3), 16);
  const g = parseInt(colour.slice(3, 5), 16);
  const b = parseInt(colour.slice(5, 7), 16);
  const luminance = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
  return luminance > 0.62 ? '#0B1119' : '#FFFFFF';
}

function markerLabel(v) {
  const run = String(v.run_number || '').trim();
  if (run) return run;

  const routeName = String(v.route_name || '').trim();
  const lower = routeName.toLowerCase();
  if (lower.includes('out of service')) return 'OOS';
  if (lower.includes('non revenue')) return 'NR';
  if (lower.includes('empty')) return 'ET';

  for (const candidate of [routeName, String(v.route_id || '').trim()]) {
    if (candidate && candidate.toLowerCase() !== 'none' && candidate.length <= 5) {
      return candidate;
    }
  }
  return '';
}

function markerIcon(v) {
  const label = markerLabel(v);
  const colour = lineColour(v);
  const textColour = lineTextColour(colour);
  const compact = window.matchMedia('(max-width: 760px)').matches;
  const demoClass = v.status === 'demo' ? 'demo' : '';

  if (!label) {
    return L.divIcon({
      className: '',
      html: `<div class="train-marker unknown ${demoClass}"
                   style="--line-colour:${colour};--line-text:${textColour};"></div>`,
      iconSize: [14, 14],
      iconAnchor: [7, 7]
    });
  }

  const height = compact ? 18 : 20;
  const width = Math.round(Math.min(
    68,
    Math.max(28, label.length * (compact ? 7.6 : 8.4) + (compact ? 12 : 14))
  ));
  const tooltip = `${label} · ${v.route_name || v.route_id || 'Unknown route'} → ${v.destination || 'Unknown destination'}`;

  return L.divIcon({
    className: '',
    html: `
      <div class="train-marker ${demoClass}"
           style="--line-colour:${colour};--line-text:${textColour};"
           title="${esc(tooltip)}">
        <span class="train-marker-run">${esc(label)}</span>
      </div>
    `,
    iconSize: [width, height],
    iconAnchor: [width / 2, height / 2]
  });
}



function formatSpeed(speed) {
  return Number.isFinite(Number(speed))
    ? `${(Number(speed) * 3.6).toFixed(1)} km/h`
    : 'Unavailable';
}

function statusLabel(status) {
  if (window.matchMedia('(max-width: 760px)').matches) {
    return status === 'live' ? 'Live' : status === 'demo' ? 'Demo' : 'Offline';
  }
  return status === 'live'
    ? 'Live data connected'
    : status === 'demo' ? 'Demo mode' : 'Feed unavailable';
}

function formatDirection(bearing) {
  if (bearing == null || !Number.isFinite(Number(bearing))) return 'Unavailable';
  const directions = ['N','NE','E','SE','S','SW','W','NW'];
  return directions[Math.round(Number(bearing) / 45) % 8];
}

function popupHtml(v) {
  const colour = lineColour(v);
  const textColour = lineTextColour(colour);
  const route = v.route_name || v.route_id || 'Unknown route';
  const destination = v.destination || v.label || 'Unknown destination';

  return `
    <div class="popup-head">
      <span class="popup-badge" style="background:${colour};color:${textColour};">${esc(markerLabel(v))}</span>
      <div class="popup-heading">
        <div class="popup-title">${esc(route)} → ${esc(destination)}</div>
        <div class="popup-muted">${v.status === 'demo' ? 'Demo position' : 'Live feed position'}</div>
      </div>
    </div>
    <hr>
    <div><b>Run number:</b> ${esc(v.run_number || '—')}</div>
    <div><b>Vehicle ID:</b> ${esc(v.id)}</div>
    <div><b>Route:</b> ${esc(v.route_name || v.route_id)}</div>
    <div><b>Route code:</b> ${esc(v.route_id)}</div>
    <div><b>Destination:</b> ${esc(v.destination)}</div>
    <div><b>Trip:</b> ${esc(v.trip_id)}</div>
    <div><b>Current stop:</b> ${esc(v.stop_name || v.stop_id)}</div>
    <div><b>Speed:</b> ${formatSpeed(v.speed)}</div>
    <div><b>Direction:</b> ${formatDirection(v.bearing)}</div>
    <div><b>Last update:</b> ${v.age_seconds == null ? 'Unknown' : `${v.age_seconds}s ago`}</div>
	<div><b>Train class:</b> ${esc(v.vehicle_category_id || 'Unknown')}</div>
<div><b>Block ID:</b> ${esc(v.block_id || 'Unknown')}</div>
  `;
}

function popupOptions() {
  const mobile = window.matchMedia('(max-width: 760px)').matches;
  return {
    maxWidth: Math.min(300, window.innerWidth - 60),
    autoPanPaddingTopLeft: L.point(10, mobile ? 58 : 16),
    autoPanPaddingBottomRight: L.point(16, 16)
  };
}

function selectVehicle(id, fromMarker = false) {
  selectedId = id;

  document.querySelectorAll('.vehicle-item').forEach(el => {
    el.classList.toggle('active', el.dataset.id === id);
  });

  const marker = markers.get(id);
  if (marker) {
    map.panTo(marker.getLatLng());
    // Leaflet's own popup click handler toggles the popup, so only force it
    // open when the selection came from the sidebar or a station panel.
    if (!fromMarker) marker.openPopup();
  }
}

let selectedFilters = new Set([
  'AM', 'suburban34', 'A', 'B', 'M', 'T',
  'suburban2', 'C', 'K', 'S',
  'intercityElectric', 'D', 'H', 'V',
  'intercityDiesel', 'J', 'N',
  'regional', 'P', 'X', 'R',
  'indianPacific', 'heritage', 'inspection', 'freight'
]);

const trainGroups = {
  suburban34: ['A', 'B', 'M', 'T'],
  suburban2: ['C', 'K', 'S'],
  intercityElectric: ['D', 'H', 'V'],
  intercityDiesel: ['J', 'N'],
  regional: ['P', 'X', 'R']
};

function matchesTrainFilter(v, categoryCounts = null) {
  const category = String(v.vehicle_category_id || '').toUpperCase();
  const routeId = String(v.route_id || '');
  const routeName = String(v.route_name || '').toLowerCase();
  const setName = String(v.set_name || '').toLowerCase();

  // Check individual codes / groups
  for (const f of selectedFilters) {
    if (trainGroups[f]) {
      if (trainGroups[f].some(code => category.startsWith(code))) return true;
    }
    if (['AM', 'A', 'B', 'M', 'T', 'C', 'K', 'S', 'D', 'H', 'V', 'J', 'N', 'P', 'X', 'R'].includes(f)) {
      if (category.startsWith(f)) return true;
    }
  }

  // Miscellaneous checks
  if (selectedFilters.has('indianPacific') && (routeId.includes('IP') || routeName.includes('indian pacific') || setName.includes('indian pacific'))) return true;
  if (selectedFilters.has('heritage') && (routeName.includes('heritage') || setName.includes('heritage'))) return true;
  if (selectedFilters.has('inspection') && (category.startsWith('I') || routeName.includes('inspection') || setName.includes('inspection'))) return true;
  if (selectedFilters.has('freight') && (routeId.startsWith('RTTA') || routeName.includes('freight') || routeName.includes('non-revenue') || setName.includes('freight'))) return true;

  // If none matched specifically but misc misc catches it:
  if (!category && selectedFilters.size > 0) {
    // If uncategorized, let freight/miscellaneous catch it if selected
    if (selectedFilters.has('freight')) return true;
  }

  return false;
}


function renderVehicles(data) {
  const vehicles = data.vehicles || [];
  tripVehicleIds = new Map(
    vehicles.filter(v => v.trip_id).map(v => [v.trip_id, String(v.id)])
  );
  const carriageFilter = $('carriageFilter');

const carriages = [...new Set(
  vehicles.map(v => v.carriages).filter(v => v != null)
)].sort((a, b) => a - b);
const nextCarriageOptionsKey = carriages.join('|');
if (carriageOptionsKey !== nextCarriageOptionsKey) {
  carriageOptionsKey = nextCarriageOptionsKey;
  carriageFilter.innerHTML =
    '<option value="all">All carriage counts</option>' +
    carriages.map(c => `<option value="${c}">${c} cars</option>`).join('');
}

carriageFilter.value = carriages.map(String).includes(selectedCarriages)
  ? selectedCarriages : 'all';

selectedCarriages = carriageFilter.value;

const visibleVehicles = vehicles.filter(v =>
  matchesTrainFilter(v) &&
  (selectedCarriages === 'all' ||
   String(v.carriages) === selectedCarriages)
);

  updateFilterCountsAndLabel(vehicles);

  $('vehicleCount').textContent = visibleVehicles.length;
  $('countFoot').textContent = data.status === 'live'
    ? 'Positions received from feed'
    : 'Illustrative sample markers';

  $('feedMode').textContent = data.status === 'live'
    ? 'LIVE FEED'
    : data.status === 'demo' ? 'DEMO MODE' : 'FEED ERROR';

  $('feedMessage').textContent = data.message || 'No status message.';
  $('feedIndicator').className = `feed-indicator ${data.status}`;
  $('statusDot').className = `status-dot ${data.status}`;

  $('statusText').textContent = statusLabel(data.status);

  $('lastUpdated').textContent = data.updated_at
    ? new Date(data.updated_at).toLocaleTimeString()
    : '—';

  const currentIds = new Set(vehicles.map(v => String(v.id)));

  for (const [id, marker] of markers) {
    if (!currentIds.has(id)) {
      map.removeLayer(marker);
      markers.delete(id);
    }
  }

  vehicles.forEach(v => {
    if (!Number.isFinite(Number(v.latitude)) ||
        !Number.isFinite(Number(v.longitude))) return;

    const id = String(v.id);
    let marker = markers.get(id);

    if (!marker) {
      marker = L.marker([v.latitude, v.longitude], {
        icon: markerIcon(v)
      }).addTo(map);

      marker.on('click', () => selectVehicle(id, true));
      markers.set(id, marker);
    } else {
      marker.setLatLng([v.latitude, v.longitude]);
      const iconKey = `${markerLabel(v)}|${lineColour(v)}|${compactViewport.matches}`;
      if (marker._orailsIconKey !== iconKey) {
        marker.setIcon(markerIcon(v));
        marker._orailsIconKey = iconKey;
      }
    }

    if (!marker._orailsIconKey) {
      marker._orailsIconKey = `${markerLabel(v)}|${lineColour(v)}|${compactViewport.matches}`;
    }
    const popupKey = popupHtml(v);
    if (marker._orailsPopupKey !== popupKey) {
      marker.bindPopup(popupKey, popupOptions());
      marker._orailsPopupKey = popupKey;
    }

const matchesSet = matchesTrainFilter(v);

    const matchesCarriages =
      selectedCarriages === 'all' ||
      String(v.carriages) === selectedCarriages;

    if (matchesSet && matchesCarriages) {
      if (!map.hasLayer(marker)) marker.addTo(map);
    } else {
      if (map.hasLayer(marker)) map.removeLayer(marker);
    }
  });

  const nextVehicleListKey = `${selectedId || ''}|` + visibleVehicles.map(v =>
    `${v.id}|${v.route_name || v.route_id}|${v.destination || v.label}|${v.set_name}|${v.carriages}|${v.stop_name || v.stop_id}|${v.speed}|${v.bearing}|${v.status}|${v.age_seconds}`
  ).join('~');

  if (vehicleListKey !== nextVehicleListKey) {
    vehicleListKey = nextVehicleListKey;
    $('vehicleList').innerHTML = visibleVehicles.length
      ? visibleVehicles.map(v => `
      <div class="vehicle-item ${selectedId === String(v.id) ? 'active' : ''}"
           data-id="${esc(v.id)}">
        <div class="vehicle-title">
          ${esc(v.route_name || v.route_id || 'Unknown route')}
          → ${esc(v.destination || v.label || 'Unknown destination')}
        </div>
        <div class="vehicle-meta">
          ${esc(v.set_name || 'Unknown set')} ·
          ${v.carriages == null ? 'Unknown carriages' : `${v.carriages} cars`}
        </div>
        <div class="vehicle-meta">
          Current station: ${esc(v.stop_name || v.stop_id || 'Unknown')}
        </div>
        <div class="vehicle-meta">
          Speed: ${esc(formatSpeed(v.speed))} ·
          Direction: ${esc(formatDirection(v.bearing))}
        </div>
        <div class="vehicle-meta vehicle-age">
          ${v.status === 'demo' ? 'DEMO' : 'LIVE'} ·
          ${v.age_seconds == null ? 'Unknown update time' : `${v.age_seconds}s ago`}
        </div>
      </div>
      `).join('')
      : `<div class="empty-list">No vehicle positions available.</div>`;

    document.querySelectorAll('.vehicle-item').forEach(el => {
      el.addEventListener('click', () => selectVehicle(el.dataset.id));
    });
  }
}

async function loadVehicles(force = false) {
  if (vehicleLoadInFlight && !force) return;
  if (vehicleLoadController) vehicleLoadController.abort();
  const controller = new AbortController();
  vehicleLoadController = controller;
  vehicleLoadInFlight = true;
  try {
    const response = await fetch('/api/vehicles' + (force ? '?refresh=1' : ''), {
      cache: 'no-store',
      signal: controller.signal
    });

    if (!response.ok) throw new Error(`Server returned ${response.status}`);

    renderVehicles(await response.json());
  } catch (err) {
    if (err.name === 'AbortError') return;
    $('statusText').textContent = 'Backend unavailable';
    $('feedMessage').textContent = err.message;
    $('feedMode').textContent = 'CONNECTION ERROR';
    $('feedIndicator').className = 'feed-indicator error';
    $('statusDot').className = 'status-dot error';
  } finally {
    if (vehicleLoadController === controller) {
      vehicleLoadInFlight = false;
      vehicleLoadController = null;
    }
  }
}

$('recenterBtn').addEventListener('click', () => {
  map.setView([-33.8688, 151.2093], 12);
});

$('refreshBtn').addEventListener('click', () => loadVehicles(true));

function updateFilterCountsAndLabel(vehicles) {
  const counts = {};
  const allCodes = ['AM', 'suburban34', 'A', 'B', 'M', 'T', 'suburban2', 'C', 'K', 'S',
                    'intercityElectric', 'D', 'H', 'V', 'intercityDiesel', 'J', 'N',
                    'regional', 'P', 'X', 'R', 'indianPacific', 'heritage', 'inspection', 'freight'];

  for (const code of allCodes) {
    counts[code] = vehicles.filter(v => {
      const cat = String(v.vehicle_category_id || '').toUpperCase();
      const rid = String(v.route_id || '');
      const rname = String(v.route_name || '').toLowerCase();
      const sname = String(v.set_name || '').toLowerCase();
      if (trainGroups[code]) {
        return trainGroups[code].some(c => cat.startsWith(c));
      }
      if (['AM', 'A', 'B', 'M', 'T', 'C', 'K', 'S', 'D', 'H', 'V', 'J', 'N', 'P', 'X', 'R'].includes(code)) {
        return cat.startsWith(code);
      }
      if (code === 'indianPacific') return rid.includes('IP') || rname.includes('indian pacific') || sname.includes('indian pacific');
      if (code === 'heritage') return rname.includes('heritage') || sname.includes('heritage');
      if (code === 'inspection') return cat.startsWith('I') || rname.includes('inspection') || sname.includes('inspection');
      if (code === 'freight') return rid.startsWith('RTTA') || rname.includes('freight') || rname.includes('non-revenue') || sname.includes('freight') || (!cat && true);
      return false;
    }).length;
  }

  document.querySelectorAll('.filter-count').forEach(span => {
    const group = span.dataset.group;
    if (counts[group] !== undefined) {
      span.textContent = `(${counts[group]})`;
    }
  });

  const totalSelected = selectedFilters.size;
  const totalPossible = allCodes.length;
  if (totalSelected === totalPossible) {
    $('setFilterLabel').textContent = 'Any (All selected)';
  } else if (totalSelected === 0) {
    $('setFilterLabel').textContent = 'None selected';
  } else {
    const visibleCount = vehicles.filter(v => matchesTrainFilter(v)).length;
    $('setFilterLabel').textContent = `${visibleCount} sets selected shown (${totalSelected}/${totalPossible} categories)`;
  }
}

const filterButton = $('setFilterButton');
const filterMenu = $('setFilterMenu');

filterButton.addEventListener('click', (e) => {
  e.stopPropagation();
  filterMenu.classList.toggle('open');
});

document.addEventListener('click', (e) => {
  if (!filterMenu.contains(e.target) && e.target !== filterButton) {
    filterMenu.classList.remove('open');
  }
});

filterMenu.querySelectorAll('input[type="checkbox"]').forEach(checkbox => {
  checkbox.addEventListener('change', () => {
    const val = checkbox.value;
    if (checkbox.checked) {
      selectedFilters.add(val);
    } else {
      selectedFilters.delete(val);
    }
    loadVehicles(true);
  });
});

$('selectAllFilters').addEventListener('click', () => {
  filterMenu.querySelectorAll('input[type="checkbox"]').forEach(cb => {
    cb.checked = true;
    selectedFilters.add(cb.value);
  });
  loadVehicles(true);
});

$('clearAllFilters').addEventListener('click', () => {
  filterMenu.querySelectorAll('input[type="checkbox"]').forEach(cb => {
    cb.checked = false;
    selectedFilters.delete(cb.value);
  });
  loadVehicles(true);
});

async function loadStats() {
  try {
    const response = await fetch('/api/stats', { cache: 'no-store' });
    if (!response.ok) return;
    const stats = await response.json();
    const visitors = Number(stats.visitors || 0);
    const label = visitors === 1 ? 'visitor' : 'visitors';
    $('siteStats').textContent =
      `v${stats.version || '0.6.1-alpha'} · ${visitors.toLocaleString()} ${label}`;
  } catch (err) {
    // Stats are optional; keep the static version label on failure.
  }
}

$('carriageFilter').addEventListener('change', event => {
  selectedCarriages = event.target.value;
  loadVehicles(true);
});
loadVehicles();
loadStats();
const vehiclePollMs = compactViewport.matches ? 30000 : 15000;
setInterval(() => {
  if (document.hidden) return;
  if (compactViewport.matches && document.body.classList.contains('sheet-open')) return;
  loadVehicles();
}, vehiclePollMs);
setInterval(() => {
  if (!document.hidden) loadStats();
}, 60000);

document.addEventListener('visibilitychange', () => {
  if (!document.hidden) loadVehicles();
});

let mapResizeFrame = 0;
window.addEventListener('resize', () => {
  if (mapResizeFrame) cancelAnimationFrame(mapResizeFrame);
  mapResizeFrame = requestAnimationFrame(() => {
    map.invalidateSize({ pan: false, debounceMoveend: true });
  });
});
