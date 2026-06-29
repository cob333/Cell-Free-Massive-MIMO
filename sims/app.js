const AREA_SIZE = 500;
const PMAX_MW = 100;
const PMIN_MW = 5;
const NOISE_W = 10 ** ((-94 - 30) / 10);
const PC_W = 0.1;
const PATHLOSS_EXP = 3.7;
const REFERENCE_DISTANCE = 10;
const PATHLOSS_CONSTANT = 1e-3;
const W_MIN = 0.6;
const W_MAX = 2.5;

const state = {
  running: false,
  timer: null,
  iteration: 0,
  seed: 20260504,
  aps: [],
  users: [],
  gains: [],
  weights: [],
  power: [],
  unweightedPower: [],
  centralizedPower: [],
  centralizedCursor: 0,
  randomPower: [],
  utilityTraces: {},
  baselineUtilities: [],
  metrics: null,
};

const STRATEGY_STYLES = {
  "Full Power": { color: "#d33f36", dash: [7, 3], label: "Full" },
  "Equal Power": { color: "#2563c9", dash: [4, 3], label: "Equal" },
  "Random Power": { color: "#172033", dash: [1, 3], label: "Random" },
  "Fractional Power": { color: "#d98b18", dash: [6, 2], label: "FPC" },
  "Centralized Search": { color: "#0096a5", dash: [7, 2, 1, 2], label: "Centralized" },
  "Unweighted Game": { color: "#8f3fc1", dash: [4, 2], label: "Unweighted" },
  "Game-Based": { color: "#14975b", dash: [], label: "Game-Based" },
};

const controls = {
  apCount: document.getElementById("apCount"),
  userCount: document.getElementById("userCount"),
  lambdaCost: document.getElementById("lambdaCost"),
  relaxation: document.getElementById("relaxation"),
  speed: document.getElementById("speed"),
  toggleRun: document.getElementById("toggleRun"),
  stepOnce: document.getElementById("stepOnce"),
  reset: document.getElementById("reset"),
};

const outputs = {
  apCount: document.getElementById("apCountValue"),
  userCount: document.getElementById("userCountValue"),
  lambdaCost: document.getElementById("lambdaValue"),
  relaxation: document.getElementById("relaxationValue"),
  speed: document.getElementById("speedValue"),
  iteration: document.getElementById("iterationMetric"),
  avgSe: document.getElementById("avgSeMetric"),
  ee: document.getElementById("eeMetric"),
  fairness: document.getElementById("fairnessMetric"),
  statusDot: document.getElementById("statusDot"),
  statusText: document.getElementById("statusText"),
};

const canvases = {
  network: document.getElementById("networkCanvas"),
  utility: document.getElementById("utilityChart"),
  power: document.getElementById("powerChart"),
};

function createRng(seed) {
  let value = seed >>> 0;
  return () => {
    value = (1664525 * value + 1013904223) >>> 0;
    return value / 4294967296;
  };
}

function gaussian(rng) {
  const u1 = Math.max(rng(), 1e-12);
  const u2 = rng();
  return Math.sqrt(-2 * Math.log(u1)) * Math.cos(2 * Math.PI * u2);
}

function distance(a, b) {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

function makePositions(count, rng) {
  return Array.from({ length: count }, () => ({
    x: rng() * AREA_SIZE,
    y: rng() * AREA_SIZE,
  }));
}

function makeGainMatrix(apCount, userCount, rng) {
  const aps = makePositions(apCount, rng);
  const users = makePositions(userCount, rng);
  const channels = Array.from({ length: apCount }, () => Array(userCount));

  for (let m = 0; m < apCount; m += 1) {
    for (let k = 0; k < userCount; k += 1) {
      const d = Math.max(distance(aps[m], users[k]), REFERENCE_DISTANCE);
      const shadow = 10 ** ((gaussian(rng) * 4) / 10);
      const beta = PATHLOSS_CONSTANT * (d / REFERENCE_DISTANCE) ** (-PATHLOSS_EXP) * shadow;
      const scale = Math.sqrt(beta / 2);
      channels[m][k] = {
        re: gaussian(rng) * scale,
        im: gaussian(rng) * scale,
      };
    }
  }

  const norms = Array.from({ length: userCount }, (_, k) => {
    let sum = 1e-30;
    for (let m = 0; m < apCount; m += 1) {
      const c = channels[m][k];
      sum += c.re * c.re + c.im * c.im;
    }
    return sum;
  });

  const gains = Array.from({ length: userCount }, () => Array(userCount).fill(0));
  for (let k = 0; k < userCount; k += 1) {
    gains[k][k] = norms[k];
    for (let j = 0; j < userCount; j += 1) {
      if (j === k) continue;
      let re = 0;
      let im = 0;
      for (let m = 0; m < apCount; m += 1) {
        const a = channels[m][k];
        const b = channels[m][j];
        re += a.re * b.re + a.im * b.im;
        im += a.re * b.im - a.im * b.re;
      }
      gains[k][j] = (re * re + im * im) / norms[k];
    }
  }

  return { aps, users, gains };
}

function fairnessWeights(gains) {
  const desired = gains.map((row, idx) => row[idx]);
  const avg = desired.reduce((a, b) => a + b, 0) / desired.length;
  return desired.map((gain) => Math.min(Math.max(Math.sqrt(avg / Math.max(gain, 1e-30)), W_MIN), W_MAX));
}

function ratesFromPower(gains, powerMw) {
  return powerMw.map((mw, k) => {
    const powerW = powerMw.map((p) => p / 1000);
    let interference = NOISE_W;
    for (let j = 0; j < powerMw.length; j += 1) {
      if (j !== k) interference += powerW[j] * gains[k][j];
    }
    const signal = powerW[k] * gains[k][k];
    return Math.log2(1 + signal / Math.max(interference, 1e-30));
  });
}

function evaluatePower(gains, powerMw) {
  const rates = ratesFromPower(gains, powerMw);
  const sumSe = rates.reduce((a, b) => a + b, 0);
  const totalPowerW = powerMw.reduce((a, b) => a + b, 0) / 1000;
  const fairnessDen = rates.length * rates.reduce((a, b) => a + b * b, 0);
  const fairness = fairnessDen > 0 ? (sumSe * sumSe) / fairnessDen : 0;
  return {
    rates,
    sumSe,
    avgSe: sumSe / rates.length,
    ee: sumSe / (totalPowerW + PC_W),
    fairness,
  };
}

function evaluate() {
  return evaluatePower(state.gains, state.power);
}

function utilitySumFor(powerMw, lambdaCost, weighted = true) {
  const rates = ratesFromPower(state.gains, powerMw);
  const weights = weighted ? state.weights : Array.from({ length: powerMw.length }, () => 1);
  return rates.reduce((sum, rate, k) => sum + weights[k] * rate - lambdaCost * powerMw[k], 0);
}

function utilitySum(lambdaCost) {
  return utilitySumFor(state.power, lambdaCost, true);
}

function bestResponseStep(power, lambdaCost, weighted, relaxation) {
  const weights = weighted ? state.weights : Array.from({ length: power.length }, () => 1);
  return power.map((oldPower, k) => {
    let interferenceW = NOISE_W;
    for (let j = 0; j < power.length; j += 1) {
      if (j !== k) interferenceW += (power[j] / 1000) * state.gains[k][j];
    }
    let br = weights[k] / (lambdaCost * Math.log(2)) - (1000 * interferenceW) / Math.max(state.gains[k][k], 1e-30);
    br = Math.min(Math.max(br, PMIN_MW), PMAX_MW);
    return (1 - relaxation) * oldPower + relaxation * br;
  });
}

function fractionalPower() {
  const desired = state.gains.map((row, idx) => row[idx]);
  const avg = desired.reduce((a, b) => a + b, 0) / desired.length;
  return desired.map((gain) => {
    const compensation = (avg / Math.max(gain, 1e-30)) ** 0.5;
    return Math.min(Math.max(0.5 * PMAX_MW * compensation, PMIN_MW), PMAX_MW);
  });
}

function centralizedSearchStep(power, lambdaCost, cursor) {
  const candidates = [PMIN_MW, 0.25 * PMAX_MW, 0.5 * PMAX_MW, 0.75 * PMAX_MW, PMAX_MW];
  const updated = [...power];
  const k = cursor % updated.length;
  let bestPower = updated[k];
  let bestValue = utilitySumFor(updated, lambdaCost, true);
  candidates.forEach((candidate) => {
    const trial = [...updated];
    trial[k] = candidate;
    const value = utilitySumFor(trial, lambdaCost, true);
    if (value > bestValue + 1e-9) {
      bestValue = value;
      bestPower = candidate;
    }
  });
  updated[k] = bestPower;
  return {
    power: updated,
    cursor: (cursor + 1) % updated.length,
  };
}

function computeBaselineUtilities(lambdaCost) {
  const n = state.users.length;
  const equal = Array.from({ length: n }, () => 0.5 * PMAX_MW);
  return [
    ["Full Power", Array.from({ length: n }, () => PMAX_MW)],
    ["Equal Power", equal],
    ["Random Power", state.randomPower],
    ["Fractional Power", fractionalPower()],
  ].map(([name, power]) => ({ name, value: utilitySumFor(power, lambdaCost, true) }));
}

function stepSimulation() {
  const lambdaCost = Number(controls.lambdaCost.value);
  const relaxation = Number(controls.relaxation.value);

  state.power = bestResponseStep(state.power, lambdaCost, true, relaxation);
  state.unweightedPower = bestResponseStep(state.unweightedPower, lambdaCost, false, relaxation);
  const centralized = centralizedSearchStep(state.centralizedPower, lambdaCost, state.centralizedCursor);
  state.centralizedPower = centralized.power;
  state.centralizedCursor = centralized.cursor;
  state.iteration += 1;
  state.metrics = evaluate();
  state.utilityTraces["Game-Based"].push(utilitySum(lambdaCost));
  state.utilityTraces["Unweighted Game"].push(utilitySumFor(state.unweightedPower, lambdaCost, true));
  state.utilityTraces["Centralized Search"].push(utilitySumFor(state.centralizedPower, lambdaCost, true));
  Object.keys(state.utilityTraces).forEach((name) => {
    if (state.utilityTraces[name].length > 80) state.utilityTraces[name].shift();
  });
  render();
}

function resetSimulation() {
  const rng = createRng(state.seed + Number(controls.apCount.value) * 31 + Number(controls.userCount.value) * 97);
  const model = makeGainMatrix(Number(controls.apCount.value), Number(controls.userCount.value), rng);
  state.aps = model.aps;
  state.users = model.users;
  state.gains = model.gains;
  state.weights = fairnessWeights(state.gains);
  state.power = Array.from({ length: state.users.length }, () => 10 + rng() * 80);
  state.unweightedPower = [...state.power];
  state.centralizedPower = Array.from({ length: state.users.length }, () => 0.5 * PMAX_MW);
  state.centralizedCursor = 0;
  state.randomPower = Array.from({ length: state.users.length }, () => PMIN_MW + rng() * (PMAX_MW - PMIN_MW));
  state.iteration = 0;
  state.metrics = evaluate();
  const lambdaCost = Number(controls.lambdaCost.value);
  state.utilityTraces = {
    "Game-Based": [utilitySum(lambdaCost)],
    "Unweighted Game": [utilitySumFor(state.unweightedPower, lambdaCost, true)],
    "Centralized Search": [utilitySumFor(state.centralizedPower, lambdaCost, true)],
  };
  state.baselineUtilities = computeBaselineUtilities(lambdaCost);
  render();
}

function scalePoint(point, width, height) {
  const pad = 34;
  return {
    x: pad + (point.x / AREA_SIZE) * (width - 2 * pad),
    y: pad + (point.y / AREA_SIZE) * (height - 2 * pad),
  };
}

function clearCanvas(canvas) {
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  return ctx;
}

function drawNetwork() {
  const canvas = canvases.network;
  const ctx = clearCanvas(canvas);
  ctx.fillStyle = "#fbfcff";
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  ctx.strokeStyle = "#d8dee9";
  ctx.lineWidth = 1;
  for (let i = 0; i < 5; i += 1) {
    const x = 34 + i * (canvas.width - 68) / 4;
    const y = 34 + i * (canvas.height - 68) / 4;
    ctx.beginPath();
    ctx.moveTo(x, 34);
    ctx.lineTo(x, canvas.height - 34);
    ctx.moveTo(34, y);
    ctx.lineTo(canvas.width - 34, y);
    ctx.stroke();
  }

  state.users.forEach((user, k) => {
    const up = scalePoint(user, canvas.width, canvas.height);
    const strongest = [...state.aps]
      .map((ap, idx) => ({ idx, dist: distance(ap, user) }))
      .sort((a, b) => a.dist - b.dist)
      .slice(0, 3);
    strongest.forEach(({ idx }, rank) => {
      const ap = scalePoint(state.aps[idx], canvas.width, canvas.height);
      ctx.strokeStyle = `rgba(37, 99, 201, ${0.34 - rank * 0.08})`;
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.moveTo(ap.x, ap.y);
      ctx.lineTo(up.x, up.y);
      ctx.stroke();
    });
  });

  state.aps.forEach((ap) => {
    const p = scalePoint(ap, canvas.width, canvas.height);
    ctx.fillStyle = "#14975b";
    ctx.beginPath();
    ctx.moveTo(p.x, p.y - 7);
    ctx.lineTo(p.x + 7, p.y + 6);
    ctx.lineTo(p.x - 7, p.y + 6);
    ctx.closePath();
    ctx.fill();
  });

  state.users.forEach((user, k) => {
    const p = scalePoint(user, canvas.width, canvas.height);
    const radius = 5 + 9 * (state.power[k] / PMAX_MW);
    ctx.fillStyle = "#d33f36";
    ctx.beginPath();
    ctx.arc(p.x, p.y, radius, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#ffffff";
    ctx.font = "700 10px system-ui";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(String(k + 1), p.x, p.y);
  });

  ctx.fillStyle = "#172033";
  ctx.font = "700 14px system-ui";
  ctx.textAlign = "left";
  ctx.fillText("AP/user topology", 20, 24);
  ctx.fillStyle = "#667085";
  ctx.font = "12px system-ui";
  ctx.fillText("User radius follows transmit power", 20, canvas.height - 16);
}

function drawUtilityChart() {
  const canvas = canvases.utility;
  const ctx = clearCanvas(canvas);
  const traceEntries = Object.entries(state.utilityTraces);
  const maxLen = Math.max(2, ...traceEntries.map(([, values]) => values.length));
  const dynamicSeries = traceEntries.map(([name, values]) => ({ name, values, baseline: false }));
  const baselineSeries = state.baselineUtilities.map(({ name, value }) => ({
    name,
    values: Array.from({ length: maxLen }, () => value),
    baseline: true,
  }));
  const series = [...baselineSeries, ...dynamicSeries];
  const allValues = series.flatMap(({ values }) => values);
  const legendColumns = canvas.width >= 900 ? 7 : 3;
  const legendRows = Math.ceil(series.length / legendColumns);
  const legendRowH = 15;
  const pad = {
    left: 44,
    right: 18,
    top: 24 + legendRows * legendRowH,
    bottom: 32,
  };
  let min = Math.min(...allValues);
  let max = Math.max(...allValues);
  let span = Math.max(max - min, 1e-9);
  min -= span * 0.08;
  max += span * 0.18;
  span = max - min;
  const plotW = canvas.width - pad.left - pad.right;
  const plotH = canvas.height - pad.top - pad.bottom;

  ctx.strokeStyle = "#d8dee9";
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(pad.left, pad.top);
  ctx.lineTo(pad.left, canvas.height - pad.bottom);
  ctx.lineTo(canvas.width - pad.right, canvas.height - pad.bottom);
  ctx.stroke();

  series.forEach(({ name, values, baseline }) => {
    const style = STRATEGY_STYLES[name] || { color: "#172033", dash: [] };
    ctx.strokeStyle = style.color;
    ctx.lineWidth = baseline ? 1.15 : 2.3;
    ctx.setLineDash(style.dash);
    ctx.beginPath();
    values.forEach((value, idx) => {
      const x = pad.left + idx * plotW / Math.max(maxLen - 1, 1);
      const y = canvas.height - pad.bottom - ((value - min) / span) * plotH;
      if (idx === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();
  });
  ctx.setLineDash([]);

  ctx.fillStyle = "#667085";
  ctx.font = "12px system-ui";
  ctx.textAlign = "right";
  ctx.textBaseline = "middle";
  ctx.fillText(max.toFixed(1), pad.left - 5, pad.top);
  ctx.fillText(min.toFixed(1), pad.left - 5, canvas.height - pad.bottom);

  const legendItems = series.map(({ name }) => name);
  const colW = (canvas.width - pad.left - pad.right) / legendColumns;
  ctx.font = canvas.width >= 900 ? "12px system-ui" : "10px system-ui";
  ctx.textAlign = "left";
  ctx.textBaseline = "middle";
  legendItems.forEach((name, idx) => {
    const style = STRATEGY_STYLES[name] || { color: "#172033", dash: [], label: name };
    const col = idx % legendColumns;
    const row = Math.floor(idx / legendColumns);
    const x = pad.left + col * colW;
    const y = 16 + row * legendRowH;
    ctx.strokeStyle = style.color;
    ctx.lineWidth = name.includes("Game") ? 2.2 : 1.4;
    ctx.setLineDash(style.dash);
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(x + 18, y);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = "#172033";
    ctx.fillText(style.label || name, x + 23, y);
  });
}

function drawPowerChart() {
  const canvas = canvases.power;
  const ctx = clearCanvas(canvas);
  const pad = 22;
  const barGap = 3;
  const barW = (canvas.width - 2 * pad) / state.power.length - barGap;
  ctx.strokeStyle = "#d8dee9";
  ctx.beginPath();
  ctx.moveTo(pad, pad);
  ctx.lineTo(pad, canvas.height - pad);
  ctx.lineTo(canvas.width - pad, canvas.height - pad);
  ctx.stroke();

  state.power.forEach((power, idx) => {
    const h = (power / PMAX_MW) * (canvas.height - 2 * pad);
    const x = pad + idx * (barW + barGap);
    const y = canvas.height - pad - h;
    ctx.fillStyle = idx % 2 === 0 ? "#2563c9" : "#14975b";
    ctx.fillRect(x, y, Math.max(barW, 2), h);
  });
}

function renderMetrics() {
  outputs.iteration.textContent = String(state.iteration);
  outputs.avgSe.textContent = state.metrics.avgSe.toFixed(2);
  outputs.ee.textContent = state.metrics.ee.toFixed(1);
  outputs.fairness.textContent = state.metrics.fairness.toFixed(3);
}

function render() {
  drawNetwork();
  drawUtilityChart();
  drawPowerChart();
  renderMetrics();
}

function syncLabels() {
  outputs.apCount.textContent = controls.apCount.value;
  outputs.userCount.textContent = controls.userCount.value;
  outputs.lambdaCost.textContent = Number(controls.lambdaCost.value).toFixed(2);
  outputs.relaxation.textContent = Number(controls.relaxation.value).toFixed(2);
  outputs.speed.textContent = controls.speed.value;
}

function setRunning(running) {
  state.running = running;
  controls.toggleRun.textContent = running ? "Pause" : "Run";
  outputs.statusText.textContent = running ? "Running" : "Paused";
  outputs.statusDot.classList.toggle("running", running);
  if (state.timer) clearInterval(state.timer);
  if (running) {
    const interval = Math.max(30, 320 - Number(controls.speed.value) * 14);
    state.timer = setInterval(stepSimulation, interval);
  }
}

Object.values(controls).forEach((control) => {
  if (control instanceof HTMLInputElement) {
    control.addEventListener("input", () => {
      syncLabels();
      if (["apCount", "userCount", "lambdaCost"].includes(control.id)) resetSimulation();
      if (control.id === "relaxation") render();
      if (control.id === "speed" && state.running) setRunning(true);
    });
  }
});

controls.toggleRun.addEventListener("click", () => setRunning(!state.running));
controls.stepOnce.addEventListener("click", () => stepSimulation());
controls.reset.addEventListener("click", () => {
  state.seed += 17;
  resetSimulation();
});

window.addEventListener("resize", render);

syncLabels();
resetSimulation();
