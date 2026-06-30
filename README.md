# PRAHARI SDK

PRAHARI is a behavioral-risk SDK for digital banking prototypes. It gives a banking website a browser collector, a scoring API, and a final decision engine that can return `ALLOW`, `MONITOR`, `STEP_UP`, or `BLOCK_OR_HOLD` for sensitive actions.

This repository is the integration package. It does not contain real banking credentials, real account data, or any Central Bank of India backend integration.

## What You Integrate

- Browser SDK: `sdk/prahari-human-behavior.js`
- Scoring API: `prahari_human_behavior/api.py`
- Runtime model artifacts:
  - `artifacts/family_scorers/`
  - `artifacts/stream_model/`
  - `artifacts/remaining_modules/`

The browser SDK collects first-party interaction signals, sends aggregated behavior segments to the API, then asks the API for a fused final decision whenever the website performs a login, payment, beneficiary, device, PIN, or account-change action.

## Install And Run API

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -e ".[dev]"
python3 scripts/serve.py
```

Default API URL:

```text
http://127.0.0.1:8877
```

Health check:

```bash
curl http://127.0.0.1:8877/health
```

The response should show all runtime artifacts as `true`.

## Add Browser SDK

Copy or serve this file from the banking website:

```text
sdk/prahari-human-behavior.js
```

Load it before the banking app starts:

```html
<script src="/prahari-human-behavior.js"></script>
<script>
  window.prahari = new window.PrahariWebSDK({
    baseUrl: "http://127.0.0.1:8877",
    userId: "customer_001",
    sessionId: crypto.randomUUID(),
    bankingChannel: "internet_banking",
    environment: {
      new_device_flag: 0
    },
    onDecision: (decision) => {
      if (decision.decision === "ALLOW") return;
      if (decision.decision === "MONITOR") return console.log("PRAHARI monitor", decision);
      if (decision.decision === "STEP_UP") return showStepUpVerification(decision);
      if (decision.decision === "BLOCK_OR_HOLD") return blockOrHoldSession(decision);
    }
  }).attach(document);
</script>
```

## Mark Website Context

Add `data-prahari-context` to important inputs. The SDK uses these context keys to understand where a behavior happened.

```html
<input data-prahari-context="login.user_id" />
<input data-prahari-context="login.password" type="password" />
<input data-prahari-context="login.otp" />
<input data-prahari-context="transfer.amount" />
<input data-prahari-context="transfer.beneficiary_account" />
<input data-prahari-context="upi.pin" type="password" />
```

Useful built-in context keys:

```text
login.user_id
login.password
login.otp
login.pin
transfer.amount
transfer.beneficiary_name
transfer.beneficiary_account
transfer.vpa
transfer.remarks
upi.pin
upi.collect
upi.qr
action.submit
page.generic
```

Mark sensitive controls so the default demo handler can disable them on `BLOCK_OR_HOLD`:

```html
<button data-prahari-sensitive="true">Transfer Funds</button>
```

## Score Sensitive Actions

Call `scoreAction` when the user attempts a meaningful banking action.

Login:

```js
const result = await window.prahari.scoreAction({
  channel: "internet_banking",
  action_type: "login"
});
```

UPI transfer:

```js
const result = await window.prahari.scoreAction({
  channel: "upi",
  action_type: "upi_transfer",
  amount: 45000,
  new_beneficiary_flag: 1,
  first_payment_to_beneficiary_flag: 1,
  amount_percentile_for_user: 0.98
});
```

High-risk account change:

```js
const result = await window.prahari.scoreAction({
  channel: "internet_banking",
  action_type: "password_reset",
  recent_device_change_flag: 1
});
```

Expected output shape:

```js
{
  human_behavior: { human_behavior_score: 0.64 },
  environment: { environment_score: 0.20 },
  journey: { journey_score: 0.30 },
  action: { action_module_score: 0.82 },
  decision: {
    decision: "STEP_UP",
    final_risk_score: 0.82,
    reason_codes: ["critical_action"]
  }
}
```

## Enforce Decisions

PRAHARI returns a decision. The host banking website must enforce it.

```js
function applyPrahariDecision(result) {
  const decision = result.decision.decision;

  if (decision === "ALLOW") {
    return submitBankingAction();
  }

  if (decision === "MONITOR") {
    logRiskEvent(result);
    return submitBankingAction();
  }

  if (decision === "STEP_UP") {
    return showOtpOrBiometricChallenge(result);
  }

  if (decision === "BLOCK_OR_HOLD") {
    return holdTransactionAndLockSensitiveActions(result);
  }
}
```

For real deployment, never rely only on browser-side blocking. The server that performs the banking action must also check the PRAHARI decision before completing the action.

## API Contract

`POST /score/segments`

Called by the browser SDK. It receives aggregated human-behavior segments and returns individual-family evidence plus stream-level risk.

`POST /score/final-risk`

Called by the browser SDK when an action is attempted. It receives:

- `human_behavior`: output from `/score/segments`
- `environment`: device, browser, IP, time, and integrity snapshot
- `journey.events`: normalized website action sequence
- `action`: current banking action request

It returns the final fused decision.

## Plugin Hooks

Use plugins when the host website needs to add audit traces, custom environment attributes, or custom telemetry without changing SDK internals.

```js
const sdk = new window.PrahariWebSDK({
  baseUrl: "http://127.0.0.1:8877",
  plugins: [{
    name: "audit-trace",
    onSegment(segment) {
      console.debug("PRAHARI segment", segment.behavior_family);
    },
    beforeFinalRisk(payload) {
      payload.action.request_id = window.currentRequestId;
      return payload;
    },
    afterDecision(decision) {
      console.debug("PRAHARI decision", decision.decision);
    }
  }]
}).attach(document);
```

Supported plugin hooks:

```text
onSegment(segment, sdk)
beforeSegments(payload, sdk)
afterSegments(result, payload, sdk)
beforeFinalRisk(payload, sdk)
afterDecision(decision, result, sdk)
```

## Test

```bash
python3 -m pytest tests/test_public_sdk_contract.py tests/test_sdk_full_orchestration_js.py
```
