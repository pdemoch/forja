"use strict";
const $ = id => document.getElementById(id);
const state = {workspace:null, token:null, versions:[], runs:[], selected:"", busy:false};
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
  $("spec").textContent=v?JSON.stringify({status:v.status,spec:v.spec,validation:v.validation},null,2):"O contrato do agente aparecerá aqui.";
  $("history").replaceChildren();
  for(const run of state.runs){
    const tr=document.createElement("tr");
    for(const val of [run.created_at,statusNames[run.status]||run.status,Number(run.duration_ms).toFixed(3)+" ms",run.tokens,run.trace_id]){
      const td=document.createElement("td");td.textContent=String(val);tr.append(td);
    }
    const link=document.createElement("button");link.type="button";link.textContent="Detalhes";link.disabled=disabled;link.onclick=()=>{$("result").textContent=JSON.stringify(run,null,2);$("arsenal").scrollIntoView();};
    const td=document.createElement("td");td.append(link);tr.append(td);$("history").append(tr);
  }
  $("empty").hidden=state.runs.length>0;
  $("empty").textContent=w?"Nenhuma execução registrada.":"Conecte uma oficina para consultar o histórico.";
}
async function refresh(){
  const [workspace,versions,runs]=await Promise.all([api(path()),api(path()+"/versions"),api(path()+"/executions")]);
  state.workspace=workspace;state.versions=versions;state.runs=runs;
  if(!current())state.selected=versions[0]?.id||"";
}
function clearCredentials(){$("credentials").hidden=true;$("newKey").value="";$("newId").value="";$("newKey").type="password";}
function reset(){state.workspace=null;state.token=null;state.versions=[];state.runs=[];state.selected="";$("result").textContent="Nenhuma execução selecionada.";clearCredentials();}
async function action(fn){
  if(state.busy)return;
  state.busy=true;document.body.classList.add("busy");render();
  try{await fn();}catch(e){message(e.message,true);}finally{state.busy=false;document.body.classList.remove("busy");render();}
}
$("create").addEventListener("submit",e=>{e.preventDefault();action(async()=>{
  const admin=$("admin").value;$("admin").value="";
  const w=await api(base,"POST",{name:$("name").value.trim()},admin);
  reset();state.workspace={id:w.id,name:w.name,discovery:"none"};state.token=w.token;
  $("newId").value=w.id;$("newKey").value=w.token;$("credentials").hidden=false;
  $("wid").value=w.id;await refresh();message("Oficina criada. Guarde o ID e o token antes de sair.");
});});
$("connect").addEventListener("submit",e=>{e.preventDefault();action(async()=>{
  const id=$("wid").value.trim(), token=$("key").value;$("key").value="";
  const w=await api(base+"/"+encodeURIComponent(id),"GET",undefined,token);
  reset();state.workspace=w;state.token=token;await refresh();message("Oficina conectada.");
});});
$("showKey").onclick=()=>{$("newKey").type=$("newKey").type==="password"?"text":"password";};
$("disconnect").onclick=()=>{reset();$("key").value="";$("admin").value="";message("Oficina desconectada.");render();};
$("version").onchange=()=>{state.selected=$("version").value;render();};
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
  const r=await api(versionPath()+"/executions","POST",{item_id:$("item").value});
  $("result").textContent=JSON.stringify(r,null,2);await refresh();message(r.status==="succeeded"?"Execução concluída.":"Execução falhou: "+r.error,r.status!=="succeeded");
});};
api("/health","GET",undefined,null).then(h=>{$("health").textContent=h.status==="ok"?"Online":h.status;$("ollama").textContent=h.ollama==="not_integrated"?"Ollama não integrado":h.ollama;if(!h.admin_configured)message("Configure FORJA_ADMIN_TOKEN antes de criar oficinas.",true);}).catch(()=>{$("health").textContent="Indisponível";message("Não foi possível acessar o motor.",true);});
render();
