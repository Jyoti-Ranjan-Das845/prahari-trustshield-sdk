from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def run_node(script: str) -> None:
    subprocess.run(["node", "-e", script], cwd=ROOT, check=True)


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is required for SDK JavaScript checks.")
def test_sdk_contracts_and_collectors_emit_all_eight_behavior_families() -> None:
    script = r"""
const fs = require('fs');
let now = 1000;
const listeners = {};
global.window = {
  innerWidth: 1200,
  innerHeight: 800,
  addEventListener(type, handler) { listeners[type] = handler; },
  dispatchEvent() {}
};
global.document = {
  addEventListener(type, handler) { listeners[type] = handler; },
  documentElement: { scrollTop: 0, scrollHeight: 2400, clientHeight: 800 },
  body: { scrollTop: 0, scrollHeight: 2400, clientHeight: 800 },
  querySelectorAll() { return []; }
};
global.crypto = { randomUUID: () => 'session-test' };
global.performance = { now: () => (now += 37) };
global.fetch = async () => ({ json: async () => ({ family_evidence: [], stream: { stream_risk: 0.12, reason_codes: ['none'] } }) });
eval(fs.readFileSync('sdk/prahari-human-behavior.js', 'utf8'));

const expected = [
  'typing_rhythm',
  'pointer_movement',
  'touch_gesture',
  'scroll_behavior',
  'field_hesitation',
  'paste_autofill',
  'correction_form_behavior',
  'ui_navigation_flow',
];
const contracts = window.PrahariWebSDK.Contracts;
if (JSON.stringify(contracts.behaviorFamilies) !== JSON.stringify(expected)) {
  throw new Error(`unexpected behavior families: ${JSON.stringify(contracts.behaviorFamilies)}`);
}

const emitted = [];
const sdk = new window.PrahariWebSDK({
  userId: 'u1',
  sessionId: 's1',
  onEvidence: (segments) => emitted.splice(0, emitted.length, ...segments),
});

const userField = { dataset: { prahariContext: 'login.user_id' }, value: '' };
sdk.onFocus({ target: userField });
for (const key of ['a', 'b', 'c', 'd', 'Backspace', 'e']) {
  sdk.onKeyDown({ target: userField, key });
  sdk.onKeyUp({ target: userField, key });
}
userField.value = 'abc';
sdk.onInput({ target: userField, inputType: 'insertText' });
sdk.onBlur({ target: userField });

const passwordField = { dataset: { prahariContext: 'login.password' }, value: '' };
sdk.onFocus({ target: passwordField });
passwordField.value = 'secret-value';
sdk.onInput({ target: passwordField, inputType: 'insertReplacementText' });
sdk.onBlur({ target: passwordField });

for (let i = 0; i < 8; i++) {
  sdk.onPointer({ target: userField, pointerType: 'mouse', clientX: 100 + i * 12, clientY: 120 + i * 8, pressure: 0 });
}
sdk.onClick({ target: { dataset: { prahariContext: 'page.generic' } } });

for (let i = 0; i < 8; i++) {
  sdk.onPointer({ target: userField, pointerType: 'touch', clientX: 200 + i * 7, clientY: 240 + i * 9, pressure: 0.4, width: 12, height: 14 });
}
sdk.flushTouch({ flow_family: 'payment_confirm', semantic_family: 'confirm_submit', contextKey: 'action.submit' });

for (let i = 0; i < 6; i++) {
  document.documentElement.scrollTop += 80;
  sdk.onScroll({ target: document });
}
sdk.flushScroll({ flow_family: 'general_navigation', semantic_family: 'nav_select', contextKey: 'page.generic' });
sdk.flushNavigation({ flow_family: 'payment_entry', semantic_family: 'amount_entry', contextKey: 'transfer.amount' });

const families = new Set(emitted.map((segment) => segment.behavior_family));
for (const family of expected) {
  if (!families.has(family)) throw new Error(`missing emitted family: ${family}`);
}
for (const segment of emitted) {
  if (!segment.feature_mask || !Array.isArray(segment.feature_mask.observed)) {
    throw new Error(`missing feature mask for ${segment.behavior_family}`);
  }
  if (!segment.schema_version) throw new Error(`missing segment schema for ${segment.behavior_family}`);
}
"""
    run_node(script)


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is required for SDK JavaScript checks.")
def test_sdk_scores_final_risk_and_invokes_decision_handler() -> None:
    script = r"""
const fs = require('fs');
let now = 1000;
const calls = [];
global.window = {
  innerWidth: 1200,
  innerHeight: 800,
  addEventListener() {},
  dispatchEvent() {}
};
global.document = {
  addEventListener() {},
  documentElement: { scrollTop: 0, scrollHeight: 2400, clientHeight: 800 },
  body: { scrollTop: 0, scrollHeight: 2400, clientHeight: 800 },
  querySelectorAll() { return []; }
};
global.crypto = { randomUUID: () => 'session-test' };
global.performance = { now: () => (now += 41) };
global.fetch = async (url, opts) => {
  const body = opts && opts.body ? JSON.parse(opts.body) : {};
  calls.push({ url, body });
  if (String(url).endsWith('/score/segments')) {
    return { json: async () => ({
      family_evidence: [{ behavior_family: 'typing_rhythm', anomaly_score: 0.71 }],
      stream: { stream_risk: 0.74, reason_codes: ['multiple_medium_anomalies'] },
    }) };
  }
  if (String(url).endsWith('/score/final-risk')) {
    return { json: async () => ({
      human_behavior: body.human_behavior,
      environment: { environment_score: 0.66, reason_codes: ['new_device'] },
      journey: { journey_score: 0.61, reason_codes: ['multiple_failed_login_attempts'] },
      action: { action_module_score: 0.82, reason_codes: ['first_payment_to_new_beneficiary'] },
      decision: {
        schema_version: 'prahari.final_decision.v1',
        decision: 'STEP_UP',
        final_risk_score: 0.81,
        reason_codes: ['human_plus_journey_anomaly_on_sensitive_action'],
      },
    }) };
  }
  throw new Error(`unexpected URL ${url}`);
};
eval(fs.readFileSync('sdk/prahari-human-behavior.js', 'utf8'));

let decisionSeen = null;
const sdk = new window.PrahariWebSDK({
  baseUrl: 'https://prahari.example',
  userId: 'u1',
  sessionId: 's1',
  bankingChannel: 'upi',
  environment: { is_vpn: 1, new_device_flag: 1 },
  onDecision: (decision) => { decisionSeen = decision; },
});
sdk.recordJourney('login_start');
sdk.recordJourney('credential_submit');
sdk.recordJourney('login_fail');
sdk.addSegment('typing_rhythm', { flow_family: 'login', semantic_family: 'password_entry', contextKey: 'login.password' }, {
  key_count: 8,
  valid_key_count: 8,
  repeat_key_count: 0,
  mean_dwell_ms: 90,
  median_dwell_ms: 88,
  p95_dwell_ms: 120,
  std_dwell_ms: 10,
  mean_flight_ms: 140,
  median_flight_ms: 135,
  p95_flight_ms: 210,
  std_flight_ms: 30,
  mean_down_down_ms: 230,
  p95_pause_ms: 300,
  pause_count_gt_1500ms: 0,
  typing_speed_keys_per_sec: 4.1,
  burst_count: 1,
  backspace_key_count: 0,
  delete_key_count: 0,
  modifier_usage_count: 0,
  composition_used_flag: 0,
});

sdk.scoreAction({
  channel: 'upi',
  action_type: 'upi_transfer',
  amount: 45000,
  new_beneficiary_flag: 1,
  first_payment_to_beneficiary_flag: 1,
}).then((result) => {
  if (!decisionSeen || decisionSeen.decision !== 'STEP_UP') throw new Error('decision callback not invoked');
  if (calls.length !== 2) throw new Error(`expected two backend calls, got ${calls.length}`);
  const finalCall = calls[1];
  if (!finalCall.url.endsWith('/score/final-risk')) throw new Error('missing final-risk call');
  if (finalCall.body.human_behavior.human_behavior_score !== 0.74) throw new Error('human score not forwarded');
  if (finalCall.body.environment.new_device_flag !== 1) throw new Error('environment not forwarded');
  if (finalCall.body.journey.events.length < 3) throw new Error('journey events not forwarded');
  if (finalCall.body.action.action_type !== 'upi_transfer') throw new Error('action not forwarded');
  if (result.decision.decision !== 'STEP_UP') throw new Error('unexpected result decision');
}).catch((err) => {
  console.error(err);
  process.exit(1);
});
"""
    run_node(script)


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is required for SDK JavaScript checks.")
def test_sdk_plugins_can_observe_and_enrich_scoring_pipeline() -> None:
    script = r"""
const fs = require('fs');
let now = 1000;
const calls = [];
const pluginEvents = [];
global.window = {
  innerWidth: 1200,
  innerHeight: 800,
  addEventListener() {},
  dispatchEvent() {}
};
global.document = {
  addEventListener() {},
  documentElement: { scrollTop: 0, scrollHeight: 2400, clientHeight: 800 },
  body: { scrollTop: 0, scrollHeight: 2400, clientHeight: 800 },
  querySelectorAll() { return []; }
};
global.crypto = { randomUUID: () => 'session-test' };
global.performance = { now: () => (now += 41) };
global.fetch = async (url, opts) => {
  const body = opts && opts.body ? JSON.parse(opts.body) : {};
  calls.push({ url, body });
  if (String(url).endsWith('/score/segments')) {
    return { json: async () => ({
      family_evidence: [{ behavior_family: 'typing_rhythm', anomaly_score: 0.51 }],
      stream: { stream_risk: 0.52, reason_codes: ['plugin_test'] },
    }) };
  }
  if (String(url).endsWith('/score/final-risk')) {
    if (body.action.plugin_trace_id !== 'plugin-001') {
      throw new Error('plugin did not enrich final-risk payload');
    }
    return { json: async () => ({
      decision: {
        schema_version: 'prahari.final_decision.v1',
        decision: 'MONITOR',
        final_risk_score: 0.52,
        reason_codes: ['plugin_test'],
      },
    }) };
  }
  throw new Error(`unexpected URL ${url}`);
};
eval(fs.readFileSync('sdk/prahari-human-behavior.js', 'utf8'));

const sdk = new window.PrahariWebSDK({
  baseUrl: 'https://prahari.example',
  userId: 'u1',
  sessionId: 's1',
  plugins: [{
    name: 'audit-plugin',
    onSegment(segment) {
      pluginEvents.push(`segment:${segment.behavior_family}`);
    },
    beforeFinalRisk(payload) {
      pluginEvents.push('beforeFinalRisk');
      payload.action.plugin_trace_id = 'plugin-001';
      return payload;
    },
    afterDecision(decision) {
      pluginEvents.push(`decision:${decision.decision}`);
    },
  }],
});

sdk.addSegment('typing_rhythm', { flow_family: 'login', semantic_family: 'password_entry', contextKey: 'login.password' }, {
  key_count: 8,
  valid_key_count: 8,
  repeat_key_count: 0,
  mean_dwell_ms: 90,
  median_dwell_ms: 88,
  p95_dwell_ms: 120,
  std_dwell_ms: 10,
  mean_flight_ms: 140,
  median_flight_ms: 135,
  p95_flight_ms: 210,
  std_flight_ms: 30,
  mean_down_down_ms: 230,
  p95_pause_ms: 300,
  pause_count_gt_1500ms: 0,
  typing_speed_keys_per_sec: 4.1,
  burst_count: 1,
  backspace_key_count: 0,
  delete_key_count: 0,
  modifier_usage_count: 0,
  composition_used_flag: 0,
});

sdk.scoreAction({ channel: 'internet_banking', action_type: 'login' }).then(() => {
  for (const expected of ['segment:typing_rhythm', 'beforeFinalRisk', 'decision:MONITOR']) {
    if (!pluginEvents.includes(expected)) throw new Error(`missing plugin event ${expected}`);
  }
  if (calls.length !== 2) throw new Error(`expected two backend calls, got ${calls.length}`);
}).catch((err) => {
  console.error(err);
  process.exit(1);
});
"""
    run_node(script)
