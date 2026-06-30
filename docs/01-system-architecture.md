# System Architecture

## High-Level Flow

```mermaid
flowchart LR
  A["Banking website or app"] --> B["PRAHARI browser SDK"]
  B --> C["Human behavior segments"]
  C --> D["/score/segments"]
  D --> E["Human behavior evidence"]
  A --> F["Environment snapshot"]
  A --> G["Journey events"]
  A --> H["Action request"]
  E --> I["/score/final-risk"]
  F --> I
  G --> I
  H --> I
  I --> J["Final decision"]
  J --> K["Host website enforcement"]
```

## Module Boundary

PRAHARI is designed as a modular risk engine instead of one monolithic fraud model.

| Layer | Responsibility | Runtime owner |
|---|---|---|
| Browser SDK | Collect and aggregate first-party interaction events | Host website frontend |
| Segment scoring API | Score individual behavior families and behavior stream | PRAHARI backend |
| Environment detector | Score device/network/browser/session risk | PRAHARI backend |
| Journey detector | Score sequence/path risk inside the banking channel | PRAHARI backend |
| Action detector | Score current action severity and action fraud risk | PRAHARI backend |
| Final decision engine | Fuse module scores and return action decision | PRAHARI backend |
| Enforcement layer | Allow, monitor, step-up, hold, or block | Host banking app/server |

## Why Not One Model

A single end-to-end model would require a large, naturally collected, fully labeled banking dataset containing:

- user interaction streams;
- device and network signals;
- page/action journey;
- transaction/action metadata;
- fraud/genuine labels;
- cross-channel data for Internet Banking, Mobile Banking, UPI, and other digital channels.

That dataset was not available. The four-module design lets us train and evaluate each evidence source with the best available public or proxy data, then fuse the outputs through a transparent final decision engine.

## Final Decision Logic

The final decision engine uses weighted module scores plus interaction boosts.

Default weights:

| Score | Weight |
|---|---:|
| Human behavior | `0.30` |
| Environment | `0.25` |
| Journey | `0.25` |
| Action | `0.20` |

The engine then applies interaction boosts for combinations such as:

- new device plus critical action;
- proxy/VPN plus critical action;
- repeated authentication failures plus critical action;
- human anomaly plus first payment to a new beneficiary;
- journey anomaly plus new beneficiary transfer;
- human plus journey anomaly on sensitive action.

## Decision Semantics

| Decision | Meaning | Typical host action |
|---|---|---|
| `ALLOW` | Risk is low enough to proceed | Continue normal flow |
| `MONITOR` | Risk is elevated but not enough to interrupt | Continue but log/observe strictly |
| `STEP_UP` | Risk requires stronger verification | OTP, biometric, re-authentication, cooling period |
| `BLOCK_OR_HOLD` | Risk is high enough to stop or hold | Disable sensitive actions, hold transaction, lock session |

## Service Boundary After Refactor

The refactored code follows a simple adapter-service-contract split:

| Part | File | Role |
|---|---|---|
| Public contracts | `prahari_human_behavior/contracts.py` | Stable request/decision names and request models |
| Application service | `prahari_human_behavior/service.py` | Orchestrates scoring without HTTP concerns |
| HTTP adapter | `prahari_human_behavior/api.py` | FastAPI routes over the service |
| Browser SDK | `sdk/prahari-human-behavior.js` | Web collector and client-side scoring orchestrator |

The endpoint URLs remain stable:

```text
POST /score/segments
POST /score/final-risk
```

