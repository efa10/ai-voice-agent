"""Run all test cases, or interact with a mock visit. Python 3.10+ (no pip install)."""
import json,sys
from tests.test_policy import run_cases,call
from app.policy import seed
if "--interactive" in sys.argv:
    db=seed()
    print("Mock visits V01–V10. Enter e.g. V01 then 1. Type /noanswer to simulate no answer.")
    vid=input("Visit ID: ").strip().upper()
    while vid in db["visits"]:
        try: u=input("Customer: ")
        except (KeyboardInterrupt,EOFError): break
        if u=="/quit": break
        a=call(db,vid,"" if u=="/noanswer" else u,"no_answer" if u=="/noanswer" else "reply")
        print(json.dumps(a,ensure_ascii=False,indent=2))
else:
    for r in run_cases():
        a=r["result"]
        print(f"{r['case']}: {a['status']} | {a['reason']} | promoted={a['promoted_visits']}")
