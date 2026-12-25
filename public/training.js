let activeTest=null, callClock;
function confirmExit(next){
 dialog("Leave this assessment?",'<p>Unfinished decisions will be discarded. No score will be saved.</p><button id="stay">Stay</button> <button class="danger" id="leave">Leave</button>');
 element("stay").onclick=()=>modal.close();
 element("leave").onclick=()=>{stopTest();modal.close();next();};
}
function stopTest(){
 activeTest?.silence?.();
 activeTest=null;
 clearInterval(callClock);
 window.speechSynthesis?.cancel();
 element("phone").replaceChildren();
}
window.addEventListener("beforeunload",e=>{if(activeTest){e.preventDefault();e.returnValue="";}});
async function startTest(id,mode="adaptive"){
 if(activeTest)return confirmExit(()=>startTest(id,mode));
 const token=++generation;
 try{
  const test=await api("scenario/"+id+"?training="+mode);
  if(token!==generation)return;
  activeTest=Object.assign(test,{token,origin:location.hash,steps:[test.step],answers:[],index:0});
  view("test");
  for(const key of ["test-message","test-choices","test-feedback","test-call-bar","phone"])element(key).hidden=true;
  for(const key of ["back","exit","stepMeter"])element(key).hidden=false;
  element("test-title").textContent=test.title;
  element("test-progress").textContent="";
  element("meta").textContent=[test.category,test.difficulty,mode].join(" / ");
  element("exit").onclick=()=>go(test.origin.slice(1)||"dashboard");
  element("back").onclick=()=>{
   if(!test.index)return element("exit").click();
   test.index--;showStep(test);
  };
  if(test.mode==="voice")incoming(test);
  else showStep(test);
 }catch(e){toast(e.message);}
}
function showStep(test){
 const step=test.steps[test.index];
 const area=element("test-choices");
 window.speechSynthesis?.cancel();
 element("test-feedback").hidden=true;
 area.hidden=element("test-message").hidden=false;
 element("test-message").textContent=step.message;
 if(test.speak){
  const prior=test.steps.slice(0,test.index).map((item,i)=>{
   const answer=item.choices.find(c=>c.id===test.answers[i]);
   return "<p>Caller: "+esc(item.message)+"</p><p>You: "+esc(answer?.text)+"</p>";
  }).join("");
  if(prior)element("test-message").insertAdjacentHTML("afterbegin","<details><summary>Earlier conversation</summary>"+prior+"</details>");
 }
 element("test-progress").textContent="Decision "+(test.index+1)+(test.total?" of "+test.total:"");
 element("stepMeter").max=test.total||2;
 element("stepMeter").value=test.index+1;
 area.replaceChildren();
 let selected=test.answers[test.index];
 const submit=document.createElement("button");
 submit.className="primary";submit.textContent="Submit decision";submit.disabled=!selected;
 for(const choice of step.choices){
  const btn=document.createElement("button");
  btn.className="test-choice-btn";btn.textContent=choice.text;
  btn.setAttribute("aria-pressed",selected===choice.id);
  btn.onclick=()=>{
   selected=choice.id;
   if(test.answers[test.index]!==selected){test.answers.length=test.index;test.answers.push(selected);}
   for(const b of area.querySelectorAll(".test-choice-btn"))b.setAttribute("aria-pressed",b===btn);
   submit.disabled=false;
  };
  area.append(btn);
 }
 area.append(submit);
 submit.onclick=async()=>{
  const index=test.index;
  const answers=[...test.answers.slice(0,index),selected];
  for(const b of area.children)b.disabled=true;
  try{
   const result=await api("scenario/"+test.id+"/feedback",{answers,attempt:test.attempt});
   if(test!==activeTest||index!==test.index)return;
   if(test.answers[index]!==selected)test.answers=answers;
   if(result.step)test.steps[index+1]=result.step;
   area.hidden=true;
   const feedback=element("test-feedback");
   feedback.hidden=false;
   feedback.className=result.safe?"is-safe":"is-risky";
   feedback.innerHTML='<p></p><button id="revise">Review choice</button> <button class="primary" id="advance"></button>';
   feedback.querySelector("p").textContent=result.feedback;
   element("revise").onclick=()=>showStep(test);
   const next=element("advance");
   next.textContent=result.step?"Continue":"Finish & view report";
   next.onclick=()=>{
    if(!result.step)return finishTest(test,answers,next);
    test.index++;showStep(test);
   };
   next.focus();
  }catch(e){toast(e.message);if(test===activeTest)showStep(test);}
 };
 area.firstElementChild.focus();
 if(test.speak)test.speak();
}
async function finishTest(test,answers,button){
 button.disabled=true;
 button.textContent="Saving...";
 try{
  const result=await api("scenario/"+test.id+"/score",{answers,attempt:test.attempt});
  if(test!==activeTest)return;
  stopTest();
  view("history");
  window.history.replaceState(null,"","#history");
  await loadAllData();
  toast("Assessment saved");
  showReport(result.id);
 }catch(e){toast(e.message);button.disabled=false;button.textContent="Retry";}
}
function esc(value){
 const node=document.createElement("span");
 node.textContent=value??"";
 return node.innerHTML.replaceAll('"',"&quot;");
}
const on=(key,fn)=>element(key).onclick=fn;
const opt=list=>list.map(x=>"<option>"+esc(x)+"</option>").join("");
const startButton=(id,label,mode="practice")=>`<button data-start="${id}" data-mode="${mode}">${label}</button>`;
const levels=["Beginner","Intermediate","Advanced"];
const skillLabel=k=>data.profile.find(s=>s.id===k)?.name||k;
function renderTraining(){
 const {account,awards,certificates}=data.summary;
 prefs=account.signedIn?{...account.prefs,name:account.name}:readPrefs();
 preferences();
 const formal=data.history.filter(h=>h.training==="adaptive");
 const average=formal.length?Math.round(formal.reduce((sum,h)=>sum+h.score,0)/formal.length)+"%":"Unassessed";
 const measured=data.profile.filter(s=>s.score!==null).sort((a,b)=>a.score-b.score);
 const improve=measured.filter(s=>s.score<75).map(s=>s.name);
 element("overview").innerHTML=`<article><h3>Training progress <button data-go="awards">Achievements</button></h3>
 <p>Current training level: ${esc(data.plan.scenarioId && data.categories.flatMap(c=>c.options).find(o=>o.id===data.plan.scenarioId)?.difficulty)} / Average assessment score: ${average} / Completed sessions: ${data.history.length} / Skills below 75%: ${improve.length}</p>
 ${measured.map(s=>`<div class="row">${s.name}<b>${s.score}%</b></div><progress max="100" value="${s.score}" aria-label="${s.name}"></progress>`).join("")}
 ${awards.length?"Latest achievement: "+awards[0].title:"Finish your first adaptive assessment to unlock First Steps."}</article>`;
 const cards=data.categories.map(c=>`<article><h3>${icon(c.id)} ${c.name}</h3>${c.sub}
 <progress aria-label="Completed scenarios" max="${c.options.length}" value="${c.completed}"></progress>
 <p>${c.completed} of ${c.options.length} completed / Best: ${c.best===null?"Unassessed":c.best+"%"}</p>
 ${startButton(c.scenarioId,"Start "+c.difficulty,"adaptive")}</article>`).join("");
 for(const key of ["adaptive-list","categories-list"])element(key).innerHTML='<div class="deck">'+cards+'</div>';
 element("call-list").innerHTML='<div class="deck">'+data.categories.flatMap(c=>c.options.filter(o=>o.voice).map(o=>`<article><strong>${c.name} / ${o.difficulty}</strong>${esc(o.title)}${startButton(o.id,"Simulate call")}</article>`)).join("")+'</div>'+data.summary.calls.map(c=>'<p>'+new Date(c.created*1000).toLocaleString()+" / "+c.state+'</p>').join("");
 const plan=data.plan;
 const mistake=formal.flatMap(h=>h.report?.decisions||[]).find(d=>!d.safe&&d.skill===plan.skill);
 element("guidance").innerHTML=`<article><h2>${plan.skillName?plan.skillName+" / "+plan.score+"%":"Baseline assessment"}</h2>
 ${mistake?"<p>Recent risky choice: "+esc(mistake.text)+"</p>"+esc(mistake.feedback):""}<p>${esc(plan.action)}</p>
 ${startButton(plan.scenarioId,esc(plan.title),"adaptive")}</article>`;
 element("trend").innerHTML="<h3>Adaptive assessment scores</h3>"+chart(formal);
 const badges={"First Steps":"Finish one adaptive assessment","Verification Champion":"80% verification after three observations","Pressure Resistant":"80% pressure resistance after three observations","Threat Spotter":"Three safe manipulation observations","Consistent Learner":"Train on three UTC dates","HumanShield Advanced":"90% readiness across all nine categories"};
 element("badges").innerHTML='<div class="deck">'+Object.entries(badges).map(([name,goal])=>`<article><h3>${name}</h3>${goal}<b>${awards.find(a=>a.title===name)?.earned.slice(0,10)||"In progress"}</b></article>`).join("")+'</div>';
 element("certs").innerHTML='<h2>Readiness certificates</h2><p>Earn on signed-in adaptive completion. Foundation: 3 categories at 60% overall. Awareness: 6 at 75%. Security Ready: 9 at 90%.</p>'+certificates.map((c,i)=>`<button id="cert${i}">${c.title}</button>`).join("");
 certificates.forEach((c,i)=>on("cert"+i,()=>{
  dialog("HumanShield / "+c.title,`<h2>${esc(c.name)}</h2><p>Readiness: ${c.score}% / ${c.issued.slice(0,10)}</p><p>ID ${c.serial}</p><p>Training recognition only. No professional accreditation.</p><button id="print">Print or save PDF</button>`);
  on("print",()=>window.print());
 }));
 radar(formal,measured,improve);
 practice();
 historyUI();
 accountUI();
}
function radar(formal,measured,improve){
 const points=(scale)=>data.profile.map((s,i)=>{
  const a=i*2*Math.PI/7, r=scale===null?s.score||0:scale;
  return [160+Math.sin(a)*r,135-Math.cos(a)*r];
 });
 const lines=data.profile.map(s=>{
  const values=formal.slice().reverse().map(h=>h.report?.skills[s.id]).filter(v=>v!==undefined);
  const change=values.length>1?values.at(-1)-values.at(-2):null;
  return `<div class="line">${s.name} / ${values.slice(-6).map(v=>v+"%").join(" > ")||"No detailed records"} ${change===null?"":" / Change: "+change+" points"}</div>`;
 });
 element("radar").innerHTML=`<h2>Behavioural intelligence</h2>${measured.length?
 `Strongest: ${measured.at(-1).name} / Lowest: ${measured[0].name}<p>Below 75%: ${improve.join(", ")||"None"}</p>
 <svg viewBox="0 0 320 270" role="img" aria-label="Skill scores in the order listed, clockwise from top. Unassessed skills shown at centre">
 ${[25,50,75,100].map(n=>'<polygon opacity=".25" points="'+points(n).join(" ")+'"/>').join("")}
 <polygon stroke="var(--cyan)" fill="#00caff33" points="${points(null).join(" ")}"/>
 ${points(116).map(([x,y],i)=>`<text text-anchor="middle" x="${x}" y="${y}">${i+1}</text>`).join("")}</svg>`:"Take an assessment to reveal your profile."}
 <p>Last six observations by assessment, oldest first. Untested axes start at the centre.</p>${lines.map((l,i)=>"<div>"+(i+1)+". "+l+"</div>").join("")}`;
}
function practice(){
 element("picker").innerHTML=`<div class="filters"><select aria-label="Category" id="pickCat">${opt(data.categories.map(c=>c.name))}</select><select aria-label="Difficulty" id="pickLevel">${opt(levels)}</select></div><div id="pool"></div>`;
 function choose(){
  const seen=o=>data.history.filter(h=>h.training==="practice"&&h.scenarioId===o.id).length;
  const choices=data.categories[element("pickCat").selectedIndex].options.filter(o=>o.difficulty===element("pickLevel").value).sort((a,b)=>seen(a)-seen(b));
  const fresh=choices.filter(o=>seen(o)===seen(choices[0]));
  element("pool").innerHTML=startButton(fresh[Math.floor(Math.random()*fresh.length)].id,"Choose for me")+choices.map(o=>`<div class="row line">${esc(o.title)} ${startButton(o.id,seen(o)?"Retest":"Practice")}</div>`).join("");
 }
 element("pickCat").onchange=element("pickLevel").onchange=choose;choose();
 element("mistakes").innerHTML="<h2>Review mistakes</h2>"+historyList(data.history.filter(h=>h.report?.decisions.some(d=>!d.safe)));
}
function compare(h){
 const old=data.history.find(r=>r.id<h.id&&r.training===h.training&&r.scenarioId===h.scenarioId);
 return old?"Previous: "+old.score+"% / Change: "+(h.score-old.score)+" points":"First attempt in this mode";
}
function historyList(rows){
 return rows.map(h=>`<article><div class="row"><strong>${esc(h.title)} / ${h.score}%</strong><button data-report="${h.id}">View report</button></div><p>${h.date} / ${h.category} / ${h.difficulty} / ${h.training} / ${h.mode}</p>${compare(h)}</article>`).join("")||"<p>No matching records.</p>";
}
function historyUI(){
 element("history").innerHTML=`<div class="filters"><input type="search" id="titleFilter" aria-label="Search titles" placeholder="Search titles">
 ${[data.categories.map(c=>c.name),levels,["adaptive","practice"]].map((v,i)=>`<select aria-label="${["Category","Level","Mode"][i]}"><option value="">All ${["categories","levels","modes"][i]}</option>${opt(v)}</select>`).join("")}
 <input type="date" aria-label="Completed on"></div><div id="records"></div>`;
 const filter=()=>element("records").innerHTML=historyList(data.history.filter(h=>[...document.querySelectorAll("#history input,#history select")].every((field,i)=>!field.value||(i?h[["","category","difficulty","training","date"][i]]===field.value:h.title.toLowerCase().includes(field.value.toLowerCase())))));
 element("history").oninput=filter;filter();
}
document.addEventListener("click",e=>{if(e.target.dataset.report)showReport(Number(e.target.dataset.report));});
function showReport(id){
 const h=data.history.find(h=>h.id===id);
 if(!h)return toast("Refresh your assessment history.");
 const r=h.report;
 dialog(h.title,`<h2>${h.score}% / ${h.training}</h2><p>${h.category} / ${h.difficulty} / ${h.date} / ${h.mode}</p><p>${compare(h)}</p>
 ${r?`<p>${r.decisions.filter(d=>d.safe).length} safe / ${r.decisions.filter(d=>!d.safe).length} risky</p><p>${r.techniques.map(esc).join(", ")}</p>
 ${r.call?"<p>Call: "+esc(r.call)+" / Independent verification observed: "+(r.verified?"yes":"no")+"</p>":""}
 <p>${Object.entries(r.skills).map(([k,v])=>skillLabel(k)+" "+v+"%").join(" / ")}</p>
 ${r.decisions.map(d=>`<article class="${d.safe?"is-safe":"is-risky"}"><b>${d.safe?"Safe":"Risky"} / ${skillLabel(d.skill)}</b><p>${esc(d.message)}</p>Your decision: ${esc(d.text)}<p>${esc(d.feedback)}</p>Safe response: ${esc(d.safest)}</article>`).join("")}
 <h3>${esc(r.recommendation.skillName)}</h3><p>${esc(r.recommendation.action)}</p>${startButton(r.recommendation.scenarioId,"Targeted practice")}`:"<p>Decision details unavailable for older tests.</p>"}
 ${startButton(h.scenarioId,"Retest",h.training)} <button id="print">Print / save PDF</button>`);
 on("print",()=>window.print());
}
function accountUI(register=false){
 const u=data.summary.account;
 const root=element("auth");
 element("identity").innerHTML=`<h2>${esc(u.name||"Guest profile")}</h2><p>${data.summary.testsCompleted} formal assessments</p><button data-go="access">Manage account</button>`;
 element("security").querySelector("p").textContent=u.signedIn?"Change your password or sign out on the Account page.":"A cookie identifies guest history. Clearing cookies loses access. Shared browsers share guest history.";
 if(!u.available){
  root.innerHTML="<p>Accounts require persistent storage. Training on this host can reset.</p>";return;
 }
 const pass=(key,label,current=false)=>`<label>${label}<input type="password" name="${key}" maxlength="128" autocomplete="${current?"current":"new"}-password" required ${current?"":'minlength="12"'}></label>`;
 const fields=pass("password","HumanShield password (12+ characters)")+'<meter id="strength" min="0" max="4" aria-label="Password strength"></meter>'+pass("confirm","Confirm password");
 if(u.signedIn){
  root.innerHTML=`<h2>${esc(u.name)}</h2><button id="logout">Sign out</button><form id="accountForm"><h3>Change password</h3>${pass("current","Current password",true)}${fields}<button class="primary">Change password</button></form><hr><button id="delete" class="danger">Delete account</button>`;
  on("logout",()=>confirmAccount("logout"));
  on("delete",()=>confirmAccount("delete"));
 }else{
  root.innerHTML=`<h2>${register?"Register":"Sign in"}</h2><p>Use a unique password. We store your name, email, password hash, preferences and training decisions. Never enter real credentials in simulations.</p><form id="accountForm">
  ${register?'<label>Full name<input required name="name" autocomplete="name" maxlength="70"></label>':""}
  <label>Email<input type="email" required name="email" autocomplete="email" maxlength="254"></label>
  ${register?fields:pass("password","Password",true)}
  ${register?'<label><input type="checkbox" name="importGuest"> Import this browser guest history into my account</label>':'<label><input name="remember" type="checkbox"> Remember me for 30 days</label>'}
  <button class="primary">${register?"Create account":"Sign in"}</button></form>
  <button id="switchAccount">${register?"Already registered? Sign in":"Create account"}</button>
  <p>Forgot password? Email recovery is unavailable.</p>`;
  on("switchAccount",()=>accountUI(!register));
 }
 const form=element("accountForm");
 form.insertAdjacentHTML("beforeend",'<button type="button" id="visibility">Show passwords</button><p role="alert"></p>');
 on("visibility",()=>{
  const show=element("visibility").textContent==="Show passwords";
  for(const input of form.querySelectorAll('[autocomplete$="password"]'))input.type=show?"text":"password";
  element("visibility").textContent=show?"Hide passwords":"Show passwords";
 });
 if(element("strength"))form.elements.password.oninput=e=>{
  const p=e.target.value;
  element("strength").value=Number(p.length>=12)+Number(p.length>=16)+Number(/[A-Z]/.test(p)&&/[a-z]/.test(p))+Number(/[^a-zA-Z]/.test(p));
 };
 form.onsubmit=async e=>{
  e.preventDefault();
  const fields=Object.fromEntries(new FormData(form));
  const action=u.signedIn?"password":register?"register":"login";
  const submit=form.querySelector(".primary");
  submit.disabled=true;
  try{
   await api("account/"+action,{...fields,remember:!!fields.remember,importGuest:!!fields.importGuest});
   go("dashboard");await loadAllData();toast(u.signedIn?"Password changed":register?"Account created":"Signed in");
  }catch(err){form.querySelector('[role="alert"]').textContent=err.message;}
  finally{submit.disabled=false;}
 };
}
function confirmAccount(action){
 const remove=action==="delete";
 dialog(remove?"Delete account and all training records?":"Sign out?",`<form id="confirmAccount">${remove?'<label>Current password<input type="password" required name="current" autocomplete="current-password"></label>':""}<button class="danger">${remove?"Permanently delete":"Sign out"}</button><p role="alert"></p></form>`);
 element("confirmAccount").onsubmit=async e=>{
  e.preventDefault();
  try{await api("account/"+action,Object.fromEntries(new FormData(e.target)));location.replace("/");location.reload();}
  catch(err){e.target.querySelector("p").textContent=err.message;}
 };
}
function incoming(test){
 const phone=element("phone");
 phone.hidden=false;
 phone.innerHTML=`<article><h2>HumanShield Call Simulation</h2><p class="wave">Incoming call...</p><h3>Unknown caller / ${esc(test.category)}</h3>
 <div class="filters"><button class="primary" id="accept">Accept</button><button id="decline">Decline</button></div>
 <label>Optional ringtone from your device <input type="file" id="ring" accept="audio/*"></label></article>`;
 const ring=new Audio();
 element("ring").onchange=e=>{
  const file=e.target.files[0];
  if(file){ring.src=URL.createObjectURL(file);ring.loop=true;ring.play().catch(()=>toast("Cannot play this file"));}
 };
 test.silence=()=>{ring.pause();if(ring.src)URL.revokeObjectURL(ring.src);};
 const state=state=>api("call",{attempt:test.attempt,state});
 on("decline",async()=>{
  try{await state("declined");stopTest();go("calls");await loadAllData();toast("Declined. No score recorded.");}catch(e){toast(e.message);}
 });
 on("accept",async()=>{
  try{await state("accepted");}catch(e){return toast(e.message);}
  if(activeTest!==test)return;
  test.silence();
  const started=Date.now();
  phone.innerHTML=`<article>Simulated caller / ${esc(test.category)} <span id="clock">00:00</span><p class="wave">| || ||| | |||| | || |</p>
  <div class="filters" id="audio"><button id="play">Replay</button><button id="pause">Pause</button><button id="mute">Mute</button>
  <label>Volume <input id="volume" type="range" min="0" max="1" step=".1" value=".8"></label><select id="voices" aria-label="Caller voice"></select></div>
  <button id="end">End call</button></article>`;
  callClock=setInterval(()=>element("clock").textContent=new Date(Date.now()-started).toISOString().slice(14,19),1000);
  on("end",()=>confirmExit(async()=>{await state("ended").catch(reportError);go("calls");loadAllData();}));
  const speech=window.speechSynthesis;
  if(!speech)element("audio").hidden=true;
  else{
   const list=()=>element("voices").innerHTML='<option>Default voice</option>'+opt(speech.getVoices().map(v=>v.name));
   list();speech.onvoiceschanged=()=>{if(test===activeTest)list();};
   test.speak=()=>{
    speech.cancel();speech.resume();
    element("pause").textContent="Pause";
    if(test.muted)return;
    const line=new SpeechSynthesisUtterance(test.steps[test.index].message);
    line.volume=Number(element("volume").value);
    line.voice=speech.getVoices()[element("voices").selectedIndex-1]||null;
    speech.speak(line);
   };
   on("play",test.speak);
   on("pause",()=>{if(speech.paused){speech.resume();element("pause").textContent="Pause";}else{speech.pause();element("pause").textContent="Resume";}});
   on("mute",()=>{test.muted=!test.muted;element("mute").textContent=test.muted?"Unmute":"Mute";test.speak();});
   element("voices").onchange=element("volume").onchange=test.speak;
  }
  showStep(test);
 });
}
