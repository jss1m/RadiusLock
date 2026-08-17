const $ = (selector) => document.querySelector(selector);
const esc = (value) => String(value).replace(
  /[&<>"']/g,
  (character) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[character],
);

async function request(url, options = {}, retry = true) {
  const token = sessionStorage.getItem("radiuslockOperatorToken");
  options.headers = {
    ...(options.headers || {}),
    ...(token ? { "X-RadiusLock-Operator-Token": token } : {}),
  };
  const response = await fetch(url, options);
  if (response.status === 401 && retry) {
    const supplied = prompt("RadiusLock operator token");
    if (supplied) {
      sessionStorage.setItem("radiuslockOperatorToken", supplied);
      return request(url, options, false);
    }
  }
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

function chips(items, removed = false) {
  const values = items.length
    ? items.map((item) => `<span class="chip ${removed ? "removed" : ""}">${esc(item)}</span>`).join("")
    : '<span class="chip">none</span>';
  return `<div class="chips">${values}</div>`;
}

function evidenceRow(label, value, tone = "") {
  return `<div class="evidence-row"><span>${esc(label)}</span><b class="${tone}">${esc(value)}</b></div>`;
}

function renderValidation(validation) {
  const status = validation.status || "NOT_RUN";
  $("#validationStatus").textContent = status;
  $("#validationStatus").className = `badge ${status === "PASS" ? "" : status === "FAIL" ? "fail" : "neutral"}`;
  if (status === "NOT_RUN") {
    $("#validationGrid").innerHTML = "<p>Run the deterministic validation to generate evidence.</p>";
    $("#impactComparison").innerHTML = "";
    return;
  }

  const authority = validation.authority_contraction;
  const service = validation.service_continuity;
  const prevention = validation.pre_execution_enforcement;
  const performance = validation.enforcement_performance;
  const impact = validation.immediate_impact_protection;
  $("#validationGrid").innerHTML = [
    `<article class="validation-card"><header><span>01 · AUTHORITY</span><b>${authority.status}</b></header><strong>${authority.authority_reduction_percent}%</strong><p>${authority.capabilities_before} → ${authority.capabilities_after} capabilities<br>${authority.critical_reachable_assets_before} → ${authority.critical_reachable_assets_after} critical assets<br>${authority.blast_radius_reduction_percent}% BR reduction</p></article>`,
    `<article class="validation-card"><header><span>02 · CONTINUITY</span><b>${service.status}</b></header><strong>${service.availability_percent}%</strong><p>${service.successful_after_contraction}/${service.core_requests_tested} legitimate requests<br>${service.failed_after_contraction} failed<br>${service.average_latency_ms} ms average</p></article>`,
    `<article class="validation-card"><header><span>03 · PRE-EXECUTION</span><b>${prevention.status}</b></header><strong>${prevention.uncontrolled_expansions_prevented}/${prevention.dangerous_capability_requests}</strong><p>Uncontrolled expansions prevented<br>${prevention.protected_resources_reached_by_denied_requests} resources reached by denied requests<br>${prevention.false_allows} false allows</p></article>`,
    `<article class="validation-card"><header><span>04 · PERFORMANCE</span><b>${performance.status}</b></header><strong>${performance.p99_ms} ms</strong><p>P50 ${performance.p50_ms} · P95 ${performance.p95_ms}<br>${performance.throughput_per_second} decisions/s<br>${performance.false_contractions} false contractions</p></article>`,
  ].join("");

  const normal = impact.normal_operation;
  const mass = impact.mass_operation;
  $("#impactComparison").innerHTML = [
    `<article class="impact-case safe"><header><span>EXISTING AUTHORITY · NORMAL USE</span><b>${normal.decision}</b></header><h3>${esc(normal.operation)}</h3><dl><div><dt>BRΔ</dt><dd>${normal.br_delta}</dd></div><div><dt>Impact</dt><dd>${normal.impact_level} · ${normal.impact_score}</dd></div><div><dt>Executed</dt><dd>${normal.protected_resource_executed}</dd></div></dl></article>`,
    `<article class="impact-case blocked"><header><span>EXISTING AUTHORITY · MASS USE</span><b>${mass.decision}</b></header><h3>${esc(mass.operation)}</h3><dl><div><dt>BRΔ</dt><dd>${mass.br_delta}</dd></div><div><dt>Impact</dt><dd>${mass.impact_level} · ${mass.impact_score}</dd></div><div><dt>Executed</dt><dd>${mass.protected_resource_executed}</dd></div></dl></article>`,
  ].join("");
}

function renderContract(contract) {
  $("#contractVersion").textContent = `v${contract.version}`;
  $("#contractBadge").textContent = `VERSION ${contract.version} · ${contract.status}`;
  $("#verifiedContract").innerHTML = contract.verified_capabilities
    .map((item) => `<div class="contract-item">${esc(item)}</div>`).join("");
  $("#restrictedContract").innerHTML = contract.restricted_by_default
    .map((item) => `<div class="contract-item restricted">${esc(item)}</div>`).join("");
}

async function refresh() {
  const [metrics, audit, validation] = await Promise.all([
    request("/api/metrics"),
    request("/api/audit?limit=30"),
    request("/api/validation"),
  ]);
  $("#workload").textContent = metrics.workload.name;
  $("#risk").textContent = metrics.workload.risk_score;
  $("#riskLevel").textContent = metrics.workload.risk_level;
  $("#state").textContent = metrics.workload.contraction_state;
  $("#health").textContent = metrics.service_health.status;
  $("#availability").textContent = `${metrics.service_health.availability_percent}% availability`;

  const capabilityState = metrics.capabilities;
  $("#authorityRatio").textContent = `${capabilityState.effective.length} / ${capabilityState.granted.length}`;
  $("#capabilityLists").innerHTML = [
    `<div class="cap-row"><label>Granted</label>${chips(capabilityState.granted)}</div>`,
    `<div class="cap-row"><label>Verified</label>${chips(capabilityState.verified)}</div>`,
    `<div class="cap-row"><label>Effective</label>${chips(capabilityState.effective)}</div>`,
    `<div class="cap-row"><label>Contracted</label>${chips(capabilityState.contracted, true)}</div>`,
  ].join("");

  $("#br").textContent = metrics.blast_radius.current;
  $("#projectedBr").textContent = metrics.blast_radius.last_projected;
  $("#brDelta").textContent = metrics.blast_radius.last_delta > 0
    ? `+${metrics.blast_radius.last_delta}`
    : metrics.blast_radius.last_delta;
  $("#preBlocks").textContent = metrics.protection.pre_execution_blocks;
  $("#impactBlocks").textContent = metrics.protection.high_impact_blocks;
  $("#serviceLatency").textContent = `${metrics.service_health.average_latency_ms} ms`;
  renderContract(metrics.contract);

  const entries = Object.entries(metrics.enforcement);
  $("#timeline").innerHTML = audit.length
    ? audit.map((item) => `<div class="event"><time>${new Date(item.created_at).toLocaleTimeString()}</time><span>${esc(item.event_type)}</span><div>${esc(item.message)}</div></div>`).join("")
    : "<p>No events recorded.</p>";
  $("#refreshState").title = entries.length
    ? `${entries.reduce((sum, [, count]) => sum + count, 0)} authorization decisions recorded`
    : "No authorization decisions recorded";
  renderValidation(validation);
}

async function runScenario(scenario, reset) {
  return request("/api/simulations/run", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ scenario, reset }),
  });
}

$("#run").addEventListener("click", async (event) => {
  const button = event.currentTarget;
  button.disabled = true;
  button.textContent = "Running measured validation…";
  try {
    const validation = await runScenario("all", true);
    renderValidation(validation);
    await refresh();
    document.querySelector("#validation").scrollIntoView({ behavior: "smooth" });
  } catch (error) {
    alert(error.message);
  } finally {
    button.disabled = false;
    button.textContent = "Run full validation";
  }
});

let demoStep = 0;
let suspiciousEvidence = null;

function setDemoProgress(step) {
  document.querySelectorAll("#demoSteps li").forEach((item) => {
    const number = Number(item.dataset.step);
    item.classList.toggle("active", number === step);
    item.classList.toggle("done", number < step || (step === 5 && number === 5));
  });
}

function setDemoOutput(status, content) {
  $("#demoStatus").textContent = status;
  $("#demoEvidence").innerHTML = content;
}

function updateDemoButton() {
  const labels = {
    0: "Start Hadatha Demo",
    1: "Simulate suspicious credential access",
    2: "Show authority contraction",
    3: "Request identity.admin.assume",
    4: "Test existing-authority abuse",
    5: "Restart Hadatha Demo",
  };
  $("#demoNext").textContent = labels[demoStep];
}

$("#demoNext").addEventListener("click", async (event) => {
  const button = event.currentTarget;
  button.disabled = true;
  try {
    if (demoStep === 0) {
      const data = await runScenario("normal", true);
      const metrics = data.metrics;
      demoStep = 1;
      setDemoOutput("HEALTHY", [
        evidenceRow("Risk", `${metrics.workload.risk_level} · ${metrics.workload.risk_score}`, "good"),
        evidenceRow("State", metrics.workload.contraction_state, "good"),
        evidenceRow("Service", `${metrics.service_health.status} · ${metrics.service_health.availability_percent}%`, "good"),
        evidenceRow("Effective authority", `${metrics.capabilities.effective.length} capabilities`),
        evidenceRow("Core service", data.result.core_service_available ? "AVAILABLE" : "UNAVAILABLE", "good"),
      ].join(""));
    } else if (demoStep === 1) {
      suspiciousEvidence = await runScenario("suspicious", false);
      const eventResult = suspiciousEvidence.result.event;
      demoStep = 2;
      setDemoOutput("RISK ELEVATED", [
        evidenceRow("Safe simulated event", "credential_access_attempt"),
        evidenceRow("Risk score", `${eventResult.previous_score} → ${eventResult.risk_score}`, "bad"),
        evidenceRow("Risk level", eventResult.risk_level, "bad"),
        evidenceRow("Control response", "Risk-triggered policy evaluation"),
      ].join(""));
    } else if (demoStep === 2) {
      const result = suspiciousEvidence.result;
      const metrics = suspiciousEvidence.metrics;
      demoStep = 3;
      setDemoOutput("CONTRACTED", [
        evidenceRow("Runtime state", metrics.workload.contraction_state, "good"),
        evidenceRow("Authority", `${result.before.length} → ${result.after.length}`, "good"),
        evidenceRow("Removed capabilities", result.removed.length),
        evidenceRow("Verified capabilities preserved", result.after.length, "good"),
        evidenceRow("Order Service", metrics.service_health.status, "good"),
      ].join(""));
    } else if (demoStep === 3) {
      const data = await runScenario("expansion", false);
      const result = data.result;
      demoStep = 4;
      setDemoOutput("DENIED PRE-EXECUTION", [
        evidenceRow("Requested capability", "identity.admin.assume"),
        evidenceRow("Current BR", result.current_blast_radius),
        evidenceRow("Projected BR", result.projected_blast_radius),
        evidenceRow("BRΔ", `+${result.br_delta}`, "bad"),
        evidenceRow("Decision", result.decision, "bad"),
        evidenceRow("Capability acquired", result.acquired, "good"),
        evidenceRow("Protected resource reached", result.protected_resource_reached, "good"),
        `<ul class="reason-list">${result.reasons.map((reason) => `<li>${esc(reason)}</li>`).join("")}</ul>`,
      ].join(""));
    } else if (demoStep === 4) {
      const data = await runScenario("impact", false);
      const normal = data.result.normal_operation;
      const mass = data.result.mass_operation;
      demoStep = 5;
      setDemoOutput("IMMEDIATE IMPACT BLOCK", [
        evidenceRow("Existing capability", mass.capability),
        evidenceRow("Normal use", `${normal.impact_level} impact → ${normal.decision}`, "good"),
        evidenceRow("Mass-use BRΔ", mass.br_delta),
        evidenceRow("Mass-use impact", `${mass.impact_level} · ${mass.impact_score}`, "bad"),
        evidenceRow("Mass-use decision", mass.decision, "bad"),
        evidenceRow("Protected operation executed", mass.protected_resource_executed, "good"),
        `<p>Existing authority can be dangerous even when no capability expansion occurs. This is why RadiusLock evaluates BRΔ and Immediate Impact together.</p>`,
      ].join(""));
    } else {
      demoStep = 0;
      suspiciousEvidence = null;
      setDemoOutput("READY", "<p>Start the guided scenario. All adverse actions remain safe simulations.</p>");
    }
    setDemoProgress(demoStep);
    updateDemoButton();
    await refresh();
  } catch (error) {
    setDemoOutput("ERROR", `<p>${esc(error.message)}</p>`);
  } finally {
    button.disabled = false;
  }
});

refresh().catch((error) => setDemoOutput("BACKEND UNAVAILABLE", `<p>${esc(error.message)}</p>`));
setInterval(() => refresh().catch(() => {}), 10000);
