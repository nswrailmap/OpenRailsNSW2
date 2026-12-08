
const map = L.map('map', { zoomControl: false }).setView([-33.8688, 151.2093], 12);

L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
  attribution: '&copy; OpenStreetMap contributors',
  maxZoom: 19
}).addTo(map);

const markers = new Map();
let selectedId = null;
let selectedFilter = 'all';
let selectedCarriages = 'all';
let tripVehicleIds = new Map();

const $ = id => document.getElementById(id);

function esc(value) {
  return String(value ?? '—').replace(/[&<>"']/g, c => ({
    '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
  }[c]));
}



function markerIcon(v) {
  const route = esc(v.route_name || v.route_id || 'TRAIN');
  const destination = esc(v.destination || 'Unknown');
  const trainClass = esc(v.vehicle_category_id || 'CLASS UNKNOWN');
  const compact = window.matchMedia('(max-width: 760px)').matches;

  return L.divIcon({
    className: '',
    html: `
      <div class="train-marker ${v.status === 'demo' ? 'demo' : ''}">
        <span class="train-marker-route">${compact ? route : `${route} · ${destination}`}</span>
        <span class="train-marker-destination">${trainClass}</span>
      </div>
    `,
    iconSize: compact ? [70, 30] : [125, 42],
    iconAnchor: compact ? [35, 15] : [62, 21]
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
  return `
    <div class="popup-title">${esc(v.destination || v.label || v.id)}</div>
    <div class="popup-muted">Live feed position</div>
    <hr>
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

function selectVehicle(id) {
  selectedId = id;

  document.querySelectorAll('.vehicle-item').forEach(el => {
    el.classList.toggle('active', el.dataset.id === id);
  });

  const marker = markers.get(id);
  if (marker) {
    map.panTo(marker.getLatLng());
    marker.openPopup();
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

carriageFilter.innerHTML =
  '<option value="all">All carriage counts</option>' +
  carriages.map(c => `<option value="${c}">${c} cars</option>`).join('');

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

      marker.on('click', () => selectVehicle(id));
      markers.set(id, marker);
    } else {
      marker.setLatLng([v.latitude, v.longitude]);
      marker.setIcon(markerIcon(v));
    }

    marker.bindPopup(popupHtml(v));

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

async function loadVehicles(force = false) {
  try {
    const response = await fetch('/api/vehicles' + (force ? '?refresh=1' : ''), {
      cache: 'no-store'
    });

    if (!response.ok) throw new Error(`Server returned ${response.status}`);

    renderVehicles(await response.json());
  } catch (err) {
    $('statusText').textContent = 'Backend unavailable';
    $('feedMessage').textContent = err.message;
    $('feedMode').textContent = 'CONNECTION ERROR';
    $('feedIndicator').className = 'feed-indicator error';
    $('statusDot').className = 'status-dot error';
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
      `v${stats.version || '0.6.0-alpha'} · ${visitors.toLocaleString()} ${label}`;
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
setInterval(loadVehicles, 15000);
setInterval(loadStats, 60000);
