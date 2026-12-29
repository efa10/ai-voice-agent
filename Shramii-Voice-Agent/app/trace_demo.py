"""Run inside backend container with LANGSMITH_TRACING=true. Mock-only, no DB mutation."""
from langsmith import traceable, Client
from uuid import uuid4
from .graph import build_graph
from .policy import seed, output
graph=build_graph()
@traceable(name="assignment_success")
def success():
    db=seed(); run=lambda u:graph.invoke({"db":db,"event":{"visit_id":"V01","event_id":str(uuid4()),"utterance":u,"event_type":"reply","language":"en"}})
    db=run("1")["db"]
    result=output(run("Fridge not cooling; near City Hospital; 9 AM"))
    if result["agent_response"]["status"]!="confirmed": raise RuntimeError("Expected confirmed")
    return result
@traceable(name="assignment_failed_faq")
def failed():
    result=output(graph.invoke({"db":seed(),"event":{"visit_id":"V02","event_id":str(uuid4()),"utterance":"How much will the repair cost?","event_type":"reply","language":"en"}}))
    if result["agent_response"]["human_handoff"]:
        # Explicit evaluation failure, not a manufactured infrastructure outage:
        # FAQ cannot satisfy this request, so the eval run is flagged as failed.
        raise RuntimeError("Unknown repair total; FAQ cannot answer; correctly escalated to human")
    return result
if __name__=="__main__":
    print("Successful:",success()["agent_response"]["status"])
    try: failed()
    except RuntimeError as exc: print("Expected failed evaluation:",exc)
    try: Client().flush()
    except Exception: pass
    print("Open https://smith.langchain.com/ and copy the two run links from your project.")
