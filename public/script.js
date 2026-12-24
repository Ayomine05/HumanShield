async function api(path, payload) {
  const response = await fetch("/api/" + path, payload ? {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  } : {});
  if (!response.ok) throw new Error("Request failed");
  return response.json();
}

const element = id => document.getElementById(id);
const paths = {
 shield:"M12 2 3 6v6q0 6 9 10 9-4 9-10V6Z M8 12l3 3 5-6",
 dashboard:"M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
 categories:"M2 8l10-5 10 5-10 5zM6 10v7q6 5 12 0v-7M22 8v8",
 profile:"M4 20v-6h3v6zM11 20V4h3v16zM18 20V9h3v11z",
 history:"M3 11a9 9 0 1 1 2 7M3 5v6h6M12 7v6l4 2",
 threats:"M21 12a9 9 0 1 1-9-9M17 12a5 5 0 1 1-5-5M12 12l9-9",
 monitor:"M2 12h5l3-9 4 18 3-9h5",
 vulnerabilities:"M12 3 2 20h20zM12 9v5m0 3v.2",
 reports:"M5 2h10l4 4v16H5zM14 2v6h5M9 12h6m-6 5h6",
 settings:"M3 6h5m4 0h9M3 17h10m4 0h4M12 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M17 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
 help:"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4 3l-1 1v1m0 3v.1",
 menu:"M3 6h18M3 12h18M3 18h18", search:"M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
 bell:"M5 11a7 7 0 0 1 14 0v4l2 3H3l2-3zM10 21h4M12 2v2",down:"M6 9l6 6 6-6",arrow:"M4 12h16m-6-6 6 6-6 6",
 target:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0",bolt:"M14 2 4 14h7l-1 8 10-13h-7z",
 close:"M5 5l14 14M5 19 19 5",finance:"M2 9l10-6 10 6H2zm3 3v6m5-6v6m4-6v6m5-6v6M2 21h20",
 work:"M3 7h18v14H3zM8 7V3h8v4M3 12q9 5 18 0",economy:"M3 20V4m0 16h18M6 15l5-6 4 3 6-8m-6 0h6v6",
 calendar:"M3 5h18v16H3zM3 10h18M8 3v4m8-4v4"
};
function icon(key) {
 return `<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${paths[key] || paths.shield}"/></svg>`;
}
document.querySelectorAll("[data-icon]").forEach(node => node.innerHTML = icon(node.dataset.icon));
const pages = {dashboard:"Dashboard",categories:"Training categories",profile:"Behavioral profile",history:"Test history",threats:"Threat intelligence",monitor:"Security monitoring",vulnerabilities:"Vulnerability assessment",reports:"Reports",settings:"Settings"};
const groups = {dashboard:"Workspace",threats:"Security",settings:"Preferences"};
element("nav").innerHTML = Object.entries(pages).map(([id,name]) =>
 (groups[id] ? `<small>${groups[id]}</small>` : "") + `<a href="#${id}">${icon(id)}${name}</a>`).join("");
const panels = document.querySelectorAll("[data-view-panel]");
const modal = element("modal");
const pop = element("popover");
let generation = 0, data, timer, page = 0;
function toast(message) {
 clearTimeout(timer);
 element("toast").textContent = message;
 element("toast").hidden = false;
 timer = setTimeout(()=>element("toast").hidden=true,4000);
}
function reportError(){toast("Request failed. Check your connection and retry.");}
function drawer(open){
 document.body.classList.toggle("open",open);
 element("shade").hidden=!open;
 document.querySelector("main").inert=open;
 if(open) element("nav").querySelector("a").focus();
 else if(element("rail").contains(document.activeElement)) element("menu").focus();
 element("menu").setAttribute("aria-expanded",open);
}
function closePop(){
 pop.hidden=true;
 for(const id of ["bell","account"]) element(id).setAttribute("aria-expanded","false");
}
function dialog(title,html){
 closePop();
 element("modalTitle").textContent=title;
 element("content").innerHTML=html;
 modal.showModal();
}
function view(id){
 drawer(false);
 closePop();
 modal.close();
 window.speechSynthesis?.cancel();
 panels.forEach(panel=>panel.hidden=panel.dataset.viewPanel!==id);
 document.querySelectorAll("nav a").forEach(a=>a.setAttribute("aria-current",a.hash==="#"+id?"page":"false"));
 element("crumb").textContent=pages[id] || (id==="test"?"Assessment":"Page not found");
 window.scrollTo(0,0);
}
function route(){
 generation++;
 const id=location.hash.slice(1)||"dashboard";
 view(Object.hasOwn(pages,id)?id:"missing");
}
function go(id){
 if(location.hash==="#"+id) route();
 else location.hash=id;
}
window.onhashchange=route;
window.matchMedia("(min-width:1081px)").addEventListener("change",()=>drawer(false));
element("close").onclick=()=>modal.close();
element("menu").onclick=()=>drawer(element("shade").hidden);
element("shade").onclick=()=>drawer(false);
document.addEventListener("click",e=>{
 if(!e.target.closest("#popover,#account,#bell")) closePop();
 const node=e.target.closest("[data-go],[data-start],nav a,.brand");
 if(!node)return;
 if(node.dataset.start){
  modal.close();
  node.disabled=true;
  node.setAttribute("aria-busy","true");
  startTest(node.dataset.start).finally(()=>{
   node.disabled=false;
   node.removeAttribute("aria-busy");
  });
 }
 else {e.preventDefault();go(node.dataset.go||node.hash.slice(1));}
});
document.addEventListener("keydown",e=>{
 if(e.key==="Escape"){
  const trigger=document.querySelector('header button[aria-haspopup][aria-expanded="true"]');
  drawer(false);
  closePop();
  trigger?.focus();
 }
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"){e.preventDefault();drawer(false);search();}
});
function readPrefs(){
 try{return JSON.parse(localStorage.getItem("hsPrefs"))||{};}catch{return {};}
}
let prefs=readPrefs();
function preferences(){
 document.body.classList.toggle("contrast",prefs.contrast===true);
 document.body.classList.toggle("reduce",prefs.reduce===true);
 element("name").value=prefs.name||"";
 element("appearance").selectedIndex=prefs.contrast?1:0;
 element("notify").checked=prefs.notify!==false;
 element("reduce").checked=!!prefs.reduce;
 element("avatar").textContent=(prefs.name||"Guest")[0].toUpperCase();
 element("greeting").textContent=(new Date().getHours()<12?"Good morning":new Date().getHours()<18?"Good afternoon":"Good evening")+", "+(prefs.name||"Guest");
}
function save(next){
 try{localStorage.setItem("hsPrefs",JSON.stringify(next));}
 catch{return toast("Browser storage unavailable. Changes were not saved.");}
 prefs=next;
 preferences();
 updateBell();
 toast("Preferences saved");
}
element("settings").onsubmit=e=>{
 e.preventDefault();
 save({...prefs,name:element("name").value.trim(),notify:element("notify").checked,contrast:!!element("appearance").selectedIndex,reduce:element("reduce").checked});
};
element("clear").onclick=()=>{
 dialog("Reset preferences?",'<p>Your training history will stay intact.</p><button class="danger" id="confirm">Reset preferences</button>');
 element("confirm").onclick=()=>{save({});modal.close();};
};
element("help").onclick=()=>{
 drawer(false);
 dialog("Help & support","<p>Choose a category, read the simulated message and select a response. Review the explanation after each decision. See results saves your test. Leaving early discards the attempt.</p><p>Use Ctrl or Command + K to search. If training fails to load, allow cookies and retry. Clearing cookies disconnects your profile.</p>");
};
function dropdown(id,html){
 const open=element(id).getAttribute("aria-expanded")==="true";
 closePop();
 if(open)return;
 pop.innerHTML=html;
 pop.hidden=false;
 element(id).setAttribute("aria-expanded","true");
 pop.querySelector("button:not(:disabled)")?.focus();
}
element("account").onclick=()=>{
 dropdown("account",'<small>Guest session</small><button data-go="profile">My profile</button><button data-go="settings">Account settings</button><button id="securityLink">Security preferences</button><button id="support">Help & support</button><button disabled>Sign out · Guest mode</button>');
 if(pop.hidden)return;
 element("support").onclick=()=>element("help").click();
 element("securityLink").onclick=()=>{go("settings");setTimeout(()=>element("security").scrollIntoView(),80);};
};
function noticeKey(){return [data.summary.testsCompleted,data.health.status,data.health.storage].join("-");}
function updateBell(){
 element("bell").classList.toggle("unread",!!data && prefs.notify!==false && prefs.read!==noticeKey());
}
element("bell").onclick=()=>{
 if(!data)return toast("Training data unavailable");
 const last=data.history[0];
 dropdown("bell",`<strong>Notifications</strong>${prefs.notify===false?'<p>Notifications disabled.</p><button data-go="settings">Settings</button>':`
 <p>Training service · ${data.health.status==="ok"?"Online":"Unavailable"}</p>
 ${last?`<button data-go="history">${last.category} · ${last.score}% · ${last.date}</button>`:""}
 <button id="read" ${prefs.read===noticeKey()?"disabled":""}>${prefs.read===noticeKey()?"All caught up":"Mark all as read"}</button>`}`);
 if(element("read"))element("read").onclick=()=>{save({...prefs,read:noticeKey()});closePop();};
};
function search(){
 dialog("Search workspace",'<input id="lookup" type="search" placeholder="Search pages, scenarios and tests" aria-label="Search workspace"><div id="matches"></div>');
 const input=element("lookup");
 const options=Object.entries(pages).map(([key,label])=>[label,"go",key])
 .concat((data?.categories||[]).map(c=>[c.name+" · "+c.sub,"start",c.scenarioId]),
 (data?.history||[]).map(h=>[h.category+" · "+h.date+" · "+h.score+"%","go","history"]),
 reportNames.map(n=>[n,"go","reports"]));
 input.oninput=()=>element("matches").innerHTML=options.filter(([n])=>n.toLowerCase().includes(input.value.toLowerCase())).slice(0,30).map(([n,k,v])=>`<button data-${k}="${v}">${n}</button>`).join("")||"<p>No matching resources.</p>";
 input.onkeydown=e=>{
  if(e.key==="Enter") element("matches").querySelector("button")?.click();
 };
 input.oninput();input.focus();
}
element("search").onclick=search;

const reportNames=["Security overview","Threat activity","Vulnerability report","System monitoring"];
const empty="<p>No assessments yet. Complete a simulation to see your results.</p>";
function table(rows){
 return rows.length?`<table><thead><tr><th>Date</th><th>Category</th><th>Mode</th><th>Difficulty</th><th>Score</th></tr></thead><tbody>${rows.map(h=>`<tr><td>${h.date}</td><td>${h.category}</td><td>${h.mode}</td><td>${h.difficulty}</td><td>${h.score}%</td></tr>`).join("")}</tbody></table>`:empty;
}
function chart(rows){
 if(!rows.length)return empty;
 return '<p>Weighted score (%) · Last 12 tests, oldest first</p><div class="chart">'+rows.slice(0,12).reverse().map(h=>`<div tabindex="0" data-tip="${h.date} · ${h.category} · ${h.score}%" aria-label="${h.category} ${h.score}%"><i style="height:${Math.max(h.score,2)}%"></i>${h.score}</div>`).join("")+'</div>';
}
function cases(rows,inspect=false){
 return rows.map(c=>`<div class="case"><span class="tile ${c.id}">${icon(c.id==="education"?"categories":c.id)}</span><div><strong>${c.name}</strong><div class="muted">${inspect?(c.lastScore===null?"Untried":"Practiced"):c.sub}</div></div>
 <span class="tag ${c.difficulty}">${c.difficulty}</span>${inspect?"":`<span class="last">${c.lastScore===null?"—":c.lastScore+"%"}</span>`}
 <button ${inspect?'data-inspect="'+c.id+'"':'data-start="'+c.scenarioId+'"'}>${inspect?"Details":c.lastScore===null?"Start":"Retest"} ${icon("arrow")}</button></div>`).join("");
}
function catalog(){
 const query=element("query").value.toLowerCase(), status=element("status").value;
 const key=element("sort").selectedIndex?"difficulty":"name";
 const levels=["Beginner","Intermediate","Advanced","Expert"];
 const rows=data.categories.filter(c=>(c.name+" "+c.sub).toLowerCase().includes(query)&&(!status||status===(c.lastScore===null?"Untried":"Practiced"))).sort((a,b)=>key==="difficulty"?levels.indexOf(a.difficulty)-levels.indexOf(b.difficulty):a.name.localeCompare(b.name));
 const el=element("catalog");
 el.innerHTML=rows.length?cases(rows.slice(page*5,page*5+5),true)+`<div class="row"><button id="prev" ${page?"":"disabled"}>Previous</button>Page ${page+1} / ${Math.ceil(rows.length/5)}<button id="next" ${rows.length>5*(page+1)?"":"disabled"}>Next</button></div>`:"<p>No matching scenarios. Try a different filter.</p>";
 el.onclick=e=>{
 const b=e.target.closest("button");
 if(!b)return;
 if(b.dataset.inspect){
 const c=data.categories.find(c=>c.id===b.dataset.inspect);
 dialog(c.name,`<p>${c.sub}</p><p>Simulation · ${c.difficulty} · Last score: ${c.lastScore===null?"Untried":c.lastScore+"%"}</p><button class="primary" data-start="${c.scenarioId}">Start training</button>`);
 }else{page+=b.id==="next"?1:-1;catalog();}
 };
}
for(const id of ["query","sort","status"])element(id).oninput=()=>{page=0;catalog();};
function preview(){
 const [from,to,category]=["from","to","category"].map(k=>element(k).value);
 const rows=data.history.filter(h=>(!from||h.date>=from)&&(!to||h.date<=to)&&(!category||h.category===category));
 element("preview").innerHTML=from&&to&&from>to?"<p>Choose an end date after the start date.</p>":rows.length?`<h3>Assessment activity · ${rows.length} tests <button id="export">Export CSV</button></h3>${chart(rows)}${table(rows)}`:"<p>No matching assessments.</p>";
 if(element("export"))element("export").onclick=()=>{
 dialog("Export assessment history",`<p>Include ${rows.length} matching assessments in a CSV file?</p><button class="primary" id="download">Download CSV</button>`);
 element("download").onclick=()=>{
 const csv=["Date,Category,Mode,Difficulty,Score",...rows.map(h=>[h.date,h.category,h.mode,h.difficulty,h.score].join(","))].join("\r\n");
 const link=document.createElement("a");
 link.href=URL.createObjectURL(new Blob([csv],{type:"text/csv"}));link.download="HumanShield.csv";link.click();
 setTimeout(()=>URL.revokeObjectURL(link.href),2000);modal.close();toast("Download requested");
 };
 };
}
for(const id of ["from","to","category"])element(id).onchange=preview;
element("reset").onclick=()=>{for(const id of ["from","to","category"])element(id).value="";preview();};
function render(){
 const {summary:s,plan,profile,history,health,categories}=data;
 const online=health.status==="ok";
 element("service").innerHTML=online?'<i></i> Service online':"Service unavailable";
 element("date").innerHTML=icon("calendar")+new Date().toLocaleDateString("en-US",{weekday:"short",month:"short",day:"numeric",year:"numeric"});
 element("subtitle").textContent="Here’s your security training overview.";
 element("focus").textContent=plan.skillName||"Start your first assessment";
 element("advice").textContent=plan.action;
 element("practice").innerHTML=(plan.skill?"Practice now":"Start assessment")+icon("arrow");
 element("practice").dataset.start=plan.scenarioId;
 element("weak").innerHTML=`<h2>${plan.skillName||plan.title}</h2><p>${plan.action}</p>${element("practice").outerHTML.replace('id="practice"','')}`;
 element("score").innerHTML=`<div class="ring" style="--value:${s.readinessScore||0}%"><strong>${s.readinessScore??"—"}<small>/100</small></strong></div><div><b>${s.readinessLevel}</b><p>${s.testsCompleted?"Based on your latest score in each practiced category.":"Complete a test to unlock your score."}</p></div>`;
 const measured=profile.filter(p=>p.score!==null);
 element("metrics").innerHTML=[["shield","Tests completed",s.testsCompleted,"history"],["categories","Categories practiced",s.coverage+" / 9","categories"],["profile","Skills assessed",measured.length+" / 7","profile"],["target","Lowest category",s.coverage?s.weakSkill:"Unassessed","profile"]].map(([key,label,value,id])=>`<button data-go="${id}"><span class="tile">${icon(key)}</span><span>${label}<strong>${value}</strong></span></button>`).join("");
 element("dashboard-list").innerHTML=cases([...categories].sort((a,b)=>(a.lastScore??-1)-(b.lastScore??-1)).slice(0,4));
 element("categories-list").innerHTML=cases(categories);
 element("activity").innerHTML=table(history.slice(0,4));
 element("history").innerHTML=table(history);
 element("skills").innerHTML=profile.map(p=>`<div class="row">${p.name} · ${p.weight}% weight <b>${p.score===null?"Unassessed":p.score+"%"}</b></div><progress aria-label="${p.name}" max="100" value="${p.score||0}"></progress>`).join("");
 element("trend").innerHTML="<h3>Assessment scores</h3>"+chart(history);
 element("health").innerHTML=[["Training API",online?"Online":"Unavailable"],["Storage",health.storage||"Unknown"],["Active threats","No detection feed"],["Systems monitored","No network connection configured"],["Security events","No event feed"],["Vulnerabilities detected","No scanner connected"],["Last security scan","Unavailable"],["Overall protection","Unknown"]].map(([label,val])=>`<div class="row line">${label}<b>${val}</b></div>`).join("")+'<button id="refresh">Refresh status</button>';
 element("refresh").onclick=()=>loadAllData();
 element("category").innerHTML='<option value="">All categories</option>'+categories.map(c=>`<option>${c.name}</option>`).join("");
 element("reports").innerHTML=reportNames.map((n,i)=>`<article><h3>${n}</h3><p>${[s.readinessLevel+" · "+s.testsCompleted+" tests","Live threat feed unavailable.","Scanner unavailable.",online?"Training service online":"Service unavailable"][i]}</p><button data-go="${["profile","threats","vulnerabilities","monitor"][i]}">View ${["skills","simulations","practice","status"][i]}</button></article>`).join("");
 page=0;catalog();preview();updateBell();
}
let requestNumber=0;
async function loadAllData(){
 const current=++requestNumber;
 element("error").hidden=true;
 element("loading").hidden=false;
 try{
 const summary=await api("summary");
 const [categories,history,profile,plan,health]=await Promise.all([api("categories"),api("history"),api("profile"),api("recommendation"),fetch("/health").then(r=>r.json()).catch(()=>({}))]);
 if(current!==requestNumber)return;
 data={summary,categories,history,profile,plan,health};
 render();element("views").hidden=false;
 }catch{
 element("error").hidden=false;reportError();
 }finally{if(current===requestNumber)element("loading").hidden=true;}
}
element("retry").onclick=loadAllData;
preferences();
route();
loadAllData();
async function startTest(id) {
  const token = ++generation;
  try {
    const test = await api("scenario/" + id);
    if (token !== generation) return;
    test.answers = [];
    test.token = token;
    view("test");
    element("test-title").textContent = test.title;
    showStep(test, test.step);
  } catch {
    reportError();
  }
}

function showStep(test, step) {
  element("test-progress").textContent = test.total
    ? `Step ${test.answers.length + 1} of ${test.total}`
    : test.mode === "voice" ? "Adaptive call" : "Adaptive conversation";
  element("test-message").textContent = step.message;
  element("test-feedback").hidden = true;
  element("test-call-bar").hidden = test.mode !== "voice" || !window.speechSynthesis;
  element("test-listen-btn").onclick = () => {
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(new SpeechSynthesisUtterance(step.message));
  };

  const choices = element("test-choices");
  choices.replaceChildren();
  for (const choice of step.choices) {
    const button = document.createElement("button");
    button.className = "test-choice-btn";
    button.textContent = choice.text;
    button.onclick = async () => {
      for (const item of choices.children) item.disabled = true;
      window.speechSynthesis?.cancel();
      const answers = [...test.answers, choice.id];
      try {
        const result = await api(`scenario/${test.id}/feedback`, { answers });
        if (generation !== test.token) return;
        test.answers = answers;
        choices.replaceChildren();
        element("test-call-bar").hidden = true;
        const feedback = element("test-feedback");
        feedback.hidden = false;
        feedback.className = "test-feedback " + (result.safe ? "is-safe" : "is-risky");
        const message = document.createElement("p");
        message.textContent = result.feedback;
        const next = document.createElement("button");
        next.className = "test-feedback-next";
        next.textContent = result.step ? "Next" : "See results";
        next.onclick = () => result.step ? showStep(test, result.step) : finishTest(test, next);
        feedback.replaceChildren(message, next);
        next.focus();
      } catch {
        if (generation !== test.token) return;
        for (const item of choices.children) item.disabled = false;
        reportError();
      }
    };
    choices.append(button);
  }
  choices.firstElementChild.focus();
}

async function finishTest(test, button) {
  button.disabled = true;
  button.textContent = "Saving...";
  try {
    const result = await api(`scenario/${test.id}/score`, {
      answers: test.answers, attempt: test.attempt
    });
    loadAllData().catch(reportError);
    const recommendation = await api("recommendation");
    if (generation !== test.token) return;
    toast("Assessment saved");
    element("test-title").textContent = "Test complete";
    element("test-progress").textContent = "";
    element("test-message").innerHTML = `
      <strong>${result.level} / ${result.score}% weighted score</strong>
      <p>${result.safeCount} of ${result.total} safe choices. Only tested skills count.</p>
      <p>${result.change === null ? "First attempt at this scenario." : "Change since your last attempt: " + (result.change > 0 ? "+" : "") + result.change + " percentage points."}</p>
      <p><strong>Focus area: ${recommendation.skillName}.</strong> ${recommendation.action}</p>
    `;
    for (const [label, id] of [["Practice: " + recommendation.title, recommendation.scenarioId], ["Retest", test.id]]) {
      const action = document.createElement("button");
      action.className = "case-row-action";
      action.textContent = label;
      action.onclick = () => startTest(id);
      element("test-message").append(action);
    }
    element("test-feedback").hidden = true;
  } catch {
    button.disabled = false;
    button.textContent = "Retry results";
    reportError();
  }
}

const examples = [
  ["Your application expires in two minutes. Confirm now.", "Urgency", "The deadline discourages checking. Open the application portal independently."],
  ["I am your director. Skip the usual approval process.", "Authority", "A job title is being used to bypass checks. Confirm with your manager through a known channel."],
  ["Someone posted a private photo of you. See who it was.", "Curiosity", "Missing details tempt you to click. Check notifications in the official app."],
  ["Pay a small fee to claim a guaranteed cash prize.", "Greed", "A promised reward makes an upfront fee seem worthwhile. Report the message."],
  ["Your family is in danger unless you send money.", "Fear", "The threat is meant to trigger panic. Contact your family directly using a trusted number."]
];

function showLesson(index) {
  const [prompt, answer, explanation] = examples[index];
  element("prompt").textContent = '"' + prompt + '" Which tactic is being used?';
  element("explanation").textContent = "";
  element("another").hidden = true;
  element("tactics").replaceChildren();
  for (const [, tactic] of examples) {
    const button = document.createElement("button");
    button.textContent = tactic;
    button.className = "case-row-action";
    button.onclick = () => {
      element("explanation").textContent = (tactic === answer ? "Correct. " : "Look for " + answer.toLowerCase() + ". ") + explanation;
      element("another").hidden = false;
      for (const item of element("tactics").children) item.disabled = true;
    };
    element("tactics").append(button);
  }
  element("another").onclick = () => showLesson((index + 1) % examples.length);
}
showLesson(0);
