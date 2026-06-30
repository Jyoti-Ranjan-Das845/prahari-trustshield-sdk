# Datasets And Preprocessing

## Core Constraint

The main research constraint was data. We did not have a single real production banking dataset containing all four PRAHARI modules across Internet Banking, Mobile Banking, UPI, and other channels.

The solution was to use a dataset strategy:

1. Keep the final runtime architecture banking-specific.
2. Use open datasets for the closest available behavior or risk signal.
3. Clearly mark proxy datasets as proxy evidence.
4. Avoid claiming public CBI/UPI production-grade SOTA where no such dataset exists locally.
5. Prepare the SDK so first-party banking logs can later replace proxy data.

## Dataset Acceptance Rule

A dataset was useful if it satisfied at least one condition:

- It directly represented banking or payment interaction.
- It represented a core behavior family such as typing, pointer, touch, scroll, correction, or field flow.
- It represented environment, journey, or action risk in a way that could train the non-human modules.
- It had enough rows and labels to evaluate a detector.

Datasets were rejected or reserved when they required unavailable private access, had no usable raw behavior stream, or would force synthetic-only claims.

## Main Open Datasets Used

| Dataset | Main contribution | Usable size in workspace | Caveat |
|---|---|---:|---|
| CyberSignature KMT | Payment-form typing, mouse, field hesitation, correction, UI flow | 1,760 labeled payment-form instances; 88 users | Banking-adjacent card-payment form, not live UPI/internet banking |
| banking_CA / KeystrokeMouse-TZ | Internet-banking simulated keyboard/mouse/scroll/UI-flow attack data | 450 simulated attack rows; 23,079 keystroke rows; 316,358 mouse rows | Simulated attacks, not production fraud |
| CMU DSL Keystroke | Fixed-password typing benchmark | 8,160 evaluated rows | Desktop typing benchmark only |
| KeyRecs | Fixed/free text typing and correction behavior | 19,788 typing claims; 774 correction claims | Non-banking typing data |
| KLiCKe TypingTests | Large correction/backspace proxy | 8,998 evaluated claims | Large but weaker for banking correction |
| Balabit Mouse Dynamics | Desktop pointer behavior benchmark | 816 public-label test sessions | Full benchmark remained difficult |
| SapiMouse | Pointer movement benchmark | 738 evaluated claims | Mouse-only |
| DFL Mouse Dynamics | Pointer movement benchmark | 128 claims in safe-readable subset | Subset only due ZIP/materialization issues |
| Touchalytics | Mobile touch and scroll proxy | 4,132 touch-stroke rows; scroll aggregates | Mobile proxy, not banking-specific |
| ITE Typing | Text-entry auto-input and correction proxy | 173,820 held-out sections | Proxy for paste/autofill/correction |
| Mozilla Autofill | Semantic field context | 8,992 HTML field rows | Field context, not behavior anomaly |
| Figshare HMI | UI-flow/field hesitation proxy | 832 evaluated claims | UI interaction proxy |
| DUX | Field hesitation/correction stress proxy | 831 field rows; 13 correction rows | Weak/small proxy |
| Web Bot Detection | Pointer automation proxy | 60 evaluated rows | Bot proxy only |
| Africa IP Reputation | Environment risk proxy | 10,000 balanced rows in prepared training file | IP reputation proxy |
| Credit card fraud dataset | Action-risk proxy | 50,492 prepared action rows | Card-payment fraud, not UPI bank transfer |

## Preprocessing Philosophy

Each dataset had a different raw structure. The preprocessing goal was to normalize them into PRAHARI-compatible rows, not to force all datasets into the same raw schema.

The key normalized units were:

| Unit | Used by | Required fields |
|---|---|---|
| Human behavior segment | Individual family scorers | family, user, session, context, time, feature vector, label type |
| Human behavior stream | Stream detector | ordered family evidence tokens per session |
| Environment row | Environment detector | IP/device/browser/session features and label |
| Journey row | Journey detector | normalized event list and journey features |
| Action row | Action detector | channel, action type, amount/risk features and label |
| Full session row | End-to-end evaluation | human, environment, journey, action, expected decision, label |

## Human Dataset Preprocessing

### CyberSignature KMT

Raw JSON contained keyboard and mouse events in a payment form. It was converted into:

- `typing_rhythm` rows from key press/release timing;
- `pointer_movement` rows from mouse trajectories;
- `field_hesitation` rows from field focus/dwell timing;
- `correction_form_behavior` rows from text change and correction patterns;
- `ui_navigation_flow` rows from ordered field and action sequence.

It became the strongest banking-adjacent form dataset.

### banking_CA

This dataset was valuable because it is explicitly internet-banking related. It was used for:

- typing rhythm;
- pointer movement;
- scroll behavior;
- UI navigation flow.

The simulated attack table was useful for prototype evaluation, but not treated as production fraud ground truth.

### CMU DSL, KeyRecs, KLiCKe, ITE

These datasets expanded coverage for text behavior:

- CMU DSL: typing identity verification;
- KeyRecs: typing rhythm and real correction behavior;
- KLiCKe: large web typing/correction proxy;
- ITE: auto-input/correction proxy for paste/autofill-like behavior.

### Touchalytics

Touchalytics supplied mobile touch behavior and vertical gesture/scroll proxies. It helped keep mobile/UPI coverage in scope even without a true UPI interaction dataset.

## Remaining Three Module Preprocessing

### Environment

The environment training data was prepared as a tabular risk file:

```text
data/real/remaining_modules/environment_ip_reputation.csv
```

Prepared rows: `10,000`

Label counts:

- normal: `5,000`
- risky: `5,000`

Features included IP intelligence, geo consistency, device fingerprint, browser integrity, and session environment.

### Journey

The journey dataset was built from CyberSignature KMT payment-form sessions:

```text
data/real/remaining_modules/journey_cybersignature_kmt.parquet
```

Prepared rows: `1,760`

Label counts:

- genuine: `880`
- impostor/risky: `880`

It converted form interaction sequence into normalized journey events and dynamic `journey_feature__...` columns.

### Action

The action dataset used a credit-card fraud table converted into PRAHARI action-risk rows:

```text
data/real/remaining_modules/action_credit_card_fraud.csv
```

Prepared rows: `50,492`

Label counts:

- normal: `50,000`
- fraud: `492`

Action metadata was enriched with PRAHARI action taxonomy fields such as severity tier, amount percentiles, card-not-present flag, and action family.

## Why Synthetic Data Was Not The Main Claim

Synthetic SDK sessions were used only where we needed strict all-eight-family stream coverage. They were useful to test wiring and full-family sequence behavior, but they were not treated as the main proof of real-world fraud detection.

The documentation separates:

- real/open dataset training;
- banking-adjacent proxy training;
- synthetic SDK coverage tests.

This avoids overclaiming.

