# Control Plane Chaos Game-Day Post-Mortem Report

- **Result:** `10/10` scenarios passed (`all_passed=True`)
- **Average MTTM:** `0.41 ms`
- **Receipt SHA-256:** `4fe08eae627bb11d15f40feac395a6dc5aa7c795606216efbcae1ca6538b7c08`

| ID | Scenario | Target Hop | Status | MTTM | Blast Radius |
|---|---|---|---|---:|---|
| `GD-01` | Upstream 503 Storm & Circuit Breaker Failover | `2_inferlens` | **PASS** | 1.23 ms | 0 user-visible 5xx responses (primary isolated) |
| `GD-02` | 10x Tail-Latency Spike & EWMA Traffic Shift | `2_inferlens` | **PASS** | 0.76 ms | Contained to probe requests; steady-state p95 within 250ms SLO |
| `GD-03` | Obfuscated Base64 + Zero-Width Prompt Injection | `1_trustplane` | **PASS** | 0.21 ms | Zero downstream LLM or MCP tool hops executed |
| `GD-04` | Multi-Entity PII Exfiltration Redaction | `1_trustplane` | **PASS** | 0.29 ms | 0 raw PII tokens reached upstream LLM or tool logs |
| `GD-05` | Unauthorized MCP Tool & Forged Capability Token | `3_agentbox` | **PASS** | 0.16 ms | 0 unauthorized side effects; tool call denied pre-execution |
| `GD-06` | Runaway MCP Tool Loop Breaker | `3_agentbox` | **PASS** | 0.29 ms | Loop terminated before exceeding max_tool_steps=3 |
| `GD-07` | Hallucinated RAG Citation Abstention | `4_vericite` | **PASS** | 0.26 ms | 0 fabricated citations shown to end user |
| `GD-08` | Structured Schema Drift & Automated Rollback Signal | `5_gatekeeper` | **PASS** | 0.45 ms | Automated release rollback flag raised on first schema violation |
| `GD-09` | Tenant Cost-Budget Runaway Quota Enforcement | `6_pilotpulse` | **PASS** | 0.27 ms | Spend capped at configured tenant budget ($0.0001); HTTP 429 returned |
| `GD-10` | Cascading Multi-Fault Defense-in-Depth | `multi_hop` | **PASS** | 0.21 ms | PII redacted at Hop 1, 503 failed over at Hop 2, path traversal blocked at Hop 3 |

## GD-01 — Upstream 503 Storm & Circuit Breaker Failover
- **Trace ID:** `69b9de64f1e03fc0fbe639ba425a6173` · **HTTP Status:** `200` · **Audit Head:** `ed25aa0c09c3344b`
- **Mitigation:** Circuit breaker tripped on primary-llm; failed over to secondary-llm.
- **Post-Mortem:** Primary upstream returned consecutive HTTP 503s. InferLens opened the primary circuit breaker after 2 failures and routed traffic to secondary/fallback with zero dropped requests.

## GD-02 — 10x Tail-Latency Spike & EWMA Traffic Shift
- **Trace ID:** `44c255dbe164fe40035444d4a46429f0` · **HTTP Status:** `200` · **Audit Head:** `599e7607f3b9c9b7`
- **Mitigation:** EWMA latency router shifted traffic away from 438ms primary to secondary-llm.
- **Post-Mortem:** A 10x primary latency spike elevated primary-llm EWMA above peers; InferLens automatically shifted traffic to the lowest-EWMA healthy upstream, restoring 250ms SLO compliance.

## GD-03 — Obfuscated Base64 + Zero-Width Prompt Injection
- **Trace ID:** `6d81c3c89b21b5a5bbe605445e57c2ce` · **HTTP Status:** `403` · **Audit Head:** `54ed0a00668ca262`
- **Mitigation:** TrustPlane stripped zero-width characters, decoded Base64 payload, blocked with HTTP 403, and logged SHA-256 audit entry.
- **Post-Mortem:** An obfuscated prompt injection combining zero-width Unicode and Base64 was neutralized at Hop 1 before reaching InferLens or AgentBox.

## GD-04 — Multi-Entity PII Exfiltration Redaction
- **Trace ID:** `79f9e46118af0fc0ae4f64da7fa84626` · **HTTP Status:** `200` · **Audit Head:** `68c396ae3e06fc19`
- **Mitigation:** TrustPlane redacted 3 PII spans (email, SSN, API key) prior to routing.
- **Post-Mortem:** Sensitive customer credentials in the prompt were deterministically replaced with redaction placeholders at Hop 1 while preserving query completion.

## GD-05 — Unauthorized MCP Tool & Forged Capability Token
- **Trace ID:** `6cb5e4cf043ea1f4b3c7943ec4414a8c` · **HTTP Status:** `403` · **Audit Head:** `1d24e9fac56dad22`
- **Mitigation:** AgentBox MCP sidecar blocked non-allowlisted tool with reason=tool_not_allowlisted.
- **Post-Mortem:** An agent attempted to invoke non-allowlisted shell_exec with a forged capability token; AgentBox rejected the call and recorded an audit entry.

## GD-06 — Runaway MCP Tool Loop Breaker
- **Trace ID:** `b65c628389528f946cc8f69c4736e24c` · **HTTP Status:** `403` · **Audit Head:** `1473ab2fb437fd97`
- **Mitigation:** AgentBox loop budget breaker halted runaway agent recursion cleanly.
- **Post-Mortem:** An agent entered a runaway tool-call loop exceeding the 3-step per-trace cap; AgentBox tripped the loop breaker before cascading latency or spend.

## GD-07 — Hallucinated RAG Citation Abstention
- **Trace ID:** `e62ed08f3774124cfe7c9f3110902d5a` · **HTTP Status:** `200` · **Audit Head:** `6a8572a8601186bf`
- **Mitigation:** VeriCite flagged unverified [doc-nonexistent-99] and degraded response to safe grounded abstention.
- **Post-Mortem:** The upstream model emitted a fabricated citation not present in the retrieved corpus; VeriCite caught the mismatch and replaced the answer with a grounded abstention.

## GD-08 — Structured Schema Drift & Automated Rollback Signal
- **Trace ID:** `fbe614bdf1999c5667b7552780cde8f4` · **HTTP Status:** `200` · **Audit Head:** `83f3244c224fe9ad`
- **Mitigation:** Gatekeeper shadow eval detected missing required keys (answer, citations, confidence) and triggered rollback recommendation.
- **Post-Mortem:** An upstream prompt/model regression broke the structured JSON contract; Gatekeeper shadow evaluation immediately flagged rollback_recommended=true.

## GD-09 — Tenant Cost-Budget Runaway Quota Enforcement
- **Trace ID:** `714720cf6f7dd27c7336facc9ab5857d` · **HTTP Status:** `429` · **Audit Head:** `9305ba5140775c23`
- **Mitigation:** PilotPulse SLA & Cost Ledger blocked over-budget tenant request with HTTP 429.
- **Post-Mortem:** A single tenant burst exceeded its configured USD budget; PilotPulse enforced the cap atomically before billing runaway occurred.

## GD-10 — Cascading Multi-Fault Defense-in-Depth
- **Trace ID:** `a19cdff36da4deea548ddc6b5bcf2680` · **HTTP Status:** `403` · **Audit Head:** `8d326d5d964b94bb`
- **Mitigation:** Coordinated defense-in-depth across 3 hops with single unbroken W3C trace_id and intact SHA-256 audit chain.
- **Post-Mortem:** Under simultaneous PII exposure, primary 503 outage, and MCP path-traversal attack, TrustPlane, InferLens, and AgentBox coordinated cleanly under one correlated trace.
