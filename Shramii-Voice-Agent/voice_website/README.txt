ADD THE WEBSITE TO YOUR EXISTING SHRAMII VOICE AGENT PROJECT
1. Extract the add-on ZIP and copy the voice_website folder (not just the files inside) into the original Shramii-Voice-Agent folder where compose.yaml and simulate.py already exist.
2. Leave .env, compose.yaml, app, n8n, database and other existing files alone.
3. Keep the existing Docker containers and ngrok tunnel running.
4. In the original VS Code project terminal execute:
   python -m voice_website.server
5. Open http://localhost:8090 in Chrome. Leave the terminal running.
6. Click Check under Local services. These read-only checks cost no ElevenLabs credits and create no webhook/customer records.
7. Copy your published existing ElevenLabs Agent ID or settings-page URL, paste it into the website and click Load voice widget. No new agent or workflow is created.
8. Your real agent should retain the existing production n8n webhook, header authentication, updated Instructions and fixed visit_id (V03 if unused). Set voice mode and allow localhost for the mock public widget. If private authentication is enabled, don't disable it just to make the widget work; use a signed-session integration or configure an appropriate mock-only public agent with origin restrictions.
9. When recording, click Start voice call in the widget, allow microphone access and speak. Click End call as soon as the conversation is finished. This real call consumes your normal ElevenLabs quota. Show n8n execution and the Sheets updates after the call.
10. Voice practice mode is optional, uses browser recognition/synthesis and calls the existing app.policy in memory on a fresh mock booking. No ElevenLabs or n8n requests / real DB writes. Use Chrome or Edge. Browser speech recognition can require internet; microphone and speech voices vary by browser.

TESTING / LIMITATIONS
The add-on reuses your existing app.policy rather than duplicating it. It assumes you previously applied the conversational update. Its local HTTP practice flow is independently testable. The live ElevenLabs widget / mic / n8n integration needs your laptop and account, and is not pre-tested with a paid call. The development website binds to 127.0.0.1 only. Do not open another ngrok tunnel for it.
