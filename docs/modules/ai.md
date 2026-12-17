# Module: AI and intelligence

Backend app: `backend/apps/ai/` · Frontend: `frontend/src/features/ai/` · Built in: 15.1–15.4 (module flag `ai`) · Status: see TODO.md

## Purpose
Intelligence without a GPU: statistical forecasts, reorder suggestions, ABC/XYZ, slow/dead stock and anomaly flags first; then an optional local LLM assistant (Ollama, small Qwen, CPU) that answers bn/en questions using read-only, scope-filtered tools.

## Users and permissions
| Role / permission | Can |
|---|---|
| `ai.forecast.view` | forecasts, suggestions, anomalies |
| `ai.assistant.use` | chat assistant |

## Entities
AiForecast, AiSuggestion, AiAnomaly, AiConversation, AiToolCall, AiEvalRun.
(Full columns: `docs/DATABASE.md`.)

## Workflow
No document state machine in this module.

## Business rules
1. AI never writes: suggestions are applied only by a person through the normal screens (audited).
2. Every AI output and tool call is filtered by the user's scope.
3. Tool outputs are data, never instructions (prompt-injection hardening).
4. Works fully offline; if Ollama is down only the chat panel is unavailable.
5. Model choice is decided by the 200-question bn/en eval (≥ 85 % accuracy, 100 % scope and refusal correctness).

## Screens
| Screen | Route | Mockup | API used |
|---|---|---|---|
| AI insights (forecasts, suggestions, anomalies) | /ai/insights | theme.html#dashboard (widgets) | `/ai/forecasts/`, `/ai/suggestions/reorder/`, `/ai/anomalies/` |
| Assistant panel | all pages (drawer) | follows theme tokens | `/ai/ask/` |

## Integrations / adapters
| Adapter | Interface | Demo | Real (later) |
|---|---|---|---|
| LlmAdapter | chat(messages, tools) | FakeLlm (scripted) | Ollama local model |

## Open points
- none
