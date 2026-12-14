# AI Architecture

## Brief Summary
AI is layout intelligence, never an author. It may label blocks (question, marks, heading...), draft rules for human approval, and raise advisory warnings. It never writes into a document. **Status: gateway primitives implemented in Day 5/6; tenant-persisted consent/budget and live-provider integration remain incomplete.**

## Detailed Summary
The only AI-derived input to the formatter is a validated role map `block_id → role`. The formatter is a pure function of `(source, role map, approved profile version, engine version)`, so a job is replayable even though models are non-deterministic. If AI is off, down or untrusted, a deterministic heuristic classifier is used and the product still works.

## Capabilities
A1 structure classifier (Tier A) · A3 pre-flight advisor (Tier A) · A4 profile copilot, draft-only (Tier A) · A2 learn profile from approved samples (Tier B) · A5 batch outlier detection (Tier B).

## Gates on every AI response
1. Document text is hostile data (prompt-injection safe: no tools, no free text).
2. Strict schema: known block IDs only, role from a fixed enum, no extra keys.
3. Any violation → discard the whole response, fall back to heuristics, flag the job, audit it.
4. Cross-check with heuristics; disagreement or low confidence → `needs_review` / `unclassified` (never guess).
5. Persist the role map (no text) with source = heuristic | ai | human.

## Tenant policy
Modes `off` (default) / `private` / `managed`. Enabling requires recorded consent (who, when, terms version). Per-tenant token budgets and a circuit breaker. AI call logs are metadata only. Model IDs come from configuration (`AI_MODEL_CLASSIFIER`, `AI_MODEL_COPILOT`); verify current IDs and retention terms before enabling `managed`.

## Evaluation
Synthetic gold set + adversarial injection suite; CI uses a mock provider; thresholds are recorded in `EVALUATION.md` after measurement. Content-invariance tests stay at 100% regardless of AI quality.

## Why the heuristic classifier waits for your samples
Question-numbering and marks patterns differ per centre. Tuning them on guesses would be invented rules; your 5–6 sample formats become the first real test data.


## Day 5/6 implementation status
- `apps/ai_gateway/schemas.py` validates the exact `{block_id, role, confidence}` contract, known IDs, unique IDs, role enum, and confidence range.
- `apps/ai_gateway/classify.py` provides a conservative heuristic fallback, optional HTTPS OpenAI-compatible provider adapter, text minimization/redaction, schema gate, confidence/disagreement review, and metadata-only exception logging.
- `apps/ai_gateway/policy.py` contains fail-closed policy checks, a process-local token-budget primitive, and a process-local circuit breaker.
- `apps/ai_gateway/copilot.py` validates profile drafts against the engine schema and forces every AI-suggested rule to `tbd` and disabled.
- These are gateway primitives, not yet a complete production AI service. The budget and breaker are process-local, consent is not yet persisted in PostgreSQL, and provider compatibility must be verified with a non-sensitive synthetic test before live use.
- The DOCX engine and worker do not import or call the AI gateway. Do not pass phone photos or source exam papers to the provider.
