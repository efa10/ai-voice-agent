# Flow diagram — Shramii
Mermaid preview in GitHub or a compatible Markdown viewer.

```mermaid
flowchart TD
  C[Mock customer: English or Hindi speech] --> E[ElevenLabs voice agent]
  E --> W[n8n authenticated webhook]
  T[Text / no-answer simulator] --> W
  W --> A[FastAPI /api/turn]
  subgraph LG[LangGraph state and conditional routes]
    CA[Calling agent: classify response] -->|Confirm / Cancel / Reschedule / Invalid / No answer| DA[Decision agent]
    CA -->|Details or question| DE[Detail agent]
    CA -->|Urgent or unclear| H[Human handoff]
    DE -->|Bilingual JSON| DA
    DE -->|Known FAQ| R[Respond]
    DE -->|Missing FAQ / unclear| H
    DA -->|Full slot| H
    DA -->|Decision + reason| R
    H --> R
    F[FAQ and price list] --> DE
  end
  A --> CA
  R --> P[(PostgreSQL transaction)]
  P --> M[(MongoDB call documents)]
  P --> N[n8n reply then snapshot]
  N --> S[Google Sheets: logs, schedule, human queue, waiting list]
  N --> E
  LG -.-> LS[LangSmith]
```

State includes event, visit, customer, details, intent, route, reason, message, handoff and updated mock schedule.
