"use strict";

const state = {
  stations: [],
  currentStation: null,
  customReadings: null,
};

const stationSelect = document.getElementById("station-select");
const profileSelect = document.getElementById("profile-select");
const contrastToggle = document.getElementById("contrast-toggle");
const aqiBadge = document.getElementById("aqi-badge");
const aqiCategory = document.getElementById("aqi-category");
const aqiMeta = document.getElementById("aqi-meta");
const aqiSummary = document.getElementById("aqi-summary");
const forecastBox = document.getElementById("forecast-box");
const breakdownBody = document.getElementById("breakdown-body");
const askForm = document.getElementById("ask-form");
const questionInput = document.getElementById("question-input");
const assistantResponse = document.getElementById("assistant-response");
const simulatorForm = document.getElementById("simulator-form");
const resetSimBtn = document.getElementById("reset-sim-btn");

function setSafeText(element, text) {
  element.textContent = text;
}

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

    const tdName = document.createElement("td");
    setSafeText(tdName, row.label);

    const tdVal = document.createElement("td");
    setSafeText(tdVal, `${row.concentration} ${row.unit}`);

    const tdSub = document.createElement("td");
    setSafeText(tdSub, String(row.sub_aqi));

    const tdCat = document.createElement("td");
    setSafeText(tdCat, row.category);

    tr.append(tdName, tdVal, tdSub, tdCat);
    breakdownBody.appendChild(tr);
  }
}

function syncSimulatorInputs(readings) {
  for (const key of ["pm25", "pm10", "o3", "no2", "so2", "co"]) {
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
  setSafeText(meta, `Confidence: ${Math.round(data.confidence * 100)}% • Station: ${data.station_name}`);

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
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        station_id: state.currentStation.id,
        profile: profileSelect.value,
        readings: state.customReadings,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      renderError(assistantResponse, data.error || "Unable to process request.");
      return;
    }
    renderAssistantReply(data);
  } catch (err) {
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
    }
  } catch (err) {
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
  for (const key of ["pm25", "pm10", "o3", "no2", "so2", "co"]) {
    readings[key] = Number(document.getElementById(`sim-${key}`).value);
  }

  try {
    const res = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ readings, profile: profileSelect.value }),
    });
    const data = await res.json();
    if (!res.ok) {
      renderError(assistantResponse, data.error || "Invalid simulation values.");
      return;
    }
    state.customReadings = readings;
    renderAnalysis(data.analysis, null, "Custom Simulation");
  } catch (err) {
    renderError(assistantResponse, "Network error while running simulation.");
  }
});

resetSimBtn.addEventListener("click", () => {
  if (state.currentStation) {
    selectStation(state.currentStation.id);
  }
});

loadStations();
