# SHRAMII — Bilingual AI Voice Agent
**AI/ML Intern Assignment | mock repair visits | English + Hindi**

An ElevenLabs voice agent records each reply through n8n, which calls a FastAPI backend. LangGraph routes a calling, detail and decision agent with a human-handoff node. PostgreSQL is authoritative for the booking and technician schedule; MongoDB saves transcript/structured analysis documents; n8n projects records into Google Sheets. No real customer's phone number is included.

## 1. Start here: run without accounts

Extract this folder, open VS Code, choose **File > Open Folder > Shramii-Voice-Agent** and open Terminal. With Python 3.10+ installed:

```bash
python simulate.py
python -m unittest tests.test_policy -v
python simulate.py --interactive
```

The first command shows all eight assignment cases. Interactive mode lets you select a mock visit (V01–V10) and enter replies. Enter `/noanswer` for a missed call or `/quit` to exit. This offline simulation runs the same business rules directly; it does **not** run LangGraph, PostgreSQL, MongoDB or ElevenLabs. It needs no API key.

Example successful chat on V01:

1. Enter `1`.
2. Enter `Fridge is not cooling; near City Hospital; 9 AM`.
3. The visit should be confirmed and details displayed.

## 2. Run the actual backend and n8n

Install **Docker Desktop** and start Docker. Use Docker Compose V2. The included Compose starts PostgreSQL 16, MongoDB 7, the Python/FastAPI/LangGraph backend and self-hosted n8n. It uses the current n8n image on first pull; see version note below.

Windows PowerShell:
```powershell
Copy-Item .env.example .env
notepad .env
docker compose up -d --build
docker compose ps
docker compose logs -f backend
```

macOS/Linux: use `cp .env.example .env` instead of Copy-Item. In .env, replace every CHANGEME value with your own secret; for the DB passwords use URL-safe characters (letters/numbers/underscore). Keep `.env` private; never upload it to GitHub, share screenshots of keys or send secrets in chat.

Backend health: open <http://localhost:8000/health> (should show `{"ok":true}`).
API docs: <http://localhost:8000/docs>. Use the value of BACKEND_API_KEY as header `x-api-key` in local requests.

n8n: open <http://localhost:5678> and create the local owner account if prompted.

### Mock data and safeguards

On first startup the system seeds tomorrow's date in Asia/Kolkata, 10 booked visits, 3 technicians, 4 waiting customers and 12 total slots (09:00, 11:00, 14:00, 16:00 per technician). IDs are V01–V10 and C01–C14, with synthetic phone placeholders. No outbound calls are automatically initiated. Waiting-list promotions are **offers / reserved slots awaiting acceptance**, not confirmed visits.

A repeat startup preserves the data. To seed a new tomorrow or rerun independent demos, use the local reset endpoint (only enabled when ALLOW_DEMO_RESET=true) and clear the Google Sheet data rows separately. Don't reset a real database. You can also isolate test cases offline without altering the running project.

## 3. Prepare Google Sheets (use your existing spreadsheet if desired)

Create one spreadsheet named **Shramii Voice Agent** or open your existing sheet. Create/rename four tabs to exactly:

| Tab | Purpose | Unique column |
|---|---|---|
| CallLog | Every reply, wrong key and no answer; transcript, all details, reasons | event_id |
| Schedule | All 12 slot rows, including empty slots and their statuses | slot_key |
| HumanQueue | Every event sent to manual review | event_id |
| WaitingList | Waiting customers, position, preferred slot, promotion status | waiting_id |

For each tab, import its matching CSV from `spreadsheet/` using File > Import > Upload > Replace current sheet (only in a new/empty tab), or copy the entire first header row into row 1. Do not rename columns. **The n8n input fields have the exact same names for automatic mapping.** Don't set up a protected or merged header row. Google Sheets is a view, not the scheduling database; edits there do not change bookings.

Copy the spreadsheet ID (the string between `/d/` and `/edit` in its URL).

## 4. Import and configure n8n

1. In n8n create a workflow > menu (…) > **Import from File**; select `n8n/01-elevenlabs-voice-workflow.json`.
2. Open **Voice Webhook**. Auth is Header Auth. Create a credential named Shramii Voice Webhook with Name `X-Shramii-Webhook-Key` and a new long random secret value. This is separate from BACKEND_API_KEY.
3. Open **Process Turn** and **Get Database Snapshot**. Assign a different Header Auth credential: Name `X-API-Key`, Value = BACKEND_API_KEY from .env. URLs are already set to `http://backend:8000` (Docker internal address; not localhost).
4. For **Upsert CallLog**, **Upsert Schedule**, **Upsert HumanQueue**, **Upsert WaitingList**, connect Google Sheets credentials. Use Google OAuth2 or a Google service account. For self-hosted OAuth2, create your own Google Cloud OAuth client, enable Google Sheets API + Google Drive API, and copy the callback URL displayed by n8n into the client's authorized redirect URIs. A service account is also possible: enable APIs, configure its credential in n8n and share the spreadsheet with its service account email as Editor.
5. In each node select your spreadsheet (By ID) and select the correct tab by name or from the list. Operation **Append or Update Row**, Mapping mode **Map Automatically**. Select matching column from the table above. Refresh column schema if needed. Set cell input to RAW if visible. The workflow also neutralizes formula-like strings from user speech.
6. Import `n8n/02-manual-sheets-sync.json` into a second workflow and configure the same backend and Sheets credentials and four tab selections. Click Execute Workflow; initial schedule and waiting list should appear. This is also your recovery workflow if spreadsheet or Mongo syncing fails.
7. In the first workflow select **Listen for test event** and make the request below. Check the execution output and the spreadsheet. When ready publish/activate it and use the **Production URL** (not the test URL). Do not publish before the credential is configured.

The first workflow responds to ElevenLabs immediately after the authoritative DB transaction, then updates the Sheets projection. If the Sheets write fails, the caller still receives the correct booking decision; inspect the execution and rerun the manual sync. The snapshot also retries missed Mongo documents using PostgreSQL's durable event records.

### Test n8n first (PowerShell)

Replace SECRET with your private webhook credential. Select Listen for test event before making the first call. Use /webhook/ instead of /webhook-test/ after publishing.

```powershell
$body = @{
  visit_id = "V01"
  utterance = "1"
  event_type = "reply"
  conversation_id = "mock-test-1"
  event_id = "demo-event-001"
  language = "en"
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://localhost:5678/webhook-test/shramii/turn" -Headers @{"X-Shramii-Webhook-Key"="SECRET"} -ContentType "application/json" -Body $body
```

Next send the details with a different event_id and utterance `Fridge is not cooling; near City Hospital; 9 AM`. You should see status confirmed. Sending the exact same event_id + payload retries the stored response without duplicate booking or event rows. If the same ID is used with different data, backend returns HTTP 409.

### Existing n8n Cloud users

The JSON was built for the included self-hosted stack. If using n8n Cloud instead, deploy the FastAPI service with PostgreSQL and MongoDB on a reachable HTTPS host, change both HTTP Request URLs to that host, and configure the backend credential there. `http://backend:8000` only works inside the included Docker network.

## 5. Connect ElevenLabs

ElevenLabs needs a secure public HTTPS webhook. localhost is not reachable from ElevenLabs.

For a temporary demo, use an HTTPS tunnel to local port 5678 (for example, Cloudflare Tunnel or ngrok), and use the public root URL in WEBHOOK_URL in .env. Recreate the n8n container after changing the environment: `docker compose up -d n8n`. The n8n editor should have an owner password and the webhook must have header authentication; a temporary tunnel may expose the editor as well. For production, use a proper restricted reverse proxy exposing only the desired webhook path and a separate private editor. Stop the tunnel when finished.

In ElevenLabs:

1. Open **Agents** (ElevenAgents, formerly Conversational AI) and create a new agent, e.g. Shramii Repair Voice Agent.
2. In the agent settings set English as the default, add Hindi, and select a multilingual voice.
3. Paste the complete text from `elevenlabs/agent-prompt.txt` into the system prompt. Set first message: “Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule. You can also say your choice.”
4. Create a string dynamic variable **visit_id** with a test value **V01**. The system conversation variable is `system__conversation_id`. During demo use the chosen mock visit ID as the dynamic variable; do not allow caller speech to change the ID.
5. Add a **Server / Webhook Tool**. Name: `process_customer_turn`. Description: Record each customer turn and obtain the authoritative response. Method POST. URL: `https://YOUR-PUBLIC-HOST/webhook/shramii/turn` (copy the published n8n production webhook).
6. Configure the tool's header `X-Shramii-Webhook-Key` as a secret, identical to the first n8n credential. Don't put it in the prompt or body. Set timeout to around 30–60 seconds, depending on UI limits.
7. Use `elevenlabs/tool-parameters.json` as the field-by-field configuration reference (not an ElevenLabs API import file). Select the value source per row:

| Name | Type | Value source |
|---|---|---|
| visit_id | String | Dynamic variable visit_id |
| utterance | String | Extract from conversation: exact latest customer words |
| conversation_id | String | Dynamic variable system__conversation_id |
| language | String | Extract from conversation: en or hi |
| event_type | String | Constant reply |

Make all five required. The webhook sends JSON automatically. You do not need to send event_id: the n8n workflow generates it per execution. For a real system, use a provider turn ID that survives webhook retries.
8. Save the agent. Try **Test / Talk to agent** in browser with microphone permissions. Say “one” or “1”; then, “Fridge is not cooling, near City Hospital, 9 AM.” Check n8n executions, CallLog and Schedule.

**Phone/no-answer:** This project uses the assignment's permitted browser/text simulation. Spoken 1/2/3 substitutes for telephone keypad presses. For no answer, submit a normal webhook request with event_type `no_answer` and empty utterance via PowerShell; the agent cannot infer an unanswered phone attempt. An actual PSTN implementation would require a consented phone number, telephony account and signed provider call-status webhooks, mapped into these events. No real numbers should be used here.

## 6. Enable real model calls and LangSmith

The default DEMO_MODE=true uses a conservative parser and the real LangGraph backend, so the API can be exercised without a model key. To demonstrate actual LangChain **model calls, prompts and Pydantic structured output**, change `.env`:
```dotenv
DEMO_MODE=false
OPENAI_API_KEY=your_private_model_key
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your_private_langsmith_key
LANGSMITH_PROJECT=shramii-voice-agent
```
Create these keys in your own provider accounts. A model key requires separate API access/billing, not just ChatGPT Plus. RAG uses a small lexical retrieval over explicit LangChain Document FAQ records, returning only supported answers and escalating unknown repair costs. No embeddings or paid vector DB are necessary for four documents.

Restart `docker compose up -d backend`. Run:
```bash
docker compose exec backend python -m app.trace_demo
```
Visit <https://smith.langchain.com/> > your project. Copy the **assignment_success** trace link and **assignment_failed_faq** trace link (intentional evaluation failure when FAQ cannot satisfy the unknown repair cost, with human escalation). The script runs on isolated in-memory mock data, not on real bookings. Traces are not bundled; the two links must be generated in your own account.

## 7. Databases and queries

PostgreSQL stores structured relational data: customers, visits, technicians, waiting list, schedule and durable call responses. Foreign keys connect the records and the primary key prevents double-booking a technician on the same date and time. The UNIQUE visit_id prevents a visit occupying multiple slots. The scheduling operation and event record are committed together, with a transaction advisory lock to serialize this small demo. Existing slots are held for unclear cases, unanswered calls and opt-outs; only cancellations or successful moves release a slot.

MongoDB stores flexible per-event conversation transcripts, extracted JSON, collected details and decision logs. Variations in free-text exchanges fit document storage; a unique event ID supports repeat-safe upsert. Human handoff is a queue entry and not a live agent transfer. SQL is authoritative; Mongo writes are retried via snapshots after outages.

SQL schema: `database/schema.sql`; query: `database/queries.sql`.
Run Postgres query:
```bash
docker compose exec postgres psql -U shramii -d shramii
```
Paste the SELECT from the queries file. Exit with `\q`.

Mongo query (replace MONGO_PASSWORD with your own):
```bash
docker compose exec mongo mongosh -u shramii -p MONGO_PASSWORD --authenticationDatabase admin
```
```javascript
use shramii
db.call_events.findOne()
db.call_events.find({"agent_decision.human_handoff":true})
```

## 8. Assignment submission checklist

- Code repository: this folder with README, API and workflow configurations.
- Three minutes demo: follow `docs/demo-video-script.md`; record your live run.
- Trace links: generate both as described in Section 6.
- Flow: `docs/flow-diagram.md`; one page integration design: `docs/integration-design.md`.
- Eight outputs: `docs/test_results.json` and `docs/test-results.md`.
- Ten Hindi/English sample training rows: `data/training_examples.jsonl`.
- Price list and FAQ: `data/faq.md`.
- Mock voice tool: `elevenlabs/`; import n8n workflows: `n8n/`.

### Push to GitHub

In this folder, after creating an empty GitHub repository:
```bash
git init
git add .
git commit -m "Build Shramii AI voice agent"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPOSITORY.git
git push -u origin main
```
Ensure .env is not tracked (`git status` and `git ls-files .env`).

## 9. Security and limits

- Only mock data. No real calls, no stored real phone numbers, no actual dispatches.
- Header secrets protect demo requests; fixed demo visit IDs are not real account authentication. Real booking IDs must be bound to a verified session/customer.
- Offline tests assert the eight scenarios, Hindi, known FAQ, waitlist, partial extraction, cancellation and opt-out. Docker, live ElevenLabs, n8n import and Google OAuth require your own environment/credentials; they were not end-to-end verified here.
- Keyword safeguards and demo parser cover the test cases but are not a production NLU/safety system. Real prompt extraction is optional; risk controls and human queue need production review. No-answer and actual DTMF are simulated, not provider-integrated.
- Sheets sync is eventually consistent; concurrent projections may temporarily be out of order. Run manual sync after activity. PostgreSQL enforces the schedule. Google Sheets formula-like values are neutralized.
- The demo seeds fixed IDs for one day; reset for a new date. The reset is destructive for this mock database. Turn off ALLOW_DEMO_RESET before any deployment.
- n8n version and UI labels may evolve; this JSON uses standard node types and resource mapping config, but select your credentials/document/tabs after import. Pin a verified n8n version after your first successful run.

Official reference:
- https://elevenlabs.io/docs/eleven-agents/customization/tools/webhook-tools
- https://elevenlabs.io/docs/eleven-agents/customization/personalization/dynamic-variables
- https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.webhook/
- https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.googlesheets/
- https://docs.langchain.com/oss/python/langgraph/overview
