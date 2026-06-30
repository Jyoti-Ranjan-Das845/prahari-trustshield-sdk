# PRAHARI Docs Agent Map

This folder explains the PRAHARI SDK from problem statement to final implementation. Use it as the project memory for agents, reviewers, and teammates.

## Reading Order

1. `00-problem-and-solution.md`
   - Start here for the hackathon problem, why behavioral authentication is needed, and what PRAHARI proposes.

2. `01-system-architecture.md`
   - Explains the four-module design: Human Behavior, Environment, Journey, Action Severity, and the final decision engine.

3. `02-human-behavior-module.md`
   - Details the eight human behavior families, raw event collection, context tagging, segment scoring, stream scoring, and why the SDK is service-agnostic.

4. `03-datasets-and-preprocessing.md`
   - Tracks the dataset constraint, the open datasets used, what each dataset contributed, and what preprocessing converted them into PRAHARI-compatible training rows.

5. `04-training-and-model-selection.md`
   - Explains the model choices for individual behavior detectors, stream detector, environment detector, journey detector, action detector, and final fusion.

6. `05-evaluation-and-limitations.md`
   - Lists module-level and full-system scores, test-set results, scenario pass rates, and limitations that must not be overclaimed.

7. `06-sdk-runtime-and-integration.md`
   - Practical integration guide for a banking website: where the SDK attaches, what it collects, what endpoints are called, and who enforces the final action.

8. `07-research-journey.md`
   - Narrative of how the design evolved: initial assumptions, failed paths, dataset constraints, architecture pivots, and final decisions.

9. `reference/metric-glossary.md`
   - Defines metrics such as AUC, EER, Precision at 1% FPR, Recall at 1% FPR, and scenario pass rate.

10. `reference/source-index.md`
   - Source URLs and local report paths used to build the documentation.

## Fast Context

PRAHARI solves AI-driven behavioral authentication for digital banking. The official problem scope includes Internet Banking, Mobile Banking, UPI Platforms, and other Digital Banking Channels. The requested capabilities include behavior-based risk scoring, distinguishing legitimate and suspicious users, detecting login behavior patterns, preventing account takeover and fraud, and hardening login after failed attempts.

The implemented SDK is not limited to login or UPI. It attaches once to the host banking app, collects interaction behavior across all services where the page is active, and lets the host call `scoreAction(...)` at every meaningful action checkpoint.

## Core Runtime Flow

```text
Browser events
  -> PRAHARI Web SDK collectors
  -> behavior segments
  -> POST /score/segments
  -> human behavior evidence and stream risk
  -> POST /score/final-risk with environment, journey, and action
  -> final decision: ALLOW, MONITOR, STEP_UP, BLOCK_OR_HOLD
  -> host banking website enforces the decision
```

## Important Caveats

- There is no public, exact, production-grade CBI/UPI/internet-banking behavioral fraud dataset in this workspace.
- The system uses real open datasets and banking-adjacent proxies where exact data is unavailable.
- Synthetic SDK streams were used for strict all-eight-family stream coverage, but the documentation separates synthetic evidence from real/proxy open datasets.
- The prototype is a proof of concept. Real banking deployment would require first-party banking logs, server-side enforcement, privacy review, and production calibration.

