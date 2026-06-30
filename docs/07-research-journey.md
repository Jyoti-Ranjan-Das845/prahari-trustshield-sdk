# Research Journey

This file records how the design evolved. It is intentionally written as a research narrative so future readers understand why the final architecture looks the way it does.

## Phase 1: Start From The Problem, Not The Model

The problem statement asked for behavioral authentication across digital banking channels. The first temptation was to choose a model family immediately, such as autoencoders or LightGBM.

That was premature.

The real question was:

```text
What behaviors are observable across Internet Banking, Mobile Banking, UPI, and other digital banking channels, and what risk decision should they support?
```

This led to the first design decision:

- do not make a standalone website as the core solution;
- make an SDK plus backend scoring API;
- let any banking website/app integrate it without changing its business UI.

## Phase 2: Understand Behavioral Authentication

The early discussion explored:

- autoencoders;
- LSTM autoencoders;
- sequence modeling;
- user-specific baselines;
- drift and adaptive training;
- trusted sessions;
- context-aware behavior.

The important conclusion was:

```text
Behavior is not one raw event. It is a contextual pattern over a field, flow, device, and session.
```

That is why the SDK does not send raw keystrokes as the final model input. It aggregates events into behavior families and attaches context.

## Phase 3: Close The Behavior Scope

The behavior space was too open at first. We could keep adding signals forever:

- typing;
- mouse;
- touch;
- scroll;
- device motion;
- paste;
- field order;
- journey events;
- environment;
- transaction details.

To make the prototype buildable, the project separated four spaces:

1. Human behavior.
2. Environment.
3. Journey.
4. Action severity.

Inside human behavior, eight active families were finalized:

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

`device_motion` was reserved because it is important for mobile/UPI but data-gated.

## Phase 4: Dataset Reality Check

The hardest constraint was dataset availability.

We wanted:

- banking-specific;
- cross-channel;
- context-rich;
- user/session-labeled;
- fraud/genuine labeled;
- enough rows for training;
- enough diversity for stream behavior.

No single public dataset had that.

So the strategy became:

- use CyberSignature and banking_CA for banking-adjacent/payment/internet-banking behavior;
- use CMU, KeyRecs, KLiCKe, ITE, Touchalytics, Balabit, SapiMouse, DFL, Figshare HMI, and Mozilla Autofill for behavior-specific training/proxies;
- use IP reputation, CyberSignature-derived journey rows, and credit-card fraud proxy rows for the remaining three modules;
- document every caveat.

This avoided the bad path of pretending synthetic data was real banking data.

## Phase 5: Model Choice Became Data-Driven

Autoencoders were initially attractive because anomaly detection fits behavioral authentication. But the final data was not one homogeneous stream.

The final model choices were pragmatic:

- robust baselines and tree models for fixed behavior vectors;
- stream token model for ordered behavior evidence;
- rules plus ExtraTrees for environment and action risk;
- state-machine plus Markov plus ExtraTrees for journey;
- transparent weighted fusion for the final decision.

This made the system easier to explain and easier to wire into a banking prototype.

## Phase 6: Full SDK Instead Of A Demo-Only Page

The project then moved from model research to integration design.

A demo website alone would not answer the hackathon problem well, because a bank needs something it can plug into existing channels. Therefore the deliverable became:

- browser SDK;
- backend scoring API;
- model artifacts;
- final decision engine;
- sandbox/demo integration;
- README for developer use;
- docs explaining the research and dataset story.

## Phase 7: Refactor Into Contracts And Service

Before publishing, the SDK package was refactored:

- public contracts moved to `contracts.py`;
- orchestration moved to `service.py`;
- FastAPI became an adapter;
- browser SDK gained plugin hooks;
- README became integration-focused;
- training reports and raw data stayed out of the SDK package.

This makes the repository shareable with a teammate who needs to integrate it into a banking website.

## Current Honest Claim

The final claim is:

```text
PRAHARI is a behavioral-risk SDK and scoring API for digital banking prototypes. It combines human interaction, environment, journey, and action-risk evidence to return transparent risk decisions. It is trained and evaluated on open and banking-adjacent datasets, with explicit caveats where exact production banking data is unavailable.
```

That claim is strong enough for a POC and honest enough for technical review.

