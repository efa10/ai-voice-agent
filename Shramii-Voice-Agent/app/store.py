"""Postgres is authoritative; Mongo is an idempotent document projection."""
import os
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pymongo import MongoClient
from .policy import seed, tomorrow, schedule_rows, output, minutes

def connect():
    return psycopg.connect(os.environ["DATABASE_URL"],row_factory=dict_row)

def lock(conn):
    # Serialize the small demo's schedule mutations; SQL uniqueness is the final guard.
    conn.execute("SELECT pg_advisory_xact_lock(731240)")

def load(conn):
    def rows(table,key):
        return {r[key]:r for r in conn.execute("SELECT * FROM "+table).fetchall()}
    visits=rows("visits","visit_id")
    for v in visits.values(): v["visit_date"]=str(v["visit_date"])
    sch={}
    for r in conn.execute("SELECT * FROM final_schedule").fetchall():
        r["visit_date"]=str(r["visit_date"]); sch[f'{r["visit_date"]}|{r["technician_id"]}|{r["slot"]}']=r
    return {"customers":rows("customers","customer_id"),"visits":visits,"waiting":rows("waiting_list","waiting_id"),"schedule":sch,"technicians":{r["technician_id"]:r["name"] for r in conn.execute("SELECT * FROM technicians")}}

def persist(conn,db):
    for c in db["customers"].values():
        conn.execute("INSERT INTO customers VALUES (%s,%s,%s,%s) ON CONFLICT(customer_id) DO UPDATE SET do_not_call=EXCLUDED.do_not_call",(c["customer_id"],c["name"],c["phone"],c["do_not_call"]))
    for tid,name in db["technicians"].items():
        conn.execute("INSERT INTO technicians VALUES (%s,%s) ON CONFLICT DO NOTHING",(tid,name))
    for v in db["visits"].values():
        conn.execute("INSERT INTO visits VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT(visit_id) DO UPDATE SET status=EXCLUDED.status,details=EXCLUDED.details,reason=EXCLUDED.reason",(v["visit_id"],v["customer_id"],v["visit_date"],v["status"],Jsonb(v["details"]),v["reason"]))
    for w in db["waiting"].values():
        conn.execute("INSERT INTO waiting_list VALUES (%s,%s,%s,%s,%s) ON CONFLICT(waiting_id) DO UPDATE SET status=EXCLUDED.status",(w["waiting_id"],w["customer_id"],w["preferred_slot"],w["status"],w["position"]))
    conn.execute("DELETE FROM final_schedule")
    for r in db["schedule"].values():
        conn.execute("INSERT INTO final_schedule VALUES (%s,%s,%s,%s)",(r["visit_date"],r["technician_id"],r["slot"],r["visit_id"]))

def init_db():
    from pathlib import Path
    with connect() as conn:
        conn.execute(Path(__file__).resolve().parent.parent.joinpath("database/schema.sql").read_text())
        lock(conn)
        if not conn.execute("SELECT 1 FROM visits LIMIT 1").fetchone(): persist(conn,seed())

def reset_db():
    with connect() as conn:
        lock(conn)
        conn.execute("TRUNCATE call_responses,final_schedule,waiting_list,visits,technicians,customers")
        persist(conn,seed())
    with MongoClient(os.environ["MONGODB_URL"],serverSelectionTimeoutMS=2500) as m:
        m.shramii.call_events.delete_many({})

def mongo_save(event,result):
    a=result["agent_response"]
    doc={"_id":event["event_id"],"visit_id":event["visit_id"],"conversation_id":event.get("conversation_id",""),"timestamp":event["timestamp"],"transcript":[{"role":"customer","text":event.get("utterance","")},{"role":"agent","text":a["message"]}],"extracted_json":result["extracted"],"collected_details":a["details"],"agent_decision":a}
    try:
        with MongoClient(os.environ["MONGODB_URL"],serverSelectionTimeoutMS=2000) as m:
            m.shramii.call_events.update_one({"_id":doc["_id"]},{"$set":{k:v for k,v in doc.items() if k!="_id"}},upsert=True)
        return True
    except Exception: return False

def process(event, graph):
    with connect() as conn:
        lock(conn)
        existing=conn.execute("SELECT payload,response FROM call_responses WHERE event_id=%s",(event["event_id"],)).fetchone()
        if existing:
            # Reject accidental reuse for a different event.
            original=existing["payload"]
            if any(original.get(k)!=event.get(k) for k in ("visit_id","utterance","event_type","conversation_id","language")):
                raise ValueError("event_id already used with different data")
            event=original; result=existing["response"]
        else:
            db=load(conn)
            if event["visit_id"] not in db["visits"]: raise KeyError("Unknown demo visit ID")
            s=graph.invoke({"db":db,"event":event},config={"run_name":"Shramii_"+event["visit_id"],"metadata":{"event_id":event["event_id"]}})
            result=output(s)
            persist(conn,s["db"])
            conn.execute("INSERT INTO call_responses(event_id,visit_id,payload,response) VALUES (%s,%s,%s,%s)",(event["event_id"],event["visit_id"],Jsonb(event),Jsonb(result)))
    result["mongo_saved"]=mongo_save(event,result)
    return result

def sync():
    with connect() as conn:
        db=load(conn)
        events=conn.execute("SELECT payload,response FROM call_responses ORDER BY received_at").fetchall()
    failed=[]
    for e in events:
        if not mongo_save(e["payload"],e["response"]): failed.append(e["payload"]["event_id"])
    # Build projection history from durable events; a moved/cancelled dynamic slot remains visible as cleared.
    history=set()
    for event in events:
        row=event["response"].get("sheet_row",{})
        day,tech,slot=row.get("visit_date"),row.get("technician_id"),row.get("assigned_slot")
        if day and tech in db["technicians"] and minutes(slot) is not None:
            history.add(f"{day}|{tech}|{slot}")
    db["schedule_history"]=sorted(history)
    dates=sorted({v["visit_date"] for v in db["visits"].values()})
    return {"events":[e["response"]["sheet_row"] for e in events],"schedule":[r for day in dates for r in schedule_rows(db,day)],"waiting":[{**w,"customer_name":db["customers"][w["customer_id"]]["name"],"preferred_slot":w["preferred_slot"] or ""} for w in db["waiting"].values()],"mongo_failed_events":failed}
