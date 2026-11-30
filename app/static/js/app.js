import { RobustWebSocket } from './ws-client.js';
import { getNormalizedVideoCoordinates } from './utils/projection.js';
import { DeviceListComponent } from './components/device-list.js';

let wsClient;
let deviceListComponent;
let powerChart;
let weeklyTrendChart;
let isHeatmapActive = false;
let isDrawing = false;
let startX, startY, endX, endY;
let drawnBbox = [0, 0, 1, 1];
let currentDeviceStates = {};
let zoneContext = { total: 0, zones: [] };
let lastForecastPct = 0;

document.addEventListener("DOMContentLoaded", () => {
  if (window.Chart) {
    Chart.defaults.font.family = "Manrope, sans-serif";
    Chart.defaults.color = "#5C625E";
  }

  const container = document.getElementById("device-list-container");
  if (container) {
    deviceListComponent = new DeviceListComponent(
      container,
      (deviceId) => toggleDevice(deviceId),
      (deviceId) => {
        if (window.deleteDevice) {
          window.deleteDevice(deviceId);
        }
      }
    );
  }

  const wsProtocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const wsUrl = `${wsProtocol}//${window.location.host}/ws/status`;

  wsClient = new RobustWebSocket(
    wsUrl,
    (data) => updateDashboard(data),
    (status) => updateConnectionBadge(status)
  );
  wsClient.connect();

  initChart();
  bindGlobalEvents();
  loadZoneContext();
});

function loadZoneContext(zones) {
  if (Array.isArray(zones)) {
    zoneContext.zones = zones;
    zoneContext.total = zones.length;
    return;
  }
  fetch("/api/config")
    .then((res) => (res.ok ? res.json() : null))
    .then((cfg) => {
      if (!cfg) return;
      zoneContext.zones = cfg.spatial_zones || [];
      zoneContext.total = zoneContext.zones.length;
    })
    .catch(() => {});
}

function updateConnectionBadge(status) {
  const badge = document.getElementById("connection-badge");
  if (!badge) return;

  if (status === "CONNECTED") {
    badge.className = "status-pill is-connected";
    badge.innerHTML = `<span class="dot" aria-hidden="true"></span> Connected`;
  } else if (status === "CONNECTING") {
    badge.className = "status-pill is-connecting";
    badge.innerHTML = `<span class="dot" aria-hidden="true"></span> Connecting to room sensor…`;
  } else {
    badge.className = "status-pill is-lost";
    badge.innerHTML = `<span class="dot" aria-hidden="true"></span> Connection lost — reconnecting…`;
  }
}

function updateDashboard(data) {
  if (data.occupant_count !== undefined) {
    const el = document.getElementById("stat-occupants");
    if (el) el.textContent = data.occupant_count;
  }
  if (data.occupancy_status !== undefined) {
    const el = document.getElementById("stat-status");
    if (el) {
      el.textContent = data.occupancy_status;
      const occupied = String(data.occupancy_status).toLowerCase().includes("occupied");
      el.classList.toggle("is-occupied", occupied);
      el.classList.toggle("is-empty", !occupied);
    }
  }
  if (data.empty_duration_sec !== undefined) {
    const el = document.getElementById("stat-empty-dur");
    if (el) el.textContent = `${data.empty_duration_sec.toFixed(1)}s`;
  }
  if (data.seconds_until_empty !== undefined) {
    const el = document.getElementById("stat-countdown");
    if (el) el.textContent = `${data.seconds_until_empty.toFixed(1)}s`;
  }

  if (data.device_states && deviceListComponent) {
    currentDeviceStates = data.device_states;
    const zeroNotice = document.getElementById("zero-device-notice");
    if (Object.keys(data.device_states).length === 0) {
      if (zeroNotice) zeroNotice.classList.remove("hidden");
    } else {
      if (zeroNotice) zeroNotice.classList.add("hidden");
    }
    deviceListComponent.update(data.device_states, data.device_telemetry, data.device_countdowns);
  }

  updatePresenceDial(data);

  if (data.energy_metrics) {
    updateEnergyMetrics(data.energy_metrics);
  }

  if (data.forecast) {
    updateForecast(data.forecast);
  }

  if (data.event_logs) {
    updateEventLogs(data.event_logs);
  }

  if (data.video_playback && window.syncVideoPlaybackUI) {
    window.syncVideoPlaybackUI(data.video_playback);
  }
}

function updateEventLogs(logs) {
  const container = document.getElementById("event-log-rows");
  const badge = document.getElementById("audit-log-badge");

  if (badge) {
    badge.textContent = logs ? logs.length : 0;
  }

  if (!container) return;

  if (!logs || logs.length === 0) {
    container.innerHTML = `
      <tr>
        <td colspan="4" class="py-6 text-center text-zinc-600">
          No events logged yet.
        </td>
      </tr>
    `;
    return;
  }

  let html = "";
  for (const log of logs) {
    const timeStr = log.timestamp ? new Date(log.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : "—";
    const deviceName = log.device_id ? log.device_id.toUpperCase() : (log.action === "CONFIG_UPDATE" ? "SYSTEM" : "N/A");
    const action = log.action || "UPDATE";
    const reason = log.reason || log.details || "System Event";
    const status = log.status || "CONFIRMED";

    let actionBadgeClass = "event-action-chip";
    if (action === "ON" || action === "TURN_ON") {
      actionBadgeClass = "event-action-chip is-on";
    } else if (action === "DIM") {
      actionBadgeClass = "event-action-chip is-dim";
    } else if (action === "OFF" || action === "TURN_OFF") {
      actionBadgeClass = "event-action-chip is-off";
    } else if (action === "CONFIG_UPDATE") {
      actionBadgeClass = "event-action-chip is-config";
    }

    let statusDot = "";
    if (status === "PENDING") {
      statusDot = `<span class="inline-block w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse mr-1" aria-hidden="true"></span>`;
    } else if (status === "CONFIRMED") {
      statusDot = `<span class="inline-block w-1.5 h-1.5 rounded-full bg-emerald-400 mr-1" aria-hidden="true"></span>`;
    }

    html += `
      <tr class="transition-colors">
        <td class="py-2.5 font-mono text-[11px] text-zinc-400">${timeStr}</td>
        <td class="py-2.5 font-semibold text-zinc-200">${deviceName}</td>
        <td class="py-2.5">
          <span class="${actionBadgeClass}">
            ${statusDot}${action}
          </span>
        </td>
        <td class="py-2.5 text-zinc-400 text-[11px] truncate max-w-[150px]" title="${reason}">${reason}</td>
      </tr>
    `;
  }

  container.innerHTML = html;
}

let lastAnalyticsFetch = 0;

function updateEnergyMetrics(m) {
  const curPwr = document.getElementById("stat-power-draw");
  const basePwr = document.getElementById("stat-baseline-power");
  const savedKwh = document.getElementById("stat-saved-kwh");
  const savedCo2 = document.getElementById("stat-saved-co2");
  const savedCost = document.getElementById("stat-saved-cost");
  const effPct = document.getElementById("stat-efficiency");

  if (curPwr && m.current_power_watts !== undefined) curPwr.textContent = `${m.current_power_watts.toFixed(1)} W`;
  if (basePwr) {
    const rated = m.rated_baseline_watts !== undefined ? m.rated_baseline_watts : (m.baseline_power_watts || 0);
    const scheduleStatus = m.schedule_active === false ? " (Off-Schedule)" : "";
    basePwr.textContent = `${rated.toFixed(0)} W${scheduleStatus}`;
  }
function formatMMK(amount) {
  const num = Number(amount) || 0;
  if (Math.abs(num) < 100 && num !== 0) {
    return `${num.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} MMK`;
  }
  return `${Math.round(num).toLocaleString("en-US")} MMK`;
}

  if (savedKwh && m.saved_kwh !== undefined) savedKwh.textContent = `${m.saved_kwh.toFixed(4)} kWh`;
  if (savedCo2 && m.saved_co2_kg !== undefined) savedCo2.textContent = `${m.saved_co2_kg.toFixed(2)} kg`;
  if (savedCost && (m.saved_cost_mmk !== undefined || m.saved_cost_usd !== undefined)) {
    savedCost.textContent = formatMMK(m.saved_cost_mmk ?? m.saved_cost_usd ?? 0);
  }
  if (effPct && m.energy_efficiency_pct !== undefined) effPct.textContent = `${m.energy_efficiency_pct.toFixed(1)}%`;

  const tariffEl = document.getElementById("stat-tariff-rate");
  if (tariffEl && m.tariff_rate_kwh !== undefined) {
    const tierText = m.tariff_tier && m.tariff_tier !== "FLAT" ? ` (${m.tariff_tier})` : "";
    tariffEl.textContent = `${Math.round(m.tariff_rate_kwh).toLocaleString("en-US")} MMK / kWh${tierText}`;
  }

  // Update schedule mask status indicator in insights panel
  const scheduleMaskEl = document.getElementById("insight-schedule-mask");
  if (scheduleMaskEl && m.schedule_active !== undefined) {
    if (m.schedule_active) {
      scheduleMaskEl.textContent = "Business Schedule Active";
      scheduleMaskEl.className = "text-sky-300 font-semibold";
    } else {
      scheduleMaskEl.textContent = "Off-Schedule (No Baseline)";
      scheduleMaskEl.className = "text-zinc-500 font-semibold";
    }
  }

  updateEnergyDial(m);

  // Periodically refresh 24-hour analytics chart every 5 seconds
  const now = Date.now();
  if (now - lastAnalyticsFetch > 5000) {
    lastAnalyticsFetch = now;
    fetchAnalyticsData();
  }
}

async function fetchAnalyticsData() {
  try {
    const [hourlyRes, dailyRes] = await Promise.all([
      fetch("/api/analytics/hourly/today"),
      fetch("/api/analytics/daily/today")
    ]);

    if (!hourlyRes.ok || !dailyRes.ok) return;

    const hourlyData = await hourlyRes.json();
    const dailyData = await dailyRes.json();

    if (hourlyData && hourlyData.hourly_summary && powerChart) {
      const hourly = hourlyData.hourly_summary;
      const actuals = hourly.map(h => h.kwh_actual);
      const baselines = hourly.map(h => h.kwh_baseline);

      const actualColors = hourly.map(h => h.schedule_active ? 'rgba(6, 51, 31, 0.9)' : 'rgba(186, 187, 199, 0.45)');
      const baselineColors = hourly.map(h => h.schedule_active ? 'rgba(198, 150, 108, 0.6)' : 'rgba(186, 187, 199, 0.3)');

      powerChart.data.datasets[0].data = actuals;
      powerChart.data.datasets[0].backgroundColor = actualColors;
      powerChart.data.datasets[1].data = baselines;
      powerChart.data.datasets[1].backgroundColor = baselineColors;

      const maxVal = Math.max(...actuals, ...baselines, 0);
      powerChart.options.scales.y.suggestedMax = maxVal > 0 ? maxVal * 1.15 : 0.005;

      powerChart.update();
    }

    if (dailyData) {
      const peakDemandEl = document.getElementById("insight-peak-demand");
      if (peakDemandEl) {
        const peakHourFormatted = dailyData.peak_hour !== undefined ? (dailyData.peak_hour === 0 ? '12 AM' : dailyData.peak_hour < 12 ? `${dailyData.peak_hour} AM` : dailyData.peak_hour === 12 ? '12 PM' : `${dailyData.peak_hour - 12} PM`) : '--';
        peakDemandEl.textContent = `${(dailyData.peak_power_watts || 0).toFixed(1)} W at ${peakHourFormatted}`;
      }

      const peakSavingsEl = document.getElementById("insight-peak-savings");
      if (peakSavingsEl) {
        const totSaved = dailyData.total_kwh_saved || 0;
        let savedLabel;
        if (totSaved <= 0) {
          savedLabel = `0.00 kWh (Logging intervals)`;
        } else if (totSaved < 0.01) {
          savedLabel = `${(totSaved * 1000).toFixed(1)} Wh Saved Today`;
        } else if (totSaved < 1) {
          savedLabel = `${totSaved.toFixed(4)} kWh Saved Today`;
        } else {
          savedLabel = `${totSaved.toFixed(2)} kWh Saved Today`;
        }
        peakSavingsEl.textContent = savedLabel;
      }

      const deviceListEl = document.getElementById("device-usage-list");
      if (deviceListEl) {
        const usageHours = dailyData.device_usage_hours || {};
        const devKeys = Object.keys(usageHours);
        if (devKeys.length === 0) {
          deviceListEl.innerHTML = `<span class="text-zinc-500 italic">No device usage recorded yet today.</span>`;
        } else {
          deviceListEl.innerHTML = devKeys.map(dev => {
            const hrs = usageHours[dev];
            const pct = Math.min(100, Math.round((hrs / 24.0) * 100));
            let hrsLabel;
            if (hrs < 0.1) {
              const mins = (hrs * 60);
              hrsLabel = mins < 1 ? `${(mins * 60).toFixed(0)}s` : `${mins.toFixed(1)} min`;
            } else if (hrs < 1) {
              hrsLabel = `${hrs.toFixed(2)} hrs`;
            } else {
              hrsLabel = `${hrs.toFixed(1)} hrs`;
            }
            return `
              <div class="flex justify-between items-center">
                <span class="font-bold text-zinc-200 capitalize">${dev}</span>
                <span class="text-emerald-400 font-mono">${hrsLabel} (${pct < 1 && hrs > 0 ? '<1' : pct}% of day)</span>
              </div>
            `;
          }).join("");
        }
      }
    }
  } catch (err) {
    console.error("Error fetching 24-hour analytics:", err);
  }
}

function downloadCSVReport() {
  window.location.href = "/api/analytics/export/csv";
}

async function toggleWeeklyModal(show = true) {
  const modal = document.getElementById("weekly-trend-modal");
  if (!modal) return;

  if (!show) {
    modal.classList.add("hidden");
    return;
  }

  modal.classList.remove("hidden");

  try {
    const res = await fetch("/api/analytics/weekly");
    if (!res.ok) return;
    const data = await res.json();
    const trend = data.weekly_trend || [];

    // Calculate aggregate totals and averages across the 7-day window
    const totSaved = trend.reduce((sum, d) => sum + (d.total_kwh_saved || 0), 0);
    const totCost = trend.reduce((sum, d) => sum + (d.total_cost_saved_mmk ?? d.total_cost_saved_usd ?? 0), 0);
    const avgEff = trend.length ? (trend.reduce((sum, d) => sum + (d.savings_percentage || 0), 0) / trend.length) : 0;

    const savedKwhEl = document.getElementById("weekly-modal-saved-kwh");
    const savedCostEl = document.getElementById("weekly-modal-saved-cost");
    const effEl = document.getElementById("weekly-modal-efficiency");

    if (savedKwhEl) savedKwhEl.textContent = `${totSaved.toFixed(2)} kWh`;
    if (savedCostEl) savedCostEl.textContent = formatMMK(totCost);
    if (effEl) effEl.textContent = `${avgEff.toFixed(1)}%`;

    renderWeeklyTrendChart(trend);
  } catch (err) {
    console.error("Error fetching weekly trend:", err);
  }
}

function renderWeeklyTrendChart(trend) {
  const ctx = document.getElementById('weeklyTrendChart');
  if (!ctx) return;

  const labels = trend.map(d => {
    const parts = (d.date || "").split("-");
    if (parts.length === 3) {
      const dt = new Date(parseInt(parts[0], 10), parseInt(parts[1], 10) - 1, parseInt(parts[2], 10));
      return dt.toLocaleDateString(undefined, { weekday: 'short', month: 'numeric', day: 'numeric' });
    }
    return d.date || "";
  });

  const actuals = trend.map(d => Number((d.total_kwh_actual || 0).toFixed(4)));
  const baselines = trend.map(d => Number((d.total_kwh_baseline || 0).toFixed(4)));
  const saved = trend.map(d => Number((d.total_kwh_saved || 0).toFixed(4)));

  const maxVal = Math.max(...actuals, ...baselines, ...saved, 0.005);

  if (weeklyTrendChart) {
    weeklyTrendChart.data.labels = labels;
    weeklyTrendChart.data.datasets[0].data = actuals;
    weeklyTrendChart.data.datasets[1].data = baselines;
    weeklyTrendChart.data.datasets[2].data = saved;
    weeklyTrendChart.options.scales.y.suggestedMax = maxVal > 0 ? maxVal * 1.15 : 0.01;
    weeklyTrendChart.update();
    return;
  }

  weeklyTrendChart = new Chart(ctx.getContext('2d'), {
    type: 'line',
    data: {
      labels: labels,
      datasets: [
        {
          label: 'Actual kWh',
          data: actuals,
          borderColor: '#06331f',
          backgroundColor: 'rgba(6, 51, 31, 0.1)',
          fill: true,
          tension: 0.35,
          borderWidth: 2.5,
          pointBackgroundColor: '#06331f',
          pointBorderColor: '#f0f0f3',
          pointBorderWidth: 1.5,
          pointRadius: 4,
          pointHoverRadius: 6,
        },
        {
          label: 'Baseline kWh',
          data: baselines,
          borderColor: '#857964',
          backgroundColor: 'rgba(133, 121, 100, 0.06)',
          fill: true,
          tension: 0.35,
          borderWidth: 2,
          borderDash: [5, 5],
          pointBackgroundColor: '#857964',
          pointBorderColor: '#f0f0f3',
          pointBorderWidth: 1.5,
          pointRadius: 4,
          pointHoverRadius: 6,
        },
        {
          label: 'Net Saved kWh',
          data: saved,
          borderColor: '#c6966c',
          backgroundColor: 'rgba(198, 150, 108, 0.08)',
          fill: false,
          tension: 0.35,
          borderWidth: 2,
          pointBackgroundColor: '#c6966c',
          pointBorderColor: '#f0f0f3',
          pointBorderWidth: 1.5,
          pointRadius: 4,
          pointHoverRadius: 6,
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: {
        mode: 'index',
        intersect: false,
      },
      animation: { duration: 500 },
      scales: {
        x: {
          grid: { color: 'rgba(186, 187, 199, 0.18)' },
          ticks: { color: '#5c625e', font: { size: 11, weight: '600' } }
        },
        y: {
          beginAtZero: true,
          suggestedMax: maxVal > 0 ? maxVal * 1.15 : 0.01,
          grid: { color: 'rgba(186, 187, 199, 0.24)' },
          ticks: {
            color: '#5c625e',
            font: { size: 10, weight: '600' },
            callback: function(val) {
              if (val < 0.01 && val > 0) return val.toFixed(4);
              return val.toFixed(3);
            }
          },
          title: { display: true, text: 'Energy (kWh)', color: '#5c625e', font: { size: 11, weight: '700' } }
        }
      },
      plugins: {
        legend: {
          position: 'top',
          labels: {
            color: '#1e2320',
            font: { size: 11, weight: '700' },
            usePointStyle: true,
            pointStyle: 'circle',
            padding: 16,
            generateLabels: function (chart) {
              const palette = ['#06331f', '#c6966c', '#857964'];
              return chart.data.datasets.map((ds, i) => ({
                text: ds.label,
                fillStyle: palette[i % palette.length],
                strokeStyle: palette[i % palette.length],
                lineWidth: 0,
                pointStyle: 'circle',
                hidden: !chart.isDatasetVisible(i),
                datasetIndex: i,
              }));
            }
          }
        },
        tooltip: {
          backgroundColor: 'rgba(250, 250, 252, 0.98)',
          titleColor: '#1e2320',
          bodyColor: '#5c625e',
          borderColor: '#dddde4',
          borderWidth: 1,
          padding: 10,
          boxPadding: 4,
          usePointStyle: true,
        }
      }
    }
  });
}

function updateForecast(forecast) {
  if (!forecast) return;

  const probEl = document.getElementById("forecast-prob");
  const statusEl = document.getElementById("forecast-status");
  const reasonEl = document.getElementById("forecast-reason");

  const pct = Math.round((forecast.predicted_occupancy_probability || 0) * 100);

  if (probEl) {
    probEl.textContent = `${pct}%`;
  }

  if (statusEl) {
    const rec = forecast.prewarm_hvac_recommended || forecast.prewarm_lighting_recommended;
    statusEl.textContent = rec ? "Pre-warm Recommended" : "Normal Standby";
    statusEl.className = rec
      ? "text-xs font-semibold text-emerald-400"
      : "text-xs font-semibold text-amber-300";
  }

  if (reasonEl && forecast.reason) {
    reasonEl.textContent = forecast.reason;
  }

  lastForecastPct = pct;
  const dialForecast = document.getElementById("energy-dial-forecast");
  if (dialForecast) dialForecast.textContent = `${pct}%`;
  setDialProgress(
    document.getElementById("energy-dial-forecast-arc"),
    DIAL_INNER_CIRCUMFERENCE,
    pct / 100
  );
}

/* --------------------------------------------------------------------------
   Signature dials — presence (zones) and energy (efficiency + forecast)
   -------------------------------------------------------------------------- */

const DIAL_CIRCUMFERENCE = 314.16;
const DIAL_INNER_CIRCUMFERENCE = 226.19;

function setDialProgress(el, circumference, fraction) {
  if (!el) return;
  const safe = Number.isFinite(fraction) ? Math.max(0, Math.min(1, fraction)) : 0;
  el.style.strokeDashoffset = (circumference * (1 - safe)).toFixed(2);
}

function isDeviceOn(deviceId) {
  const key = Object.keys(currentDeviceStates).find(
    (candidate) => candidate.toLowerCase() === String(deviceId).toLowerCase()
  );
  const state = String(currentDeviceStates[key] || "").toUpperCase();
  return state === "ON" || state === "DIM";
}

function countActiveZones() {
  const zones = zoneContext.zones || [];
  let active = 0;
  for (const zone of zones) {
    const assigned = Array.isArray(zone.assigned_devices) ? zone.assigned_devices : [];
    if (assigned.some(isDeviceOn)) active += 1;
  }
  return active;
}

function updatePresenceDial(data) {
  const occupants = Number(data.occupant_count || 0);
  const occupied = String(data.occupancy_status || "").toLowerCase().includes("occupied");
  const active = countActiveZones();
  const total = zoneContext.total || 0;

  const valueEl = document.getElementById("presence-dial-value");
  if (valueEl) valueEl.textContent = String(occupants);

  const zoneEl = document.getElementById("presence-dial-zones");
  if (zoneEl) zoneEl.textContent = total > 0 ? `${active} / ${total}` : "No zones mapped";

  const emptyEl = document.getElementById("presence-dial-empty");
  if (emptyEl && data.empty_duration_sec !== undefined) {
    emptyEl.textContent = `${Number(data.empty_duration_sec).toFixed(1)}s`;
  }

  const countdownEl = document.getElementById("presence-dial-countdown");
  if (countdownEl && data.seconds_until_empty !== undefined) {
    countdownEl.textContent = `${Number(data.seconds_until_empty).toFixed(1)}s`;
  }

  const stateEl = document.getElementById("presence-state");
  if (stateEl) {
    stateEl.className = `state-tag ${occupied ? "is-occupied" : "is-empty"}`;
    stateEl.innerHTML = `<span class="dot" aria-hidden="true"></span> ${occupied ? "Occupied" : "Empty"}`;
  }

  const fraction = total > 0 ? active / total : 0;
  setDialProgress(document.getElementById("presence-dial-arc"), DIAL_CIRCUMFERENCE, fraction);
}

function updateEnergyDial(metrics) {
  const efficiency = Number(metrics.energy_efficiency_pct || 0);

  const valueEl = document.getElementById("energy-dial-value");
  if (valueEl) valueEl.textContent = `${efficiency.toFixed(1)}%`;
  setDialProgress(document.getElementById("energy-dial-arc"), DIAL_CIRCUMFERENCE, efficiency / 100);

  const netEl = document.getElementById("energy-dial-net");
  if (netEl && metrics.saved_kwh !== undefined) {
    netEl.textContent = `${Number(metrics.saved_kwh).toFixed(4)} kWh`;
  }

  const baseEl = document.getElementById("energy-dial-baseline");
  if (baseEl) {
    const rated =
      metrics.rated_baseline_watts !== undefined
        ? metrics.rated_baseline_watts
        : metrics.baseline_power_watts || 0;
    baseEl.textContent = `${Number(rated).toFixed(0)} W`;
  }

  const forecastEl = document.getElementById("energy-dial-forecast");
  if (forecastEl) forecastEl.textContent = `${lastForecastPct}%`;
  setDialProgress(
    document.getElementById("energy-dial-forecast-arc"),
    DIAL_INNER_CIRCUMFERENCE,
    lastForecastPct / 100
  );

  const stateEl = document.getElementById("energy-dial-state");
  if (stateEl && metrics.schedule_active !== undefined) {
    stateEl.innerHTML = `<span class="dot" aria-hidden="true"></span> ${
      metrics.schedule_active ? "Schedule active" : "Off-schedule"
    }`;
  }
}

function toggleDevice(deviceId) {
  const currentState = currentDeviceStates[deviceId] || "OFF";
  const targetState = (currentState === "ON" || currentState === "DIM") ? "OFF" : "ON";
  if (wsClient) {
    wsClient.send({
      type: "TOGGLE_DEVICE",
      device_id: deviceId,
      state: targetState
    });
  }
}

function initChart() {
  const ctx = document.getElementById('powerChart');
  if (!ctx) return;
  const labels = [
    '12AM', '1AM', '2AM', '3AM', '4AM', '5AM', '6AM', '7AM',
    '8AM', '9AM', '10AM', '11AM', '12PM', '1PM', '2PM', '3PM',
    '4PM', '5PM', '6PM', '7PM', '8PM', '9PM', '10PM', '11PM'
  ];

  powerChart = new Chart(ctx.getContext('2d'), {
    type: 'bar',
    data: {
      labels: labels,
      datasets: [
        {
          label: 'Actual kWh',
          data: Array(24).fill(0),
          backgroundColor: 'rgba(6, 51, 31, 0.9)',
          borderRadius: 6,
          borderWidth: 0,
        },
        {
          label: 'Baseline kWh',
          data: Array(24).fill(0),
          backgroundColor: 'rgba(198, 150, 108, 0.6)',
          borderRadius: 6,
          borderWidth: 0,
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: 500 },
      scales: {
        x: {
          grid: { display: false },
          ticks: { color: '#5c625e', font: { size: 10, weight: '600' } }
        },
        y: {
          beginAtZero: true,
          suggestedMax: 0.005,
          grid: { color: 'rgba(186, 187, 199, 0.24)' },
          ticks: {
            color: '#5c625e',
            font: { size: 10, weight: '600' },
            callback: function(val) {
              if (val < 0.01 && val > 0) return val.toFixed(4);
              return val.toFixed(3);
            }
          },
          title: { display: true, text: 'Energy (kWh)', color: '#5c625e', font: { size: 10, weight: '700' } }
        }
      },
      plugins: {
        legend: {
          labels: {
            color: '#1e2320',
            font: { size: 11, weight: '700' },
            usePointStyle: true,
            pointStyle: 'circle',
            generateLabels: function (chart) {
              const palette = ['#06331f', '#c6966c'];
              return chart.data.datasets.map((ds, i) => ({
                text: ds.label,
                fillStyle: palette[i % palette.length],
                strokeStyle: palette[i % palette.length],
                lineWidth: 0,
                pointStyle: 'circle',
                hidden: !chart.isDatasetVisible(i),
                datasetIndex: i,
              }));
            }
          }
        }
      }
    }
  });

  fetchAnalyticsData();
}


function bindGlobalEvents() {
  window.toggleDevice = toggleDevice;
  window.downloadCSVReport = downloadCSVReport;
  window.toggleWeeklyModal = toggleWeeklyModal;

  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      toggleWeeklyModal(false);
    }
  });

  window.addEventListener("zone-config-updated", (e) => {
    loadZoneContext(e.detail);
  });
}

