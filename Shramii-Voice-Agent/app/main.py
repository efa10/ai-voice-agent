from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4
import hmac
import os
from fastapi import FastAPI, Header, HTTPException, Depends
from pydantic import BaseModel, Field
from .graph import build_graph
from .store import init_db, process, sync, reset_db

@asynccontextmanager
async def lifespan(app):
    if not os.getenv("BACKEND_API_KEY"): raise RuntimeError("Set BACKEND_API_KEY")
    init_db()
    app.state.graph=build_graph()
    yield

api=FastAPI(title="Shramii Voice Agent – Mock Data",lifespan=lifespan)
def authenticate(x_api_key:str=Header(default="")):
    if not hmac.compare_digest(x_api_key, os.environ["BACKEND_API_KEY"]):
        raise HTTPException(401,"Invalid API key")

class Turn(BaseModel):
    visit_id:str=Field(pattern=r"^[VP][0-9]{2}$")
    utterance:str=Field(default="",max_length=4000)
    event_type:Literal["reply","no_answer","wrong_key"]="reply"
    event_id:str=Field(default_factory=lambda:str(uuid4()),min_length=1,max_length=160)
    conversation_id:str=Field(default="demo",max_length=160)
    language:Literal["en","hi"]="en"

@api.get("/health")
def health(): return {"ok":True}

@api.post("/api/turn",dependencies=[Depends(authenticate)])
def turn(request:Turn):
    e=request.model_dump(); e["timestamp"]=datetime.now(timezone.utc).isoformat()
    try: return process(e,api.state.graph)
    except KeyError: raise HTTPException(404,"Unknown mock visit")
    except ValueError as err: raise HTTPException(409,str(err))

@api.get("/api/sync",dependencies=[Depends(authenticate)])
def get_sync(): return sync()

@api.post("/api/reset-demo",dependencies=[Depends(authenticate)])
def reset():
    if os.getenv("ALLOW_DEMO_RESET","false").lower()!="true": raise HTTPException(403,"Reset disabled")
    reset_db(); return {"ok":True,"message":"Mock database reset. Clear Sheets data rows separately."}
