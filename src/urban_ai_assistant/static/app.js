"use strict";

/**
 * Urban AI Quality Assistant frontend controller.
 * Uses safe DOM textContent rendering and WCAG 2.1 AA live regions.
 */
(() => {
  const state = {
  stations: [],
  currentStation: null,
  customReadings: null,
};

const POLLUTANT_KEYS = ["pm25", "pm10", "o3", "no2", "so2", "co"];

const stationSelect = document.getElementById("station-select");
const profileSelect = document.getElementById("profile-select");
const contrastToggle = document.getElementById("contrast-toggle");
const textScaleToggle = document.getElementById("text-scale-toggle");
const aqiBadge = document.getElementById("aqi-badge");
const aqiCategory = document.getElementById("aqi-category");
const aqiMeta = document.getElementById("aqi-meta");
const aqiSummary = document.getElementById("aqi-summary");
const forecastBox = document.getElementById("forecast-box");
const breakdownBody = document.getElementById("breakdown-body");
const comparisonBody = document.getElementById("comparison-body");
const askForm = document.getElementById("ask-form");
const questionInput = document.getElementById("question-input");
const assistantResponse = document.getElementById("assistant-response");
const simulatorForm = document.getElementById("simulator-form");
const resetSimBtn = document.getElementById("reset-sim-btn");

/**
 * Assign plain text to an element without HTML injection risk.
 * @param {HTMLElement} element
 * @param {string} text
 */
function setSafeText(element, text) {
  element.textContent = text;
}

/**
 * Create a table cell with safe text content.
 * @param {string} text
 * @returns {HTMLTableCellElement}
 */
function createCell(text) {
  const td = document.createElement("td");
  setSafeText(td, text);
  return td;
}

/**
 * Send a JSON POST request and return parsed response data.
 * @param {string} url
 * @param {object} payload
 * @returns {Promise<{ok: boolean, data: any}>}
 */
async function postJson(url, payload) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  return { ok: res.ok, data };
}

/**
 * Render current AQI overview, forecast, and pollutant breakdown table.
 * @param {object} analysis
 * @param {object|null} forecast
 * @param {string} zoneLabel
 */
function renderAnalysis(analysis, forecast, zoneLabel) {
  setSafeText(aqiBadge, String(analysis.overall_aqi));
  aqiBadge.style.backgroundColor = analysis.color_hex;
  aqiBadge.style.color = analysis.text_color_hex;

  setSafeText(aqiCategory, `${analysis.category} (AQI ${analysis.overall_aqi})`);
  setSafeText(aqiMeta, `${zoneLabel} • Dominant: ${analysis.dominant_label}`);
  setSafeText(aqiSummary, analysis.health_summary);

  if (forecast) {
    const preds = forecast.predictions_pm25.join(" → ");
    setSafeText(
      forecastBox,
      `Trend: ${forecast.direction} (${forecast.slope_per_hour} µg/m³/hr) | Next 3h PM2.5: ${preds} µg/m³ | Projected AQI: ${forecast.horizon_aqi} (${forecast.horizon_category})`
    );
  } else {
    setSafeText(forecastBox, "Custom simulation active — showing instant EPA AQI calculation.");
  }

  breakdownBody.replaceChildren();
  for (const row of analysis.breakdown) {
    const tr = document.createElement("tr");
    tr.append(
      createCell(row.label),
      createCell(`${row.concentration} ${row.unit}`),
      createCell(String(row.sub_aqi)),
      createCell(row.category)
    );
    breakdownBody.appendChild(tr);
  }
}

/**
 * Render city-wide zone comparison table sorted from cleanest to highest AQI.
 * @param {Array<object>} stations
 */
function renderComparison(stations) {
  const ranked = [...stations].sort(
    (a, b) => a.analysis.overall_aqi - b.analysis.overall_aqi
  );
  comparisonBody.replaceChildren();
  ranked.forEach((station, index) => {
    const tr = document.createElement("tr");
    tr.append(
      createCell(`#${index + 1}`),
      createCell(station.name),
      createCell(`${station.analysis.overall_aqi} (${station.analysis.category})`),
      createCell(station.forecast.direction),
      createCell(`${station.green_cover_pct}%`)
    );
    comparisonBody.appendChild(tr);
  });
}

function syncSimulatorInputs(readings) {
  for (const key of POLLUTANT_KEYS) {
    const input = document.getElementById(`sim-${key}`);
    if (input && readings[key] !== undefined) {
      input.value = String(readings[key]);
    }
  }
}

function selectStation(stationId) {
  const station = state.stations.find((s) => s.id === stationId);
  if (!station) return;
  state.currentStation = station;
  state.customReadings = null;
  syncSimulatorInputs(station.readings);
  renderAnalysis(station.analysis, station.forecast, station.zone);
}

function renderAssistantReply(data) {
  assistantResponse.replaceChildren();

  const heading = document.createElement("h4");
  setSafeText(heading, data.headline);

  const body = document.createElement("p");
  setSafeText(body, data.answer);

  const meta = document.createElement("p");
  meta.className = "muted";
  setSafeText(
    meta,
    `Confidence: ${Math.round(data.confidence * 100)}% • Station: ${data.station_name}`
  );

  const list = document.createElement("ul");
  for (const rec of data.recommendations) {
    const li = document.createElement("li");
    setSafeText(li, rec);
    list.appendChild(li);
  }

  assistantResponse.append(heading, body, meta, list);
}

function renderError(container, message) {
  container.replaceChildren();
  const p = document.createElement("p");
  setSafeText(p, `Error: ${message}`);
  container.appendChild(p);
}

async function askAssistant(question) {
  if (!state.currentStation) return;
  setSafeText(assistantResponse, "Analyzing urban air quality...");
  try {
    const { ok, data } = await postJson("/api/ask", {
      question,
      station_id: state.currentStation.id,
      profile: profileSelect.value,
      readings: state.customReadings,
    });
    if (!ok) {
      renderError(assistantResponse, data.error || "Unable to process request.");
      return;
    }
    renderAssistantReply(data);
  } catch {
    renderError(assistantResponse, "Network error while contacting the Urban AI Assistant.");
  }
}

async function loadStations() {
  try {
    const res = await fetch("/api/stations");
    const data = await res.json();
    state.stations = data.stations || [];
    stationSelect.replaceChildren();
    for (const station of state.stations) {
      const option = document.createElement("option");
      option.value = station.id;
      setSafeText(option, `${station.name} (AQI ${station.analysis.overall_aqi})`);
      stationSelect.appendChild(option);
    }
    if (state.stations.length > 0) {
      selectStation(state.stations[0].id);
      renderComparison(state.stations);
    }
  } catch {
    setSafeText(aqiCategory, "Unable to load station data.");
  }
}

stationSelect.addEventListener("change", (event) => {
  selectStation(event.target.value);
});

contrastToggle.addEventListener("click", () => {
  const enabled = document.body.classList.toggle("high-contrast");
  contrastToggle.setAttribute("aria-pressed", String(enabled));
  setSafeText(contrastToggle, enabled ? "High Contrast: On" : "High Contrast: Off");
});

textScaleToggle.addEventListener("click", () => {
  const enabled = document.body.classList.toggle("large-text");
  textScaleToggle.setAttribute("aria-pressed", String(enabled));
  setSafeText(textScaleToggle, enabled ? "Large Text: On" : "Large Text: Off");
});

askForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const q = questionInput.value.trim();
  if (q) {
    askAssistant(q);
  }
});

document.querySelectorAll(".btn-chip").forEach((btn) => {
  btn.addEventListener("click", () => {
    const q = btn.getAttribute("data-question");
    if (q) {
      questionInput.value = q;
      askAssistant(q);
    }
  });
});

simulatorForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const readings = {};
  for (const key of POLLUTANT_KEYS) {
    readings[key] = Number(document.getElementById(`sim-${key}`).value);
  }

  try {
    const { ok, data } = await postJson("/api/analyze", {
      readings,
      profile: profileSelect.value,
    });
    if (!ok) {
      renderError(assistantResponse, data.error || "Invalid simulation values.");
      return;
    }
    state.customReadings = readings;
    renderAnalysis(data.analysis, null, "Custom Simulation");
  } catch {
    renderError(assistantResponse, "Network error while running simulation.");
  }
});

resetSimBtn.addEventListener("click", () => {
  if (state.currentStation) {
    selectStation(state.currentStation.id);
  }
});

  loadStations();
})();
