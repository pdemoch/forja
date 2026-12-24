"use strict";
const $ = id => document.getElementById(id);
const state = {workspace:null, token:null, versions:[], runs:[], selected:"", busy:false, connectors:[]};
const base = "/api/v1/workspaces";
const statusNames = {draft:"Rascunho",awaiting_approval:"Aguardando aprovação",approved:"Aprovada",published:"Publicada",rejected:"Rejeitada",succeeded:"Sucesso",failed:"Falha",none:"Não iniciada",review:"Em revisão"};
function message(text,error=false){$("notice").textContent=text;$("notice").classList.toggle("error",error);}
async function api(path,method="GET",data,token=state.token){
  const headers={}; if(token)headers.Authorization="Bearer "+token;
  if(data!==undefined)headers["Content-Type"]="application/json";
  const response=await fetch(path,{method,headers,body:data===undefined?undefined:JSON.stringify(data),cache:"no-store"});
  let payload;try{payload=await response.json();}catch{throw Error("Resposta inválida do servidor.");}
  if(!response.ok)throw Error(typeof payload.detail==="string"?payload.detail:JSON.stringify(payload.detail||payload));
  return payload;
}
function path(){return base+"/"+encodeURIComponent(state.workspace.id);}
function current(){return state.versions.find(v=>v.id===state.selected);}
function versionPath(){return path()+"/versions/"+encodeURIComponent(state.selected);}
const errorNames={invalid_stock_schema:"O registro não possui todos os campos numéricos necessários.",item_not_found:"O produto não foi encontrado no catálogo.",tool_not_allowed:"A ferramenta solicitada não está autorizada."};
const caseNames={low:"Detecta estoque abaixo do mínimo",ok:"Reconhece estoque adequado",missing_field:"Trata registros incompletos",forbidden_tool:"Bloqueia ferramentas não autorizadas"};
const scenarios={low:{stock:2,minimum:5},ok:{stock:8,minimum:5},invalid:{stock:2,minimum:null}};
function describeRun(run){
  if(run.status==="failed")return {kind:"failed",symbol:"!",title:"Falha controlada",text:errorNames[run.error]||"A execução terminou com erro."};
  if(run.status==="succeeded"&&run.result?.alert===true)return {kind:"alert",symbol:"!",title:"Estoque abaixo do mínimo",text:"O agente identificou uma ruptura potencial e emitiu um alerta."};
  if(run.status==="succeeded"&&run.result?.alert===false)return {kind:"ok",symbol:"✓",title:"Estoque adequado",text:"O agente confirmou que o estoque atende ao mínimo. Nenhum alerta necessário."};
  return {kind:"neutral",symbol:"◇",title:statusNames[run.status]||"Estado desconhecido",text:"Nenhum diagnóstico disponível."};
}
function renderScenario(){
  const s=scenarios[$("item").value],target=$("scenarioPreview");
  target.replaceChildren();
  if(!s)return;
  const heading=document.createElement("strong");heading.textContent="Dados fictícios de entrada";target.append(heading);
  const row=document.createElement("div");row.className="scenario-values";
  for(const [label,value] of [["Estoque atual",s.stock],["Estoque mínimo",s.minimum]]){
    const item=document.createElement("div"),caption=document.createElement("small"),number=document.createElement("strong");
    caption.textContent=label;number.textContent=value===null?"Ausente":value+" caixas";item.append(caption,number);row.append(item);
  }
  target.append(row);
  if(s.minimum!==null){
    const bars=document.createElement("div");bars.className="scenario-bars";
    for(const [label,value] of [["Atual",s.stock],["Mínimo",s.minimum]]){
      const line=document.createElement("div"),name=document.createElement("span"),meter=document.createElement("meter");
      name.textContent=label;meter.min=0;meter.max=Math.max(s.stock,s.minimum,10);meter.value=value;meter.setAttribute("aria-label",label+" "+value+" caixas");line.append(name,meter);bars.append(line);
    }
    target.append(bars);
  }
}
function showRun(run,scenario=null){
  const card=$("runCard"),context=$("resultContext");
  context.hidden=true;context.textContent="";
  $("runTechnical").hidden=!run;$("runTechnical").open=false;$("runMetrics").hidden=!run;
  if(!run){card.dataset.kind="neutral";$("outcomeSymbol").textContent="◇";$("outcomeTitle").textContent="Aguardando execução";$("outcomeText").textContent="Selecione um cenário e execute uma versão publicada.";$("result").textContent="";return;}
  const d=describeRun(run);
  card.dataset.kind=d.kind;$("outcomeSymbol").textContent=d.symbol;$("outcomeTitle").textContent=d.title;$("outcomeText").textContent=d.text;
  $("runDuration").textContent=Number(run.duration_ms).toFixed(3)+" ms";$("runTokens").textContent=String(run.tokens);
  const s=scenarios[scenario];
  if(s){context.hidden=false;context.textContent="Entrada desta execução: "+s.stock+" caixas em estoque · mínimo "+(s.minimum===null?"ausente":s.minimum+" caixas")+(s.minimum!==null&&run.result?.alert===true?" · déficit de "+(s.minimum-s.stock)+" caixas":"");}
  else{context.hidden=false;context.textContent="Registro histórico. A entrada original não é persistida nesta versão.";}
  $("result").textContent=JSON.stringify(run,null,2);
}
function renderAgent(w,v){
  $("agentEmpty").hidden=!!v;$("agentCard").hidden=!v;
  const discovery=w?.discovery, status=v?.status;
  const stages=[discovery==="approved",!!v,["awaiting_approval","approved","published"].includes(status),status==="published"];
  const nodes=$("journey").children;
  let next=stages.indexOf(false);if(next<0)next=4;
  Array.from(nodes).forEach((node,i)=>{node.dataset.stage=stages[i]?"done":i===next&&w?"current":"pending";if(i===next&&w)node.setAttribute("aria-current","step");else node.removeAttribute("aria-current");});
  $("journeyCount").textContent=w?stages.filter(Boolean).length+" / 4 marcos":"—";
  $("nextStep").textContent=!w?"Conecte uma oficina":discovery==="review"?"Revise e aprove o catálogo":!stages[0]?"Descubra o catálogo":!v?"Fabrique um agente":status==="rejected"?"Validação rejeitada: fabrique outra versão":status==="draft"?"Valide o agente":status==="awaiting_approval"?"Revise os testes e aprove":status==="approved"?"Publique a versão":status==="published"?"Agente disponível para execução":"Verifique o estado do agente";
  if(!v){$("spec").textContent="";return;}
  const spec=v.spec;
  $("agentName").textContent=spec.name;$("agentStatus").textContent=statusNames[status]||status;$("agentStatus").dataset.status=status;
  $("agentMission").textContent="Identificar produtos cujo estoque está abaixo do mínimo configurado e emitir um diagnóstico.";
  $("agentIdentity").textContent="Oficina: "+w.name+" · versão "+v.id.slice(0,8);
  $("agentMode").textContent=spec.execution_mode==="deterministic"?"Regra Python, sem LLM":spec.execution_mode;
  $("agentTools").textContent=(spec.allowed_tools||[]).map(x=>x==="demo.get_item"?"Consultar produto (demo)":x).join(", ")||"Nenhuma";
  $("agentPermission").textContent=spec.permissions?.write===false?"Somente leitura":"Ver contrato";
  $("agentBudget").textContent=String(spec.budget?.max_tokens??"—");
  const cases=Array.isArray(v.validation)?v.validation:[];
  $("validationSummary").textContent=cases.length?cases.filter(c=>c.passed).length+" de "+cases.length+" testes aprovados":"Aguardando validação. Nenhum teste executado para esta versão.";
  $("validationCases").replaceChildren();
  for(const c of cases){const el=document.createElement("div");el.className="validation-case";el.dataset.passed=String(c.passed);el.textContent=(c.passed?"✓ ":"✕ ")+(caseNames[c.case]||c.case)+(c.passed?" — aprovado":" — reprovado");$("validationCases").append(el);}
  $("spec").textContent=JSON.stringify({status,spec,validation:v.validation},null,2);
}
function element(tag,text,cls){
  const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(cls)node.className=cls;return node;
}
function renderConnectors(){
  const external=state.workspace?.kind==="external",list=$("connectorList");
  $("connectorArea").hidden=!external;$("externalNext").hidden=!external;
  for(const id of ["bigorna","arsenal","torre"])$(id).hidden=external;
  for(const link of document.querySelectorAll('nav a[href="#bigorna"],nav a[href="#arsenal"],nav a[href="#torre"]'))link.hidden=external;
  $("connectorScan").disabled=state.busy||!external;
  list.replaceChildren();
  if(!external)return;
  const approvedCount=state.connectors.reduce((sum,c)=>sum+c.approved.length,0);
  $("externalStatus").textContent=state.connectors.length+" conexão(ões) descoberta(s) · "+approvedCount+" capacidade(s) autorizada(s) para uso futuro.";
  if(!state.connectors.length)list.append(element("p","Nenhuma conexão cadastrada. Informe a URL OpenAPI do sistema.","empty-state"));
  for(const c of state.connectors){
    const card=element("article",undefined,"connector-card");
    const title=element("h3",c.title+" · "+c.api_version);
    card.append(element("p","REST / OPENAPI · DOCUMENTO LIDO","eyebrow"),title,element("p",c.url,"subtle"),element("p","Verificado em "+c.checked_at+" · "+c.capabilities.length+" operações documentadas","subtle"));
    const counts=element("div",undefined,"connector-counts");counts.append(element("strong",c.capabilities.filter(x=>x.candidate_read).length+" candidatas a leitura"),element("span",c.approved.length+" autorizadas · execução bloqueada"));
    card.append(counts);
    const form=element("form");const groups=new Map();
    for(const cap of c.capabilities){
      const group=cap.group||"Outras capacidades";
      if(!groups.has(group)){const section=element("section",undefined,"cap-group");section.append(element("h4",group));groups.set(group,section);form.append(section);}
      const label=element("label",undefined,"capability-row");
      const input=document.createElement("input");input.type="checkbox";input.value=cap.id;input.checked=c.approved.includes(cap.id);input.disabled=state.busy||!cap.candidate_read;
      const description=element("div");description.append(element("strong",cap.summary||cap.path),element("small",cap.method+" "+cap.path),element("small",cap.candidate_read?"Candidata a leitura · revisar efeito real":"Bloqueada nesta fase"));
      label.append(input,description);groups.get(group).append(label);
    }
    const button=element("button","Autorizar capacidades selecionadas","primary");button.type="submit";button.disabled=state.busy||!c.capabilities.some(x=>x.candidate_read);form.append(button);
    form.onsubmit=e=>{e.preventDefault();const ids=Array.from(form.querySelectorAll("input:checked")).map(x=>x.value);if(!ids.length){message("Selecione pelo menos uma capacidade candidata a leitura.",true);return;}action(async()=>{await api(path()+"/connectors/"+encodeURIComponent(c.id)+"/approve","POST",{capability_ids:ids});await refresh();message("Escopo autorizado. Nenhum endpoint de negócio foi executado.");});};
    card.append(form);list.append(card);
  }
}
function render(){
  const w=state.workspace,v=current(),s=v?.status,d=w?.discovery,disabled=state.busy;
  $("active").textContent=w?.name||"Nenhuma conectada";
  $("versionsCount").textContent=w?state.versions.length:"—";
  $("runsCount").textContent=w?state.runs.length:"—";
  $("discoveryState").textContent="Descoberta: "+(statusNames[d]||"—")+(d==="review"||d==="approved"?" · demo.get_item · somente leitura":"");
  const flags={disconnect:!!w,discover:!!w&&d!=="approved",discoveryApprove:d==="review",propose:d==="approved",validate:s==="draft",approve:s==="awaiting_approval",publish:s==="approved",run:s==="published",version:state.versions.length>0};
  Object.entries(flags).forEach(([id,allowed])=>$(id).disabled=disabled||!allowed);
  document.querySelectorAll("#create button,#connect button").forEach(b=>b.disabled=disabled);
  const select=$("version");select.replaceChildren(new Option("Selecione uma versão",""));
  state.versions.forEach(x=>select.add(new Option(x.spec.name+" · "+(statusNames[x.status]||x.status)+" · "+x.id.slice(0,8),x.id)));
  select.value=state.selected;
  renderAgent(w,v);
  renderConnectors();
  $("runSummary").hidden=!w;
  $("historyTotal").textContent=state.runs.length;
  $("historyAlerts").textContent=state.runs.filter(r=>r.status==="succeeded"&&r.result?.alert===true).length;
  $("historyOk").textContent=state.runs.filter(r=>r.status==="succeeded"&&r.result?.alert===false).length;
  $("historyFailed").textContent=state.runs.filter(r=>r.status==="failed").length;
  $("history").replaceChildren();
  for(const run of state.runs){
    const tr=document.createElement("tr");
    for(const val of [run.created_at,describeRun(run).title,Number(run.duration_ms).toFixed(3)+" ms",run.tokens,run.trace_id]){
      const td=document.createElement("td");td.textContent=String(val);tr.append(td);
    }
    const link=document.createElement("button");link.type="button";link.textContent="Detalhes";link.disabled=disabled;link.onclick=()=>{showRun(run);$("arsenal").scrollIntoView();};
    const td=document.createElement("td");td.append(link);tr.append(td);$("history").append(tr);
  }
  $("empty").hidden=state.runs.length>0;
  $("empty").textContent=w?"Nenhuma execução registrada.":"Conecte uma oficina para consultar o histórico.";
}
async function refresh(){
  const [workspace,versions,runs]=await Promise.all([api(path()),api(path()+"/versions"),api(path()+"/executions")]);
  state.workspace=workspace;state.versions=versions;state.runs=runs;
  state.connectors=workspace.kind==="external"?await api(path()+"/connectors"):[];
  if(!current())state.selected=versions[0]?.id||"";
}
function clearCredentials(){$("credentials").hidden=true;$("newKey").value="";$("newId").value="";$("newKey").type="password";}
function reset(){state.workspace=null;state.token=null;state.versions=[];state.runs=[];state.connectors=[];state.selected="";$("connectorKey").value="";$("connectorUrl").value="";showRun(null);clearCredentials();}
async function action(fn){
  if(state.busy)return;
  state.busy=true;document.body.classList.add("busy");render();
  try{await fn();}catch(e){message(e.message,true);}finally{state.busy=false;document.body.classList.remove("busy");render();}
}
$("create").addEventListener("submit",e=>{e.preventDefault();action(async()=>{
  const admin=$("admin").value;$("admin").value="";
  const w=await api(base,"POST",{name:$("name").value.trim(),kind:$("workspaceKind").value},admin);
  reset();state.workspace={id:w.id,name:w.name,discovery:"none",kind:w.kind};state.token=w.token;
  $("newId").value=w.id;$("newKey").value=w.token;$("credentials").hidden=false;
  $("wid").value=w.id;await refresh();message("Oficina criada. Guarde o ID e o token antes de sair.");
});});
$("connect").addEventListener("submit",e=>{e.preventDefault();action(async()=>{
  const id=$("wid").value.trim(), token=$("key").value;$("key").value="";
  const w=await api(base+"/"+encodeURIComponent(id),"GET",undefined,token);
  reset();state.workspace=w;state.token=token;await refresh();message("Oficina conectada.");
});});
$("connectorForm").onsubmit=e=>{e.preventDefault();action(async()=>{
  const url=$("connectorUrl").value.trim(),key=$("connectorKey").value;$("connectorKey").value="";
  await api(path()+"/connectors","POST",{url,bearer_token:key||null});
  $("connectorUrl").value="";await refresh();message("Documento OpenAPI recebido. Revise as capacidades antes de autorizar.");
});};
$("showKey").onclick=()=>{$("newKey").type=$("newKey").type==="password"?"text":"password";};
$("disconnect").onclick=()=>{reset();$("key").value="";$("admin").value="";message("Oficina desconectada.");render();};
$("version").onchange=()=>{state.selected=$("version").value;showRun(null);render();};
$("item").onchange=renderScenario;
renderScenario();
const step=(id,suffix,success,version=false)=>{$(id).onclick=()=>action(async()=>{
  const r=await api((version?versionPath():path())+suffix,"POST");
  if(r.version_id)state.selected=r.version_id;
  await refresh();message(success+" · "+(statusNames[r.status]||r.status));
});};
step("discover","/discoveries","Catálogo descoberto");
step("discoveryApprove","/discoveries/approve","Descoberta aprovada");
step("propose","/agent-proposals","Molde criado");
step("validate","/validate","Validação concluída",true);
step("approve","/approve","Versão aprovada",true);
step("publish","/publish","Versão publicada",true);
$("execute").onsubmit=e=>{e.preventDefault();action(async()=>{
  const scenario=$("item").value;
  const r=await api(versionPath()+"/executions","POST",{item_id:scenario});
  showRun(r,scenario);await refresh();message(r.status==="succeeded"?"Execução concluída.":"Execução falhou: "+r.error,r.status!=="succeeded");
});};
api("/health","GET",undefined,null).then(h=>{$("health").textContent=h.status==="ok"?"Online":h.status;$("ollama").textContent=h.ollama==="not_integrated"?"Ollama não integrado":h.ollama;if(!h.admin_configured)message("Configure FORJA_ADMIN_TOKEN antes de criar oficinas.",true);}).catch(()=>{$("health").textContent="Indisponível";message("Não foi possível acessar o motor.",true);});
render();
