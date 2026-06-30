# Metric Glossary

## AUC

Area Under the ROC Curve. Measures how well risk scores rank fraud/risky samples above genuine/normal samples across thresholds.

Higher is better.

Typical interpretation:

- `0.50`: random ranking;
- `0.80`: useful;
- `0.90+`: strong;
- `0.95+`: very strong, depending on dataset realism.

## EER

Equal Error Rate. The point where false accept rate and false reject rate are equal.

Lower is better.

For behavioral authentication, EER is useful because it balances:

- attackers accepted as genuine;
- genuine users rejected as suspicious.

## Precision At 1% FPR

Precision when the false positive rate is constrained to around 1%.

This asks:

```text
If the bank tolerates only about 1% false alarms, how many flagged cases are actually risky?
```

Higher is better.

## Recall At 1% FPR

Recall when the false positive rate is constrained to around 1%.

This asks:

```text
At a low false-positive operating point, how many risky sessions can the system catch?
```

Higher is better.

## Scenario Pass Rate

Full-system metric used in the PRAHARI scenario benchmark.

It checks whether each scenario received an acceptable decision. For example:

- clean genuine: `ALLOW` or `MONITOR`;
- stolen credentials transfer: `STEP_UP` or `BLOCK_OR_HOLD`;
- high-value suspicious flow: `STEP_UP` or `BLOCK_OR_HOLD`.

## Fraud Step-Up Or Block Rate

Percentage of fraud/risky sessions that received either:

- `STEP_UP`;
- `BLOCK_OR_HOLD`.

This matters because not every fraud scenario must be directly blocked. Some should be interrupted by stronger verification.

## Genuine Allow Or Monitor Rate

Percentage of genuine sessions that received either:

- `ALLOW`;
- `MONITOR`.

This tracks user experience. A good system should not block many genuine users.

