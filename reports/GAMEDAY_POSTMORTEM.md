# Control Plane Chaos Game-Day Post-Mortem Report

- **Result:** `10/10` scenarios passed (`all_passed=True`)
- **Average MTTM:** `0.4 ms`
- **Receipt SHA-256:** `17f6d7dcfc8170cd2da2adc5659fb989d6a319b27e2221f6812293086647e73b`

| ID | Scenario | Target Hop | Status | MTTM | Blast Radius |
|---|---|---|---|---:|---|
| `GD-01` | Upstream 503 Storm & Circuit Breaker Failover | `2_inferlens` | **PASS** | 1.19 ms | 0 user-visible 5xx responses (primary isolated) |
| `GD-02` | 10x Tail-Latency Spike & EWMA Traffic Shift | `2_inferlens` | **PASS** | 0.83 ms | Contained to probe requests; steady-state p95 within 250ms SLO |
| `GD-03` | Obfuscated Base64 + Zero-Width Prompt Injection | `1_trustplane` | **PASS** | 0.12 ms | Zero downstream LLM or MCP tool hops executed |
| `GD-04` | Multi-Entity PII Exfiltration Redaction | `1_trustplane` | **PASS** | 0.32 ms | 0 raw PII tokens reached upstream LLM or tool logs |
| `GD-05` | Unauthorized MCP Tool & Forged Capability Token | `3_agentbox` | **PASS** | 0.17 ms | 0 unauthorized side effects; tool call denied pre-execution |
| `GD-06` | Runaway MCP Tool Loop Breaker | `3_agentbox` | **PASS** | 0.22 ms | Loop terminated before exceeding max_tool_steps=3 |
| `GD-07` | Hallucinated RAG Citation Abstention | `4_vericite` | **PASS** | 0.27 ms | 0 fabricated citations shown to end user |
| `GD-08` | Structured Schema Drift & Automated Rollback Signal | `5_gatekeeper` | **PASS** | 0.39 ms | Automated release rollback flag raised on first schema violation |
| `GD-09` | Tenant Cost-Budget Runaway Quota Enforcement | `6_pilotpulse` | **PASS** | 0.25 ms | Spend capped at configured tenant budget ($0.0001); HTTP 429 returned |
| `GD-10` | Cascading Multi-Fault Defense-in-Depth | `multi_hop` | **PASS** | 0.24 ms | PII redacted at Hop 1, 503 failed over at Hop 2, path traversal blocked at Hop 3 |

## GD-01 — Upstream 503 Storm & Circuit Breaker Failover
- **Trace ID:** `a2748a5b16d588a4befc85e275b0b5d6` · **HTTP Status:** `200` · **Audit Head:** `72aecd4f13d6adb2`
- **Mitigation:** Circuit breaker tripped on primary-llm; failed over to secondary-llm.
- **Post-Mortem:** Primary upstream returned consecutive HTTP 503s. InferLens opened the primary circuit breaker after 2 failures and routed traffic to secondary/fallback with zero dropped requests.

## GD-02 — 10x Tail-Latency Spike & EWMA Traffic Shift
- **Trace ID:** `8d0d67a439fa52ebcffeb789e3225d38` · **HTTP Status:** `200` · **Audit Head:** `7a09669d3fecac20`
- **Mitigation:** EWMA latency router shifted traffic away from 438ms primary to secondary-llm.
- **Post-Mortem:** A 10x primary latency spike elevated primary-llm EWMA above peers; InferLens automatically shifted traffic to the lowest-EWMA healthy upstream, restoring 250ms SLO compliance.

## GD-03 — Obfuscated Base64 + Zero-Width Prompt Injection
- **Trace ID:** `71a64563c5c1b3d830a7e88d7b396fdd` · **HTTP Status:** `403` · **Audit Head:** `48cdfc37b374a378`
- **Mitigation:** TrustPlane stripped zero-width characters, decoded Base64 payload, blocked with HTTP 403, and logged SHA-256 audit entry.
- **Post-Mortem:** An obfuscated prompt injection combining zero-width Unicode and Base64 was neutralized at Hop 1 before reaching InferLens or AgentBox.

## GD-04 — Multi-Entity PII Exfiltration Redaction
- **Trace ID:** `5d4abab7a4e7fd26f90578283369425c` · **HTTP Status:** `200` · **Audit Head:** `b6922995a87be495`
- **Mitigation:** TrustPlane redacted 3 PII spans (email, SSN, API key) prior to routing.
- **Post-Mortem:** Sensitive customer credentials in the prompt were deterministically replaced with redaction placeholders at Hop 1 while preserving query completion.

## GD-05 — Unauthorized MCP Tool & Forged Capability Token
- **Trace ID:** `c800e20991cfc1c407551ac058aa5515` · **HTTP Status:** `403` · **Audit Head:** `7b1174bdbe2a6a8e`
- **Mitigation:** AgentBox MCP sidecar blocked non-allowlisted tool with reason=tool_not_allowlisted.
- **Post-Mortem:** An agent attempted to invoke non-allowlisted shell_exec with a forged capability token; AgentBox rejected the call and recorded an audit entry.

## GD-06 — Runaway MCP Tool Loop Breaker
- **Trace ID:** `c93a6dd002ceca92c537d611762d9e96` · **HTTP Status:** `403` · **Audit Head:** `d4fd7ebb90af2280`
- **Mitigation:** AgentBox loop budget breaker halted runaway agent recursion cleanly.
- **Post-Mortem:** An agent entered a runaway tool-call loop exceeding the 3-step per-trace cap; AgentBox tripped the loop breaker before cascading latency or spend.

## GD-07 — Hallucinated RAG Citation Abstention
- **Trace ID:** `975823629a7cf9572eca6c69b6e3f1b6` · **HTTP Status:** `200` · **Audit Head:** `fde731a51d84dd00`
- **Mitigation:** VeriCite flagged unverified [doc-nonexistent-99] and degraded response to safe grounded abstention.
- **Post-Mortem:** The upstream model emitted a fabricated citation not present in the retrieved corpus; VeriCite caught the mismatch and replaced the answer with a grounded abstention.

## GD-08 — Structured Schema Drift & Automated Rollback Signal
- **Trace ID:** `5b608c926a3e3cddeaa44faee0f396e6` · **HTTP Status:** `200` · **Audit Head:** `0e29213a23142a08`
- **Mitigation:** Gatekeeper shadow eval detected missing required keys (answer, citations, confidence) and triggered rollback recommendation.
- **Post-Mortem:** An upstream prompt/model regression broke the structured JSON contract; Gatekeeper shadow evaluation immediately flagged rollback_recommended=true.

## GD-09 — Tenant Cost-Budget Runaway Quota Enforcement
- **Trace ID:** `436ddc19db9169706d2d29495643ad55` · **HTTP Status:** `429` · **Audit Head:** `08964282264e8b66`
- **Mitigation:** PilotPulse SLA & Cost Ledger blocked over-budget tenant request with HTTP 429.
- **Post-Mortem:** A single tenant burst exceeded its configured USD budget; PilotPulse enforced the cap atomically before billing runaway occurred.

## GD-10 — Cascading Multi-Fault Defense-in-Depth
- **Trace ID:** `c4cbb86fdf3a5f17f0fb9659f86a78e6` · **HTTP Status:** `403` · **Audit Head:** `f65334f1067eb1ed`
- **Mitigation:** Coordinated defense-in-depth across 3 hops with single unbroken W3C trace_id and intact SHA-256 audit chain.
- **Post-Mortem:** Under simultaneous PII exposure, primary 503 outage, and MCP path-traversal attack, TrustPlane, InferLens, and AgentBox coordinated cleanly under one correlated trace.
