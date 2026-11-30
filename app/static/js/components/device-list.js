/**
 * Keyed DOM diffing virtual device cards.
 * Soft Roast presentation: raised clay squircles, inset ramp groove,
 * forest primary state, caramel ramping. Diffing behaviour is unchanged.
 */
export class DeviceListComponent {
  constructor(containerEl, onToggle, onDelete) {
    this.container = containerEl;
    this.onToggle = onToggle;
    this.onDelete = onDelete;
    this.nodesMap = new Map(); // Keyed node cache: device_id -> DOM element
  }

  update(deviceStates, deviceTelemetry, deviceTimeouts) {
    const activeKeys = new Set(Object.keys(deviceStates));

    // Remove deleted devices
    for (const [id, node] of this.nodesMap.entries()) {
      if (!activeKeys.has(id)) {
        node.remove();
        this.nodesMap.delete(id);
      }
    }

    // Keyed surgical patch or creation
    for (const [id, state] of Object.entries(deviceStates)) {
      const pwrPct = deviceTelemetry?.[id]?.power_pct ?? (state === "ON" ? 100 : state === "DIM" ? 30 : 0);
      const isRamping = deviceTelemetry?.[id]?.is_ramping ?? false;
      const timeout = deviceTimeouts?.[id] ?? 10;
      const isOn = state === "ON" || state === "DIM";

      let displayStatus = state;
      if (isRamping) {
        displayStatus = isOn ? "RAMPING UP" : "RAMPING DOWN";
      }

      if (!this.nodesMap.has(id)) {
        const el = this.createDeviceNode(id, state, displayStatus, pwrPct, isRamping, timeout, isOn);
        this.container.appendChild(el);
        this.nodesMap.set(id, el);
      } else {
        this.patchDeviceNode(this.nodesMap.get(id), state, displayStatus, pwrPct, isRamping, timeout, isOn);
      }
    }
  }

  createDeviceNode(id, state, displayStatus, pwrPct, isRamping, timeout, isOn) {
    const card = document.createElement("div");
    card.id = `device-card-${id}`;
    card.className = `glass-panel device-card flex flex-col gap-3 ${this.stateClass(isOn, isRamping)}`;

    const labelName = id.replace(/_/g, " ");
    const actionLabel = isOn ? "Turn off" : "Turn on";
    const icon = this.iconFor(id);

    card.innerHTML = `
      <div class="flex items-center justify-between gap-3">
        <div class="flex items-center gap-3.5 min-w-0">
          <div class="device-icon-box p-3" aria-hidden="true">
            <i class="fa-solid ${icon} text-lg"></i>
          </div>
          <div class="min-w-0">
            <div class="flex items-center gap-2 flex-wrap">
              <h4 class="text-sm font-black-heading text-zinc-100 capitalize truncate">${labelName}</h4>
              <span class="device-timeout-chip">${timeout}s auto-off</span>
            </div>
            <p class="device-state-text text-xs font-semibold mt-0.5">
              Status: ${displayStatus} (${pwrPct}%)
            </p>
          </div>
        </div>
        <div class="flex items-center gap-2 shrink-0">
          <button class="device-toggle-btn ${isOn ? "is-on" : "is-off"}" type="button">
            <i class="fa-solid ${isOn ? "fa-power-off" : "fa-bolt"}" aria-hidden="true"></i> ${actionLabel}
          </button>
          ${
            this.onDelete
              ? `<button class="device-delete-btn p-2" type="button" aria-label="Delete ${labelName}" title="Delete ${labelName}">
                   <i class="fa-solid fa-trash text-xs" aria-hidden="true"></i>
                 </button>`
              : ""
          }
        </div>
      </div>

      <!-- Power ramp groove -->
      <div class="power-ramp-track" role="img" aria-label="Power level ${pwrPct} percent">
        <div class="power-ramp-fill" style="width: ${pwrPct}%"></div>
      </div>
    `;

    const toggleBtn = card.querySelector(".device-toggle-btn");
    toggleBtn.addEventListener("click", () => {
      if (this.onToggle) this.onToggle(id);
    });

    const deleteBtn = card.querySelector(".device-delete-btn");
    if (deleteBtn && this.onDelete) {
      deleteBtn.addEventListener("click", () => this.onDelete(id));
    }

    return card;
  }

  patchDeviceNode(node, state, displayStatus, pwrPct, isRamping, timeout, isOn) {
    const stateEl = node.querySelector(".device-state-text");
    const iconContainer = node.querySelector(".device-icon-box");
    const toggleBtn = node.querySelector(".device-toggle-btn");
    const rampFill = node.querySelector(".power-ramp-fill");

    node.classList.remove("is-on", "is-off", "is-ramping");
    node.classList.add(...this.stateClass(isOn, isRamping).split(" "));

    const newStatusText = `Status: ${displayStatus} (${pwrPct}%)`;
    if (stateEl && stateEl.textContent.trim() !== newStatusText) {
      stateEl.textContent = newStatusText;
    }

    if (iconContainer) {
      iconContainer.className = "device-icon-box p-3";
    }

    if (toggleBtn) {
      const actionLabel = isOn ? "Turn off" : "Turn on";
      toggleBtn.classList.toggle("is-on", isOn);
      toggleBtn.classList.toggle("is-off", !isOn);
      toggleBtn.innerHTML = `<i class="fa-solid ${
        isOn ? "fa-power-off" : "fa-bolt"
      }" aria-hidden="true"></i> ${actionLabel}`;
    }

    if (rampFill) {
      rampFill.style.width = `${pwrPct}%`;
      const track = rampFill.parentElement;
      if (track) track.setAttribute("aria-label", `Power level ${pwrPct} percent`);
    }

    const timeoutChip = node.querySelector(".device-timeout-chip");
    if (timeoutChip) timeoutChip.textContent = `${timeout}s auto-off`;
  }

  stateClass(isOn, isRamping) {
    return [isOn ? "is-on" : "is-off", isRamping ? "is-ramping" : ""]
      .filter(Boolean)
      .join(" ");
  }

  iconFor(id) {
    if (id.includes("ac") || id.includes("hvac")) return "fa-snowflake";
    if (id.includes("fan")) return "fa-fan";
    if (id.includes("light") || id.includes("lamp")) return "fa-lightbulb";
    return "fa-plug";
  }
}
