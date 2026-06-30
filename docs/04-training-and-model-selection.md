# Training And Model Selection

## Design Rule

The model choice followed the data shape:

- fixed tabular behavior segments: robust baselines and tree models;
- ordered behavior streams: tokenized sequence detector and supervised stream aggregator;
- environment/action rows: explainable tabular risk models;
- journey events: state-machine rules, Markov transition likelihood, and tabular classifier;
- final decision: transparent fusion policy, not a hidden neural net.

This was intentional. The problem did not provide enough natural full-system banking data to justify one large opaque end-to-end deep model.

## Human Behavior Individual Detectors

Individual detectors use a `FamilyScorerRegistry` with:

- user baseline when enough samples exist;
- population baseline fallback;
- robust median/MAD distance;
- covariance distance when sample size supports it;
- rule signals for impossible or strongly suspicious patterns;
- contrastive identity scoring for supported behavior families.

The behavior families are:

```text
typing_rhythm
pointer_movement
touch_gesture
scroll_behavior
field_hesitation
paste_autofill
correction_form_behavior
ui_navigation_flow
```

## Why Autoencoder Was Not The Only Final Choice

Autoencoders are useful when the model learns normal behavior and detects reconstruction error for abnormal behavior. But the final system needed multiple data types:

- one fixed vector per segment;
- variable session streams;
- categorical environment/action features;
- journey event sequences;
- business severity policy.

For fixed feature vectors and limited public data, robust baselines and tree models were more practical and easier to explain than forcing every detector into an autoencoder. For sequences, a stream model was still useful, but it operated on ordered behavior evidence tokens rather than raw page events.

## Stream Detector

Stream detector input is not raw browser events. It receives ordered tokens built from family evidence:

```text
family anomaly evidence -> token sequence -> stream risk
```

Token fields include:

- behavior family;
- flow family;
- semantic family;
- anomaly score bucket;
- confidence bucket;
- delta-time bucket;
- reason code.

Experiments included:

| Corpus | Rows | Model | AUC | EER | Recall @ 1% FPR |
|---|---:|---|---:|---:|---:|
| strict all-eight | 1,660 | normal-only Transformer stream detector | 0.8522 | 0.2373 | 0.4144 |
| strict all-eight | 1,660 | supervised stream aggregator | 1.0000 | 0.0000 | 1.0000 |
| filtered eight-only | 3,870 | normal-only Transformer stream detector | 0.6505 | 0.3574 | 0.1287 |
| filtered eight-only | 3,870 | supervised stream aggregator | 0.9189 | 0.1939 | 0.4913 |

The strict all-eight corpus includes SDK-simulated complete streams. The filtered corpus combines CyberSignature, banking_CA, and SDK streams, but many real/proxy sources do not contain all eight families.

## Environment Detector

Goal:

```text
Is the technical environment risky?
```

Model:

```text
rules + ExtraTreesClassifier + user environment baseline
```

Feature groups:

- IP intelligence;
- geo consistency;
- device fingerprint;
- browser/app integrity;
- session environment.

Final score:

```text
environment_score =
  0.45 * rule_score
  + 0.35 * ml_risk_probability
  + 0.20 * user_environment_drift_score
```

## Journey Detector

Goal:

```text
Is the sequence of actions inside the banking channel suspicious?
```

Model:

```text
state machine rules + Markov transition model + ExtraTreesClassifier + claimed-user journey baseline
```

It looks for:

- invalid transitions;
- multiple failed logins;
- repeated OTP failures;
- rare transitions;
- new beneficiary before transfer;
- profile/security change before transfer;
- claimed-user journey mismatch.

## Action Severity Detector

Goal:

```text
How risky is the current action if the account is compromised?
```

Model:

```text
severity taxonomy + ExtraTreesClassifier
```

Examples:

| Action | Severity idea |
|---|---|
| `balance_view` | low |
| `statement_view` | medium |
| `beneficiary_add` | high |
| `fund_transfer` | high |
| `upi_transfer` | critical |
| `password_reset` | critical |
| `upi_pin_reset` | critical |
| `device_bind` | critical |

## Final Fusion

The fusion engine is deterministic and inspectable.

Weighted base:

```text
0.30 * human_behavior_score
+ 0.25 * environment_score
+ 0.25 * journey_score
+ 0.20 * action_module_score
```

Then interaction boosts are added for high-risk combinations. This is important because a single score can be tolerable alone but dangerous in combination. Example:

```text
new device + critical action
proxy + critical action
multiple failed logins + transfer
human anomaly + new beneficiary transfer
```

Final decisions:

```text
ALLOW
MONITOR
STEP_UP
BLOCK_OR_HOLD
```

