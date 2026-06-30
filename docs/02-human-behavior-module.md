# Human Behavior Module

## Goal

The Human Behavior module answers:

```text
Does the way this user is interacting look normal for the claimed user, current context, and current flow?
```

It does not decide final blocking by itself. It produces `human_behavior_score`, family evidence, stream evidence, confidence, and reason codes.

## Service-Agnostic Collection

The SDK is not tied to login or UPI. It attaches once to the host page:

```js
const sdk = new window.PrahariWebSDK({ baseUrl }).attach(document);
```

After that, it collects behavior anywhere the app renders:

- login;
- dashboard;
- account summary;
- statement view;
- beneficiary setup;
- fund transfer;
- UPI payment;
- UPI PIN reset;
- device binding;
- password reset;
- limit change;
- profile update;
- card actions;
- any other digital banking service.

The host website calls `scoreAction(...)` at meaningful action checkpoints.

## Context Design

Raw behavior is not enough. The same behavior can mean different things in different places. For example, fast typing in remarks is different from fast entry into an OTP/PIN field.

PRAHARI keeps three context levels:

| Context key | Purpose | Examples |
|---|---|---|
| `banking_channel` | Which banking channel is active | `internet_banking`, `upi`, `mobile_banking` |
| `flow_family` | What task flow the user is inside | `login`, `payment_entry`, `payee_setup`, `step_up_code` |
| `semantic_family` | What kind of field/action emitted the behavior | `password_entry`, `amount_entry`, `recipient_entry`, `confirm_submit` |

Example field tags:

```html
<input data-prahari-context="login.password" />
<input data-prahari-context="transfer.amount" />
<input data-prahari-context="upi.pin" />
```

If a field is not tagged, the SDK still collects generic behavior, but the model receives less semantic clarity.

## Eight Active Behavior Families

| Family | What it captures | Why it matters |
|---|---|---|
| `typing_rhythm` | dwell time, flight time, typing speed, pauses, backspace/modifier usage | Login, OTP, PIN-like entry, amount/remarks entry |
| `pointer_movement` | mouse path, velocity, acceleration, direction changes, click context | Internet banking and desktop web navigation |
| `touch_gesture` | touch path, pressure bucket, contact size, swipe/tap timing | Mobile banking and UPI |
| `scroll_behavior` | scroll depth, velocity, bursts, reversals, scroll-to-click delay | Statements, transaction review, beneficiary lists |
| `field_hesitation` | focus duration, time to first input, pause/revisit behavior | Suspicious uncertainty around sensitive fields |
| `paste_autofill` | paste event count, bulk input, input without keydown, password-manager-like signals | Scripted fill, copy-paste, autofill patterns |
| `correction_form_behavior` | delete count, correction rate, correction bursts, late edits | Human typing correction vs scripted or stressed behavior |
| `ui_navigation_flow` | field order, field entropy, key/mouse mix, backtracking, flow timing | Whole-task interaction pattern beyond one raw signal |

`device_motion` was considered but reserved because raw accelerometer/gyroscope data was not locally available in a reliable open dataset.

## Raw Events To Segments

The SDK listens to:

- `keydown`, `keyup`;
- `focus`, `blur`;
- `beforeinput`, `input`, `paste`;
- `pointermove`, `pointerdown`, `pointerup`;
- `click`, `submit`;
- `scroll`, `popstate`.

It does not send every raw event directly. Instead, it aggregates events into behavior segments:

```text
raw browser events -> family feature vector -> segment -> /score/segments
```

Each segment includes:

- `behavior_family`;
- `feature_vector`;
- `feature_mask`;
- `surface_channel`;
- `input_method`;
- `flow_family`;
- `semantic_family`;
- `banking_channel`;
- `source_user_id`;
- `source_session_id`;
- timing fields.

## Individual Family Scoring

Individual behavior-family scoring uses a family scorer registry:

- user-specific baselines when enough user data exists;
- population baselines as fallback;
- robust median/MAD distance;
- covariance distance where enough samples exist;
- rule-based anomaly boosts for obvious impossible patterns;
- contrastive identity models for supported families.

Output per segment:

- `anomaly_score`;
- `confidence`;
- `reason_codes`;
- `baseline_level`;
- latency.

## Stream Scoring

Individual segments do not tell the full story. The stream detector looks at the order of behavior-family evidence across a session.

Each scored family segment becomes a token containing:

- behavior family;
- flow family;
- semantic family;
- delta-time bucket;
- anomaly score bucket;
- confidence bucket;
- primary reason code.

The stream detector uses:

- rule templates;
- Markov transition fallback;
- causal Transformer stream model in the broader training experiments;
- promoted supervised stream aggregator for available labeled stream data.

The runtime artifact currently used by the API is:

```text
artifacts/stream_model/
```

## Human Module Output

The SDK converts `/score/segments` output into:

```json
{
  "schema_version": "human_behavior.module_evidence.v1",
  "module": "human_behavior",
  "human_behavior_score": 0.74,
  "source": "sdk_segments_stream_detector",
  "reason_codes": ["multiple_medium_anomalies"]
}
```

This is passed into `/score/final-risk` with environment, journey, and action data.

