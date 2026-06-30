# SDK Runtime And Integration

## What Gets Installed

The integration package contains:

- `sdk/prahari-human-behavior.js`: browser-side collector and client orchestrator;
- `prahari_human_behavior/api.py`: FastAPI scoring API;
- `prahari_human_behavior/service.py`: scoring orchestration service;
- `prahari_human_behavior/contracts.py`: request/decision contracts;
- `artifacts/family_scorers/`: individual behavior scorers;
- `artifacts/stream_model/`: stream behavior model;
- `artifacts/remaining_modules/`: environment, journey, and action models.

## Attach Once, Use Everywhere

The SDK is service-agnostic. It should be attached once to the banking app:

```js
const sdk = new window.PrahariWebSDK({
  baseUrl: "http://127.0.0.1:8877",
  userId: "customer_001",
  sessionId: crypto.randomUUID(),
  bankingChannel: "internet_banking"
}).attach(document);
```

After attaching, it collects behavior across all screens and services where the JavaScript runtime is active.

## Field Context Tags

Context tags improve model clarity.

```html
<input data-prahari-context="login.user_id" />
<input data-prahari-context="login.password" type="password" />
<input data-prahari-context="login.otp" />
<input data-prahari-context="transfer.amount" />
<input data-prahari-context="transfer.beneficiary_account" />
<input data-prahari-context="upi.pin" type="password" />
```

Context tags are not limited to these examples. Add tags to every important service field when possible.

## Action Scoring

The website should call `scoreAction(...)` when an action is attempted.

Examples:

```js
await sdk.scoreAction({
  channel: "internet_banking",
  action_type: "login"
});
```

```js
await sdk.scoreAction({
  channel: "upi",
  action_type: "upi_transfer",
  amount: 45000,
  new_beneficiary_flag: 1,
  first_payment_to_beneficiary_flag: 1
});
```

```js
await sdk.scoreAction({
  channel: "internet_banking",
  action_type: "password_reset",
  recent_device_change_flag: 1
});
```

## The Two Main Endpoints

### `POST /score/segments`

Called by the SDK to score human behavior segments.

Input:

```json
{
  "segments": [
    {
      "segment_id": "session_1_0_typing_rhythm",
      "behavior_family": "typing_rhythm",
      "feature_vector": {
        "key_count": 8,
        "mean_dwell_ms": 90
      }
    }
  ]
}
```

Output:

```json
{
  "family_evidence": [],
  "stream": {
    "stream_risk": 0.74,
    "reason_codes": ["multiple_medium_anomalies"]
  }
}
```

### `POST /score/final-risk`

Called when a meaningful action is attempted.

Input:

```json
{
  "human_behavior": {"human_behavior_score": 0.74},
  "environment": {"new_device_flag": 1, "is_vpn": 0},
  "journey": {"events": [{"event_type": "login_success", "timestamp_ms": 100}]},
  "action": {"channel": "upi", "action_type": "upi_transfer", "amount": 45000}
}
```

Output:

```json
{
  "decision": {
    "decision": "STEP_UP",
    "final_risk_score": 0.81,
    "reason_codes": ["human_plus_journey_anomaly_on_sensitive_action"]
  }
}
```

## Enforcement Contract

PRAHARI returns the decision. The host website/backend enforces it.

```js
function handleDecision(result) {
  const decision = result.decision.decision;

  if (decision === "ALLOW") return submitAction();
  if (decision === "MONITOR") return submitAndLogRisk(result);
  if (decision === "STEP_UP") return showStepUpChallenge(result);
  if (decision === "BLOCK_OR_HOLD") return holdOrBlockAction(result);
}
```

Client-side enforcement is useful for demos. Production enforcement must happen server-side before money movement or account security changes are finalized.

## Plugin Hooks

The browser SDK supports plugins:

```js
const sdk = new window.PrahariWebSDK({
  baseUrl,
  plugins: [{
    name: "audit-trace",
    onSegment(segment) {},
    beforeSegments(payload) { return payload; },
    afterSegments(result, payload) {},
    beforeFinalRisk(payload) { return payload; },
    afterDecision(decision, result) {}
  }]
}).attach(document);
```

Use plugins for:

- request ID enrichment;
- audit logging;
- custom environment attributes;
- telemetry;
- integration-specific trace propagation.

