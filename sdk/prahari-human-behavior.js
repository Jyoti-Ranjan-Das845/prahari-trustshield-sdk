(() => {
  const BEHAVIOR_FAMILIES = [
    "typing_rhythm",
    "pointer_movement",
    "touch_gesture",
    "scroll_behavior",
    "field_hesitation",
    "paste_autofill",
    "correction_form_behavior",
    "ui_navigation_flow",
  ];

  const FEATURE_SCHEMA = {
    typing_rhythm: [
      "key_count", "valid_key_count", "repeat_key_count", "mean_dwell_ms", "median_dwell_ms",
      "p95_dwell_ms", "std_dwell_ms", "mean_flight_ms", "median_flight_ms", "p95_flight_ms",
      "std_flight_ms", "mean_down_down_ms", "p95_pause_ms", "pause_count_gt_1500ms",
      "typing_speed_keys_per_sec", "burst_count", "backspace_key_count", "delete_key_count",
      "modifier_usage_count", "composition_used_flag",
    ],
    pointer_movement: [
      "point_count", "duration_ms", "total_distance_norm", "straight_line_distance_norm",
      "path_efficiency_ratio", "mean_velocity_norm_per_ms", "p95_velocity_norm_per_ms",
      "mean_acceleration", "p95_acceleration", "mean_jerk", "direction_change_count",
      "curvature_mean", "curvature_p95", "hover_before_click_ms", "click_hold_ms",
      "double_click_interval_ms", "overshoot_count",
    ],
    touch_gesture: [
      "touch_point_count", "gesture_duration_ms", "touch_total_distance_norm",
      "touch_straight_distance_norm", "touch_path_efficiency_ratio", "touch_mean_velocity",
      "touch_p95_velocity", "touch_mean_pressure_bucket", "touch_contact_width_bucket_mode",
      "touch_contact_height_bucket_mode", "tap_duration_ms", "swipe_angle_bucket",
      "touch_direction_change_count", "multi_touch_overlap_count",
    ],
    scroll_behavior: [
      "scroll_event_count", "scroll_duration_ms", "scroll_distance_y_norm",
      "scroll_distance_x_norm", "mean_scroll_velocity", "p95_scroll_velocity",
      "scroll_direction_reversal_count", "scroll_burst_count", "max_scroll_depth_norm",
      "scroll_to_click_delay_ms", "scroll_idle_gap_p95_ms",
    ],
    field_hesitation: [
      "field_focus_duration_ms", "focus_to_first_input_ms", "last_input_to_blur_ms",
      "last_input_to_submit_ms", "page_arrival_to_first_action_ms", "inter_field_gap_ms",
      "inactive_time_ratio", "long_pause_count_gt_1500ms", "very_long_pause_count_gt_5000ms",
      "field_revisit_count",
    ],
    paste_autofill: [
      "paste_event_count", "paste_after_focus_ms", "paste_field_count_in_session",
      "bulk_input_event_count", "bulk_input_without_keydown_flag", "autofill_suspected_flag",
      "password_manager_like_flag", "bulk_input_context_key",
    ],
    correction_form_behavior: [
      "input_event_count", "delete_input_count", "correction_rate", "correction_burst_count",
      "field_reorder_count", "field_skip_count", "field_revisit_count", "submit_attempt_count",
      "total_form_time_ms", "final_action_delay_ms", "submit_input_method",
    ],
    ui_navigation_flow: [
      "flow_event_count", "flow_duration_ms", "key_event_count", "valid_key_count",
      "mouse_event_count", "mouse_movement_count", "mouse_press_count", "scroll_event_count",
      "field_transition_count", "unique_field_count", "field_sequence_entropy",
      "field_revisit_count", "field_backtrack_count", "mean_field_dwell_ms",
      "p95_field_dwell_ms", "mean_inter_field_gap_ms", "p95_inter_field_gap_ms",
      "long_inter_field_gap_count", "first_action_to_first_key_ms", "key_mouse_switch_count",
      "key_fraction", "text_changed_key_ratio", "mean_dwell_ms", "median_dwell_ms",
      "p95_dwell_ms", "mean_flight_ms", "p95_flight_ms", "typing_speed_keys_per_sec",
      "correction_key_count", "correction_rate", "modifier_usage_count",
      "pointer_total_distance_norm", "pointer_straight_distance_norm",
      "pointer_path_efficiency_ratio", "pointer_mean_velocity_norm_per_ms",
      "pointer_p95_velocity_norm_per_ms", "pointer_direction_change_count",
      "name_key_fraction", "card_no_key_fraction", "cvc_key_fraction", "expiry_key_fraction",
      "name_first_flag", "card_before_cvc_flag", "cvc_before_expiry_flag",
    ],
  };

  const CONTEXT_REGISTRY = {
    "login.user_id": ["login", "user_id_entry"],
    "login.password": ["login", "password_entry"],
    "login.otp": ["step_up_code", "otp_entry"],
    "login.pin": ["step_up_code", "pin_entry"],
    "transfer.amount": ["payment_entry", "amount_entry"],
    "transfer.beneficiary_name": ["payee_setup", "recipient_entry"],
    "transfer.beneficiary_account": ["payee_setup", "recipient_entry"],
    "transfer.vpa": ["payee_setup", "recipient_entry"],
    "transfer.remarks": ["payment_entry", "remarks_entry"],
    "upi.pin": ["step_up_code", "pin_entry"],
    "upi.collect": ["payment_confirm", "confirm_submit"],
    "upi.qr": ["payment_entry", "recipient_entry"],
    "action.submit": ["payment_confirm", "confirm_submit"],
    "page.generic": ["general_navigation", "nav_select"],
  };

  const ACTION_TO_JOURNEY_EVENT = {
    login: "login_success",
    upi_login: "login_success",
    balance_view: "account_view",
    dashboard_view: "dashboard_view",
    statement_view: "statement_view",
    beneficiary_add: "beneficiary_add_submit",
    fund_transfer: "transfer_submit",
    upi_transfer: "transfer_submit",
    upi_collect_approve: "transfer_submit",
    qr_payment: "transfer_submit",
    mandate_create: "transfer_submit",
    limit_change: "limit_change_start",
    password_reset: "password_reset_start",
    upi_pin_reset: "upi_pin_reset_start",
    device_bind: "device_bind_start",
  };

  const DECISIONS = ["ALLOW", "MONITOR", "STEP_UP", "BLOCK_OR_HOLD"];

  const Contracts = Object.freeze({
    schemaVersion: "prahari.web_sdk.v1",
    behaviorFamilies: Object.freeze([...BEHAVIOR_FAMILIES]),
    featureSchema: Object.freeze(FEATURE_SCHEMA),
    contextRegistry: Object.freeze(CONTEXT_REGISTRY),
    decisions: Object.freeze([...DECISIONS]),
  });

  function rootWindow() {
    return typeof window !== "undefined" ? window : globalThis;
  }

  function rootDocument() {
    return typeof document !== "undefined" ? document : null;
  }

  function nowMs() {
    if (typeof performance !== "undefined" && performance && typeof performance.now === "function") {
      return performance.now();
    }
    return Date.now();
  }

  function uuid() {
    if (typeof crypto !== "undefined" && crypto && typeof crypto.randomUUID === "function") {
      return crypto.randomUUID();
    }
    return `session_${Date.now()}_${Math.random().toString(16).slice(2)}`;
  }

  function clamp(value, min = 0, max = 1) {
    const n = Number.isFinite(Number(value)) ? Number(value) : 0;
    return Math.min(max, Math.max(min, n));
  }

  function percentile(values, p) {
    const finite = values.filter((value) => Number.isFinite(value));
    if (!finite.length) return 0;
    const sorted = finite.slice().sort((a, b) => a - b);
    const idx = Math.min(sorted.length - 1, Math.max(0, Math.floor((p / 100) * sorted.length)));
    return sorted[idx];
  }

  function avg(values) {
    const finite = values.filter((value) => Number.isFinite(value));
    return finite.length ? finite.reduce((a, b) => a + b, 0) / finite.length : 0;
  }

  function std(values) {
    const finite = values.filter((value) => Number.isFinite(value));
    if (finite.length < 2) return 0;
    const m = avg(finite);
    return Math.sqrt(avg(finite.map((value) => (value - m) ** 2)));
  }

  function entropy(values) {
    if (!values.length) return 0;
    const counts = new Map();
    for (const value of values) counts.set(value, (counts.get(value) || 0) + 1);
    let out = 0;
    for (const count of counts.values()) {
      const p = count / values.length;
      out -= p * Math.log2(p);
    }
    return out;
  }

  function safeTargetValueLength(target) {
    return target && typeof target.value === "string" ? target.value.length : 0;
  }

  function contextFor(el) {
    const key = el && el.dataset && el.dataset.prahariContext ? el.dataset.prahariContext : "page.generic";
    const pair = CONTEXT_REGISTRY[key] || ["generic_form", "generic_text"];
    return { contextKey: key, flow_family: pair[0], semantic_family: pair[1] };
  }

  function normalizeContext(ctx) {
    if (!ctx) return contextFor(null);
    return {
      contextKey: ctx.contextKey || ctx.context_key || "page.generic",
      flow_family: ctx.flow_family || ctx.flowFamily || "generic_form",
      semantic_family: ctx.semantic_family || ctx.semanticFamily || "generic_text",
    };
  }

  function featureMask(family, features) {
    const expected = FEATURE_SCHEMA[family] || [];
    const observed = expected.filter((name) => Object.prototype.hasOwnProperty.call(features, name) && features[name] !== null && features[name] !== undefined);
    return {
      expected,
      observed,
      missing: expected.filter((name) => !observed.includes(name)),
      observed_count: observed.length,
      expected_count: expected.length,
      coverage: expected.length ? observed.length / expected.length : 1,
    };
  }

  function normalizeConfig(opts) {
    const baseUrl = String(opts.baseUrl || opts.apiUrl || "http://127.0.0.1:8877").replace(/\/+$/, "");
    return {
      appId: opts.appId || "prahari-demo-bank",
      userId: opts.userId || opts.claimedUserId || "demo_user_000",
      sessionId: opts.sessionId || uuid(),
      bankingChannel: opts.bankingChannel || "internet_banking",
      surfaceChannel: opts.surfaceChannel || "desktop_web",
      inputMethod: opts.inputMethod || "keyboard_mouse",
      baseUrl,
      segmentsEndpoint: opts.segmentsEndpoint || `${baseUrl}/score/segments`,
      finalRiskEndpoint: opts.finalRiskEndpoint || `${baseUrl}/score/final-risk`,
      environment: { ...(opts.environment || {}) },
      onEvidence: typeof opts.onEvidence === "function" ? opts.onEvidence : () => {},
      onDecision: typeof opts.onDecision === "function" ? opts.onDecision : () => {},
      onError: typeof opts.onError === "function" ? opts.onError : () => {},
      transport: opts.transport || null,
      decisionHandler: opts.decisionHandler || null,
      plugins: Array.isArray(opts.plugins) ? opts.plugins.filter((plugin) => plugin && typeof plugin === "object") : [],
    };
  }

  class FetchTransport {
    async postJson(url, body) {
      if (typeof fetch !== "function") throw new Error("PRAHARI SDK requires fetch or a custom transport.");
      const response = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!response || typeof response.json !== "function") return {};
      return response.json();
    }
  }

  class BrowserDecisionHandler {
    constructor(root, onDecision) {
      this.root = root;
      this.onDecision = onDecision;
      this.lastDecision = null;
    }

    apply(decisionPayload) {
      const decision = decisionPayload && typeof decisionPayload.decision === "object" ? decisionPayload.decision : decisionPayload;
      this.lastDecision = decision;
      this.onDecision(decision);
      const doc = rootDocument();
      if (doc && typeof doc.querySelectorAll === "function" && decision && decision.decision === "BLOCK_OR_HOLD") {
        for (const el of doc.querySelectorAll("[data-prahari-sensitive]")) {
          try {
            el.disabled = true;
            el.setAttribute("aria-disabled", "true");
          } catch (_) {
            // Some host elements may not be mutable. Decision is still emitted.
          }
        }
      }
      const root = this.root || rootWindow();
      if (root && typeof root.dispatchEvent === "function" && typeof root.CustomEvent === "function") {
        root.dispatchEvent(new root.CustomEvent("prahari:decision", { detail: decision }));
      }
      return decision;
    }
  }

  class PrahariWebSDK {
    constructor(opts = {}) {
      this.config = normalizeConfig(opts);
      this.transport = this.config.transport || new FetchTransport();
      this.decisionHandler = this.config.decisionHandler || new BrowserDecisionHandler(rootWindow(), this.config.onDecision);
      this.startedAt = nowMs();
      this.segments = [];
      this.journeyEvents = [];
      this.keydowns = [];
      this.keyups = [];
      this.pointer = [];
      this.touch = [];
      this.scrollEvents = [];
      this.navigationEvents = [];
      this.fieldVisits = new Map();
      this.focusInfo = new Map();
      this.bulkFields = new Set();
      this.lastScrollTop = this.scrollTop();
      this.lastClickAt = null;
      this.lastFieldBlurAt = null;
    }

    attach(root = rootDocument()) {
      if (!root || typeof root.addEventListener !== "function") return this;
      root.addEventListener("keydown", (event) => this.onKeyDown(event), true);
      root.addEventListener("keyup", (event) => this.onKeyUp(event), true);
      root.addEventListener("focus", (event) => this.onFocus(event), true);
      root.addEventListener("blur", (event) => this.onBlur(event), true);
      root.addEventListener("beforeinput", (event) => this.onBeforeInput(event), true);
      root.addEventListener("input", (event) => this.onInput(event), true);
      root.addEventListener("paste", (event) => this.onPaste(event), true);
      root.addEventListener("pointermove", (event) => this.onPointer(event), true);
      root.addEventListener("pointerdown", (event) => this.onPointer(event), true);
      root.addEventListener("pointerup", (event) => this.onPointer(event), true);
      root.addEventListener("click", (event) => this.onClick(event), true);
      root.addEventListener("submit", (event) => this.onSubmit(event), true);
      const win = rootWindow();
      if (win && typeof win.addEventListener === "function") {
        win.addEventListener("scroll", (event) => this.onScroll(event), true);
        win.addEventListener("popstate", () => this.recordJourney("back"));
      }
      return this;
    }

    rel() {
      return Math.max(0, nowMs() - this.startedAt);
    }

    notifyPlugins(hook, ...args) {
      for (const plugin of this.config.plugins) {
        const fn = plugin && plugin[hook];
        if (typeof fn !== "function") continue;
        try {
          fn.call(plugin, ...args, this);
        } catch (error) {
          this.config.onError(error);
        }
      }
    }

    async applyPluginPipeline(hook, value) {
      let current = value;
      for (const plugin of this.config.plugins) {
        const fn = plugin && plugin[hook];
        if (typeof fn !== "function") continue;
        try {
          const next = await fn.call(plugin, current, this);
          if (next !== undefined) current = next;
        } catch (error) {
          this.config.onError(error);
        }
      }
      return current;
    }

    setEnvironment(snapshot = {}) {
      this.config.environment = { ...this.config.environment, ...snapshot };
      return this;
    }

    recordJourney(eventType, attributes = {}) {
      const event = {
        event_type: String(eventType),
        timestamp_ms: this.rel(),
        ...attributes,
      };
      this.journeyEvents.push(event);
      return event;
    }

    keyClass(key) {
      if (/^[a-z]$/i.test(key)) return "alpha";
      if (/^[0-9]$/.test(key)) return "digit";
      if (key === "Backspace") return "backspace";
      if (key === "Delete") return "delete";
      if (key === "Enter") return "enter";
      if (key === "Tab") return "tab";
      if (String(key).includes("Arrow")) return "arrow";
      if (["Shift", "Meta", "Alt", "Control"].includes(key)) return "modifier";
      if (key === " ") return "whitespace";
      return "other";
    }

    onKeyDown(event) {
      const ctx = contextFor(event.target);
      const item = { t: this.rel(), keyClass: this.keyClass(event.key), key: event.key, context: ctx };
      this.keydowns.push(item);
      this.navigationEvents.push({ t: item.t, type: "key", context: ctx, keyClass: item.keyClass });
      const info = this.focusInfo.get(event.target);
      if (info) {
        info.lastKeydown = item.t;
        if (item.keyClass === "backspace" || item.keyClass === "delete") info.deletes += 1;
      }
    }

    onKeyUp(event) {
      const ctx = contextFor(event.target);
      this.keyups.push({ t: this.rel(), keyClass: this.keyClass(event.key), key: event.key, context: ctx });
    }

    onFocus(event) {
      const ctx = contextFor(event.target);
      const visits = (this.fieldVisits.get(ctx.contextKey) || 0) + 1;
      this.fieldVisits.set(ctx.contextKey, visits);
      this.focusInfo.set(event.target, {
        t: this.rel(),
        firstInput: null,
        inputCount: 0,
        deletes: 0,
        lastKeydown: null,
        lastInputAt: null,
        lastValueLength: safeTargetValueLength(event.target),
        pasteCount: 0,
        bulkCount: 0,
        firstBulkAt: null,
        withoutKeydown: false,
        autofillSuspected: false,
        passwordManagerLike: false,
        lastPasteSegmentAt: null,
        context: ctx,
        revisitCount: Math.max(0, visits - 1),
        previousBlurGap: this.lastFieldBlurAt === null ? 0 : Math.max(0, this.rel() - this.lastFieldBlurAt),
      });
      this.navigationEvents.push({ t: this.rel(), type: "focus", context: ctx });
    }

    onBeforeInput(event) {
      const inputType = event.inputType || "";
      if (inputType === "insertFromPaste") this.markBulkInput(event.target, { paste: true, inputType });
    }

    onInput(event) {
      const info = this.focusInfo.get(event.target);
      if (!info) return;
      const now = this.rel();
      info.inputCount += 1;
      if (info.firstInput === null) info.firstInput = now;
      info.lastInputAt = now;
      const inputType = event.inputType || "";
      if (inputType.includes("delete")) info.deletes += 1;
      const previousLength = info.lastValueLength;
      const currentLength = safeTargetValueLength(event.target);
      const delta = Math.max(0, currentLength - previousLength);
      info.lastValueLength = currentLength;
      this.navigationEvents.push({ t: now, type: "input", context: info.context });
      if (inputType === "insertFromPaste" || inputType === "insertReplacementText" || delta > 1) {
        this.markBulkInput(event.target, { paste: inputType === "insertFromPaste", inputType });
      }
    }

    onPaste(event) {
      this.markBulkInput(event.target, { paste: true, inputType: "paste" });
    }

    markBulkInput(target, opts = {}) {
      if (!this.focusInfo.has(target)) this.onFocus({ target });
      const info = this.focusInfo.get(target);
      const now = this.rel();
      const ctx = info.context || contextFor(target);
      const recentKeydown = info.lastKeydown !== null && now - info.lastKeydown <= 120;
      const inputType = opts.inputType || "";
      const isPaste = Boolean(opts.paste) || inputType === "insertFromPaste";
      info.bulkCount += 1;
      if (isPaste) info.pasteCount += 1;
      if (info.firstBulkAt === null) info.firstBulkAt = now;
      if (!recentKeydown) info.withoutKeydown = true;
      if (!isPaste && !recentKeydown) info.autofillSuspected = true;
      if (inputType === "insertReplacementText") info.autofillSuspected = true;
      if (["password_entry", "user_id_entry", "pin_entry"].includes(ctx.semantic_family) && !recentKeydown && info.bulkCount > 0) {
        info.passwordManagerLike = true;
      }
      this.bulkFields.add(ctx.contextKey);
      if (info.lastPasteSegmentAt !== null && now - info.lastPasteSegmentAt < 80) return;
      info.lastPasteSegmentAt = now;
      this.addSegment("paste_autofill", ctx, {
        paste_event_count: info.pasteCount,
        paste_after_focus_ms: Math.max(0, (info.firstBulkAt || now) - info.t),
        paste_field_count_in_session: this.bulkFields.size,
        bulk_input_event_count: info.bulkCount,
        bulk_input_without_keydown_flag: info.withoutKeydown ? 1 : 0,
        autofill_suspected_flag: info.autofillSuspected ? 1 : 0,
        password_manager_like_flag: info.passwordManagerLike ? 1 : 0,
        bulk_input_context_key: this.contextCode(ctx),
      });
    }

    contextCode(ctx) {
      const order = ["user_id_entry", "password_entry", "otp_entry", "pin_entry", "amount_entry", "recipient_entry", "remarks_entry", "confirm_submit", "generic_text"];
      return Math.max(0, order.indexOf(ctx.semantic_family));
    }

    onBlur(event) {
      const info = this.focusInfo.get(event.target);
      if (!info) return;
      const now = this.rel();
      const lastInputToBlur = info.lastInputAt === null ? 0 : Math.max(0, now - info.lastInputAt);
      this.addSegment("field_hesitation", info.context, {
        field_focus_duration_ms: now - info.t,
        focus_to_first_input_ms: info.firstInput === null ? now - info.t : info.firstInput - info.t,
        last_input_to_blur_ms: lastInputToBlur,
        last_input_to_submit_ms: 0,
        page_arrival_to_first_action_ms: info.firstInput === null ? now - info.t : info.firstInput,
        inter_field_gap_ms: info.previousBlurGap,
        inactive_time_ratio: 0,
        long_pause_count_gt_1500ms: now - info.t > 1500 ? 1 : 0,
        very_long_pause_count_gt_5000ms: now - info.t > 5000 ? 1 : 0,
        field_revisit_count: info.revisitCount,
      });
      if (info.inputCount > 0 || info.deletes > 0) {
        this.addSegment("correction_form_behavior", info.context, {
          input_event_count: info.inputCount,
          delete_input_count: info.deletes,
          correction_rate: info.deletes / Math.max(info.inputCount, 1),
          correction_burst_count: info.deletes > 2 ? 1 : 0,
          field_reorder_count: 0,
          field_skip_count: 0,
          field_revisit_count: info.revisitCount,
          submit_attempt_count: 0,
          total_form_time_ms: now - info.t,
          final_action_delay_ms: 0,
          submit_input_method: 1,
        });
      }
      this.flushTyping(info.context);
      this.lastFieldBlurAt = now;
      this.focusInfo.delete(event.target);
    }

    onPointer(event) {
      const point = {
        t: this.rel(),
        x: Number(event.clientX || 0) / Math.max(rootWindow().innerWidth || 1, 1),
        y: Number(event.clientY || 0) / Math.max(rootWindow().innerHeight || 1, 1),
        pressure: Number.isFinite(Number(event.pressure)) ? Number(event.pressure) : 0,
        width: Number.isFinite(Number(event.width)) ? Number(event.width) : 0,
        height: Number.isFinite(Number(event.height)) ? Number(event.height) : 0,
        type: event.pointerType || "mouse",
      };
      this.pointer.push(point);
      if (point.type === "touch") this.touch.push(point);
      this.navigationEvents.push({ t: point.t, type: point.type === "touch" ? "touch" : "pointer", context: contextFor(event.target) });
      if (this.pointer.length > 240) this.pointer.shift();
      if (this.touch.length > 160) this.touch.shift();
    }

    onClick(event) {
      const ctx = contextFor(event.target);
      this.lastClickAt = this.rel();
      this.navigationEvents.push({ t: this.lastClickAt, type: "click", context: ctx });
      this.flushPointer(ctx);
      if (ctx.semantic_family === "confirm_submit") {
        this.flushScroll(ctx);
        this.flushNavigation(ctx);
        this.recordJourney("transfer_submit");
        this.send().catch((err) => this.config.onError(err));
      }
    }

    onSubmit(event) {
      const ctx = contextFor(event.target);
      this.navigationEvents.push({ t: this.rel(), type: "submit", context: ctx });
      this.flushNavigation(ctx);
    }

    onScroll(event) {
      const top = this.scrollTop(event && event.target);
      const t = this.rel();
      const deltaY = top - this.lastScrollTop;
      this.lastScrollTop = top;
      this.scrollEvents.push({ t, top, deltaY, x: this.scrollLeft(event && event.target) });
      this.navigationEvents.push({ t, type: "scroll", context: contextFor(event && event.target) });
      if (this.scrollEvents.length > 160) this.scrollEvents.shift();
    }

    scrollTop(target) {
      const doc = rootDocument();
      const el = target && target !== doc ? target : doc && (doc.documentElement || doc.body);
      return Number((el && (el.scrollTop || el.pageYOffset)) || (rootWindow() && rootWindow().scrollY) || 0);
    }

    scrollLeft(target) {
      const doc = rootDocument();
      const el = target && target !== doc ? target : doc && (doc.documentElement || doc.body);
      return Number((el && (el.scrollLeft || el.pageXOffset)) || (rootWindow() && rootWindow().scrollX) || 0);
    }

    maxScrollY() {
      const doc = rootDocument();
      const el = doc && (doc.documentElement || doc.body);
      const height = Number((el && el.scrollHeight) || 1);
      const client = Number((el && el.clientHeight) || rootWindow().innerHeight || 1);
      return Math.max(1, height - client);
    }

    flushTyping(ctx) {
      const down = this.keydowns.splice(0);
      const up = this.keyups.splice(0);
      if (down.length < 4) return null;
      const dwell = [];
      const flights = [];
      for (let i = 0; i < Math.min(down.length, up.length); i++) dwell.push(Math.max(0, up[i].t - down[i].t));
      for (let i = 1; i < down.length; i++) flights.push(Math.max(0, down[i].t - (up[i - 1] ? up[i - 1].t : down[i - 1].t)));
      const duration = Math.max(1, down[down.length - 1].t - down[0].t);
      return this.addSegment("typing_rhythm", ctx, {
        key_count: down.length,
        valid_key_count: down.length,
        repeat_key_count: 0,
        mean_dwell_ms: avg(dwell),
        median_dwell_ms: percentile(dwell, 50),
        p95_dwell_ms: percentile(dwell, 95),
        std_dwell_ms: std(dwell),
        mean_flight_ms: avg(flights),
        median_flight_ms: percentile(flights, 50),
        p95_flight_ms: percentile(flights, 95),
        std_flight_ms: std(flights),
        mean_down_down_ms: duration / down.length,
        p95_pause_ms: percentile(flights, 95),
        pause_count_gt_1500ms: flights.filter((v) => v > 1500).length,
        typing_speed_keys_per_sec: down.length / (duration / 1000),
        burst_count: flights.filter((v) => v < 120).length,
        backspace_key_count: down.filter((v) => v.keyClass === "backspace").length,
        delete_key_count: down.filter((v) => v.keyClass === "delete").length,
        modifier_usage_count: down.filter((v) => v.keyClass === "modifier").length,
        composition_used_flag: 0,
      });
    }

    flushPointer(ctx) {
      const pts = this.pointer.splice(0).filter((p) => p.type !== "touch");
      if (pts.length < 4) return null;
      const distances = pairDistances(pts);
      const velocities = pairVelocities(pts, distances);
      const dist = distances.reduce((a, b) => a + b, 0);
      const straight = Math.hypot(pts[pts.length - 1].x - pts[0].x, pts[pts.length - 1].y - pts[0].y);
      const duration = Math.max(1, pts[pts.length - 1].t - pts[0].t);
      return this.addSegment("pointer_movement", ctx, {
        point_count: pts.length,
        duration_ms: duration,
        total_distance_norm: dist,
        straight_line_distance_norm: straight,
        path_efficiency_ratio: straight / Math.max(dist, 0.00001),
        mean_velocity_norm_per_ms: avg(velocities),
        p95_velocity_norm_per_ms: percentile(velocities, 95),
        mean_acceleration: avg(deltas(velocities).map(Math.abs)),
        p95_acceleration: percentile(deltas(velocities).map(Math.abs), 95),
        mean_jerk: 0,
        direction_change_count: directionChanges(pts),
        curvature_mean: 0,
        curvature_p95: 0,
        hover_before_click_ms: 0,
        click_hold_ms: 0,
        double_click_interval_ms: 0,
        overshoot_count: 0,
      });
    }

    flushTouch(ctx) {
      const pts = this.touch.splice(0);
      if (pts.length < 4) return null;
      const distances = pairDistances(pts);
      const velocities = pairVelocities(pts, distances);
      const total = distances.reduce((a, b) => a + b, 0);
      const straight = Math.hypot(pts[pts.length - 1].x - pts[0].x, pts[pts.length - 1].y - pts[0].y);
      const duration = Math.max(1, pts[pts.length - 1].t - pts[0].t);
      const angle = Math.atan2(pts[pts.length - 1].y - pts[0].y, pts[pts.length - 1].x - pts[0].x);
      return this.addSegment("touch_gesture", ctx, {
        touch_point_count: pts.length,
        gesture_duration_ms: duration,
        touch_total_distance_norm: total,
        touch_straight_distance_norm: straight,
        touch_path_efficiency_ratio: straight / Math.max(total, 0.00001),
        touch_mean_velocity: avg(velocities),
        touch_p95_velocity: percentile(velocities, 95),
        touch_mean_pressure_bucket: Math.round(clamp(avg(pts.map((p) => p.pressure)), 0, 1) * 5),
        touch_contact_width_bucket_mode: Math.round(clamp(avg(pts.map((p) => p.width)) / 30, 0, 1) * 5),
        touch_contact_height_bucket_mode: Math.round(clamp(avg(pts.map((p) => p.height)) / 30, 0, 1) * 5),
        tap_duration_ms: total < 0.02 ? duration : 0,
        swipe_angle_bucket: Math.max(0, Math.min(7, Math.floor(((angle + Math.PI) / (2 * Math.PI)) * 8))),
        touch_direction_change_count: directionChanges(pts),
        multi_touch_overlap_count: 0,
      });
    }

    flushScroll(ctx) {
      const events = this.scrollEvents.splice(0);
      if (events.length < 2) return null;
      const start = events[0];
      const end = events[events.length - 1];
      const duration = Math.max(1, end.t - start.t);
      const yDistances = events.slice(1).map((event, idx) => Math.abs(event.top - events[idx].top) / this.maxScrollY());
      const velocities = yDistances.map((dist, idx) => dist / Math.max(events[idx + 1].t - events[idx].t, 1));
      const signed = events.slice(1).map((event, idx) => event.top - events[idx].top);
      return this.addSegment("scroll_behavior", ctx, {
        scroll_event_count: events.length,
        scroll_duration_ms: duration,
        scroll_distance_y_norm: yDistances.reduce((a, b) => a + b, 0),
        scroll_distance_x_norm: 0,
        mean_scroll_velocity: avg(velocities),
        p95_scroll_velocity: percentile(velocities, 95),
        scroll_direction_reversal_count: signChanges(signed),
        scroll_burst_count: velocities.filter((value) => value > avg(velocities) * 1.5).length,
        max_scroll_depth_norm: clamp(Math.max(...events.map((event) => event.top)) / this.maxScrollY()),
        scroll_to_click_delay_ms: this.lastClickAt === null ? 0 : Math.max(0, this.rel() - this.lastClickAt),
        scroll_idle_gap_p95_ms: percentile(deltas(events.map((event) => event.t)).map(Math.abs), 95),
      });
    }

    flushNavigation(ctx) {
      const events = this.navigationEvents.splice(0);
      if (events.length < 2) return null;
      const duration = Math.max(1, events[events.length - 1].t - events[0].t);
      const keyEvents = events.filter((event) => event.type === "key");
      const pointerEvents = events.filter((event) => ["pointer", "touch", "click"].includes(event.type));
      const scrollEvents = events.filter((event) => event.type === "scroll");
      const contexts = events.map((event) => event.context && event.context.contextKey).filter(Boolean);
      const uniqueContexts = [...new Set(contexts)];
      const fieldDwell = deltas(events.filter((event) => event.type === "focus").map((event) => event.t)).map(Math.abs);
      const switches = events.slice(1).filter((event, idx) => groupEventType(event.type) !== groupEventType(events[idx].type)).length;
      const pointerDistance = this.segments
        .filter((segment) => segment.behavior_family === "pointer_movement")
        .slice(-3)
        .reduce((sum, segment) => sum + Number(segment.feature_vector.total_distance_norm || 0), 0);
      const pointerStraight = this.segments
        .filter((segment) => segment.behavior_family === "pointer_movement")
        .slice(-3)
        .reduce((sum, segment) => sum + Number(segment.feature_vector.straight_line_distance_norm || 0), 0);
      return this.addSegment("ui_navigation_flow", ctx, {
        flow_event_count: events.length,
        flow_duration_ms: duration,
        key_event_count: keyEvents.length,
        valid_key_count: keyEvents.filter((event) => ["alpha", "digit", "whitespace"].includes(event.keyClass)).length,
        mouse_event_count: pointerEvents.length,
        mouse_movement_count: pointerEvents.filter((event) => event.type === "pointer").length,
        mouse_press_count: pointerEvents.filter((event) => event.type === "click").length,
        scroll_event_count: scrollEvents.length,
        field_transition_count: Math.max(0, uniqueContexts.length - 1),
        unique_field_count: uniqueContexts.length,
        field_sequence_entropy: entropy(contexts),
        field_revisit_count: contexts.length - uniqueContexts.length,
        field_backtrack_count: backtrackCount(contexts),
        mean_field_dwell_ms: avg(fieldDwell),
        p95_field_dwell_ms: percentile(fieldDwell, 95),
        mean_inter_field_gap_ms: avg(fieldDwell),
        p95_inter_field_gap_ms: percentile(fieldDwell, 95),
        long_inter_field_gap_count: fieldDwell.filter((value) => value > 1500).length,
        first_action_to_first_key_ms: firstDelta(events, "key"),
        key_mouse_switch_count: switches,
        key_fraction: keyEvents.length / Math.max(events.length, 1),
        text_changed_key_ratio: keyEvents.filter((event) => ["alpha", "digit"].includes(event.keyClass)).length / Math.max(keyEvents.length, 1),
        mean_dwell_ms: 0,
        median_dwell_ms: 0,
        p95_dwell_ms: 0,
        mean_flight_ms: 0,
        p95_flight_ms: 0,
        typing_speed_keys_per_sec: keyEvents.length / (duration / 1000),
        correction_key_count: keyEvents.filter((event) => ["backspace", "delete"].includes(event.keyClass)).length,
        correction_rate: keyEvents.filter((event) => ["backspace", "delete"].includes(event.keyClass)).length / Math.max(keyEvents.length, 1),
        modifier_usage_count: keyEvents.filter((event) => event.keyClass === "modifier").length,
        pointer_total_distance_norm: pointerDistance,
        pointer_straight_distance_norm: pointerStraight,
        pointer_path_efficiency_ratio: pointerStraight / Math.max(pointerDistance, 0.00001),
        pointer_mean_velocity_norm_per_ms: pointerDistance / duration,
        pointer_p95_velocity_norm_per_ms: pointerDistance / duration,
        pointer_direction_change_count: 0,
        name_key_fraction: fieldFraction(contexts, "beneficiary_name"),
        card_no_key_fraction: fieldFraction(contexts, "beneficiary_account"),
        cvc_key_fraction: fieldFraction(contexts, "pin"),
        expiry_key_fraction: 0,
        name_first_flag: contexts.findIndex((value) => String(value).includes("beneficiary_name")) <= contexts.findIndex((value) => String(value).includes("beneficiary_account")) ? 1 : 0,
        card_before_cvc_flag: 1,
        cvc_before_expiry_flag: 1,
      });
    }

    addSegment(family, ctx, featureVector) {
      if (!BEHAVIOR_FAMILIES.includes(family)) throw new Error(`Unknown PRAHARI behavior family: ${family}`);
      const context = normalizeContext(ctx);
      const now = this.rel();
      const duration = Number(featureVector.duration_ms || featureVector.gesture_duration_ms || featureVector.scroll_duration_ms || featureVector.flow_duration_ms || featureVector.field_focus_duration_ms || featureVector.total_form_time_ms || 1);
      const mask = featureMask(family, featureVector);
      const segment = {
        schema_version: "prahari.human_segment.v1",
        source_dataset: "live_demo",
        source_user_id: this.config.userId,
        source_session_id: this.config.sessionId,
        segment_id: `${this.config.sessionId}_${this.segments.length}_${family}`,
        behavior_family: family,
        segment_start_ms: Math.max(0, now - Math.max(duration, 1)),
        segment_end_ms: now,
        duration_ms: Math.max(duration, 1),
        surface_channel: family === "touch_gesture" ? "mobile_web" : this.config.surfaceChannel,
        input_method: family === "touch_gesture" ? "touch" : this.config.inputMethod,
        flow_family: context.flow_family,
        semantic_family: context.semantic_family,
        banking_channel: this.config.bankingChannel,
        feature_vector: featureVector,
        feature_mask: mask,
        feature_vector_version: "hb.features.v1",
        source_split: "live",
        label_type: "unknown",
      };
      this.segments.push(segment);
      this.notifyPlugins("onSegment", segment);
      this.config.onEvidence(this.segments);
      return segment;
    }

    buildEnvironmentSnapshot() {
      const nav = typeof navigator !== "undefined" ? navigator : {};
      const scr = typeof screen !== "undefined" ? screen : {};
      const now = new Date();
      return {
        user_id: this.config.userId,
        device_id_hash: this.config.environment.device_id_hash || this.config.sessionId,
        webdriver_flag: nav.webdriver ? 1 : 0,
        headless_flag: /HeadlessChrome/i.test(String(nav.userAgent || "")) ? 1 : 0,
        screen_resolution_bucket: scr.width && scr.height ? `${scr.width}x${scr.height}` : "unknown",
        browser_feature_entropy_bucket: 0,
        hour_of_day: now.getHours(),
        day_of_week: now.getDay(),
        ...this.config.environment,
      };
    }

    humanEvidenceFromSegmentScore(score) {
      const stream = score && score.stream ? score.stream : null;
      if (stream) {
        return {
          schema_version: "human_behavior.module_evidence.v1",
          module: "human_behavior",
          human_behavior_score: Number(stream.stream_risk || 0),
          source: "sdk_segments_stream_detector",
          stream,
          reason_codes: Array.isArray(stream.reason_codes) ? stream.reason_codes : ["none"],
        };
      }
      const evidence = score && Array.isArray(score.family_evidence) ? score.family_evidence : [];
      const maxScore = evidence.reduce((max, item) => Math.max(max, Number(item.anomaly_score || 0)), 0);
      return {
        schema_version: "human_behavior.module_evidence.v1",
        module: "human_behavior",
        human_behavior_score: maxScore,
        source: "sdk_family_evidence",
        reason_codes: ["family_score_aggregate"],
      };
    }

    async send() {
      if (!this.segments.length) return null;
      const body = await this.applyPluginPipeline("beforeSegments", { segments: this.segments.slice(-48) });
      const result = await this.transport.postJson(this.config.segmentsEndpoint, body);
      this.notifyPlugins("afterSegments", result, body);
      this.config.onEvidence(this.segments, result);
      return result;
    }

    async scoreAction(action = {}) {
      const ctx = contextFor({ dataset: { prahariContext: action.context_key || action.contextKey || "action.submit" } });
      this.flushPointer(ctx);
      this.flushTouch(ctx);
      this.flushScroll(ctx);
      this.flushNavigation(ctx);
      const mappedEvent = ACTION_TO_JOURNEY_EVENT[action.action_type] || action.journey_event || "transfer_submit";
      this.recordJourney(mappedEvent, { action_type: action.action_type || "unknown", channel: action.channel || this.config.bankingChannel });
      const humanScore = await this.send();
      const payload = {
        human_behavior: this.humanEvidenceFromSegmentScore(humanScore),
        environment: this.buildEnvironmentSnapshot(),
        journey: { events: this.journeyEvents.slice(-80) },
        action: {
          channel: action.channel || this.config.bankingChannel,
          ...action,
        },
      };
      const finalPayload = await this.applyPluginPipeline("beforeFinalRisk", payload);
      const result = await this.transport.postJson(this.config.finalRiskEndpoint, finalPayload);
      const decision = this.decisionHandler.apply(result && result.decision ? result.decision : result);
      this.notifyPlugins("afterDecision", decision, result);
      return result;
    }

    async runScenario(scenario) {
      if (!scenario || !Array.isArray(scenario.steps)) throw new Error("Scenario must include a steps array.");
      for (const step of scenario.steps) {
        if (step.type === "journey") this.recordJourney(step.event_type, step.attributes || {});
        if (step.type === "environment") this.setEnvironment(step.snapshot || {});
        if (step.type === "segment") this.addSegment(step.behavior_family, step.context || {}, step.feature_vector || {});
        if (step.type === "action") return this.scoreAction(step.action || {});
      }
      return null;
    }
  }

  function pairDistances(points) {
    const out = [];
    for (let i = 1; i < points.length; i++) out.push(Math.hypot(points[i].x - points[i - 1].x, points[i].y - points[i - 1].y));
    return out;
  }

  function pairVelocities(points, distances) {
    return distances.map((dist, idx) => dist / Math.max(points[idx + 1].t - points[idx].t, 1));
  }

  function deltas(values) {
    const out = [];
    for (let i = 1; i < values.length; i++) out.push(values[i] - values[i - 1]);
    return out;
  }

  function signChanges(values) {
    let count = 0;
    let previous = 0;
    for (const value of values) {
      const sign = Math.sign(value);
      if (sign && previous && sign !== previous) count += 1;
      if (sign) previous = sign;
    }
    return count;
  }

  function directionChanges(points) {
    if (points.length < 3) return 0;
    const angles = [];
    for (let i = 1; i < points.length; i++) angles.push(Math.atan2(points[i].y - points[i - 1].y, points[i].x - points[i - 1].x));
    return deltas(angles).filter((value) => Math.abs(value) > Math.PI / 4).length;
  }

  function groupEventType(type) {
    if (type === "key" || type === "input") return "keyboard";
    if (type === "pointer" || type === "touch" || type === "click") return "pointer";
    return type;
  }

  function backtrackCount(contexts) {
    let count = 0;
    for (let i = 2; i < contexts.length; i++) {
      if (contexts[i] === contexts[i - 2] && contexts[i] !== contexts[i - 1]) count += 1;
    }
    return count;
  }

  function firstDelta(events, type) {
    const first = events[0] ? events[0].t : 0;
    const found = events.find((event) => event.type === type);
    return found ? Math.max(0, found.t - first) : 0;
  }

  function fieldFraction(contexts, needle) {
    if (!contexts.length) return 0;
    return contexts.filter((value) => String(value).includes(needle)).length / contexts.length;
  }

  PrahariWebSDK.Contracts = Contracts;
  PrahariWebSDK.FetchTransport = FetchTransport;
  PrahariWebSDK.BrowserDecisionHandler = BrowserDecisionHandler;

  const root = rootWindow();
  root.PrahariWebSDK = PrahariWebSDK;
  root.PrahariHumanBehavior = PrahariWebSDK;
})();
