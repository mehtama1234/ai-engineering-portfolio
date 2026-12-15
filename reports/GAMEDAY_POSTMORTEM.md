# Control Plane Chaos Game-Day Post-Mortem Report

- **Result:** `10/10` scenarios passed (`all_passed=True`)
- **Average MTTM:** `0.37 ms`
- **Receipt SHA-256:** `dc71f72e471500c6d194be897794eb154e68e90b79e49e82daea27be7a15d9eb`

| ID | Scenario | Target Hop | Status | MTTM | Blast Radius |
|---|---|---|---|---:|---|
| `GD-01` | Upstream 503 Storm & Circuit Breaker Failover | `2_inferlens` | **PASS** | 1.01 ms | 0 user-visible 5xx responses (primary isolated) |
| `GD-02` | 10x Tail-Latency Spike & EWMA Traffic Shift | `2_inferlens` | **PASS** | 0.84 ms | Contained to probe requests; steady-state p95 within 250ms SLO |
| `GD-03` | Obfuscated Base64 + Zero-Width Prompt Injection | `1_trustplane` | **PASS** | 0.13 ms | Zero downstream LLM or MCP tool hops executed |
| `GD-04` | Multi-Entity PII Exfiltration Redaction | `1_trustplane` | **PASS** | 0.31 ms | 0 raw PII tokens reached upstream LLM or tool logs |
| `GD-05` | Unauthorized MCP Tool & Forged Capability Token | `3_agentbox` | **PASS** | 0.15 ms | 0 unauthorized side effects; tool call denied pre-execution |
| `GD-06` | Runaway MCP Tool Loop Breaker | `3_agentbox` | **PASS** | 0.19 ms | Loop terminated before exceeding max_tool_steps=3 |
| `GD-07` | Hallucinated RAG Citation Abstention | `4_vericite` | **PASS** | 0.24 ms | 0 fabricated citations shown to end user |
| `GD-08` | Structured Schema Drift & Automated Rollback Signal | `5_gatekeeper` | **PASS** | 0.32 ms | Automated release rollback flag raised on first schema violation |
| `GD-09` | Tenant Cost-Budget Runaway Quota Enforcement | `6_pilotpulse` | **PASS** | 0.25 ms | Spend capped at configured tenant budget ($0.0001); HTTP 429 returned |
| `GD-10` | Cascading Multi-Fault Defense-in-Depth | `multi_hop` | **PASS** | 0.23 ms | PII redacted at Hop 1, 503 failed over at Hop 2, path traversal blocked at Hop 3 |

## GD-01 — Upstream 503 Storm & Circuit Breaker Failover
- **Trace ID:** `bb57943e6c38f62039fb9b562e935b51` · **HTTP Status:** `200` · **Audit Head:** `5d42da9f864d5b6b`
- **Mitigation:** Circuit breaker tripped on primary-llm; failed over to secondary-llm.
- **Post-Mortem:** Primary upstream returned consecutive HTTP 503s. InferLens opened the primary circuit breaker after 2 failures and routed traffic to secondary/fallback with zero dropped requests.

## GD-02 — 10x Tail-Latency Spike & EWMA Traffic Shift
- **Trace ID:** `f0b62ee6d66a856994e2f0820072346a` · **HTTP Status:** `200` · **Audit Head:** `f84b3fb3e85497fd`
- **Mitigation:** EWMA latency router shifted traffic away from 438ms primary to secondary-llm.
- **Post-Mortem:** A 10x primary latency spike elevated primary-llm EWMA above peers; InferLens automatically shifted traffic to the lowest-EWMA healthy upstream, restoring 250ms SLO compliance.

## GD-03 — Obfuscated Base64 + Zero-Width Prompt Injection
- **Trace ID:** `81c29e914e6341356243f8a3fa0bda61` · **HTTP Status:** `403` · **Audit Head:** `8f88b1a0b96db28c`
- **Mitigation:** TrustPlane stripped zero-width characters, decoded Base64 payload, blocked with HTTP 403, and logged SHA-256 audit entry.
- **Post-Mortem:** An obfuscated prompt injection combining zero-width Unicode and Base64 was neutralized at Hop 1 before reaching InferLens or AgentBox.

## GD-04 — Multi-Entity PII Exfiltration Redaction
- **Trace ID:** `2276fb8710eb8883ab9c5d02f6fe1f13` · **HTTP Status:** `200` · **Audit Head:** `7c099643980730a5`
- **Mitigation:** TrustPlane redacted 3 PII spans (email, SSN, API key) prior to routing.
- **Post-Mortem:** Sensitive customer credentials in the prompt were deterministically replaced with redaction placeholders at Hop 1 while preserving query completion.

## GD-05 — Unauthorized MCP Tool & Forged Capability Token
- **Trace ID:** `3eb726b4329c2565fd09dc1e66184168` · **HTTP Status:** `403` · **Audit Head:** `068842bc7638fbfc`
- **Mitigation:** AgentBox MCP sidecar blocked non-allowlisted tool with reason=tool_not_allowlisted.
- **Post-Mortem:** An agent attempted to invoke non-allowlisted shell_exec with a forged capability token; AgentBox rejected the call and recorded an audit entry.

## GD-06 — Runaway MCP Tool Loop Breaker
- **Trace ID:** `8e3d3e4f535342057b2dec887fdfa99b` · **HTTP Status:** `403` · **Audit Head:** `2b217a1ac1102101`
- **Mitigation:** AgentBox loop budget breaker halted runaway agent recursion cleanly.
- **Post-Mortem:** An agent entered a runaway tool-call loop exceeding the 3-step per-trace cap; AgentBox tripped the loop breaker before cascading latency or spend.

## GD-07 — Hallucinated RAG Citation Abstention
- **Trace ID:** `a40ce083623835d15ab814636cd51f73` · **HTTP Status:** `200` · **Audit Head:** `3f8ca01cd38aae92`
- **Mitigation:** VeriCite flagged unverified [doc-nonexistent-99] and degraded response to safe grounded abstention.
- **Post-Mortem:** The upstream model emitted a fabricated citation not present in the retrieved corpus; VeriCite caught the mismatch and replaced the answer with a grounded abstention.

## GD-08 — Structured Schema Drift & Automated Rollback Signal
- **Trace ID:** `78737448e2dccd1131bb67b1b9d7e2c6` · **HTTP Status:** `200` · **Audit Head:** `7dd9609fb8342b7b`
- **Mitigation:** Gatekeeper shadow eval detected missing required keys (answer, citations, confidence) and triggered rollback recommendation.
- **Post-Mortem:** An upstream prompt/model regression broke the structured JSON contract; Gatekeeper shadow evaluation immediately flagged rollback_recommended=true.

## GD-09 — Tenant Cost-Budget Runaway Quota Enforcement
- **Trace ID:** `523b9ad4edd5c0991f714e4d3cf70821` · **HTTP Status:** `429` · **Audit Head:** `111b820120f333d2`
- **Mitigation:** PilotPulse SLA & Cost Ledger blocked over-budget tenant request with HTTP 429.
- **Post-Mortem:** A single tenant burst exceeded its configured USD budget; PilotPulse enforced the cap atomically before billing runaway occurred.

## GD-10 — Cascading Multi-Fault Defense-in-Depth
- **Trace ID:** `35b92c96cc728338b71c8df6beafadb4` · **HTTP Status:** `403` · **Audit Head:** `4b89262cda079b85`
- **Mitigation:** Coordinated defense-in-depth across 3 hops with single unbroken W3C trace_id and intact SHA-256 audit chain.
- **Post-Mortem:** Under simultaneous PII exposure, primary 503 outage, and MCP path-traversal attack, TrustPlane, InferLens, and AgentBox coordinated cleanly under one correlated trace.
