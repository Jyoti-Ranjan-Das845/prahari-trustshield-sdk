# Evaluation And Limitations

## Full-System Test Set

The full-system evaluation composes complete sessions from real module-level datasets. It is an assembled adversarial benchmark, not a naturally collected four-module banking dataset.

Rows: `350`

- Fraud rows: `200`
- Genuine rows: `150`

## Full-System Metrics

| Metric | Score |
|---|---:|
| AUC | `0.9353` |
| EER | `14.58%` |
| Precision at 1% FPR | `99.11%` |
| Recall at 1% FPR | `55.50%` |
| Scenario pass rate | `85.71%` |
| Fraud step-up/block rate | `85.00%` |
| Fraud direct block rate | `50.50%` |
| Genuine allow/monitor rate | `88.00%` |

## Scenario Results

| Scenario | Rows | Label | Mean risk | Pass rate |
|---|---:|---:|---:|---:|
| `clean_genuine` | 50 | 0 | 0.2731 | 1.0000 |
| `new_beneficiary_velocity` | 50 | 1 | 0.7328 | 0.7800 |
| `pin_reset_then_transfer` | 50 | 1 | 0.9015 | 1.0000 |
| `risky_environment_low_risk_action` | 50 | 0 | 0.4325 | 0.6000 |
| `session_hijack_after_login` | 50 | 1 | 0.6300 | 0.6200 |
| `stolen_credentials_upi_transfer` | 50 | 1 | 0.9575 | 1.0000 |
| `trusted_high_value_genuine` | 50 | 0 | 0.5371 | 1.0000 |

## Remaining Three Module Scores

| Module | Model | Test rows | AUC | EER | Precision @ 1% FPR | Recall @ 1% FPR |
|---|---|---:|---:|---:|---:|---:|
| Environment | rules + ExtraTrees + user baseline | 3,000 | 0.9998 | 0.23% | 1.0000 | 0.9973 |
| Journey | state machine + Markov + ExtraTrees | 1,144 | 0.9840 | 5.32% | 0.9973 | 0.8273 |
| Action | severity taxonomy + ExtraTrees | 15,148 | 0.9796 | 6.74% | 0.6098 | 0.8446 |

## Representative Human Behavior Scores

| Behavior / Dataset | Rows | AUC | EER | Note |
|---|---:|---:|---:|---|
| CMU typing expanded enrollment | 8,160 | 0.9951 | 2.30% | Strong typing benchmark, protocol caveat |
| KeyRecs typing | 19,788 | 0.9628 | 9.37% | Real typing dataset |
| banking_CA typing | 135 | 0.9930 | 4.44% | Simulated internet-banking attack proxy |
| DFL safe-readable pointer BiGRU | 128 | 0.9681 | 5.21% | Pointer subset, not full DFL/Balabit SOTA |
| banking_CA pointer | 135 | 0.9641 | 6.11% | Simulated internet-banking attack proxy |
| Touchalytics touch aggregate | 54 | 0.9877 | 3.70% | Mobile touch proxy |
| Touchalytics scroll aggregate | 64 | 0.9844 | 6.25% | Mobile scroll proxy |
| Figshare HMI field hesitation | 832 | 0.9945 | 2.88% | UI-flow proxy |
| ITE paste/autofill proxy | 173,820 | 0.9887 | 4.41% | Auto-input proxy, not exact fraud |
| KeyRecs correction behavior | 774 | 0.9694 | 6.85% | Real correction proxy |
| CyberSignature correction expanded | 1,056 | 0.9081 | 15.51% | Banking-adjacent payment-form context |
| CyberSignature UI flow | 1,056 | 0.9808 | 6.31% | Payment-form flow |
| banking_CA UI flow | 135 | 1.0000 | 0.00% | Simulated attack evidence; do not overclaim |

## What The Scores Mean

The system is strong at:

- catching clear risky environment patterns;
- scoring high-risk actions;
- detecting certain journey anomalies;
- using human behavior families as separate evidence;
- escalating many fraud scenarios to step-up or block.

The system is weaker at:

- subtle session hijack scenarios;
- risky environment with low-risk action, because interruption should be conservative;
- exact UPI/mobile banking behavior due missing real public UPI datasets;
- strict all-eight-family real stream training, because no open real dataset contains all eight behavior families together.

## Do Not Overclaim

Do not claim:

- trained on real CBI production data;
- trained on true live UPI fraud logs;
- exact production SOTA across all banking channels;
- one universal model that solves behavioral authentication.

Correct claim:

```text
PRAHARI is a proof-of-concept behavioral-risk SDK trained and evaluated on open public datasets, banking-adjacent datasets, and composed full-system benchmarks, with clear module boundaries so first-party banking data can replace proxy evidence later.
```

## Production Gaps

Before real deployment, a bank would need:

- first-party interaction logs from actual internet-banking, mobile-banking, and UPI flows;
- production fraud/genuine labels;
- privacy and consent review;
- server-side enforcement integration;
- calibration against bank risk appetite;
- drift monitoring and periodic retraining;
- model governance and audit logs;
- adversarial abuse testing.

