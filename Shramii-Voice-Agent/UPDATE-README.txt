SHRAMII — CONVERSATIONAL VOICE AGENT UPDATE
Install this patch in the existing project, NOT in a new independent Docker project.

WHAT THIS UPDATE DOES
- Restores the assignment's 1/2/3 greeting, then asks why the appliance needs repair, the nearest landmark and the customer's preferred time.
- Recognizes clear natural confirm/cancel/reschedule expressions while preserving the true transcript. Acknowledges details, supports out-of-order answers and avoids repeating already-saved questions.
- Responds differently to known FAQs, human requests, vague times, unavailable slots, urgent issues and opt-outs.
- Recognizes common English/Hindi speech and handles a stray Hindi filler in English.
- Schedules on the existing booked date only, with a 60-minute mock visit duration and overlap checks. Requested date changes require manual review. Existing seed slots are not a list of allowed times.
- Preserves PostgreSQL/MongoDB data, n8n workflow and credentials, Google Sheet headers/ID and ngrok settings.
- The first message says "scheduled repair visit" rather than "tomorrow" because the preserved mock dataset may have been seeded on an earlier day.

INSTALL ON WINDOWS
1. End any active ElevenLabs conversation. Back up your original project folder or any custom edits.
2. Extract this ZIP. Open the extracted Shramii-Conversational-Update folder. Copy the app, database, data, elevenlabs and tests folders INTO the existing Shramii-Voice-Agent folder that already contains compose.yaml and .env. Merge same-name folders and replace matching files. Keep everything else; do not delete the original folder.
3. Open a VS Code terminal in the original folder. Run:
   python -m unittest tests.test_policy -v
   docker compose up -d --build backend
   docker compose ps
   docker compose logs --tail=30 backend
   The Python unit tests use isolated memory, not the live database or spreadsheet.
4. In your browser open http://localhost:8001/health (your existing host port). Expect {"ok":true}. Keep the Docker containers and the existing authenticated ngrok tunnel online. Check 127.0.0.1:4040 and n8n's published workflow. These checks do not create new customer call records.
5. In ElevenLabs Agent settings paste the whole elevenlabs/first-message.txt into First message and elevenlabs/agent-prompt.txt into Instructions. Keep the existing webhook and auth. Use the tool-field-guidance.txt to set the correct parameters. For the recording, choose V03 if not already used. V02 may be in human review; a fresh preview does not clear that booking.
6. Set English as primary language; Hindi as an additional language. Publish. Keep Mock tools OFF to exercise real n8n and Sheets.
7. When ready to record, start ONE preview conversation on V03 and speak the demo lines below once, waiting for each answer. No live trial run is needed merely to install the patch.
8. Open CallLog and Schedule in the existing sheet to show the newly saved details and status.

ONE-TAKE VOICE SCRIPT (customer lines; wait for agent after each)
- "One."
- "My refrigerator is not cooling."
- "Near City Hospital."
- "I prefer five fifteen PM."
Expected: V03 should progress from booked -> awaiting_details -> confirmed at 17:15 if availability remains unchanged. The exact live tool response is authoritative. Do not claim a confirmation if it says human review.
The recorded mock data may have an earlier seed date; use the actual date in Schedule, not an invented tomorrow date.
A new preview preserves the existing visit's data. For a different demonstration case, choose a different unused mock visit ID. Do not reset the database, delete volumes, or clear your Sheets to install this patch.

WHAT WAS VERIFIED / LIMITATIONS
21 offline unit tests passed, including the original 8 required cases and the fresh-visit demo dialogue. No live ElevenLabs call was made and no sheet row or database record was changed by these tests. Live Docker startup, voice transcription, authentication and n8n/Sheets writes must run on your laptop.
The mock backend uses deterministic intents and field extraction in DEMO_MODE=true. It is not unrestricted general-purpose conversational intelligence. With your own model key, DEMO_MODE=false uses LangChain structured extraction; the booking decisions remain backend rules. Human handoff is a queue entry, not a live transfer. New dates or entirely new bookings are out of scope for the assignment demonstration.
