"""Pure business rules. The offline simulator and LangGraph execute these same nodes."""
from __future__ import annotations
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import re
from typing import TypedDict, Any

SEED_SLOTS = ("09:00", "11:00", "14:00", "16:00")  # Initial mock bookings only; not a list of allowed times.
VISIT_MINUTES = 60  # Demo assumption; duration can be configured after confirming business requirements.
TECHS = ("T01", "T02", "T03")
DETAILS = ("appliance_problem", "address_landmark", "preferred_time_slot")
FAQ = (
    ("hours", ("working hours", "opening hours", "service hours", "business hours", "what time do you work", "समय क्या", "काम का समय"), "Tell me the time that works for you on the booked day. I will check the mock technician schedule before confirming.", "बुक की गई तारीख पर जो समय सुविधाजनक हो, बताएं। पुष्टि से पहले मैं टेक्नीशियन की उपलब्धता जांचूंगा।"),
    ("inspection", ("inspection fee", "inspection charge", "inspection cost", "cost of inspection", "visit fee", "visit charge", "visiting charge", "diagnostic fee", "जांच शुल्क", "जाँच शुल्क", "विजिट फीस"), "The mock inspection visit fee is ₹299; repair charges are not included.", "मॉक निरीक्षण शुल्क ₹299 है; मरम्मत का खर्च इसमें शामिल नहीं है।"),
    ("payment", ("payment method", "payment options", "how can i pay", "how do i pay", "can i pay", "accept upi", "accept cash", "pay online", "भुगतान", "पैसे कैसे"), "For this mock service, cash or UPI is accepted after the visit.", "इस मॉक सेवा में विजिट के बाद नकद या UPI स्वीकार है।"),
    ("coverage", ("which appliances", "what appliances", "appliances do you", "do you repair", "do you fix", "कौन से उपकरण", "किन उपकरणों"), "The mock service covers refrigerators, washing machines and air conditioners.", "हम फ्रिज, वॉशिंग मशीन और एसी की मॉक सेवा देते हैं।"),
)

class State(TypedDict, total=False):
    event: dict
    db: dict
    visit: dict
    customer: dict
    route: str
    intent: str
    details: dict
    extracted: dict
    reason: str
    message: str
    handoff: bool
    knowledge: str | None
    promoted: list
    status: str
    language: str

def tomorrow():
    return (datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)).isoformat()

def seed(day=None):
    day = day or tomorrow()
    db = {"customers": {}, "visits": {}, "schedule": {}, "waiting": {}, "technicians": dict(zip(TECHS, ("Aarav", "Meera", "Kabir")))}
    for i in range(1,15):
        cid = f"C{i:02}"
        db["customers"][cid] = {"customer_id":cid,"name":f"Mock Customer {i:02}","phone":f"MOCK-{i:03}","do_not_call":False}
    for i in range(1,11):
        vid=f"V{i:02}"; cid=f"C{i:02}"
        db["visits"][vid]={"visit_id":vid,"customer_id":cid,"visit_date":day,"status":"booked","details":{},"reason":"Initial booking"}
        tech=TECHS[(i-1)%3]; slot=SEED_SLOTS[(i-1)//3]
        db["schedule"][f"{day}|{tech}|{slot}"]={"visit_date":day,"technician_id":tech,"slot":slot,"visit_id":vid}
    for i, slot in enumerate((None,"11:00","14:00","16:00"),1):
        wid=f"W{i:02}"
        db["waiting"][wid]={"waiting_id":wid,"customer_id":f"C{i+10:02}","preferred_slot":slot,"status":"waiting","position":i}
    return db

def text_in(s, patterns):
    return any(p in s for p in patterns)

def language(event):
    # A stray Hindi filler (e.g. "अ, my washing machine ...") is not a language switch.
    raw=event.get("utterance","")
    hi=len(re.findall(r"[\u0900-\u097f]+",raw))
    en=len(re.findall(r"[A-Za-z]+",raw))
    if hi>=2 and hi>en: return "hi"
    if en>=3 and en>hi*2: return "en"
    return "hi" if event.get("language")=="hi" or (hi and not en) else "en"

def result_msg(s, en, hi):
    return hi if s["language"]=="hi" else en

def menu_intent(u):
    """Recognize clear spoken requests without replacing the recorded utterance."""
    clean=re.sub(r"^(?:(?:hello|hi|hey|uh|um|please|yes|okay|ok)[ ,.]+)+","",u).strip(" .!?,;:।")
    exact={
        "1":"confirm","one":"confirm","एक":"confirm","१":"confirm","confirm":"confirm","confirmed":"confirm",
        "i confirm":"confirm","yes":"confirm","पुष्टि":"confirm","हाँ":"confirm","हा":"confirm",
        "2":"cancel","two":"cancel","दो":"cancel","२":"cancel","cancel":"cancel","cancel visit":"cancel","cancel it":"cancel","रद्द":"cancel","रद्द करें":"cancel",
        "3":"reschedule","three":"reschedule","तीन":"reschedule","३":"reschedule","reschedule":"reschedule","change time":"reschedule","reschedule visit":"reschedule","समय बदलें":"reschedule",
    }
    if clean in exact: return exact[clean]
    numbered=re.match(r"^(1|2|3|one|two|three|एक|दो|तीन|१|२|३)\s*[,;।-]",clean)
    if numbered: return exact[numbered[1]]
    if re.search(r"\b(?:do not|don't|don’t|not|never|no need to|don't want to|do not want to)\s+(?:want to\s+)?(?:confirm|cancel|reschedule|change|move)\b",u) or text_in(u,("रद्द नहीं","पुष्टि नहीं","बदलना नहीं")):
        return "clarify_choice"
    if text_in(u,("will not be home","won't be home","won’t be home","not be at home","won't be at home","won’t be at home","घर पर नहीं","घर में नहीं","ghar par nahi")):
        return "cancel"
    # A policy/information question is not an authorization to change a booking.
    if re.search(r"\b(?:what happens if|how (?:can|do|would) i|what is|what are|is there a|what if)\b",u) or text_in(u,("नीति क्या","कैसे रद्द","कैसे बदल")):
        return None
    patterns={
        "cancel":r"\b(?:cancel\s+(?:(?:my|the|this|tomorrow's|tomorrow’s)\s+)?(?:repair\s+|service\s+)?(?:appointment|visit|order|booking)|(?:want|need|like|have) to cancel|please cancel|can (?:you|we|i) cancel)\b",
        "reschedule":r"\b(?:reschedule|change (?:my |the |this )?(?:appointment|visit|booking|time|slot)|move (?:my |the )?(?:appointment|visit|booking)|(?:a )?different (?:time|slot))\b",
        "confirm":r"\b(?:confirm\s+(?:(?:my|the|this|tomorrow's|tomorrow’s)\s+)?(?:repair\s+|service\s+)?(?:appointment|visit|order|booking)|(?:want|need|like|happy) to confirm|please confirm|yes[, ]+i confirm)\b",
    }
    hits=[intent for intent,p in patterns.items() if re.search(p,u)]
    if text_in(u,("रद्द करना","रद्द कर","कैंसिल","cancel kar")): hits.append("cancel")
    if text_in(u,("समय बदल","फिर से शेड्यूल","रीशेड्यूल","reschedule kar")): hits.append("reschedule")
    if text_in(u,("पुष्टि करना","पुष्टि कर","कन्फर्म","कंफर्म","confirm kar")): hits.append("confirm")
    hits=set(hits)
    return next(iter(hits)) if len(hits)==1 else "clarify_choice" if hits else None

def service_question(u):
    if any(text_in(u,keys) for _,keys,_,_ in FAQ): return True
    return bool(re.search(r"\b(?:how much|price|cost|fees?|charges?|warranty|guarantee|spare parts|refund|cancellation policy|service areas?|coverage|payment|how long|technician qualifications)\b",u) or
                text_in(u,("क्या कीमत","कितना","खर्च","शुल्क","फीस","भुगतान","वारंटी","गारंटी","कौन से उपकरण","कब तक")))

def calling(s:State):
    e=s["event"]; db=s["db"]; v=db["visits"][e["visit_id"]]; c=db["customers"][v["customer_id"]]
    s.update(visit=v,customer=c,language=language(e),promoted=[],handoff=False,knowledge=None,extracted={},details=dict(v["details"]))
    raw=e.get("utterance","").strip().lower()
    u=raw.strip(" .!?,;:।")
    # Global overrides before all other intents; never let an LLM override these.
    if c["do_not_call"] or text_in(u,("do not call","don't call","stop calling","never call","फोन मत","कॉल मत","फिर फोन न","dobara call mat")):
        return dict(s,route="decision",intent="opt_out")
    if text_in(u,("burning smell","burnt smell","smells burnt","smell of burning","smoke","sparks","fire","जलने की गंध","जलने की बदबू","धुआं","धुआँ","चिंगारी","jalne ki")):
        return dict(s,route="human",intent="urgent",reason="Potential electrical/fire hazard")
    if e.get("event_type")=="no_answer":
        return dict(s,route="decision",intent="no_answer")
    if v["status"]=="cancelled":
        return dict(s,route="respond",intent="none",reason="Visit previously cancelled",message=result_msg(s,"This visit was already cancelled.","यह विजिट पहले ही रद्द है।"))
    if v["status"]=="human_review":
        return dict(s,route="human",intent="review",reason="Existing case requires human review")
    if re.search(r"\b(?:human (?:agent|representative)|real person|customer support representative|speak to (?:a )?(?:person|human)|talk to (?:a )?(?:person|human))\b",u) or text_in(u,("इंसान से बात","प्रतिनिधि से बात","मानव सहायता")):
        return dict(s,route="human",intent="requested_human",reason="Customer requested a human representative")
    # Service questions take precedence over booking changes. RAG never guesses prices.
    if service_question(u):
        return dict(s,route="detail",intent="question")
    if v["status"] in ("awaiting_details","reschedule_pending") and all(s["details"].get(k) for k in ("appliance_problem","address_landmark")) and not s["details"].get("preferred_time_slot") and u in ("2","two","दो","२","3","three","तीन","३"):
        return dict(s,route="respond",intent="clarify_time_or_choice",reason="A bare number could mean time or menu choice; no booking change",message=result_msg(s,"Did you mean an appointment time, or do you want to cancel or reschedule? Please say the full time or the action you want.","क्या आपका मतलब समय से है या आप विजिट रद्द करना या समय बदलना चाहते हैं? कृपया पूरा समय या विकल्प बताएं।"))
    choice=menu_intent(u)
    if choice in ("cancel","clarify_choice"):
        return dict(s,route="decision",intent=choice)
    if choice in ("confirm","reschedule"):
        # A choice may contain repair details or the new requested time in the same utterance.
        return dict(s,route="detail",intent=choice)
    if u in ("thank you","thanks","okay","ok","धन्यवाद","ठीक है"):
        if v["status"] in ("awaiting_details","reschedule_pending"):
            return dict(s,route="decision",intent="clarify_detail")
        return dict(s,route="respond",intent="acknowledgment",reason="Customer acknowledged response; no booking change",message=result_msg(s,"You're welcome.","आपका स्वागत है।"))
    if raw.endswith("?") and preferred_time(raw) is None or re.match(r"^(?:what|why|how|where|when|who|which|do you|is there|can you tell me)\b",u) and preferred_time(raw) is None:
        return dict(s,route="detail",intent="question")
    if v["status"] in ("awaiting_details","reschedule_pending") and not s["details"].get("preferred_time_slot") and re.fullmatch(r"(?:at )?(?:[1-9]|1[0-2]|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)(?: o'clock)?",u):
        return dict(s,route="detail",intent="details")
    if re.fullmatch(r"\d+",u) or e.get("event_type")=="wrong_key":
        return dict(s,route="decision",intent="wrong_key")
    if v["status"] in ("awaiting_details","reschedule_pending","confirmed"):
        return dict(s,route="detail",intent="details")
    if text_in(u,("maybe","sometime","शायद","कभी भी","पता नहीं")):
        return dict(s,route="human",intent="unclear",reason="Ambiguous commitment or preferred time")
    # Capture supplied details but do not book until the customer chooses an action.
    return dict(s,route="detail",intent="before_choice")

def retrieve(question):
    u=question.lower()
    ranked=sorted(((sum(k in u for k in keys),id,en,hi) for id,keys,en,hi in FAQ),reverse=True)
    # An inspection fee is not a quote for the total repair cost.
    if text_in(u,("repair cost","repair price","मरम्मत का खर्च","मरम्मत की कीमत","total cost","warranty","guarantee","वारंटी","गारंटी","spare parts","refund")):
        return None
    return ranked[0][1:] if ranked[0][0]>0 else None

def minutes(slot):
    if not isinstance(slot,str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",slot): return None
    h,m=map(int,slot.split(":")); return h*60+m

def preferred_time(text):
    """Extract definite 24-hour or AM/PM clock times; do not invent a time."""
    u=text.lower().translate(str.maketrans("०१२३४५६७८९","0123456789"))
    u=re.sub(r"\b([ap])\s*\.\s*m\.?",r"\1m",u)
    u=re.sub(r"\b([ap])\s+m\b",r"\1m",u)
    # Normalize words only in explicit time expressions.
    aliases={"zero":"0","one":"1","two":"2","three":"3","four":"4","five":"5","six":"6","seven":"7","eight":"8","nine":"9","ten":"10","eleven":"11","twelve":"12"}
    for word,num in aliases.items():
        u=re.sub(r"\b"+word+r"(?=\s+(?:am|pm|in the morning|in the afternoon|in the evening|at night|fifteen|thirty|forty[- ]five|o'clock)\b)",num,u)
    for word,num in {"fifteen":"15","thirty":"30","forty five":"45","forty-five":"45"}.items():
        u=re.sub(r"(\b\d{1,2})\s+"+word+r"\b",r"\1:"+num,u)
    u=re.sub(r"\b(\d{1,2})\s+([0-5]\d)(?=\s*(?:am|pm|in the morning|in the afternoon|in the evening|at night)\b)",r"\1:\2",u)
    u=re.sub(r"\s+(in the morning|in the afternoon|in the evening|at night)\b",lambda m:" am" if m[1]=="in the morning" else " pm",u)
    u=re.sub(r"\s+o'clock\s*", " ",u)
    found=[]
    # Explicit AM/PM (6 PM, 10:30 a.m., five thirty in the evening).
    for m in re.finditer(r"(?<![\d:])(\d{1,2})(?::([0-5]\d))?\s*([ap]m)\b",u):
        h=int(m[1]); minute=int(m[2] or 0)
        if 1<=h<=12:
            found.append((m.start(),m.end(),f"{h%12+(12 if m[3]=='pm' else 0):02}:{minute:02}"))
    # Hindi day periods + digits, e.g. सुबह 10:30 or शाम 6 बजे.
    hn={"एक":1,"दो":2,"तीन":3,"चार":4,"पांच":5,"पाँच":5,"छह":6,"सात":7,"आठ":8,"नौ":9,"दस":10,"ग्यारह":11,"बारह":12}
    for m in re.finditer(r"(सुबह|दोपहर|शाम|रात)\s+(\d{1,2}|एक|दो|तीन|चार|पांच|पाँच|छह|सात|आठ|नौ|दस|ग्यारह|बारह)(?::([0-5]\d))?",u):
        h=int(m[2]) if m[2].isdigit() else hn[m[2]]
        if 1<=h<=12:
            found.append((m.start(),m.end(),f"{h%12+(0 if m[1]=='सुबह' else 12):02}:{int(m[3] or 0):02}"))
    # Explicit minutes in 24-hour format (HH:MM). Skip matches already consumed by AM/PM or Hindi.
    for m in re.finditer(r"(?<![\d:])((?:[01]\d|2[0-3]):[0-5]\d)(?![\d:])",u):
        if not any(m.start()<end and m.end()>start for start,end,_ in found):
            # Do not take a malformed/invalid twelve-hour expression as 24-hour.
            if not re.match(r"\s*[ap]m\b",u[m.end():]):
                found.append((m.start(),m.end(),m[1]))
    values={v for _,_,v in found}
    return next(iter(values)) if len(values)==1 else None

def offline_extract(utterance):
    """Conservative bilingual demo parser. Live model extraction is optional."""
    u=utterance.lower()
    out={"appliance_name":None,"appliance_problem":None,"address_landmark":None,"preferred_time_slot":preferred_time(utterance),"unclear":False}
    match=re.search(r"fridge|refrigerator|washing machine|washer|air conditioner|\bac\b|फ्रिज|वॉशिंग मशीन|एसी",utterance,re.I)
    if match:
        out["appliance_name"]=match[0]
        segment=utterance[match.start():]
        problem=re.split(r"[;,।]|\s+(?:near|next to|opposite|landmark|and i prefer|i prefer|at\s+\d)\b|\s+के पास",segment,maxsplit=1,flags=re.I)[0].strip(" .")
        # Appliance name alone is not a description of a fault.
        if problem.lower()!=match[0].lower():
            out["appliance_problem"]=problem
    match=re.search(r"(?:\bnear\s+|\bnext to\s+|\bopposite\s+|landmark\s*(?:is|[:=])\s*|पास\s+|नज़दीक\s+)([^;,।]+)",utterance,re.I)
    if match:
        out["address_landmark"]=re.split(r"\s+(?:and i prefer|i prefer|preferred time|at\s+\d)\b",match[1],maxsplit=1,flags=re.I)[0].strip(" .")
    if not out["address_landmark"]:
        match=re.search(r"(?:^|[;,।])\s*(?:मैं\s+)?([^;,।]+?)\s+के\s+पास(?:\s+(?:रहता|रहती|हूँ|हूं|है|रहते).*)?(?:[;,।]|$)",utterance)
        if match:
            out["address_landmark"]=match[1].strip(" .")
    out["unclear"]=text_in(u,("maybe","sometime","after lunch","not sure","शायद","पता नहीं","दोपहर के बाद"))
    return out

def detail(s:State, extract=offline_extract, retrieval=retrieve):
    u=s["event"].get("utterance","")
    if s["intent"]=="question":
        answer=retrieval(u)
        if not answer:
            return dict(s,route="human",reason="FAQ has no verified answer",intent="unknown_faq")
        ident,en,hi=answer
        return dict(s,route="respond",knowledge=ident,reason="Answered using FAQ: "+ident,message=result_msg(s,en,hi))
    try: x=extract(u)
    except Exception:
        return dict(s,route="human",intent="extraction_failed",reason="Structured extraction failed; no booking changed")
    intent=s["intent"]
    d=dict(s["visit"]["details"])
    if intent=="reschedule":
        # A reschedule requires a newly supplied time, never the old preference.
        d.pop("preferred_time_slot",None)
    if x.get("appliance_name"):
        d["appliance_name"]=x["appliance_name"]
    if not x.get("appliance_problem") and d.get("appliance_name") and not d.get("appliance_problem") and intent=="details":
        if re.search(r"\b(?:not (?:working|cooling|spinning|draining|starting|heating)|leak(?:ing|s)?|won't (?:start|turn on|work)|making (?:a )?noise|broken|doesn't work|stopped working)\b|ठंडा नहीं|काम नहीं|पानी लीक|पानी निकल|आवाज़",u,re.I):
            x["appliance_problem"]=d["appliance_name"]+": "+u.strip(" .")
    # A simple location answer can be valid without the word "near".
    # Use the existing booking state and a recognizable landmark noun, never guess a location.
    if not x.get("address_landmark") and not d.get("address_landmark") and d.get("appliance_problem") and not x.get("appliance_problem") and not x.get("preferred_time_slot") and intent=="details":
        short=u.strip(" .!।")
        if len(short.split())<=12 and re.search(r"\b(?:hospital|school|college|temple|mosque|church|park|station|mall|market|bank|bus stand|junction|gate)\b|अस्पताल|स्कूल|मंदिर|मस्जिद|स्टेशन|बाज़ार",short,re.I):
            x["address_landmark"]=short
    for key in DETAILS:
        if x.get(key): d[key]=x[key]
    s.update(extracted=x,details=d)
    if x.get("unclear") or (x.get("preferred_time_slot") and minutes(x["preferred_time_slot"]) is None):
        return dict(s,route="human",intent="unclear",reason="Customer did not provide a definite time")
    if re.search(r"\b(?:day after tomorrow|next (?:week|month|monday|tuesday|wednesday|thursday|friday|saturday|sunday)|on (?:monday|tuesday|wednesday|thursday|friday|saturday|sunday))\b|परसों|अगले (?:हफ्ते|सप्ताह|महीने)",u,re.I):
        return dict(s,route="human",intent="date_change",reason="Customer requested a different day; mock scheduler only changes the time on the booked date")
    if intent in ("confirm","reschedule"):
        return dict(s,route="decision",intent=intent)
    if intent=="before_choice":
        return dict(s,route="decision",intent="before_choice")
    if s["visit"]["status"]=="confirmed":
        # Do not silently move a confirmed booking for an unsolicited time.
        if x.get("preferred_time_slot") and x["preferred_time_slot"]!=s["visit"]["details"].get("preferred_time_slot"):
            return dict(s,details=dict(s["visit"]["details"]),route="decision",intent="clarify_choice")
        if not x.get("appliance_problem") and not x.get("address_landmark"):
            return dict(s,route="respond",intent="already_confirmed",reason="Visit already confirmed; no change requested",message=result_msg(s,"Your visit is already confirmed. Would you like to reschedule or cancel it?","आपकी विजिट पहले से तय है। क्या आप समय बदलना या रद्द करना चाहते हैं?"))
        return dict(s,route="decision",intent="correct_confirmed_details")
    if not any(x.get(k) for k in (*DETAILS,"appliance_name")):
        return dict(s,route="decision",intent="clarify_detail")
    if not all(d.get(k) for k in DETAILS):
        return dict(s,route="decision",intent="partial_details")
    return dict(s,route="decision",intent="schedule")

def current_slot(db,vid):
    return next((k for k,r in db["schedule"].items() if r["visit_id"]==vid),None)

def available(db,day,tech,slot,ignore_visit=None):
    start=minutes(slot)
    if start is None or start+VISIT_MINUTES>1440: return False
    for r in db["schedule"].values():
        if r["visit_date"]!=day or r["technician_id"]!=tech or r["visit_id"]==ignore_visit: continue
        existing=minutes(r["slot"])
        if existing is not None and start<existing+VISIT_MINUTES and existing<start+VISIT_MINUTES:
            return False
    return True

def fill_freed(s,key):
    db=s["db"]; date,tech,slot=key.split("|")
    if not available(db,date,tech,slot): return
    for w in sorted(db["waiting"].values(),key=lambda w:w["position"]):
        if w["status"]!="waiting" or db["customers"][w["customer_id"]]["do_not_call"] or w["preferred_slot"] not in (None,slot): continue
        vid="P"+w["waiting_id"][1:]
        w["status"]="promoted"
        db["visits"][vid]={"visit_id":vid,"customer_id":w["customer_id"],"visit_date":date,"status":"waitlist_offer","details":{"preferred_time_slot":slot},"reason":"Freed slot offered; waiting customer confirmation pending"}
        db["schedule"][key]={"visit_date":date,"technician_id":tech,"slot":slot,"visit_id":vid}
        s["promoted"].append(vid)
        return

def ask_missing(s):
    missing=[k for k in DETAILS if not s["details"].get(k)]
    labels={"appliance_problem":("What appliance needs repair, and what problem are you experiencing?","किस उपकरण की मरम्मत चाहिए और उसमें क्या समस्या आ रही है?"),"address_landmark":("What is the nearest landmark to your address?","आपके पते के पास कौन सा जाना-पहचाना स्थान है?"),"preferred_time_slot":("What time would work best for you on the scheduled visit date?","तय तारीख पर कौन सा समय आपके लिए सुविधाजनक रहेगा?")}
    if s["details"].get("appliance_name"):
        labels["appliance_problem"]=("What problem are you experiencing with that appliance?","उस उपकरण में क्या समस्या आ रही है?")
    if not missing: return result_msg(s,"Thank you. I have all the details.","धन्यवाद। सभी जानकारी मिल गई है।")
    idx=1 if s["language"]=="hi" else 0
    acknowledgments=[]
    for k,en,hi in (("appliance_problem","I've noted the appliance problem.","मैंने उपकरण की समस्या दर्ज कर ली है।"),
                    ("address_landmark","I've noted the landmark.","मैंने लैंडमार्क दर्ज कर लिया है।"),
                    ("preferred_time_slot","I've noted your preferred time.","मैंने आपका पसंदीदा समय दर्ज कर लिया है।")):
        if s.get("extracted",{}).get(k):
            acknowledgments.append(result_msg(s,en,hi))
    if not acknowledgments:
        if s["intent"]=="confirm": acknowledgments.append(result_msg(s,"I'll help you confirm your repair visit.","मैं आपकी मरम्मत विजिट की पुष्टि करने में मदद करूंगा।"))
        elif s["intent"]=="reschedule": acknowledgments.append(result_msg(s,"I'll help you change the visit time.","मैं विजिट का समय बदलने में मदद करूंगा।"))
    return " ".join(acknowledgments+[labels[missing[0]][idx]])

def decision(s:State):
    db=s["db"]; v=s["visit"]; c=s["customer"]; i=s["intent"]; key=current_slot(db,v["visit_id"])
    def finish(status,reason,en,hi):
        v.update(status=status,reason=reason,details=s["details"])
        db["visits"][v["visit_id"]]=v
        db["customers"][c["customer_id"]]=c
        return dict(s,route="respond",reason=reason,message=result_msg(s,en,hi))
    if i=="opt_out":
        c["do_not_call"]=True
        return finish("do_not_call","Opt-out recorded; existing booking held for manual review","I have recorded your request not to call again. No further automated calls will be made.","आपका अनुरोध दर्ज कर लिया गया है। आगे स्वचालित कॉल नहीं होगी।")
    if i=="no_answer":
        return finish("no_answer","No answer; slot held pending manual confirmation","No answer recorded.","कोई जवाब नहीं मिला।")
    if i=="wrong_key":
        return dict(s,route="respond",reason="Invalid key; retain existing booking and reprompt",message=result_msg(s,"Invalid option. Press or say 1 to confirm your scheduled visit, 2 to cancel, or 3 to reschedule.","गलत विकल्प। पुष्टि के लिए 1, रद्द करने के लिए 2, समय बदलने के लिए 3 बोलें।"))
    if i=="clarify_choice":
        return dict(s,route="respond",reason="Booking action not unambiguous; no change",message=result_msg(s,"Just to make sure, would you like to confirm, cancel, or reschedule the repair visit?","कृपया स्पष्ट करें: क्या आप विजिट की पुष्टि, रद्द या समय बदलना चाहते हैं?"))
    if i=="before_choice":
        msg=result_msg(s,"Please press or say 1 to confirm, 2 to cancel, or 3 to reschedule your repair visit.","कृपया पुष्टि के लिए 1, रद्द करने के लिए 2, या समय बदलने के लिए 3 बोलें।")
        if any(s["extracted"].get(k) for k in DETAILS):
            msg=result_msg(s,"I've noted your information. ","मैंने आपकी जानकारी दर्ज कर ली है। ")+msg
        return finish(v["status"],"Awaiting explicit booking action; no schedule change",msg,msg)
    if i=="cancel":
        if key: del db["schedule"][key]; fill_freed(s,key)
        return finish("cancelled","Customer unavailable or cancelled; released slot offered to next eligible waiting customer","Your visit has been cancelled. Thank you.","आपकी विजिट रद्द कर दी गई है। धन्यवाद।")
    if i in ("confirm","reschedule"):
        status="awaiting_details" if i=="confirm" else "reschedule_pending"
        if all(s["details"].get(k) for k in DETAILS):
            return decision(dict(s,intent="schedule"))
        v.update(status=status,details=s["details"],reason="Collecting details")
        db["visits"][v["visit_id"]]=v
        return dict(s,route="respond",reason="Customer chose "+i+"; collect repair details",message=ask_missing(s))
    if i=="partial_details":
        return finish("reschedule_pending" if v["status"]=="reschedule_pending" else "awaiting_details","Saved partial details; request remaining fields",ask_missing(s),ask_missing(s))
    if i=="clarify_detail":
        missing=next((k for k in DETAILS if not s["details"].get(k)),None)
        if missing=="preferred_time_slot":
            msg=result_msg(s,"I haven't captured a definite time yet. Please tell me your preferred time, including AM or PM if needed.","मुझे अभी निश्चित समय नहीं मिला है। कृपया अपना पसंदीदा समय बताएं, जरूरत हो तो सुबह या शाम भी बताएं।")
        else:
            msg=ask_missing(s)
        return dict(s,route="respond",reason="Reply did not contain a missing detail; no booking changed",message=msg)
    if i=="correct_confirmed_details":
        return finish("confirmed","Updated repair information; confirmed time unchanged","I've updated your repair details. Your confirmed appointment time is unchanged.","मैंने मरम्मत की जानकारी अपडेट कर दी है। आपकी विजिट का तय समय वही है।")
    if i=="schedule":
        slot=s["details"]["preferred_time_slot"]; day=v["visit_date"]
        if minutes(slot) is None or minutes(slot)+VISIT_MINUTES>1440:
            return dict(s,route="human",intent="unclear",reason="Requested visit would extend beyond the booked day; needs manual coordination")
        if key and key.split("|")[-1]==slot: free=key
        else: free=next((f"{day}|{tech}|{slot}" for tech in TECHS if available(db,day,tech,slot,ignore_visit=v["visit_id"])),None)
        if not free:
            return dict(s,route="human",intent="full_slot",reason="Requested slot is full; existing slot retained")
        if key and free!=key: del db["schedule"][key]
        date,tech,t=free.split("|")
        db["schedule"][free]={"visit_date":date,"technician_id":tech,"slot":t,"visit_id":v["visit_id"]}
        if key and free!=key: fill_freed(s,key)
        return finish("confirmed","Details complete; technician slot reserved without conflict",f"Your visit is confirmed for {day} at {slot}. Thank you.",f"आपकी विजिट {day} को {slot} के लिए तय है। धन्यवाद।")
    return dict(s,route="human",reason="Unrecognized decision")

def human(s:State):
    s["visit"].update(status="human_review",reason=s["reason"],details=s["details"])
    s["db"]["visits"][s["visit"]["visit_id"]]=s["visit"]
    if s["intent"]=="urgent":
        msg=result_msg(s,"This may be unsafe. Stop using the appliance. If safe, switch off power; keep away from smoke or fire and contact emergency services if there is immediate danger. I will alert a human representative.","यह खतरनाक हो सकता है। उपकरण का उपयोग बंद करें। सुरक्षित हो तो बिजली बंद करें। धुआं या आग से दूर रहें और तत्काल खतरे में आपातकालीन सेवा से संपर्क करें। मैं मानव प्रतिनिधि को सूचित करूंगा।")
    elif s["intent"]=="unknown_faq":
        msg=result_msg(s,"I don't have a verified answer to that question. I've marked it for a human representative to review; I haven't changed your appointment.","इस सवाल का सत्यापित जवाब मेरे पास नहीं है। मैंने इसे मानव प्रतिनिधि की समीक्षा के लिए दर्ज किया है और आपकी विजिट नहीं बदली है।")
    elif s["intent"]=="requested_human":
        msg=result_msg(s,"I've recorded your request for human assistance. Your current appointment has not been changed.","मैंने मानव सहायता का आपका अनुरोध दर्ज कर लिया है। आपकी मौजूदा विजिट नहीं बदली है।")
    elif s["intent"]=="full_slot":
        msg=result_msg(s,"No technician is available at your requested time. I've kept your existing booking and marked this for human assistance.","आपके पसंदीदा समय पर कोई टेक्नीशियन उपलब्ध नहीं है। आपकी मौजूदा बुकिंग रखी है और मानव सहायता का अनुरोध दर्ज किया है।")
    elif s["intent"]=="date_change":
        msg=result_msg(s,"I can check a different time on the booked date, but changing the date requires human assistance. I have kept your existing booking.","मैं बुक की गई तारीख पर दूसरा समय जांच सकता हूँ, लेकिन तारीख बदलने के लिए मानव सहायता चाहिए। आपकी मौजूदा बुकिंग सुरक्षित है।")
    else:
        msg=result_msg(s,"I cannot safely confirm that request. I will pass this to a human representative; your existing slot remains held.","मैं इस अनुरोध की पुष्टि नहीं कर सकता। मैं इसे मानव प्रतिनिधि को भेजूंगा; आपका मौजूदा स्लॉट सुरक्षित है।")
    return dict(s,route="respond",handoff=True,message=msg)

def response(s:State):
    v=s["visit"]; c=s["customer"]; k=current_slot(s["db"],v["visit_id"])
    if v["status"] in ("do_not_call","no_answer"): s["handoff"]=True
    return dict(s,status=v["status"],route="done")

def execute_offline(db,event):
    s=calling({"db":db,"event":event})
    nodes={"detail":detail,"decision":decision,"human":human,"respond":response}
    while s["route"]!="done": s=nodes[s["route"]](s)
    return s

def output(s):
    v=s["visit"]; c=s["customer"]; k=current_slot(s["db"],v["visit_id"])
    event=s["event"]; detail=s["details"]
    a={"event_id":event["event_id"],"visit_id":v["visit_id"],"visit_date":v["visit_date"],"status":v["status"],"message":s["message"],"human_handoff":s["handoff"],"reason":s["reason"],"details":detail,"knowledge_source":s["knowledge"],"promoted_visits":s["promoted"]}
    row={"event_id":event["event_id"],"timestamp":event.get("timestamp",""),"conversation_id":event.get("conversation_id",""),"visit_id":v["visit_id"],"customer_id":c["customer_id"],"customer_name":c["name"],"phone":c["phone"],"visit_date":v["visit_date"],"event_type":event.get("event_type","reply"),"utterance":event.get("utterance",""),"intent":s["intent"],"language":s["language"],"status":v["status"],"appliance_problem":detail.get("appliance_problem",""),"address_landmark":detail.get("address_landmark",""),"preferred_time_slot":detail.get("preferred_time_slot",""),"technician_id":k.split("|")[1] if k else "","assigned_slot":k.split("|")[2] if k else "","human_handoff":s["handoff"],"do_not_call":c["do_not_call"],"reason":s["reason"],"agent_message":s["message"],"knowledge_source":s["knowledge"] or "","promoted_visits":",".join(s["promoted"])}
    return {"agent_response":a,"sheet_row":row,"extracted":s["extracted"]}

def schedule_rows(db,day):
    rows=[]
    # Retain seed rows plus all current and historic requested rows so Sheets upserts can clear old assignments.
    keys={f"{day}|{tech}|{slot}" for tech in TECHS for slot in SEED_SLOTS}
    keys.update(k for k in db["schedule"] if k.startswith(day+"|"))
    keys.update(k for k in db.get("schedule_history",[]) if k.startswith(day+"|"))
    for key in sorted(keys):
        date,tech,slot=key.split("|")
        v=db["visits"].get(db["schedule"].get(key,{}).get("visit_id"),{})
        c=db["customers"].get(v.get("customer_id"),{})
        free=available(db,day,tech,slot)
        rows.append({"slot_key":key,"visit_date":day,"technician_id":tech,"technician_name":db["technicians"][tech],"time_slot":slot,"visit_id":v.get("visit_id",""),"customer_id":c.get("customer_id",""),"customer_name":c.get("name",""),"status":v.get("status","available" if free else "unavailable"),"reason":v.get("reason","Free slot" if free else "Overlaps another visit")})
    return rows
