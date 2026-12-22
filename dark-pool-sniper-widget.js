(() => {
  const styles = document.createElement("style");
  styles.textContent = `
    .dps-card { background: linear-gradient(135deg,#102b47,#153b62); border: 1px solid #38bdf8; }
    .dps-grid { display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; margin: 12px 0; }
    .dps-field { display: flex; flex-direction: column; gap: 4px; font-size: 12px; text-align: left; }
    .dps-field input,.dps-field select { width: 180px; box-sizing: border-box; }
    .dps-check { display: inline-flex; align-items: center; gap: 8px; margin: 7px; font-size: 13px; }
    .dps-check input { width: auto; }
    .dps-status { background: #0f1430; border-radius: 12px; margin: 10px 0; padding: 10px; white-space: pre-wrap; }
    .dps-countdown { color: #67e8f9; font-size: 24px; font-weight: 700; }
    .dps-note { font-size: 12px; opacity: .8; }
  `;
  document.head.appendChild(styles);

  const card = document.createElement("section");
  card.className = "card dps-card";
  card.id = "dark-pool-sniper";
  card.innerHTML = `
    <b style="color:#67e8f9">DARK POOL SNIPER</b>
    <div class="dps-note">Index-futures gap, 15-minute relative volume, and order-flow scoring • IST</div>
    <div class="dps-countdown" id="dps-countdown">--:--:--</div>
    <div class="dps-grid">
      <label class="dps-field">Vercel URL<input id="dps-url" type="url" placeholder="https://your-project.vercel.app"></label>
      <label class="dps-field">SNIPER_TOKEN<input id="dps-token" type="password" autocomplete="off"></label>
      <label class="dps-field">Index
        <select id="dps-symbol"><option>AUTO</option><option>NIFTY</option><option>BANKNIFTY</option><option>SENSEX</option></select>
      </label>
      <label class="dps-field">Quantity (lots)<input id="dps-qty" type="number" min="1" step="1" value="1"></label>
      <label class="dps-field">Option limit price<input id="dps-limit" type="number" min="0.05" step="0.05" value="1"></label>
    </div>
    <div>
      <label class="dps-check"><input id="dps-enabled" type="checkbox"> Enable scheduled shot</label>
      <label class="dps-check"><input id="dps-live" type="checkbox"> Arm live AngelOne orders</label>
    </div>
    <button id="dps-save" style="background:#38bdf8;color:#07111d">SAVE SETTINGS</button>
    <button id="dps-fire" style="background:#fbbf24;color:#111">FIRE SECOND SHOT</button>
    <div class="dps-status" id="dps-status">Configure the Vercel project URL and SNIPER_TOKEN to connect.</div>
    <div class="dps-note">Entry 09:30:02 • auto-exit 09:35 • maximum 2 shots/day. Live orders require server enablement.</div>
  `;
  const heading = document.querySelector("h1");
  if (heading) heading.insertAdjacentElement("afterend", card);
  else document.body.prepend(card);

  const byId = (id) => document.getElementById(id);
  const urlInput = byId("dps-url");
  const tokenInput = byId("dps-token");
  const statusBox = byId("dps-status");
  const countdown = byId("dps-countdown");
  let countdownTarget = null;
  let serviceOffset = 0;
  let nextPoll = 0;
  let configLoaded = false;

  urlInput.value = sessionStorage.getItem("dps-url") || "";
  urlInput.addEventListener("change", () => {
    configLoaded = false;
    nextPoll = 0;
  });

  function serviceUrl(path) {
    const base = urlInput.value.trim().replace(/\/+$/, "");
    if (!base) throw new Error("Enter the always-on service URL.");
    const parsed = new URL(base);
    if (
      parsed.protocol !== "https:" &&
      parsed.hostname !== "localhost" &&
      parsed.hostname !== "127.0.0.1"
    ) {
      throw new Error("Use HTTPS for the service URL.");
    }
    return `${base}${path}`;
  }

  async function request(path, options = {}) {
    const response = await fetch(serviceUrl(path), {
      ...options,
      headers: {
        Authorization: `Bearer ${tokenInput.value.trim()}`,
        ...(options.body ? { "Content-Type": "application/json" } : {}),
        ...options.headers,
      },
    });
    const body = await response.json();
    if (!response.ok) throw new Error(body.error || `Service returned ${response.status}`);
    return body;
  }

  function showError(error) {
    statusBox.textContent = `Service error: ${error.message}`;
  }

  async function refresh() {
    if (!urlInput.value.trim() || !tokenInput.value.trim()) return;
    nextPoll = Date.now() + 3000;
    try {
      const state = await request("/api/dark-pool/status");
      serviceOffset = Date.parse(state.server_time) - Date.now();
      countdownTarget = Date.parse(state.entry_at);
      const config = state.config || {};
      if (!configLoaded) {
        byId("dps-symbol").value = config.symbol || "AUTO";
        byId("dps-qty").value = config.quantity || 1;
        if (config.limit_price > 0) byId("dps-limit").value = config.limit_price;
        byId("dps-enabled").checked = Boolean(config.enabled);
        byId("dps-live").checked = Boolean(config.live_armed);
        configLoaded = true;
      }
      byId("dps-live").disabled = !config.live_allowed;
      const open = state.positions?.length || 0;
      statusBox.textContent =
        `${state.last_status}\nShots today: ${state.attempts}/${state.max_shots}` +
        ` • Open positions: ${open}\nMode: ${config.live_armed ? "LIVE ARMED" : "PAPER"}`;
      byId("dps-fire").disabled = state.attempts >= state.max_shots || !config.enabled;
      nextPoll = Date.now() + 3000;
    } catch (error) {
      showError(error);
      nextPoll = Date.now() + 10000;
    }
  }

  byId("dps-save").addEventListener("click", async () => {
    try {
      const enabled = byId("dps-enabled").checked;
      const liveArmed = byId("dps-live").checked;
      if (liveArmed && !confirm("Arm live AngelOne order execution? This can place real trades.")) {
        byId("dps-live").checked = false;
        return;
      }
      sessionStorage.setItem("dps-url", urlInput.value.trim());
      const state = await request("/api/dark-pool/config", {
        method: "POST",
        body: JSON.stringify({
          symbol: byId("dps-symbol").value,
          quantity: Number(byId("dps-qty").value),
          limit_price: Number(byId("dps-limit").value),
          enabled,
          live_armed: liveArmed,
        }),
      });
      statusBox.textContent = `Settings saved.\n${state.last_status}`;
      nextPoll = 0;
      await refresh();
    } catch (error) {
      showError(error);
    }
  });

  byId("dps-fire").addEventListener("click", async () => {
    if (!confirm("Use the second daily shot with the current strategy signal?")) return;
    try {
      const result = await request("/api/dark-pool/fire", {
        method: "POST",
        body: JSON.stringify({}),
      });
      statusBox.textContent = result.status;
      await refresh();
    } catch (error) {
      showError(error);
    }
  });

  setInterval(() => {
    if (countdownTarget) {
      const remaining = Math.max(0, countdownTarget - (Date.now() + serviceOffset));
      const seconds = Math.floor(remaining / 1000);
      const h = String(Math.floor(seconds / 3600)).padStart(2, "0");
      const m = String(Math.floor((seconds % 3600) / 60)).padStart(2, "0");
      const s = String(seconds % 60).padStart(2, "0");
      countdown.textContent = `Next entry in ${h}:${m}:${s}`;
    }
    if (Date.now() >= nextPoll) refresh();
  }, 1000);
})();
