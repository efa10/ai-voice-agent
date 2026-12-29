"""Regenerate the importable n8n workflow files and exact CSV headers."""
import json,csv
from pathlib import Path
from uuid import uuid5,NAMESPACE_URL

ROOT=Path(__file__).resolve().parent.parent
CALL="event_id timestamp conversation_id visit_id customer_id customer_name phone visit_date event_type utterance intent language status appliance_problem address_landmark preferred_time_slot technician_id assigned_slot human_handoff do_not_call reason agent_message knowledge_source promoted_visits".split()
SCHEDULE="slot_key visit_date technician_id technician_name time_slot visit_id customer_id customer_name status reason".split()
WAIT="waiting_id customer_id preferred_slot status position customer_name".split()
TABS=[("CallLog","events",CALL,"event_id"),("Schedule","schedule",SCHEDULE,"slot_key"),("HumanQueue","events",CALL,"event_id"),("WaitingList","waiting",WAIT,"waiting_id")]
def uid(name): return str(uuid5(NAMESPACE_URL,"shramii-demo-"+name))
def node(name,kind,version,pos,params,**extra):
    return {"id":uid(name),"name":name,"type":"n8n-nodes-base."+kind,"typeVersion":version,"position":pos,"parameters":params,**extra}
def edge(name):return {"node":name,"type":"main","index":0}
def link(con,a,*bs):con[a]={"main":[[edge(b) for b in bs]]}
def http(name,path,pos,post=False):
    params={"method":"POST" if post else "GET","url":"http://backend:8000"+path,"authentication":"genericCredentialType","genericAuthType":"httpHeaderAuth","options":{"timeout":60000}}
    if post:
        params.update(sendBody=True,specifyBody="json",jsonBody="={{ JSON.stringify($json) }}")
    return node(name,"httpRequest",4.2,pos,params)
def projections(nodes,con,source,x):
    for idx,(tab,array,fields,key) in enumerate(TABS):
        # Escape spreadsheet formula prefixes even for untrusted transcripts.
        # Convert booleans to strings so matching and sheet type remain consistent.
        code=f"const rows = $input.first().json.{array} || [];\nreturn rows"+(".filter(r => r.human_handoff === true)" if tab=="HumanQueue" else "")+".map(r => ({json:Object.fromEntries(Object.entries(r).map(([k,v]) => [k, typeof v === 'string' && /^[=+@-]/.test(v) ? \"'\"+v : v == null ? '' : v]))}));"
        flatten="Rows "+tab; upsert="Upsert "+tab
        nodes.append(node(flatten,"code",2,[x,idx*190],{"jsCode":code}))
        nodes.append(node(upsert,"googleSheets",4.6,[x+240,idx*190],{
          "operation":"appendOrUpdate",
          "documentId":{"__rl":True,"value":"PASTE_YOUR_SPREADSHEET_ID","mode":"id"},
          "sheetName":{"__rl":True,"value":tab,"mode":"name"},
          "columns":{"mappingMode":"autoMapInputData","value":{},"matchingColumns":[key],"schema":[{"id":f,"displayName":f,"required":False,"defaultMatch":f==key,"display":True,"type":"string","canBeUsedToMatch":True} for f in fields],"attemptToConvertTypes":False,"convertFieldsToString":False},
          "options":{"cellFormat":"RAW"}},onError="continueRegularOutput"))
        link(con,flatten,upsert)
    link(con,source,*["Rows "+x[0] for x in TABS])
def workflow(turn):
    if turn:
        name="Shramii – Voice turn + Sheets"
        nodes=[
          node("Voice Webhook","webhook",2,[0,0],{"httpMethod":"POST","path":"shramii/turn","authentication":"headerAuth","responseMode":"responseNode","options":{}},webhookId=uid("voice-hook")),
          node("Normalize input","code",2,[240,0],{"jsCode":"const b=$json.body || {};\nreturn [{json:{visit_id:String(b.visit_id || '').trim().toUpperCase(),utterance:String(b.utterance || ''),event_type:b.event_type || 'reply',event_id:b.event_id || ('n8n-'+$execution.id),conversation_id:String(b.conversation_id || 'demo'),language:b.language === 'hi' ? 'hi' : 'en'}}];"}),
          http("Process Turn","/api/turn",[480,0],True),
          node("Reply to ElevenLabs","respondToWebhook",1.4,[720,0],{"respondWith":"json","responseBody":"={{ $json.agent_response }}","options":{}}),
          http("Get Database Snapshot","/api/sync",[960,0])
        ]
        con={}
        for a,b in zip(nodes,nodes[1:]): link(con,a["name"],b["name"])
        projections(nodes,con,"Get Database Snapshot",1200)
    else:
        name="Shramii – Manual database to Sheets sync"
        nodes=[node("Manual Trigger","manualTrigger",1,[0,0],{}),http("Get Database Snapshot","/api/sync",[240,0])]
        con={};link(con,"Manual Trigger","Get Database Snapshot")
        projections(nodes,con,"Get Database Snapshot",480)
    return {"name":name,"nodes":nodes,"connections":con,"pinData":{},"active":False,"settings":{"executionOrder":"v1"}}
for flag,filename in [(True,"01-elevenlabs-voice-workflow.json"),(False,"02-manual-sheets-sync.json")]:
    (ROOT/"n8n"/filename).write_text(json.dumps(workflow(flag),indent=2))
for tab,_,fields,_ in TABS:
    with (ROOT/"spreadsheet"/(tab+".csv")).open("w",newline="",encoding="utf-8") as f: csv.writer(f).writerow(fields)
