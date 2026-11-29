const $ = (id) => document.getElementById(id);
const AGENTS = [
  ["validation","01","Startup Idea Validation","Clarifies the customer problem, target audience, value proposition, feasibility and validation experiments."],
  ["market_research","02","Market Research","Frames market trends, customer needs, opportunities and TAM / SAM / SOM assumptions."],
  ["competitor_analysis","03","Competitor Analysis","Maps direct and indirect alternatives, strengths, weaknesses and differentiation."],
  ["business_model","04","Business Model","Recommends monetization, revenue streams, pricing hypotheses and acquisition channels."],
  ["financial_plan","05","Financial Planning","Estimates startup costs, monthly expenses, revenue scenarios, runway and break-even."],
  ["investor_pitch","06","Investor Pitch","Synthesizes the strategy into an executive summary, GTM plan and investor pitch outline."]
];
const LABELS = Object.fromEntries(AGENTS.map(a => [a[0],a[2]]));
let currentSession = null;
let currentPayload = null;
let currentStatus = "idle";
let pollTimer = null;
let historyCache = [];
let healthCache = null;
let workflowPausedRequested = false;

function toast(message, error=false) {
  const el=$("toast"); el.textContent=message; el.style.background=error?"#ffe8eb":"#e7fff8";
  el.style.color=error?"#581c28":"#09231f"; el.classList.add("show");
  clearTimeout(toast.timer); toast.timer=setTimeout(()=>el.classList.remove("show"),3000);
}
function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}
function titleCase(value){return String(value).replaceAll("_"," ").replace(/\b\w/g,c=>c.toUpperCase())}
async function api(url, options={}) {
  const headers={...(options.body instanceof FormData?{}:{"Content-Type":"application/json"}),...(options.headers||{})};
  const response=await fetch(url,{...options,headers});
  const type=response.headers.get("content-type")||"";
  const data=type.includes("application/json")?await response.json():null;
  if(!response.ok) throw new Error(data?.detail || `Request failed (${response.status})`);
  return data;
}
function showPage(page) {
  document.querySelectorAll(".page").forEach(el=>el.classList.toggle("active",el.id===`page-${page}`));
  document.querySelectorAll(".nav-item").forEach(el=>el.classList.toggle("active",el.dataset.page===page));
  const titles={overview:"Command center",new:"New strategy",results:"Strategy analysis",agents:"Agent network",history:"Strategy history",market:"Market intelligence",finance:"Financial studio",risk:"Risk center",knowledge:"Knowledge base",reports:"Reports center",settings:"Settings",updates:"System & updates"};
  $("page-title").textContent=titles[page]||"VenturePilot AI";
  $("page-crumb").textContent=(titles[page]||page).toUpperCase();
  if(page==="history") loadHistory();
  if(page==="agents") renderAgentDirectory();
  if(page==="market") renderMarket();
  if(page==="finance") renderFinance();
  if(page==="risk") renderRisk();
  if(page==="knowledge") loadKnowledge();
  if(page==="reports") loadReports();
  if(page==="settings") loadSettings();
  if(page==="updates") loadSystem();
}
document.addEventListener("click",e=>{
  const nav=e.target.closest("[data-page]");
  if(nav){e.preventDefault();showPage(nav.dataset.page)}
});
$("strategy-form").addEventListener("submit",startStrategy);
$("pause-btn").addEventListener("click",()=>controlWorkflow("pause"));
$("resume-btn").addEventListener("click",()=>controlWorkflow("resume"));
$("cancel-btn").addEventListener("click",()=>controlWorkflow("cancel"));
$("overview-pause-btn").addEventListener("click",()=>controlWorkflow("pause"));
$("overview-resume-btn").addEventListener("click",()=>controlWorkflow("resume"));
$("overview-stop-btn").addEventListener("click",()=>controlWorkflow("cancel"));
$("approve-btn").addEventListener("click",()=>submitApproval(true));
$("changes-btn").addEventListener("click",()=>submitApproval(false));
$("download-btn").addEventListener("click",()=>downloadPdf(currentSession));
$("share-btn").addEventListener("click",()=>shareReport(currentSession));
$("save-history-btn").addEventListener("click",saveToHistory);
$("history-search").addEventListener("input",debounce(loadHistory,250));
$("knowledge-file").addEventListener("change",uploadKnowledge);
$("settings-form").addEventListener("submit",saveSettings);
$("chat-form").addEventListener("submit",sendChat);
$("temperature").addEventListener("input",()=> $("temperature-value").textContent=Number($("temperature").value).toFixed(2));
$("refresh-system").addEventListener("click",loadSystem);

function debounce(fn,wait){let timer;return(...args)=>{clearTimeout(timer);timer=setTimeout(()=>fn(...args),wait)}}
function setConnection(health){
  healthCache=health;
  const live=health.ai_mode==="groq";
  $("connection-dot").classList.toggle("good",true);
  $("connection-title").textContent=live?"Groq AI connected":"Workspace ready · Demo mode";
  $("connection-sub").textContent=live?health.model:"Add Groq key for live analysis";
  $("metric-engine").textContent=live?"GROQ AI":"DEMO";
  $("metric-model").textContent=health.model||"No model configured";
  $("result-mode").textContent=live?"GROQ · LIVE":"DEMO MODE";
}
async function init(){
  renderNewAgentPreview();
  try{
    const health=await api("/api/health"); setConnection(health);
    $("health-api").textContent="Online"; $("health-db").textContent="SQLite";
    const [analytics,system]=await Promise.all([api("/api/analytics"),api("/api/system")]);
    renderAnalytics(analytics); $("health-kb").textContent=`${system.knowledge_documents} uploaded · 3 bundled`;
  }catch(err){
    $("connection-title").textContent="API unavailable";$("connection-sub").textContent="Start the FastAPI server";
    $("connection-dot").classList.remove("good");toast(err.message,true);
  }
  await loadOverview();
}
function renderAnalytics(data){
  $("metric-total").textContent=data.total??0;
  $("metric-approved").textContent=data.approved??0;
  $("metric-running").textContent=data.running??0;
}
async function loadOverview(){
  try{
    const [analytics,items]=await Promise.all([api("/api/analytics"),api("/api/sessions?limit=5")]);
    renderAnalytics(analytics);
    const sessions=items.sessions||[];
    $("overview-history").innerHTML=sessions.length?sessions.slice(0,4).map(historyRow).join(""):`<div class="empty-state">No strategies yet. Start with a new idea.</div>`;
    bindHistoryActions($("overview-history"));
  }catch(e){}
}
function renderNewAgentPreview(){
  $("new-agent-preview").innerHTML=AGENTS.map(a=>`<div class="preview-agent"><span class="agent-icon">${a[1]}</span><b>${a[2]}</b><small>Specialist agent</small></div>`).join("");
}
function renderAgentDirectory(statuses={}){
  $("agent-directory").innerHTML=AGENTS.map(a=>{
    const status=statuses[a[0]]||"standby";
    return `<article class="directory-card"><span class="agent-icon">${a[1]}</span><h3>${a[2]}</h3><p>${a[3]}</p><span class="agent-state">${esc(titleCase(status))}</span></article>`;
  }).join("");
  $("agent-live-log").innerHTML=currentPayload?.events?.length?renderEvents(currentPayload.events):`<div class="empty-state">Run a strategy to inspect live agent activity.</div>`;
}

async function startStrategy(event){
  event.preventDefault();
  const button=$("run-btn");
  const body={
    idea:$("idea").value.trim(),industry:$("industry").value.trim()||"General",
    target_market:$("target").value.trim()||"Not specified",location:$("location").value.trim()||"Global",
    budget:Number($("budget").value||0),currency:$("currency").value,
    founder_experience:$("experience").value.trim()||"Not specified"
  };
  if(body.idea.length<20){toast("Please provide at least 20 characters for the startup idea.",true);return}
  button.disabled=true;button.textContent="Starting agent team…";
  try{
    const data=await api("/api/strategy/start",{method:"POST",body:JSON.stringify(body)});
    currentSession=data.session_id;currentPayload={request:body,results:{},agent_status:{},events:[]};currentStatus="running";workflowPausedRequested=false;
    $("result-title").textContent=body.industry+" strategy";
    $("result-subtitle").textContent=body.idea;
    $("review-notes").value="";
    $("result-status").textContent="LIVE · RUNNING";$("result-status").className="status-chip review";
    $("result-cards").innerHTML=AGENTS.map(a=>resultCard(a,{}, "queued")).join("");
    $("download-btn").disabled=true;$("share-btn").disabled=true;
    $("approve-btn").disabled=true;$("changes-btn").disabled=true;
    $("pause-btn").disabled=false;$("cancel-btn").disabled=false;$("resume-btn").disabled=true;
    $("approval-message")?.remove();
    showPage("results");renderTrack({},0);renderOverviewLive({status:"running",events:[]},{},0);loadChat();startPolling();
    toast("Agent workflow started. Live progress will appear here.");
    await loadOverview();
  }catch(err){toast(err.message,true)}
  finally{button.disabled=false;button.innerHTML='Launch agent workflow <b>→</b>'}
}
function startPolling(){
  clearInterval(pollTimer);
  pollTimer=setInterval(()=>pollStrategy(),1700);
  pollStrategy();
}
async function pollStrategy(){
  if(!currentSession)return;
  try{
    const data=await api(`/api/strategy/${currentSession}/status`);
    currentStatus=data.status;
    currentPayload={...currentPayload,...data};
    renderLiveStatus(data);
    if(["awaiting_approval","approved","changes_requested","failed","cancelled"].includes(data.status)){
      clearInterval(pollTimer);pollTimer=null;
      $("pause-btn").disabled=true;$("resume-btn").disabled=true;$("cancel-btn").disabled=true;
      $("approve-btn").disabled=data.status!=="awaiting_approval" && data.status!=="changes_requested";
      $("changes-btn").disabled=data.status!=="awaiting_approval" && data.status!=="changes_requested";
      if(data.status==="awaiting_approval"){$("result-status").textContent="AWAITING REVIEW";$("result-status").className="status-chip review"}
      if(data.status==="approved"){$("result-status").textContent="APPROVED";$("result-status").className="status-chip online"}
      if(data.status==="failed"){$("result-status").textContent="WORKFLOW FAILED";$("result-status").className="status-chip neutral"}
      if(data.status==="cancelled"){$("result-status").textContent="STOPPED";$("result-status").className="status-chip neutral"}
      if(data.status==="awaiting_approval")toast("All specialist agents completed. Review the findings.");
      await loadOverview();
      renderAgentDirectory(data.agent_status||{});
    }
  }catch(err){console.error(err)}
}
function renderLiveStatus(data){
  const statuses=data.agent_status||{};
  const completed=AGENTS.filter(a=>["completed","completed_with_fallback"].includes(statuses[a[0]])).length;
  const progress=Math.round(completed/AGENTS.length*100);
  $("progress-fill").style.width=progress+"%";
  $("agent-track").innerHTML=AGENTS.map(a=>{
    const status=statuses[a[0]]||"queued";
    const cls=status.startsWith("completed")?"done":status==="running"?"running":status==="failed"?"failed":"";
    return `<div class="track-item ${cls}"><b>${a[1]} · ${a[2]}</b><small>${esc(titleCase(status.replaceAll("_"," ")))}</small></div>`;
  }).join("");
  $("result-cards").innerHTML=AGENTS.filter(a=>data.results?.[a[0]]).map(a=>resultCard(a,data.results[a[0]],statuses[a[0]])).join("")+
    AGENTS.filter(a=>!data.results?.[a[0]]).map(a=>resultCard(a,{},statuses[a[0]]||"queued")).join("");
  $("event-log").innerHTML=renderEvents(data.events||[]);
  $("agent-live-log").innerHTML=renderEvents(data.events||[]);
  renderOverviewLive(data,statuses,progress);
  if(data.status==="running")$("result-status").textContent=`LIVE · ${completed}/6 COMPLETE`;
  if(data.status==="awaiting_approval"){
    $("download-btn").disabled=!data.approval?.approved;
    $("share-btn").disabled=!data.approval?.approved;
  }
  if(data.status==="approved"){
    $("download-btn").disabled=false;$("share-btn").disabled=false;
    $("approve-btn").disabled=true;$("changes-btn").disabled=true;
    $("result-status").textContent="APPROVED";
  }
  if(data.approval?.notes)$("review-notes").value=data.approval.notes;
  renderAgentDirectory(statuses);
  if(data.errors?.length) data.errors.forEach(err=>console.warn(err));
}
function renderOverviewLive(data,statuses={},progress=0){
  const paused=workflowPausedRequested||data.status==="paused";
  const state=(paused?"PAUSED":(data.status||"idle").toUpperCase().replaceAll("_"," "));
  $("overview-live-state").textContent=state;
  const active=data.status==="running"||data.status==="paused";
  $("overview-pause-btn").disabled=!active||paused;
  $("overview-resume-btn").disabled=!active||!paused;
  $("overview-stop-btn").disabled=!active;
  $("overview-progress-label").textContent=paused?"Execution paused":data.status==="running"?"Agent execution in progress":data.status==="awaiting_approval"?"Analysis complete · awaiting founder review":data.status==="approved"?"Strategy approved":data.status==="failed"?"Workflow failed":data.status==="cancelled"?"Workflow stopped":"No active execution";
  $("overview-progress-fill").style.width=progress+"%";
  $("overview-progress-value").textContent=progress+"%";
  const events=data.events||[];
  $("overview-event-log").innerHTML=events.length?events.slice(-35).map((e,i)=>`<div class="terminal-line"><time>${esc(e.timestamp||new Date().toLocaleTimeString())}</time><b class="terminal-level">${esc((e.status||"INFO").toUpperCase())}</b><span><strong>${esc(e.agent||"System")}</strong> ${esc(e.message||"")}</span></div>`).join(""):`<div class="terminal-welcome"><b>VENTUREPILOT AI TERMINAL</b><span>Workflow created. Waiting for the first agent event…</span><code>$ venturepilot --watch</code></div>`;
  const latestByAgent={};events.forEach(e=>{if(e.agent)latestByAgent[e.agent]=e});
  $("overview-agent-activity").innerHTML=AGENTS.map(a=>{const st=statuses[a[0]]||"queued";const latest=latestByAgent[a[2]]||latestByAgent[a[1]];const cls=st.startsWith("completed")?"done":st==="running"?"running":st==="failed"?"failed":"queued";return `<div class="activity-item ${cls}"><span class="activity-number">${a[1]}</span><div><b>${esc(a[2])}</b><small>${esc(latest?.message||titleCase(st.replaceAll("_"," ")))}</small></div><i>${cls==="done"?"✓":cls==="running"?"●":"·"}</i></div>`}).join("");
  $("overview-terminal-clock").textContent=new Date().toLocaleTimeString();
}
function renderTrack(statuses={},completed=0){
  $("agent-track").innerHTML=AGENTS.map(a=>`<div class="track-item"><b>${a[1]} · ${a[2]}</b><small>${esc(statuses[a[0]]||"queued")}</small></div>`).join("");
  $("progress-fill").style.width=(completed/6*100)+"%";
}
function resultCard(agent,data,status){
  const done=["completed","completed_with_fallback"].includes(status);
  return `<article class="result-card"><div class="result-card-head"><span class="agent-icon">${agent[1]}</span><div><h3>${agent[2]}</h3><small>${esc(titleCase(status||"queued"))}${data?.basis?" · "+esc(data.basis):""}</small></div></div><div class="result-body">${Object.keys(data||{}).length?formatValue(data):`<span class="muted">${status==="running"?"Agent is processing its specialist task…":"Waiting for this agent to run…"}</span>`}</div></article>`;
}
function formatValue(value){
  if(value===null||value===undefined)return "<span>—</span>";
  if(Array.isArray(value))return `<ul>${value.map(v=>`<li>${formatValue(v)}</li>`).join("")}</ul>`;
  if(typeof value==="object")return Object.entries(value).map(([k,v])=>`<p><strong>${esc(titleCase(k))}:</strong> ${formatValue(v)}</p>`).join("");
  return esc(String(value));
}
function renderEvents(events){
  if(!events?.length)return `<span class="muted">No activity recorded yet.</span>`;
  return events.slice(-12).reverse().map(e=>`<div class="event-line"><b>${esc(e.agent)}</b><span>${esc(e.message)}</span> <small>· ${esc(e.status)}</small></div>`).join("");
}
async function controlWorkflow(action){
  if(!currentSession)return;
  try{
    await api(`/api/strategy/${currentSession}/control/${action}`,{method:"POST"});
    if(action==="pause"){workflowPausedRequested=true;$("pause-btn").disabled=true;$("resume-btn").disabled=false;toast("Pause requested. It takes effect at the next agent boundary.")}
    if(action==="resume"){workflowPausedRequested=false;$("pause-btn").disabled=false;$("resume-btn").disabled=true;toast("Agent workflow resumed.")}
    if(action==="cancel"){toast("Stop requested. The current AI request may finish before stopping.");}
  }catch(e){toast(e.message,true)}
}
async function submitApproval(approved){
  if(!currentSession)return;
  const notes=$("review-notes").value.trim();
  try{
    if(approved){
      const data=await api(`/api/sessions/${currentSession}/approval`,{method:"POST",body:JSON.stringify({approved:true,notes})});
      currentStatus=data.status;
      $("result-status").textContent="APPROVED";$("result-status").className="status-chip online";
      $("download-btn").disabled=false;$("share-btn").disabled=false;
      $("approve-btn").disabled=true;$("changes-btn").disabled=true;
      toast("Strategy approved. PDF and share link unlocked.");
    }else{
      const data=await api(`/api/sessions/${currentSession}/revision`,{method:"POST",body:JSON.stringify({notes:notes||"Please review and improve the strategy findings."})});
      currentStatus=data.status;
      $("result-status").textContent="CHANGES REQUESTED";$("result-status").className="status-chip review";
      $("approval-message")?.remove();
      toast("Review notes saved. Run a new strategy to regenerate agent outputs.");
    }
    await loadOverview();
  }catch(e){toast(e.message,true)}
}
async function saveToHistory(){
  if(!currentSession){toast("Run or open a strategy first.",true);return}
  try{await api(`/api/sessions/${currentSession}/save`,{method:"POST"});toast("Strategy saved to history.");await loadHistory();await loadOverview()}
  catch(e){toast(e.message,true)}
}
async function downloadPdf(id){
  if(!id)return;
  try{
    const response=await fetch(`/api/sessions/${id}/report.pdf`);
    if(!response.ok){let d={};try{d=await response.json()}catch{}throw new Error(d.detail||"PDF export failed")}
    const blob=await response.blob();
    if(blob.type!=="application/pdf" && blob.size===0)throw new Error("The report response was empty.");
    const url=URL.createObjectURL(blob),a=document.createElement("a");
    a.href=url;a.download=`venturepilot-${id.slice(0,8)}.pdf`;
    document.body.appendChild(a);a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(url),1500);
    toast("PDF report downloaded.");
  }catch(e){toast(e.message,true)}
}
async function shareReport(id){
  if(!id)return;
  try{
    const data=await api(`/api/sessions/${id}/share`,{method:"POST"});
    const url=location.origin+data.url;
    try{await navigator.clipboard.writeText(url);toast("Share link copied to clipboard.")}
    catch{window.prompt("Copy this share link:",url)}
  }catch(e){toast(e.message,true)}
}
function historyRow(s){
  const title=s.idea.length>100?s.idea.slice(0,100)+"…":s.idea;
  return `<div class="history-row"><div><div class="history-title">${esc(title)}</div><div class="history-meta">${new Date(s.updated_at).toLocaleString()} · ${esc(titleCase(s.status))}</div></div><div class="history-actions"><button data-open="${esc(s.session_id)}">Open</button><button data-delete="${esc(s.session_id)}">Delete</button></div></div>`;
}
function bindHistoryActions(container){
  container.querySelectorAll("[data-open]").forEach(b=>b.addEventListener("click",()=>openSession(b.dataset.open)));
  container.querySelectorAll("[data-delete]").forEach(b=>b.addEventListener("click",()=>removeSession(b.dataset.delete)));
}
async function loadHistory(){
  try{
    const q=$("history-search")?.value||"";
    const data=await api(`/api/sessions?limit=200&q=${encodeURIComponent(q)}`);
    historyCache=data.sessions||[];
    $("history-count").textContent=`${historyCache.length} strategies`;
    $("history-list").innerHTML=historyCache.length?historyCache.map(historyRow).join(""):`<div class="empty-state">No matching strategies found.</div>`;
    bindHistoryActions($("history-list"));
  }catch(e){toast(e.message,true)}
}
async function removeSession(id){
  if(!confirm("Delete this strategy and its activity history? This cannot be undone."))return;
  try{await api(`/api/sessions/${id}`,{method:"DELETE"});if(currentSession===id){currentSession=null;currentPayload=null}toast("Strategy deleted.");await loadHistory();await loadOverview();await loadReports()}
  catch(e){toast(e.message,true)}
}
async function openSession(id){
  try{
    const data=await api(`/api/sessions/${id}`),payload=data.payload;
    currentSession=id;currentPayload={...payload,...data,results:Object.fromEntries(AGENTS.map(a=>[a[0],payload[a[0]]||{}]))};
    currentStatus=data.status;
    $("result-title").textContent=payload.request?.industry?`${payload.request.industry} strategy`:"Strategy analysis";
    $("result-subtitle").textContent=payload.request?.idea||"Saved startup strategy";
    $("review-notes").value=payload.approval?.notes||"";
    const response={...data,results:currentPayload.results,agent_status:payload.agent_status||{},events:data.events||[],approval:payload.approval||{}};
    renderLiveStatus(response);
    $("pause-btn").disabled=data.status!=="running";$("resume-btn").disabled=true;$("cancel-btn").disabled=data.status!=="running";
    $("approve-btn").disabled=!["awaiting_approval","changes_requested"].includes(data.status);
    $("changes-btn").disabled=!["awaiting_approval","changes_requested"].includes(data.status);
    $("download-btn").disabled=!payload.approval?.approved;$("share-btn").disabled=!payload.approval?.approved;
    showPage("results");
    await loadChat();
    if(data.status==="running")startPolling();
  }catch(e){toast(e.message,true)}
}
async function loadReports(){
  try{
    const data=await api("/api/sessions?limit=300");
    const approved=(data.sessions||[]).filter(s=>s.status==="approved");
    $("reports-list").innerHTML=approved.length?approved.map(s=>`<div class="history-row"><div><div class="history-title">${esc(s.idea.slice(0,110))}</div><div class="history-meta">${new Date(s.updated_at).toLocaleString()} · Founder approved</div></div><div class="history-actions"><button data-report-download="${esc(s.session_id)}">↓ PDF</button><button data-report-share="${esc(s.session_id)}">↗ Share</button><button data-open="${esc(s.session_id)}">Open</button></div></div>`).join(""):`<div class="empty-state">No approved reports yet. Approve a completed strategy to unlock report delivery.</div>`;
    $("reports-list").querySelectorAll("[data-report-download]").forEach(b=>b.addEventListener("click",()=>downloadPdf(b.dataset.reportDownload)));
    $("reports-list").querySelectorAll("[data-report-share]").forEach(b=>b.addEventListener("click",()=>shareReport(b.dataset.reportShare)));
    bindHistoryActions($("reports-list"));
  }catch(e){toast(e.message,true)}
}
function currentResults(){return currentPayload?.results||Object.fromEntries(AGENTS.map(a=>[a[0],currentPayload?.[a[0]]||{}]))}
function insightCard(title,value){return `<article class="insight-card"><h3>${esc(title)}</h3><div class="insight-content">${formatValue(value||"No agent output available for this section.")}</div></article>`}
function renderMarket(){
  const r=currentResults();
  $("market-context").textContent=currentSession?"SELECTED STRATEGY":"NO STRATEGY SELECTED";
  if(!currentSession){$("market-content").innerHTML=`<div class="panel empty-state">Open a strategy from history or run a new analysis to populate market intelligence.</div>`;return}
  $("market-content").innerHTML=insightCard("Market trends & opportunity",r.market_research)+insightCard("Competitor landscape",r.competitor_analysis)+insightCard("Customer validation",r.validation)+insightCard("Market assumptions & evidence",r.market_research?.assumptions||r.market_research?.tam_sam_som);
}
function renderFinance(){
  const r=currentResults();$("finance-context").textContent=currentSession?"SELECTED STRATEGY":"NO STRATEGY SELECTED";
  if(!currentSession){$("finance-content").innerHTML=`<div class="panel empty-state">Financial outputs will appear here after a strategy run.</div>`;return}
  $("finance-content").innerHTML=insightCard("Startup costs & budget allocation",r.financial_plan?.startup_costs||r.financial_plan)+insightCard("Monthly expenses",r.financial_plan?.monthly_expenses||r.financial_plan?.monthly_expense_total)+insightCard("Revenue forecast",r.financial_plan?.revenue_forecast)+insightCard("Runway & break-even", {runway_months:r.financial_plan?.runway_months,break_even:r.financial_plan?.break_even,caveat:r.financial_plan?.caveat});
}
function renderRisk(){
  const r=currentResults();
  if(!currentSession){$("risk-content").innerHTML=`<div class="panel empty-state">Run a strategy to generate risk findings and mitigation recommendations.</div>`;return}
  $("risk-content").innerHTML=insightCard("Validation & adoption risks",r.validation?.risks||r.validation)+insightCard("Financial risk assumptions",r.financial_plan?.caveat||r.financial_plan)+insightCard("Operational and market risks",r.market_research?.key_risks||r.market_research?.assumptions)+insightCard("Mitigation & next actions",r.market_research?.mitigation||r.validation?.experiments);
}
async function uploadKnowledge(event){
  const file=event.target.files?.[0];if(!file)return;
  const form=new FormData();form.append("file",file);
  try{const data=await api("/api/knowledge/upload",{method:"POST",body:form});toast(`${data.filename} indexed successfully.`);await loadKnowledge()}
  catch(e){toast(e.message,true)}
  finally{event.target.value=""}
}
async function loadKnowledge(){
  try{
    const data=await api("/api/knowledge"),docs=data.documents||[];
    $("knowledge-count").textContent=`${docs.length+3} sources · ${docs.length} uploaded`;
    $("knowledge-list").innerHTML=docs.length?docs.map(d=>`<div class="history-row"><div><div class="history-title">${esc(d.filename)}</div><div class="history-meta">${(d.size_bytes/1024).toFixed(1)} KB · ${esc(d.status)} · ${new Date(d.created_at).toLocaleString()}</div></div><div class="history-actions"><button data-doc-delete="${esc(d.id)}">Remove</button></div></div>`).join(""):`<div class="empty-state">Three bundled reference documents are available. Upload your own research to extend retrieval.</div>`;
    $("knowledge-list").querySelectorAll("[data-doc-delete]").forEach(b=>b.addEventListener("click",()=>deleteKnowledge(b.dataset.docDelete)));
  }catch(e){toast(e.message,true)}
}
async function deleteKnowledge(id){
  if(!confirm("Remove this knowledge document from the local index?"))return;
  try{await api(`/api/knowledge/${id}`,{method:"DELETE"});toast("Knowledge source removed.");loadKnowledge()}
  catch(e){toast(e.message,true)}
}
async function loadSettings(){
  try{
    const data=await api("/api/settings");
    $("model-name").value=data.groq_model;$("temperature").value=data.temperature;
    $("temperature-value").textContent=Number(data.temperature).toFixed(2);
    $("key-state").textContent=data.groq_configured?`CONFIGURED · ${data.groq_api_key_masked}`:"NOT CONFIGURED";
  }catch(e){toast(e.message,true)}
}
async function saveSettings(event){
  event.preventDefault();
  const key=$("api-key").value.trim();
  const body={groq_api_key:key||null,groq_model:$("model-name").value.trim()||"openai/gpt-oss-20b",temperature:Number($("temperature").value)};
  try{
    const data=await api("/api/settings",{method:"PUT",body:JSON.stringify(body)});
    $("api-key").value="";$("key-state").textContent=data.groq_configured?`CONFIGURED · ${data.groq_api_key_masked}`:"NOT CONFIGURED";
    setConnection(await api("/api/health"));toast("AI configuration saved to local .env file.");
  }catch(e){toast(e.message,true)}
}
async function loadSystem(){
  try{
    const [system,health]=await Promise.all([api("/api/system"),api("/api/health")]);
    $("sys-api").textContent=system.api.toUpperCase();$("sys-db").textContent=system.database;
    $("sys-kb").textContent=system.knowledge_documents+3;$("sys-version").textContent=system.version;
    $("sys-ai").textContent=health.ai_mode==="groq"?`Groq · ${health.model}`:"Demo mode";
  }catch(e){toast(e.message,true)}
}
async function loadChat(){
  if(!currentSession){$("chat-messages").innerHTML='<div class="chat-empty">Open a saved strategy to continue its conversation.</div>';return}
  try{
    const data=await api(`/api/sessions/${currentSession}/chat`);
    renderChat(data.messages||[]);
  }catch(e){console.warn(e)}
}
function renderChat(messages){
  $("chat-messages").innerHTML=messages.length?messages.map(m=>`<div class="chat-message ${m.role==='user'?'user':'assistant'}">${esc(m.content)}</div>`).join(""):'<div class="chat-empty">Ask a follow-up question about this strategy. Conversation history is saved with the strategy.</div>';
  $("chat-messages").scrollTop=$("chat-messages").scrollHeight;
}
async function sendChat(event){
  event.preventDefault();
  if(!currentSession){toast("Open or run a strategy first.",true);return}
  const input=$("chat-input"),message=input.value.trim();if(!message)return;
  const button=$("chat-form").querySelector("button");button.disabled=true;
  try{
    const data=await api(`/api/sessions/${currentSession}/chat`,{method:"POST",body:JSON.stringify({message})});
    renderChat(data.messages||[]);input.value="";
  }catch(e){toast(e.message,true)}
  finally{button.disabled=false}
}

init();
