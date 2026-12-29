# One-page integration design: existing appliance booking platform

```mermaid
flowchart LR
  B[Existing booking platform] -->|Visit and customer API| DB[(PostgreSQL)]
  B -->|Confirm tomorrow batch| V[Voice provider: ElevenLabs]
  V -->|Authenticated tool POST| N[n8n webhook]
  N --> A[FastAPI + LangGraph]
  A -->|Transactional decisions| DB
  A -->|Upsert logs / transcripts| M[(MongoDB)]
  A -->|Human-review flag| Q[Service desk queue]
  DB -->|Schedule + events API| N
  N --> S[Google Sheets dashboard]
  DB -->|Status webhook / outbox| B
```

| Boundary | Proposed integration |
|---|---|
| Booking platform APIs | GET /visits?date=tomorrow, GET /customers/:id, POST /confirmation-attempts; send idempotency key and verified session token. Existing booking platform remains upstream source. |
| Live demo APIs | POST /api/turn validates event and runs LangGraph; GET /api/sync returns spreadsheet snapshot and retries Mongo projection. Health endpoint, header auth. |
| Voice webhooks | Server tool calls n8n; actual telephony provider would send signed answered/no-answer/DTMF/end events. Verify HMAC timestamp and signature, deduplicate by provider event ID. Only consented numbers. |
| Database tables | customers, visits, technicians, waiting_list, final_schedule (PK date, tech, slot; unique visit), call_responses (PK event_id). Mongo call_events per response (unique _id). |
| Decisions | Confirm or move to open slot; cancel -> release and offer to FIFO compatible customer; no-answer holds slot; unclear/full/urgent/unknown FAQ/opt-out -> service desk. Reason saved for every event. |
| Failure handling | Invalid key re-prompt; no answer holds slot; unknown info escalation. Database failure returns error before confirmation. Idempotent event retry; SQL transaction and unique constraint prevent conflict. Mongo/Sheets recover from durable SQL events via sync. |
| Production additions | Verify identity/consent; enforce opt-out globally; authenticated integration callbacks; signed status events; outbox + retry with dead-letter queue; RBAC, encryption, retention, monitoring; human ticket SLA and waiting-list acceptance workflow. |

Only demo APIs are implemented; upstream booking platform endpoints and provider status callbacks are proposed, not live code.
