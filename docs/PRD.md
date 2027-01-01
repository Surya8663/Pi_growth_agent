# Product Requirements Document: Pi Growth Agent

| Field | Detail |
| :--- | :--- |
| **Product Name** | Pi Growth Agent |
| **Document Status** | Draft v1.1 — Prototype Specification |
| **Authoring Role** | Senior Fintech Product Manager & Agentic AI Architect |
| **Inspiration / Context** | Independent Agentic AI prototype inspired by Paytm Pi Commerce |
| **Data & Integration Mode** | Synthetic merchant/ad/payment datasets with simulated Payment & Advertising APIs |
| **Target Audience** | Internal Product Management Review & Engineering Architecture Alignment |

> **Evidence & Assumptions Discipline:**  
> This PRD specifies an **independent pre-build prototype**. All numeric KPIs, latency targets, and cost thresholds in this document are **Proposed Targets** for prototype evaluation, **not measured production results**. No internal Paytm metrics, proprietary capabilities, or confirmed product gaps are cited or fabricated; any reference to existing merchant commerce/payment capabilities is explicitly marked as an **[Unverified Assumption]** based on general market patterns for merchant payment-and-commerce platforms.

---

## 1. Product Overview

**Pi Growth Agent** is an Agentic AI decision-support and campaign-optimization copilot for small and medium-sized merchants (SMBs). It bridges the gap between **digital advertising performance** (impressions, clicks, leads, ad spend) and **verified payment outcomes** (settled transactions, refunds, net order value, and unit contribution).

Small merchants typically manage ad platforms (e.g., Meta Ads, Google Ads) and payment/POS settlements in separate silos. As a result, they optimize for vanity metrics like clicks or raw leads rather than actual settled revenue and unit profitability. Pi Growth Agent ingests simulated ad-platform telemetry and simulated payment-gateway/QR/checkout settlement events, performs **strictly scoped attribution using verified campaign identifiers**, diagnoses margin-eroding spend, and proposes **explainable, human-approved budget and campaign actions**.

### Core Design Principles
1. **Verified Attribution Only (No UTM-Only Attribution):** Never assume all merchant payments originate from advertising. **UTM parameters alone are not verified attribution.** Payments are attributed to ads only through validated signed attribution tokens (`pi_attr_token`) or trusted server-side payment-link/QR mappings, backed by merchant ownership, campaign validity, transaction status, attribution window, and duplicate checks. Remaining payments are explicitly separated into **Confirmed Organic** vs. **Unattributed** revenue.
2. **Attributed vs. Incremental Clarity:** Optimize around **Contribution After Ads** while clearly distinguishing **Ad-Attributed Revenue** (observed via verified attribution) from **Causally Incremental Revenue** (true lift over a baseline/counterfactual).
3. **Human-in-the-Loop (HITL) & Server-Side Financial Control:** The agent never autonomously modifies live or simulated ad budgets, pauses campaigns, or shifts spend. Every budget modification requires **explicit merchant approval** verified by **deterministic server-side policy validation and approval checks independently of the LLM**.
4. **Simulation-First Architecture:** Built on deterministic synthetic data generators and simulated Payment & Advertising APIs so attribution logic, bounded agentic planning, guardrails, and cost controls can be rigorously evaluated without touching live merchant funds.

---

## 2. Problem Statement

Small merchants running digital acquisition campaigns face four compounding operational problems:

1. **Disconnected Ad & Payment Silos:** Ad dashboards report clicks, leads, and platform-pixel conversions, while payment settlements live in separate merchant dashboards or bank statements. Merchants cannot easily see which campaigns produced *settled, non-refunded* payments.
2. **False Attribution & Inflated ROAS:** Without verified campaign-to-payment linking, merchants either over-credit ads for organic/repeat store sales, trust easily spoofed/stripped UTM tags, or rely on platform-reported conversions that ignore payment failures, drop-offs, and refunds.
3. **Margin Blindness:** A campaign with a seemingly healthy gross ROAS (e.g., 3.0x) can still lose money once product cost (COGS), payment gateway/MDR fees, discounts, and return/refund rates are factored in.
4. **Lack of Actionable Bandwidth:** SMB owners lack dedicated performance marketers. Even when data exists, translating multi-channel metrics into daily budget decisions is too time-consuming and error-prone.

---

## 3. Target Merchant Personas

### Persona A: The Omnichannel D2C / Boutique Retailer ("Aarav's Apparel")
- **Profile:** 1–5 staff, ₹3L–₹15L monthly GMV, sells via an online storefront/payment links and a physical store.
- **Ad Spend:** ₹25,000–₹1,00,000/month across Meta and Google Search.
- **Pain Points:** High return/refund rates on certain SKUs make "high-ROAS" ad sets unprofitable; offline/repeat UPI payments pollute naive revenue comparisons.
- **Primary Need:** SKU/campaign-level net contribution visibility and clear recommendations to pause or cap margin-negative ad sets.

### Persona B: The Local Service & Appointment SMB ("Meera's Wellness Studio")
- **Profile:** Solo or small-team service provider (salon, clinic, coaching), ₹1.5L–₹6L monthly revenue.
- **Ad Spend:** ₹10,000–₹40,000/month on local lead-gen and click-to-WhatsApp/payment-link ads.
- **Pain Points:** Pays for cheap leads (low CPL) that never complete booking deposits; struggles to tell which ad creative drives actual paid appointments.
- **Primary Need:** Connecting lead-gen campaigns to verified deposit/booking payments so budget shifts toward high-conversion creatives.

### Persona C: The High-Volume Food / Quick-Order Merchant ("Vikram's Kitchen")
- **Profile:** Cloud kitchen or local QSR, ₹5L–₹20L monthly GMV, thin unit margins (12%–20% contribution margin before ads).
- **Ad Spend:** ₹30,000–₹80,000/month on hyperlocal awareness and promo campaigns.
- **Pain Points:** Thin margins leave zero room for wasted CPC; needs rapid alerts when CPA exceeds unit margin thresholds.
- **Primary Need:** Automated daily profit-and-spend digests with one-click (explicitly approved) budget caps.

---

## 4. Existing Product Capabilities vs. Proposed Enhancements

Because this is an independent prototype inspired by Paytm Pi Commerce without access to internal Paytm product documentation or telemetry, no confirmed product gaps are claimed. The baseline capabilities below are marked as **[Unverified Assumption]** where they reflect assumed capabilities of a general merchant commerce & payment platform.

| Capability Domain | Assumed Baseline Capabilities `[Unverified Assumption]` | Proposed Pi Growth Agent Enhancements |
| :--- | :--- | :--- |
| **Payments & Settlements** | `[Unverified Assumption]` Merchant receives QR, payment-link, and online checkout settlements with basic transaction history and refund tracking. | Ingests simulated payment settlement events, validates transaction status (`SETTLED`), and separates **Ad-Attributed**, **Confirmed Organic**, and **Unattributed** settlements. |
| **Commerce / Catalog** | `[Unverified Assumption]` Basic catalog/SKU listing, order management, and merchant dashboard reporting. | Adds merchant-configured **unit economics inputs** (COGS %, payment MDR %, fulfillment/discount rules) to compute **Contribution Before Ads**, **Contribution After Ads**, and **Contribution Margin %**. |
| **Digital Advertising** | `[Unverified Assumption]` Merchants run ads externally (Meta/Google) or via basic self-serve promotion tools with platform-level click/spend reporting. | Integrates simulated Ad Platform APIs (campaigns, ad sets, impressions, clicks, leads, spend) into a unified data model alongside payment settlements. |
| **Attribution** | `[Unverified Assumption]` Relies on ad-platform pixels, manual promo codes, or basic UTM tags without unified settlement-level verification. | Enforces **Verified Attribution**: requires validated signed attribution tokens (`pi_attr_token`) or trusted payment-link mappings, merchant ownership checks, campaign validation, attribution windows, and deduplication. **UTM parameters alone are rejected as unverified.** |
| **Optimization & Actions** | `[Unverified Assumption]` Static dashboards; merchants manually interpret metrics and edit ad budgets in external ad managers. | **Bounded Agentic AI Loop** plans tool calls, evaluates evidence, answers natural-language queries, proposes budget changes, validates policies server-side, executes only after explicit merchant approval, and monitors post-action outcomes. |

---

## 5. Product Objectives and Non-Goals

### 5.1 Product Objectives (Proposed Prototype Targets)
- **O1 — Verified Three-Way Revenue Separation:** Achieve 100% deterministic separation between **Ad-Attributed**, **Confirmed Organic**, and **Unattributed** payments in the simulated environment.
- **O2 — Unit-Profitability Visibility:** Compute accurate campaign-level CTR, CPC, CPL, CPA, Gross/Net ROAS, Contribution Before Ads, Contribution After Ads, and Contribution Margin % across synthetic multi-channel datasets.
- **O3 — Safe, Bounded Agentic Decision Support:** Deliver natural-language Q&A and explainable budget-reallocation recommendations via a bounded planning loop, achieving 100% compliance with **server-side policy validation** and the **explicit merchant approval** gate.
- **O4 — Cost-Efficient AI Execution:** Keep per-merchant monthly AI inference cost low enough to remain viable for SMB unit economics (proposed target: < ₹50 / ~$0.60 per active merchant/month in simulated token accounting).

### 5.2 Non-Goals (Out of Scope for Prototype)
- **NG1 — Autonomous Spend Execution:** The agent will *never* auto-adjust live or simulated budgets, bids, or campaign statuses without explicit merchant approval.
- **NG2 — Live Production Integrations:** No live Paytm, Meta, Google, or bank API credentials or real merchant PII/PCI data will be used.
- **NG3 — Probabilistic / Cross-Device Fingerprinting:** No third-party cookie tracking, device fingerprinting, or unverified probabilistic attribution that guesses which walk-in payments came from ads.
- **NG4 — Creative Asset Generation:** Generating ad images/videos is out of scope for the MVP (the agent evaluates creative *performance*, not media production).
- **NG5 — Full Accounting / Tax Filing:** Contribution metrics are operational decision metrics, not a GAAP/GST-compliant statutory accounting ledger.

---

## 6. Functional Requirements

| ID | Requirement | Description | Priority |
| :--- | :--- | :--- | :--- |
| **FR-01** | **Synthetic Data & Simulated API Connectors** | Provide simulated Payment Gateway API (orders, settlements, partial/full refunds, MDR fees) and simulated Ad Platform API (campaigns, ad sets, impressions, clicks, leads, spend) with deterministic seeding. | P0 |
| **FR-02** | **Verified Attribution & Three-Bucket Classification** | Attribute a payment to a campaign *only* when all checks pass: (1) validated `pi_attr_token` or trusted server-side payment-link/QR mapping (**UTMs alone are insufficient**), (2) merchant ownership match, (3) valid active campaign, (4) `SETTLED` transaction status, (5) within attribution window, and (6) duplicate prevention by `transaction_id`. Classify remaining settled payments into **Confirmed Organic** (verified non-ad channel/POS/repeat tag) or **Unattributed** (missing/expired/invalid metadata). | P0 |
| **FR-03** | **Metric & Contribution Engine** | Deterministically compute CTR, CPC, CPL, CPA, Gross ROAS, Net ROAS, **Contribution Before Ads**, **Contribution After Ads**, **Contribution Margin %**, and **Incremental Contribution** (when counterfactual/baseline data exists), avoiding double-counting of discounts or refunds. | P0 |
| **FR-04** | **Natural-Language Merchant Interaction** | Allow merchants to ask natural-language questions (e.g., *"Why did my profit drop this week?"*) and receive answers grounded strictly in verified tool outputs. | P0 |
| **FR-05** | **Agent Planning & Dynamic Tool Selection** | Implement a bounded agent loop that decomposes merchant queries or diagnostic triggers into a step plan, dynamically selects deterministic tools, evaluates evidence, handles missing data, and replans when needed. | P0 |
| **FR-06** | **Persistent Agent & Workflow State** | Persist merchant unit-economics profiles, conversation/plan state, pending approval records, and post-action evaluation state across sessions keyed by `merchant_id`. | P0 |
| **FR-07** | **Explainable Recommendation Cards** | Generate structured recommendations stating: target campaign, proposed action (e.g., max 25% budget adjustment), rationale grounded in verified metrics, and projected margin impact. | P0 |
| **FR-08** | **Explicit Merchant Approval & Server-Side Policy Gate** | Present every budget modification as a pending action requiring explicit merchant confirmation (`Approve` / `Reject` / `Modify Cap`). Independently of the LLM, deterministic server-side code must validate all policy rules and verify the signed approval event before executing any simulated Ad API write. | P0 |
| **FR-09** | **Result Evaluation & Outcome Monitoring** | After an approved budget change executes, automatically monitor subsequent simulated performance windows to compare realized CPA, Net ROAS, and Contribution After Ads against projected expectations. | P0 |
| **FR-10** | **Append-Only Audit Log** | Record every agent plan, tool call, diagnosis, server-side policy check, merchant approval/rejection, and simulated API mutation in an **append-only audit log** with timestamps and before/after budget states. | P0 |
| **FR-11** | **What-If Budget Simulator** | Let merchants preview projected CPA and Contribution After Ads across budget scenarios before approving a change. | P1 |
| **FR-12** | **Merchant Feedback Learning** | Incorporate structured rejection reasons into future threshold tuning and proposal ranking. | P1 |
| **FR-13** | **Automated Digest & Alerting** | Generate scheduled daily/weekly profit-and-ad-spend summaries and threshold alerts (e.g., CPA > pre-ad unit contribution). | P2 |

### 6.1 Edge-Case, Data Quality & Failure Handling Rules
- **Zero-Denominator Metric Handling:** When Impressions = 0 (CTR), Clicks = 0 (CPC), Verified Leads = 0 (CPL), Verified Paid Orders = 0 (CPA), Ad Spend = 0 (ROAS), or Net Attributed Revenue = 0 (Contribution Margin %), deterministic tools must return `null` / `"N/A"` with a `ZERO_DENOMINATOR` status flag—never `Infinity`, `NaN`, or a misleading `0%`.
- **Partial Refunds:** Deduct only the refunded amount from Gross Attributed Sales to arrive at Net Attributed Revenue. Adjust variable COGS proportionally only for returned physical goods (configurable per merchant profile) and retain non-refundable MDR where applicable. Partially refunded orders still count as paid orders unless 100% refunded/cancelled.
- **Missing Cost Inputs:** If COGS %, MDR %, or fulfillment cost inputs are missing, do not silently invent defaults. The agent must prompt the merchant for missing inputs or explicitly label output as `INCOMPLETE_COST_DATA` (reporting Gross/Net ROAS while withholding Contribution Margin).
- **Stale Data:** Track `last_synced_at` for both simulated Ad and Payment feeds. If data exceeds the freshness threshold (e.g., > 2 hours intraday or > 24 hours daily), mark metrics `STALE`, surface a freshness warning, and block new budget-change proposals until refreshed.
- **Tool Failure Handling:** Wrap simulated API calls in bounded retries with exponential backoff. If a tool fails persistently, return a structured error (`TOOL_UNAVAILABLE`) so the agent explains the gap to the merchant rather than guessing or proceeding with partial data.

---

## 7. Non-Functional Requirements

| Category | Requirement (Proposed Targets for Prototype) |
| :--- | :--- |
| **Determinism & Accuracy** | Financial and metric calculations (CTR, CPC, CPL, CPA, ROAS, Contribution metrics) must be computed by deterministic code tools, never by LLM arithmetic. Tolerance for calculation discrepancy: **0%**. |
| **Latency** | Dashboard metric aggregation: **< 500 ms** (p95 on synthetic dataset). Bounded agent recommendation generation: **< 6 s** (p95). Interactive Q&A response: **< 4 s** (p95). |
| **Reliability & Idempotency** | Simulated payment webhook ingestion and approved budget-mutation execution must be idempotent (keyed by `event_id` / `approval_id`) to prevent double-counting or duplicate budget edits. |
| **Observability** | 100% of agent runs must log model tier, token counts, tool calls, replan count, latency, and server-side policy check outcomes. |
| **Data Isolation** | Multi-tenant logical isolation by `merchant_id` across all queries, persistent state stores, and simulated API calls. |
| **Accessibility & Clarity** | Recommendations must use plain business language and clearly distinguish **Ad-Attributed**, **Confirmed Organic**, and **Unattributed** revenue. |

---

## 8. Agentic AI Workflow

Pi Growth Agent uses a **bounded, tool-grounded Agentic AI execution loop** (`max_steps = 6`, `max_replans = 2`) backed by persistent state, deterministic computation, and an independent server-side policy & HITL approval gate.

```mermaid
flowchart TD
    A["1. Scheduled Trigger or Merchant NL Query"] --> B["2. Load Persistent State & Triage Filter"]
    B -->|"Healthy & No Query"| Z["Log Healthy State (Zero LLM Call)"]
    B -->|"Query or Anomaly Detected"| C["3. Planner: Decompose Goal & Select Next Tool"]
    C --> D["4. Execute Deterministic Tool (Attribution / Metrics / Costs / History)"]
    D --> E{"5. Evaluate Evidence (Step <= 6?)"}
    E -->|"Tool Error / Stale / Missing Inputs"| F{"Replan <= 2?"}
    F -->|"Yes"| C
    F -->|"No / Unresolved"| G["Degrade Gracefully: Explain Gap or Request Cost Input"]
    E -->|"Sufficient Verified Evidence"| H["6. Synthesize Answer or Budget Proposal"]
    H --> I{"Budget Change Proposed?"}
    I -->|"No (Q&A Only)"| J["Return Grounded Answer & Update State"]
    I -->|"Yes"| K["7. Server-Side Policy Validator (Independent of LLM)"]
    K -->|"Policy Violation"| C
    K -->|"Valid"| L{"8. Explicit Merchant Approval Gate"}
    L -->|"Rejected / Expired"| M["Append-Only Audit Log + Update State"]
    L -->|"Approved (Verified Token)"| N["9. Execute Simulated Ad API Update + Audit Log"]
    N --> O["10. Monitor Post-Action Outcomes vs. Projection"]
```

### Workflow Stages & Bounded Loop Controls
1. **Persistent State & Rule-Based Triage:** Loads merchant unit-economics profile, active proposals, and recent outcomes. For scheduled runs, a deterministic rule filter checks thresholds first—if all campaigns are healthy, **no LLM call is made**.
2. **Dynamic Tool Selection & Planning:** The agent plans which tools to invoke (`fetch_ad_telemetry`, `fetch_verified_payments`, `compute_unit_economics`, `check_data_freshness`, `get_merchant_cost_profile`) based on the merchant's query or detected anomaly.
3. **Evidence Evaluation & Replanning:** After each tool call, the agent checks for missing cost inputs, stale timestamps, small sample sizes (< 20 clicks), or tool failures. If evidence is insufficient, it replans (up to `max_replans = 2`, `max_steps = 6`) or asks the merchant for missing inputs.
4. **Independent Server-Side Policy Validation:** Before any proposal reaches the merchant, deterministic backend code—**completely independent of the LLM**—validates constraints (e.g., max daily budget change $\le 25\%$, minimum sample size $\ge 20$ clicks, fresh data, and valid merchant ownership).
5. **Explicit Merchant Approval Gate:** The proposal enters `PENDING_APPROVAL`. Only an explicit merchant action verified server-side (`approval_id`, `merchant_id`, `action_hash`, non-expired TTL) unlocks `apply_budget_change` against the simulated Ad API.
6. **Outcome Monitoring:** Following an approved change, the agent schedules a post-action evaluation check (e.g., T+3 and T+7 simulated days) comparing realized CPA and Contribution After Ads against the proposal's projection.

---

## 9. User Stories and Acceptance Criteria

### US-01: Separating Ad-Attributed, Confirmed Organic, and Unattributed Revenue
- **As a** small merchant, **I want** the system to separate verified ad-attributed payments from confirmed organic sales and unattributed payments, **so that** I don't overestimate how well my ads are working.
- **Acceptance Criteria:**
  - Given 100 simulated settled payments where 35 pass all verified attribution checks (`pi_attr_token` or trusted payment-link mapping, merchant ownership, valid campaign, `SETTLED` status, within window, non-duplicate), 40 carry a confirmed organic POS/store-QR tag, and 25 have missing/expired or UTM-only metadata, the engine classifies them strictly as **35 Ad-Attributed**, **40 Confirmed Organic**, and **25 Unattributed**.
  - Unattributed and Confirmed Organic payments never enter the numerator of Ad ROAS or Ad Contribution metrics.

### US-02: Viewing Separated Contribution Metrics Without Double-Counting
- **As an** omnichannel retailer, **I want** to see Contribution Before Ads, Contribution After Ads, and Contribution Margin % accurately after discounts, refunds, COGS, and fees, **so that** I can spot campaigns that look good on gross ROAS but actually lose money.
- **Acceptance Criteria:**
  - Given a campaign with ₹35,000 Gross Order Value, ₹5,000 Discounts, ₹6,000 Refunds, ₹10,000 Ad Spend, 50% COGS on Net Attributed Revenue, and 2% MDR on gross settled volume (₹30,000):
    - Net Attributed Revenue = ₹35,000 − ₹5,000 − ₹6,000 = ₹24,000 (discounts and refunds are subtracted once, not double-counted).
    - COGS = ₹12,000; MDR = ₹600.
    - **Contribution Before Ads** = ₹24,000 − ₹12,000 − ₹600 = ₹11,400.
    - **Contribution After Ads** = ₹11,400 − ₹10,000 = ₹1,400.
    - **Contribution Margin %** = (₹1,400 / ₹24,000) × 100% = **5.83%**.
  - Campaigns with negative Contribution After Ads are flagged regardless of Gross ROAS.

### US-03: Approving or Rejecting an Agent Budget Recommendation
- **As a** busy merchant, **I want** the AI agent to explain why a campaign budget should change and wait for my explicit approval, **so that** my ad spend never changes without my consent.
- **Acceptance Criteria:**
  - When the agent proposes a maximum 25% daily budget reduction for Campaign X from **₹1,000 to ₹750**, the server-side policy validator confirms `delta = -25% <= 25%`, and the simulated Ad API budget remains ₹1,000 until the merchant clicks **Approve**.
  - Clicking **Approve** triggers an idempotent simulated API call updating the budget to ₹750, writes an entry to the **append-only audit log**, and schedules post-action outcome monitoring.
  - Clicking **Reject** leaves the budget at ₹1,000 and records the rejection reason in persistent state.

### US-04: Querying Performance in Plain Language
- **As a** service-business owner, **I want** to ask *"Which campaign brought the most paid bookings this week?"*, **so that** I can get a fast, accurate answer without reading spreadsheets.
- **Acceptance Criteria:**
  - The bounded agent loop dynamically selects the attribution and metrics tools, evaluates completeness, and cites only verified numbers returned by those tools.
  - If data is missing, stale, or has a zero denominator, the agent explicitly states the limitation rather than guessing.

---

## 10. MVP Scope and Feature Priorities (P0, P1, P2)

| Priority | Feature | Rationale |
| :--- | :--- | :--- |
| **P0 (Must-Have MVP)** | Synthetic data generator & simulated Payment/Ad APIs | Enables end-to-end testing without live credentials or PII. |
| **P0 (Must-Have MVP)** | Verified attribution engine (Ad-Attributed / Confirmed Organic / Unattributed) | Core integrity guarantee; prevents UTM-only or false ROAS inflation. |
| **P0 (Must-Have MVP)** | Deterministic metric & separated Contribution engine + edge-case handling | Ensures zero math hallucination and profit-first optimization. |
| **P0 (Must-Have MVP)** | Natural-language merchant interaction (Q&A copilot) | Core conversational interface for SMB usability. |
| **P0 (Must-Have MVP)** | Bounded agent planning, dynamic tool selection & replanning loop | Enables adaptive, evidence-grounded diagnosis and missing-data handling. |
| **P0 (Must-Have MVP)** | Persistent state (merchant profile, plans, approvals, outcomes) | Required for multi-turn continuity and post-action tracking. |
| **P0 (Must-Have MVP)** | Explicit Merchant Approval + independent server-side policy gate + append-only audit log | Non-negotiable financial governance and safety control. |
| **P0 (Must-Have MVP)** | Post-action result evaluation & outcome monitoring | Closes the loop between projected and realized simulated impact. |
| **P1 (Post-MVP)** | What-If budget & margin scenario simulator | Helps merchants build confidence before approving changes. |
| **P1 (Post-MVP)** | Merchant feedback learning from rejected proposals | Improves recommendation relevance over time. |
| **P2 (Future)** | Scheduled daily/weekly digest & threshold alerts | Drives ongoing engagement and habit formation. |
| **P2 (Future)** | Multi-channel budget reallocation across Ad Platforms | Expands optimization from single-campaign to portfolio level. |

---

## 11. Business Metrics & Definitions

All metrics below are computed deterministically from simulated Ad Platform telemetry and simulated Payment Gateway settlements. **Numeric targets are Proposed Prototype Targets, not measured results.**

### 11.1 Advertising & Unit Profitability Metrics

| Metric | Formula / Definition | Purpose & Guardrail | Proposed Prototype Target |
| :--- | :--- | :--- | :--- |
| **CTR** | $\frac{\text{Clicks}}{\text{Impressions}} \times 100\%$ (`N/A` if Impressions = 0) | Measures creative relevance and ad fatigue. | Flag >25% week-over-week drop. |
| **CPC** | $\frac{\text{Ad Spend}}{\text{Clicks}}$ (`N/A` if Clicks = 0) | Controls traffic acquisition cost. | Monitor against category ceiling. |
| **CPL** | $\frac{\text{Ad Spend}}{\text{Verified Leads}}$ (`N/A` if Leads = 0) | Evaluates lead-gen cost for service merchants. | Pair with lead-to-paid conversion rate. |
| **CPA** | $\frac{\text{Ad Spend}}{\text{Verified Paid Orders}}$ (`N/A` if Paid Orders = 0) | Cost per settled, non-cancelled order. | **Target:** CPA $\le$ Pre-Ad Unit Contribution. |
| **ROAS** | $\text{Gross ROAS} = \frac{\text{Gross Attributed Sales}}{\text{Ad Spend}}$; $\text{Net ROAS} = \frac{\text{Net Attributed Revenue}}{\text{Ad Spend}}$ | Net ROAS removes discounts and refunds (counted once). | **Proposed Target:** $\ge 15\%$ simulated Net ROAS lift in test scenarios. |
| **Contribution Before Ads** | $\text{Net Attributed Revenue} - \text{COGS} - \text{MDR} - \text{Fulfillment}$ | Maximum ad-spend budget before losing money on unit economics. | Positive pre-ad unit margin required before scaling spend. |
| **Contribution After Ads** | $\text{Contribution Before Ads} - \text{Ad Spend}$ | **Primary Profitability Metric.** Net profit after ad spend. | **Proposed Target:** Positive on $\ge 80\%$ of active ad spend post-optimization. |
| **Contribution Margin %** | $\frac{\text{Contribution After Ads}}{\text{Net Attributed Revenue}} \times 100\%$ (`N/A` if Revenue = 0) | Normalizes profitability across high- and low-AOV campaigns. | Track trend post-recommendation. |
| **Incremental Contribution** | $\text{Contribution After Ads}_{\text{treatment}} - \text{Contribution}_{\text{baseline/counterfactual}}$ | Distinguishes **causally incremental** profit lift from mere **attributed** contribution. | Measured only in controlled simulated holdout/A-B scenarios. |

### 11.2 Retention & Adoption Metrics (Separated)

| Metric | Definition | Proposed Prototype / Pilot Target |
| :--- | :--- | :--- |
| **Product Retention** | % of active prototype/pilot merchants returning to use Pi Growth Agent (Q&A or dashboard) at Day 30. | **Proposed Target:** $\ge 60\%$ Day-30 simulated pilot engagement. |
| **Advertiser Retention** | % of onboarded merchants maintaining active simulated ad campaigns at Day 30 / Day 60. | Tracked alongside margin health (no measured baseline claimed). |
| **Payment Retention** | % of onboarded merchants maintaining active simulated payment settlement volume at Day 30 / Day 60. | Tracked to observe correlation with profitable ad scaling. |
| **Recommendation Adoption** | % of generated budget/campaign proposals explicitly approved (or modified and approved) by merchants. | **Proposed Target:** $\ge 50\%$ adoption rate in benchmark scenarios. |

---

## 12. Customer and Business Benefits

### Customer (Merchant) Benefits
- **Profitability Clarity:** Replaces fragmented ad and payment dashboards with a single, verified view of Contribution Before Ads, Contribution After Ads, and unattributed/organic revenue.
- **Controlled, Risk-Reduced Decision-Making:** Merchants gain AI-powered diagnosis and time savings while retaining explicit approval control and independent server-side policy safeguards over every budget change.
- **Reduced Vanity Spend:** Quickly identifies high-click, low-conversion, or high-refund campaigns before they erode working capital.

### Platform / Business Benefits (Strategic Hypotheses)
- **Potential Retention & Engagement Uplift:** Helping merchants connect payments to profitable growth is hypothesized to support stronger product, advertiser, and payment retention *(no measured retention improvement is claimed pre-pilot)*.
- **Healthier Payment & Commerce Volume:** Scaling *profitable* campaigns sustainably supports higher-quality GMV and TPV rather than short-lived, margin-negative ad bursts.
- **Differentiated Fintech-AI Moat:** Combines verified payment settlement truth with bounded agentic optimization—something standalone ad tools cannot replicate without settlement data.

---

## 13. AI Cost Optimisation Strategy

To ensure Pi Growth Agent is economically viable for small merchants with modest ad budgets, the architecture uses a **hybrid, cost-capped AI pipeline**:

1. **Deterministic Offloading:** All SQL/data joins, attribution matching, and metric calculations run in standard Python/SQL code—**zero LLM tokens spent on math or ETL**.
2. **Rule-Based Pre-Filtering (Triage Gate):** A lightweight deterministic rules engine evaluates scheduled runs first. If metrics are within normal variance, **no LLM invocation occurs**.
3. **Bounded Execution:** Hard limits (`max_steps = 6`, `max_replans = 2`) prevent runaway agent loops on ambiguous queries.
4. **Model Tiering & Routing:**
   - **Small/Fast Model Tier:** Used for routine daily summaries, simple metric lookups, and structured JSON formatting.
   - **Reasoning Model Tier:** Invoked *only* for multi-factor anomaly diagnosis, cross-campaign trade-offs, or complex merchant Q&A.
5. **Prompt & Context Caching:** Static system instructions, metric definitions, and merchant unit-economics profiles are cached to minimize repeated input token costs.
6. **Per-Merchant Token Budgets & Rate Limits:** Hard daily and monthly token caps per `merchant_id` (e.g., max 20 interactive Q&A turns/day and 1 automated diagnostic run/day) with graceful fallback to deterministic summary cards if a cap is reached.

---

## 14. Security, Privacy, and Human Approval Requirements

| Domain | Requirement |
| :--- | :--- |
| **Explicit Merchant Approval & Server-Side Policy Gate** | **Mandatory:** No budget increase, decrease, pause, or reallocation may execute without an explicit, authenticated merchant approval event (`approval_id`, `merchant_id`, `timestamp`, `action_hash`). **Deterministic server-side policy validation and approval verification run independently of the LLM**—rejecting any out-of-policy delta (> 25%), expired approval (e.g., > 24h TTL), or stale-data proposal even if the LLM outputs malformed or injected instructions. |
| **Synthetic Data & Zero PII/PCI** | The prototype uses strictly synthetic merchant, customer, and transaction datasets. No real card numbers (PAN), CVVs, bank credentials, or real customer PII are stored or sent to any LLM. |
| **Prompt Injection & Tool Safety** | External text fields (e.g., simulated campaign names, merchant notes) are sanitized and treated as untrusted data. The LLM only accesses strictly typed, schema-validated read tools and a gated `propose_budget_change` tool—never direct database or Ad API write access. |
| **Least-Privilege API Scopes** | Simulated Ad API credentials are scoped per `merchant_id` with read-only access by default; write execution is isolated to an approval-verified backend service. |
| **Auditability** | Every recommendation, server-side policy check, approval/rejection, and simulated budget mutation is recorded in an **append-only audit log** (cryptographic hash-chaining/WORM storage is a production enhancement, not claimed for the prototype). |

---

## 15. Risks and Limitations

| Risk / Limitation | Impact | Mitigation |
| :--- | :--- | :--- |
| **Incomplete Campaign Tagging** | If a merchant omits `pi_attr_token` or trusted payment-link mappings, ad-driven sales fall into the **Unattributed** bucket, understating Ad ROAS. | Provide automated link/QR generation with embedded campaign IDs and surface an "Attribution Coverage %" health indicator. |
| **Attribution vs. Causal Incrementality Gap** | Verified attribution shows correlation via token/link, not true causal incrementality (some attributed buyers might have purchased anyway). | Label attributed metrics clearly as **Attributed** and reserve **Incremental Contribution** for controlled holdout/A-B tests. |
| **Inaccurate or Missing Cost Inputs** | Outdated or missing COGS %, MDR %, or fulfillment costs skew Contribution metrics. | Validate cost inputs during onboarding, handle missing inputs explicitly (`INCOMPLETE_COST_DATA`), and show assumptions on every card. |
| **LLM Hallucination or Premature Advice** | An LLM could misinterpret a metric or recommend pausing a campaign with too little data. | Ground all numbers in deterministic tool outputs, enforce server-side minimum sample-size guardrails, and require HITL approval. |
| **Simulation-to-Production Gap** | Synthetic APIs may not capture real-world ad-platform rate limits, attribution delays, or payment settlement lags. | Model realistic settlement delays (T+1/T+2), partial refunds, stale feeds, and API failures in the synthetic simulator. |

---

## 16. Testing and Evaluation Strategy

Because this is an Agentic AI prototype, evaluation covers **deterministic software correctness**, **safety/policy enforcement**, and **agentic execution quality**:

1. **Deterministic Unit & Integration Tests:**
   - Verify 100% accuracy of verified attribution (including UTM-only rejection, merchant ownership mismatches, expired windows, partial refunds, `FAILED`/`PENDING` exclusions, and duplicate `transaction_id` prevention).
   - Verify exact calculation of CTR, CPC, CPL, CPA, Net ROAS, Contribution Before Ads, Contribution After Ads, Contribution Margin %, and zero-denominator handling against golden synthetic datasets.
2. **Safety & Server-Side Gate Adversarial Tests:**
   - Attempt prompt-injection payloads inside synthetic campaign names or user queries to confirm the independent server-side policy validator and approval gate reject unauthorized or out-of-policy mutations.
   - Verify idempotency of approved budget updates (duplicate approval clicks must not double-apply changes).
3. **Agentic Decision & Execution Evaluation (Benchmark Suite of 20+ Scenarios):**
   - **Tool Selection Accuracy:** % of runs selecting the correct deterministic tools and parameters (proposed target: $\ge 95\%$).
   - **Task Completion Rate:** % of queries/diagnostic tasks completed cleanly within `max_steps = 6` and `max_replans = 2` (proposed target: $\ge 90\%$).
   - **Numerical Grounding & Policy Compliance:** 0% fabricated metrics; 100% adherence to server-side policy bounds.
   - **Post-Action Outcome Evaluation:** Verify that outcome-monitoring checks accurately compare realized vs. projected simulated metrics.
4. **Cost & Latency Benchmarking:**
   - Measure **Token Usage** (input, output, cached tokens per run), **Cost per Completed Task** (simulated USD/INR), and p95 latency across 100 simulated merchant-days to validate adherence to the proposed cost-per-merchant target.

---

## 17. Future Roadmap

| Phase | Horizon | Key Milestones |
| :--- | :--- | :--- |
| **Phase 1: Prototype & Simulation** | Weeks 1–4 | Synthetic data generator, simulated Payment & Ad APIs, verified attribution engine, separated Contribution engine, bounded NL agent loop, independent server-side policy/HITL gate, append-only audit log, and evaluation harness. |
| **Phase 2: Sandbox Pilot** | Months 2–3 | What-If budget simulator, merchant feedback learning from rejections, and sandbox pilot testing to establish baseline product, advertiser, and payment retention metrics. |
| **Phase 3: Multi-Channel & Real Connectors** | Months 4–6 | Production-grade OAuth connectors for live ad platforms and payment webhooks, automated verified payment-link/QR generator, cryptographic audit log hardening, and daily/weekly digest alerts. |
| **Phase 4: Portfolio & Incrementality Intelligence** | Months 6+ | Cross-channel budget allocation (Meta vs. Google vs. local promos), controlled geo/audience holdout experiments for causal **Incremental Contribution**, and anonymized category benchmarking. |
