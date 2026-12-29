"""No accounts or dependencies required: exercises the exact business-rule nodes."""
import unittest
from app.policy import seed, execute_offline, output, schedule_rows, tomorrow, preferred_time, offline_extract, available
from uuid import uuid4

def call(db,vid,utterance="",event_type="reply",lang="en"):
    return output(execute_offline(db,{"visit_id":vid,"utterance":utterance,"event_type":event_type,"language":lang,"event_id":str(uuid4()),"conversation_id":"test"}))["agent_response"]

def run_cases():
    out=[]
    def run(name, fn):
        db=seed()
        a=fn(db)
        out.append({"case":name,"result":a,"schedule":schedule_rows(db,tomorrow())})
    run("1 – Press 7",lambda db:call(db,"V01","7"))
    run("2 – No answer",lambda db:call(db,"V02",event_type="no_answer"))
    def change(db):
        call(db,"V03","1")
        return call(db,"V03","Actually, I will not be home")
    run("3 – Confirm then not home",change)
    def unclear(db):
        call(db,"V04","3")
        return call(db,"V04","Come sometime after lunch, maybe")
    run("4 – Vague time",unclear)
    def full(db):
        call(db,"V05","3")
        return call(db,"V05","Washing machine not spinning; near City Hospital; 9 AM")
    run("5 – Full slot",full)
    run("6 – Burning smell",lambda db:call(db,"V06","There is a burning smell from the appliance"))
    run("7 – Unknown repair price",lambda db:call(db,"V07","How much will the repair cost?"))
    run("8 – Opt out",lambda db:call(db,"V08","Do not call me again"))
    return out

class PolicyTests(unittest.TestCase):
    def test_required_cases(self):
        cases=run_cases()
        expected=["booked","no_answer","cancelled","human_review","human_review","human_review","human_review","do_not_call"]
        self.assertEqual([c["result"]["status"] for c in cases],expected)
        self.assertIn("Invalid option",cases[0]["result"]["message"])
        self.assertEqual(cases[2]["result"]["promoted_visits"],["P01"])
        self.assertTrue(all(cases[i]["result"]["human_handoff"] for i in (1,3,4,5,6,7)))
        self.assertEqual(next(r["time_slot"] for r in cases[4]["schedule"] if r["visit_id"]=="V05"),"11:00")
    def test_success_hindi_and_no_conflict(self):
        db=seed(); call(db,"V10","3")
        a=call(db,"V10","फ्रिज ठंडा नहीं कर रहा; पास सिटी हॉस्पिटल; शाम 4","reply","hi")
        self.assertEqual(a["status"],"confirmed")
        self.assertEqual(a["details"]["preferred_time_slot"],"16:00")
        keys=list(db["schedule"]); self.assertEqual(len(keys),len(set(keys)))
        self.assertEqual(len({r["visit_id"] for r in db["schedule"].values()}),len(db["schedule"]))
    def test_move_and_waitlist(self):
        db=seed(); call(db,"V04","3")
        a=call(db,"V04","Fridge not cooling; near Park; 4 PM")
        self.assertEqual(a["status"],"confirmed")
        self.assertEqual(a["promoted_visits"],["P01"])
        self.assertEqual(db["schedule"][tomorrow()+"|T02|16:00"]["visit_id"],"V04")
    def test_known_faq(self):
        db=seed(); a=call(db,"V01","What is the inspection fee?")
        self.assertEqual(a["knowledge_source"],"inspection")
        self.assertIn("299",a["message"])
        self.assertFalse(a["human_handoff"])
    def test_opt_out_persistent(self):
        db=seed(); call(db,"V01","Do not call me again")
        self.assertTrue(db["customers"]["C01"]["do_not_call"])
        self.assertEqual(call(db,"V01","1")["status"],"do_not_call")
    def test_partial(self):
        db=seed(); call(db,"V01","1")
        a=call(db,"V01","Fridge not cooling")
        self.assertEqual(a["status"],"awaiting_details")
        self.assertEqual(a["details"]["appliance_problem"],"Fridge not cooling")
        self.assertEqual(call(db,"V01","near Park; 9 AM")["status"],"confirmed")
    def test_arbitrary_time(self):
        db=seed()
        a=call(db,"V02","One.")
        self.assertIn("time",call(db,"V02","Washing machine leaking; near City Hospital")["message"])
        self.assertNotIn("9 AM",a["message"])
        a=call(db,"V02","5:15 p.m.")
        self.assertEqual(a["status"],"confirmed")
        self.assertEqual(a["details"]["preferred_time_slot"],"17:15")
        self.assertTrue(any(r["visit_id"]=="V02" and r["time_slot"]=="17:15" for r in schedule_rows(db,tomorrow())))
    def test_overlap(self):
        db=seed(); call(db,"V10","3")
        a=call(db,"V10","Fridge not cooling; near Park; 10:30 AM")
        self.assertEqual(a["status"],"human_review")
        self.assertTrue(a["human_handoff"])
        self.assertEqual(next(r["slot"] for r in db["schedule"].values() if r["visit_id"]=="V10"),"16:00")
    def test_spoken_time_variants(self):
        for text,want in [("Nine in the morning.","09:00"),("9:00 a.m.","09:00"),("six thirty in the evening","18:30"),("3:45 PM","15:45"),("शाम ६:१५","18:15"),("17:35","17:35")]:
            self.assertEqual(preferred_time(text),want,text)
        self.assertIsNone(preferred_time("Maybe later"))
        self.assertIsNone(preferred_time("9 AM or 6 PM"))
        self.assertEqual(offline_extract("Uh, wait, my washing machine is leaking, near City Hospital, 9 a.m.")["appliance_problem"],"washing machine is leaking")
    def test_cancel_no_second_promotion(self):
        db=seed(); call(db,"V01","2")
        a=call(db,"V01","2")
        self.assertEqual(a["promoted_visits"],[])
        self.assertEqual(sum(v["status"]=="promoted" for v in db["waiting"].values()),1)
    def test_recording_full_flow(self):
        db=seed()
        a=call(db,"V03","One.")
        self.assertEqual(a["status"],"awaiting_details")
        self.assertIn("What appliance",a["message"])
        a=call(db,"V03","My refrigerator is not cooling.")
        self.assertEqual(a["details"]["appliance_problem"],"refrigerator is not cooling")
        self.assertIn("noted the appliance problem",a["message"])
        self.assertIn("nearest landmark",a["message"])
        a=call(db,"V03","Near City Hospital.")
        self.assertEqual(a["details"]["address_landmark"],"City Hospital")
        self.assertIn("noted the landmark",a["message"])
        self.assertIn("time would work best",a["message"])
        a=call(db,"V03","I prefer 5:15 PM.")
        self.assertEqual(a["status"],"confirmed")
        self.assertEqual(a["details"]["preferred_time_slot"],"17:15")
        self.assertEqual(a["visit_date"],tomorrow())
        self.assertIn("17:15",a["message"])
    def test_natural_confirm_and_out_of_order_details(self):
        db=seed()
        raw="Hello, I would like to confirm my order."
        state=execute_offline(db,{"visit_id":"V03","utterance":raw,"event_type":"reply","language":"en","event_id":"raw-test"})
        self.assertEqual(output(state)["sheet_row"]["utterance"],raw)
        self.assertEqual(state["status"],"awaiting_details")
        a=call(db,"V03","5:15 PM")
        self.assertIn("What appliance",a["message"])
        a=call(db,"V03","Washing machine is leaking; near City Hospital")
        self.assertEqual(a["status"],"confirmed")
        self.assertEqual(a["details"]["preferred_time_slot"],"17:15")
    def test_natural_cancel_and_negation(self):
        db=seed()
        a=call(db,"V05","I don't want to cancel my appointment.")
        self.assertEqual(a["status"],"booked")
        self.assertIn("confirm, cancel, or reschedule",a["message"])
        a=call(db,"V05","I would like to cancel my appointment.")
        self.assertEqual(a["status"],"cancelled")
    def test_natural_reschedule_with_time_in_same_reply(self):
        db=seed(); call(db,"V03","1")
        call(db,"V03","Fridge is not cooling; near City Hospital; 9 AM")
        a=call(db,"V03","Can you reschedule my visit to 5:15 PM?")
        self.assertEqual(a["status"],"confirmed")
        self.assertEqual(a["details"]["preferred_time_slot"],"17:15")
    def test_faq_interrupts_without_losing_booking_context(self):
        db=seed(); call(db,"V03","1")
        call(db,"V03","Fridge is not cooling")
        a=call(db,"V03","How can I pay?")
        self.assertEqual(a["knowledge_source"],"payment")
        self.assertIn("UPI",a["message"])
        self.assertEqual(a["status"],"awaiting_details")
        a=call(db,"V03","What is your inspection fee?")
        self.assertEqual(a["knowledge_source"],"inspection")
        self.assertIn("299",a["message"])
        a=call(db,"V03","City Hospital")
        self.assertEqual(a["details"]["address_landmark"],"City Hospital")
        self.assertEqual(call(db,"V03","5 15 PM")["status"],"confirmed")
    def test_problem_collected_separately(self):
        db=seed(); call(db,"V03","1")
        a=call(db,"V03","Washing machine")
        self.assertFalse(a["details"].get("appliance_problem"))
        self.assertIn("problem are you experiencing",a["message"])
        a=call(db,"V03","It is leaking")
        self.assertIn("leaking",a["details"]["appliance_problem"])
        self.assertIn("nearest landmark",a["message"])
    def test_hindi_filler_does_not_change_english(self):
        db=seed(); call(db,"V03","1")
        a=call(db,"V03","अ, my washing machine is leaking.","reply","hi")
        self.assertIn("nearest landmark",a["message"])
    def test_request_human_and_unknown_faq_distinct(self):
        db=seed()
        a=call(db,"V03","I want to speak to a human representative")
        self.assertTrue(a["human_handoff"])
        self.assertIn("request for human assistance",a["message"])
        a=call(db,"V04","Do you provide a warranty?")
        self.assertTrue(a["human_handoff"])
        self.assertIn("don't have a verified answer",a["message"])
    def test_unqualified_time_does_not_cancel_appointment(self):
        db=seed(); call(db,"V03","1")
        call(db,"V03","Fridge leaking; near City Hospital")
        a=call(db,"V03","two")
        self.assertEqual(a["status"],"awaiting_details")
        self.assertIn("Did you mean",a["message"])
        self.assertEqual(call(db,"V03","I prefer 5:15 PM")["status"],"confirmed")
    def test_date_change_requires_review(self):
        db=seed(); call(db,"V03","1")
        a=call(db,"V03","Fridge leaking; near City Hospital; next week at 5:15 PM")
        self.assertEqual(a["status"],"human_review")
        self.assertIn("changing the date",a["message"])
        self.assertEqual(next(r["slot"] for r in db["schedule"].values() if r["visit_id"]=="V03"),"09:00")
    def test_details_before_explicit_choice_do_not_book(self):
        db=seed()
        a=call(db,"V03","Fridge leaking; near City Hospital; 5:15 PM")
        self.assertEqual(a["status"],"booked")
        self.assertIn("press or say 1",a["message"].lower())
        self.assertEqual(next(r["slot"] for r in db["schedule"].values() if r["visit_id"]=="V03"),"09:00")
        self.assertEqual(call(db,"V03","I want to confirm my visit")["status"],"confirmed")

if __name__=="__main__": unittest.main()
