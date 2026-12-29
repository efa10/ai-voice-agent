// In mongosh:
use shramii
db.call_events.createIndex({ "agent_decision.human_handoff": 1 })
db.call_events.find({"agent_decision.human_handoff": true}, {visit_id:1, transcript:1, extracted_json:1, agent_decision:1})
db.call_events.findOne()
