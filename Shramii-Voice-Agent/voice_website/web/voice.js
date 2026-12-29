"use strict";
const $=id=>document.getElementById(id);
const SpeechRecognition=window.SpeechRecognition||window.webkitSpeechRecognition;
const synth=window.speechSynthesis;
const $status=$("call-status"), $hint=$("call-hint"), orb=$("orb");
let sid=null, generation=0, recognition=null, busy=false, speaking=false, listening=false, terminal=false;
let widget=null, widgetLoading=false;
const lang=()=> $("lang").value;
function mode(state, title, hint) {
  orb.classList.remove("listening","speaking");
  if(state) orb.classList.add(state);
  $status.textContent=title;
  $hint.textContent=hint;
  $("mic").disabled=busy||speaking||listening||terminal;
}
function bubble(who,message){
  const t=$("transcript");t.querySelector(".placeholder")?.remove();
  const node=document.createElement("div");node.className="bubble"+(who==="You"?" customer":"");
  const name=document.createElement("b");name.textContent=who;
  node.append(name,document.createTextNode(message));t.append(node);t.scrollTop=t.scrollHeight;
}
function update(a){
  const status=a.status||"booked";
  const badge=$("booking-badge");badge.className="badge "+status;badge.textContent=status.replaceAll("_"," ");
  const d=a.details||{};
  $("problem").textContent=d.appliance_problem||"—";
  $("landmark").textContent=d.address_landmark||"—";
  $("time").textContent=d.preferred_time_slot||"—";
  $("date").textContent=a.visit_date||"—";
}
async function post(route,data){
  const result=await fetch("/api/practice/"+route,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
  const a=await result.json();
  if(!result.ok)throw Error(a.error||"Practice request failed");
  return a;
}
function ready(hint="Press Speak now to respond aloud.") {
  if(!sid||terminal)return;
  busy=speaking=listening=false; mode("","Your turn",hint);
}
function speak(message,language,shouldListen){
  if(!sid)return;
  const gen=generation;
  bubble("Shramii",message); speaking=true;busy=false;
  mode("speaking","Shramii is speaking","Listen to the assistant, then answer aloud.");
  if(!synth||!window.SpeechSynthesisUtterance){
    speaking=false;mode("","Audio playback unavailable","Your browser could not speak the response. Use Chrome or Edge with speech synthesis enabled.");return;
  }
  const utter=new SpeechSynthesisUtterance(message);
  utter.lang=language==="hi"?"hi-IN":"en-IN";utter.rate=.94;
  const voices=synth.getVoices();
  const match=voices.find(v=>v.lang.toLowerCase()===utter.lang.toLowerCase())||voices.find(v=>v.lang.toLowerCase().startsWith(language));
  if(match)utter.voice=match;
  utter.onend=()=>{
    if(gen!==generation||!sid)return;
    speaking=false;
    if(terminal){mode("","Practice call complete","Your booking outcome is shown in the practice summary.");$("mic").hidden=true;return;}
    ready();if(shouldListen)setTimeout(()=>{if(gen===generation)listen();},250);
  };
  utter.onerror=()=>{
    if(gen!==generation||!sid)return;
    speaking=false;
    if(terminal){mode("","Practice complete","The booking outcome is visible in the practice summary. Audio playback failed.");return;}
    ready("Browser audio playback failed. Check your output device, then press Speak now.");
  };
  synth.speak(utter);
}
function listen(){
  if(!sid||speaking||listening||busy||terminal)return;
  if(!SpeechRecognition){ready("Speech recognition is unavailable in this browser. Open the same URL in Chrome or Edge.");return;}
  const gen=generation;
  let got=false,failed=false;
  const rec=new SpeechRecognition();recognition=rec;rec.lang=lang()==="hi"?"hi-IN":"en-IN";rec.continuous=false;rec.interimResults=false;rec.maxAlternatives=1;
  listening=true;mode("listening","Listening…","Speak clearly into your microphone.");
  rec.onresult=e=>{
    if(gen!==generation||got||!sid)return;
    const words=e.results[e.resultIndex][0].transcript.trim();
    if(!words)return;
    got=true;listening=false;busy=true;mode("","Processing your reply","Checking the mock booking.");
    bubble("You",words);
    (async()=>{
      try{
        const a=await post("turn",{session:sid,utterance:words,language:lang()});
        if(gen!==generation||!sid)return;
        update(a);
        // A FAQ can be answered without ending an already confirmed or booked conversation.
        terminal=["confirmed","cancelled","human_review","do_not_call"].includes(a.status)&&!a.knowledge_source;
        speak(a.message,a.language||lang(),!terminal);
      }catch(err){if(gen===generation)ready("Could not process that reply. Press Speak now again.");}
    })();
  };
  rec.onerror=e=>{
    if(gen!==generation||!sid||got)return;
    failed=true;listening=false;
    const msg=["not-allowed","service-not-allowed"].includes(e.error)?"Microphone permission is blocked. Allow microphone access in the browser, then press Speak now.":e.error==="network"?"The browser's speech service could not connect. Check your internet connection and try again.":"No clear speech detected. Press Speak now and try again.";
    ready(msg);
  };
  rec.onend=()=>{
    if(gen!==generation)return;
    if(recognition===rec)recognition=null;
    listening=false;
    if(!got&&!failed&&sid&&!terminal)ready("Press Speak now when you are ready to answer.");
  };
  try{rec.start();}catch(err){listening=false;ready("Could not start the microphone. Check permission and try again.");}
}
async function endPractice(){
  const old=sid;
  generation++; sid=null; busy=speaking=listening=terminal=false;
  if(recognition){try{recognition.abort();}catch(e){}recognition=null;}
  synth?.cancel();
  $("start").hidden=false;$("start").disabled=false;$("mic").hidden=true;$("end").hidden=true;$("lang").disabled=false;
  mode("","Ready to talk","Start a new voice practice whenever you are ready.");
  if(old)try{await post("end",{session:old});}catch(e){}
}
$("start").onclick=async()=>{
  if(!SpeechRecognition||!synth){mode("","Voice browser required","Open this page in Chrome or Edge and allow microphone access.");return;}
  const gen=++generation;
  $("start").disabled=true;$("lang").disabled=true;busy=true;
  mode("","Starting practice","Preparing an isolated mock booking.");
  try{
    const a=await post("start",{language:lang()});
    if(gen!==generation){await post("end",{session:a.session});return;}
    sid=a.session;terminal=false;$("start").hidden=true;$("end").hidden=false;$("mic").hidden=false;$("transcript").replaceChildren();update(a);
    speak(a.message,a.language,true);
  }catch(err){if(gen===generation){$("start").disabled=false;$("lang").disabled=false;busy=false;mode("","Could not start","Keep the VS Code server running, then try again.");}}
};
$("mic").onclick=listen;
$("end").onclick=endPractice;
function switchMode(live){
  if(!live&&widget){$("live-status").textContent="End any live call in the widget and refresh this page before switching to practice.";return;}
  if(live)endPractice();
  $("live").hidden=!live;$("practice").hidden=live;
  $("live-summary").hidden=!live;$("practice-summary").hidden=live;
  $("live-tab").classList.toggle("active",live);$("practice-tab").classList.toggle("active",!live);
  $("live-tab").setAttribute("aria-pressed",String(live));$("practice-tab").setAttribute("aria-pressed",String(!live));
}
$("live-tab").onclick=()=>switchMode(true);$("practice-tab").onclick=()=>switchMode(false);
$("check").onclick=async()=>{
  const btn=$("check");btn.disabled=true;btn.textContent="Checking…";
  try{
    const r=await fetch("/api/status");if(!r.ok)throw Error();
    const status=await r.json();
    for(const key of ["backend","n8n","ngrok"]){
      const el=$("check-"+key);el.textContent=status[key]?"Online":"Not detected";el.className=status[key]?"check-ok":"check-bad";
    }
  }catch(e){for(const key of ["backend","n8n","ngrok"]){$("check-"+key).textContent="Check failed";}}
  finally{btn.disabled=false;btn.textContent="Check";}
};
$("live-form").onsubmit=e=>{
  e.preventDefault();if(widget||widgetLoading)return;
  const input=$("agent-id").value.trim();
  const id=input.match(/(?:^|\/)(agent_[A-Za-z0-9]+)(?:$|[/?#])/);
  const stat=$("live-status");
  if(!id){stat.className="error";stat.textContent="Copy the agent_… ID or the complete ElevenLabs agent settings-page URL.";return;}
  stat.className="";stat.textContent="Loading the official ElevenLabs voice widget…";
  $("load-widget").disabled=true;widgetLoading=true;
  const el=document.createElement("elevenlabs-convai");el.setAttribute("agent-id",id[1]);el.setAttribute("action-text","Talk to Shramii");el.setAttribute("start-call-text","Start voice call");el.setAttribute("end-call-text","End call");
  document.body.append(el);widget=el;
  const script=document.createElement("script");script.src="https://unpkg.com/@elevenlabs/convai-widget-embed";script.async=true;
  script.onload=()=>{widgetLoading=false;stat.textContent="Voice widget loaded. When recording, click its Start voice call button and allow microphone access. This starts your ElevenLabs conversation."; $("agent-id").disabled=true;};
  script.onerror=()=>{widgetLoading=false;el.remove();widget=null;script.remove();$("load-widget").disabled=false;stat.className="error";stat.textContent="Widget script could not load. Check your internet and try again.";};
  document.body.append(script);
};
