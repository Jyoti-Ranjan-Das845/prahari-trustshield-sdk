# Problem And Solution

## Official Problem

The hackathon problem is titled `AI-Driven Behavioral Authentication for Digital Banking`.

The official page describes the required system as an AI-driven behavioral authentication system for digital banking channels, including:

- Internet Banking
- Mobile Banking
- UPI Platforms
- Other Digital Banking Channels

The stated goals include:

- Differentiate legitimate and suspicious users.
- Implement behavior-based risk scoring.
- Identify behavioral patterns during login to digital channels.
- Prevent account takeover and digital fraud.
- Implement AI-enabled behavior-based authentication.
- Harden the login process after unsuccessful login attempts.

Source: https://www.mnnit.ac.in/hackathon2026/index.php?page=problem

## Why This Is Not Just Login Fraud

Login behavior matters because it is the first gate into the account. But account takeover and digital fraud often happen after login:

- A genuine password can be entered by an attacker.
- A user can pass OTP because the attacker has social-engineered it.
- A session can be hijacked after successful authentication.
- A new beneficiary, UPI PIN reset, device binding, or high-value transfer can be the actual fraud event.

Therefore PRAHARI treats login as one checkpoint, not the whole system.

## PRAHARI Solution In One Sentence

PRAHARI is a service-agnostic behavioral-risk SDK and scoring API that continuously collects human interaction signals, combines them with environment, journey, and action risk, and returns a final decision for the host banking system to enforce.

## What The SDK Does

The browser SDK:

1. Attaches to the banking app.
2. Listens to first-party browser events such as key, input, paste, pointer, touch, scroll, focus, blur, click, and submit.
3. Aggregates raw events into behavior segments.
4. Sends segments to the scoring API.
5. Calls the final risk API when the website attempts a meaningful action.
6. Emits a final decision to the host website.

The SDK can run across all banking service screens where it is loaded. Login and UPI examples are examples only, not limits.

## Why The System Is Four Modules

Behavioral authentication fails when one signal is forced to answer every question. PRAHARI separates the problem into four evidence modules:

| Module | Question answered | Example signals |
|---|---|---|
| Human Behavior | How is the user physically interacting? | typing rhythm, pointer motion, touch, paste/autofill, field hesitation |
| Environment | Where and from what technical environment is the session operating? | device, IP, VPN/proxy, headless browser, geo drift |
| Journey | What sequence of actions is the user taking inside the site/app? | failed login retries, OTP failures, password reset before transfer |
| Action Severity | How dangerous is the current action if the account is compromised? | UPI transfer, beneficiary add, password reset, device binding |

The final decision engine fuses the four modules into:

```text
ALLOW / MONITOR / STEP_UP / BLOCK_OR_HOLD
```

## What The Host Banking Website Must Do

PRAHARI does not replace the banking website. The website still owns:

- authentication UI;
- banking services;
- transaction execution;
- OTP or step-up challenge;
- actual block or hold enforcement.

PRAHARI returns the risk decision. The host system enforces the decision.

For demo, the SDK can disable `data-prahari-sensitive` elements on `BLOCK_OR_HOLD`, but production enforcement must happen server-side.

