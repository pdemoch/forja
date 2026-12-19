import React,{useEffect,useState} from "react"
import {api} from "./api"
import {Surface,type Layout} from "./Surface"
import "./journey.css"

const ratings={easy:"Fácil",unclear:"Confuso",blocked:"Não consegui"}
type Note={rating:keyof typeof ratings,note:string,created:string}
type Step={id:number,action:string,answer:string|null,reply:string|null,version:number|null,
  blueprint:number|null,created:string,feedback:Note[],work:{tasks:{role:string,result:string}[]}|null}
type Log={steps:Step[],layouts:Record<number,Layout>}
const when=(date:string)=>new Date(date).toLocaleString("pt-BR",{dateStyle:"short",timeStyle:"medium"})

function title(step:Step,previous?:Step){
  switch(step.action){
    case "prototype":return "Primeiro protótipo"
    case "undo":return "Ajuste desfeito"
    case "reopen":return "Nova edição"
    case "finish":return "Aprovação e construção"
    case "refactor":return "Revisão da estrutura"
    default:
      if(!step.version)return previous?"Contexto de uso":"Descoberta"
      if(step.work)return "Conversa de engenharia"
      return step.version===previous?.version?"Pedido de ajuste":"Ajuste das telas"
  }
}

function changes(before:Layout|undefined,after:Layout){
  if(!before)return after.pages.map(p=>"Tela de "+p.title)
  const lines:string[]=[]
  for(const p of after.pages){
    const old=before.pages.find(o=>o.id===p.id)
    if(!old)lines.push("Nova tela de "+p.title)
    else{
      for(const f of p.fields)if(!old.fields.some(v=>v.id===f.id))lines.push(p.title+" ganhou o campo "+f.label)
      for(const f of old.fields)if(!p.fields.some(v=>v.id===f.id))lines.push(p.title+" deixou de exibir "+f.label)
    }
  }
  for(const p of before.pages)if(!after.pages.some(v=>v.id===p.id))lines.push("Tela removida — "+p.title)
  if(before.light!==after.light)lines.push(after.light?"Tema claro":"Tema escuro")
  if(before.accent!==after.accent)lines.push("Cor de destaque — "+after.accent)
  if(before.dashboard!==after.dashboard)lines.push(after.dashboard?"Painel ativado":"Painel removido")
  if(before.compact!==after.compact)lines.push(after.compact?"Visual compacto":"Visual espaçado")
  if(before.motion!==after.motion)lines.push("Intensidade das animações alterada")
  if(before.pages.map(p=>p.id).join()!==after.pages.map(p=>p.id).join()&&!lines.length)lines.push("Ordem das telas alterada")
  return lines
}

export function Journey({id,name,owner,back,launch}:{id:string,name:string,owner:boolean,back:()=>void,launch?:()=>void}){
  const path="projects/"+id+"/journey"
  const [log,setLog]=useState<Log>()
  const [selected,setSelected]=useState(()=>Number(sessionStorage.getItem(path)))
  const [error,setError]=useState("")
  const [busy,setBusy]=useState(false)
  const [note,setNote]=useState("")
  const [rating,setRating]=useState<Note["rating"]>()
  const [done,setDone]=useState(false)
  const steps=log?.steps??[]
  const index=Math.max(0,steps.findIndex(s=>s.id===selected))
  const step=steps[index]
  const layout=step?.version?log?.layouts[step.version]:undefined
  const previous=steps[index-1]
  const diff=layout?changes(previous?.version?log?.layouts[previous.version]:undefined,layout):[]
  const [offline,setOffline]=useState(false)
  useEffect(()=>{
    if(busy||note||rating)return
    let disposed=false,pending=false
    async function refresh(){
      if(document.hidden||pending)return
      pending=true
      try{
        const next:Log=await api(path)
        if(!disposed){setLog(next);setOffline(false)}
      }catch{if(!disposed)setOffline(true)}
      finally{pending=false}
    }
    void refresh()
    const timer=setInterval(refresh,10000)
    document.addEventListener("visibilitychange",refresh)
    return ()=>{disposed=true;clearInterval(timer);document.removeEventListener("visibilitychange",refresh)}
  },[path,busy,note,rating])
  function mayLeave(){
    return !(note||rating)||window.confirm("Sair desta etapa sem salvar sua avaliação?")
  }
  function move(to:number){
    if(busy||index===to)return
    if(!mayLeave())return
    sessionStorage.setItem(path,String(steps[to].id));setSelected(steps[to].id);setRating(undefined);setDone(false);setNote("");setError("")
  }
  async function save(e:React.FormEvent){
    e.preventDefault()
    if(!log||!rating||busy)return
    setBusy(true);setError("")
    try{
      const result:Note=await api(path+"/"+step.id,"POST",{rating,note})
      setLog({...log,steps:steps.map(s=>s===step?{...s,feedback:[...s.feedback,result]}:s)})
      setDone(true);setNote("");setRating(undefined)
    }catch{setError("Não foi possível salvar. Confira sua conexão e tente novamente.")}
    finally{setBusy(false)}
  }
  return <section className="studio review">
    <div className="studio-head">
      <button disabled={busy} onClick={()=>mayLeave()&&back()}>← Voltar ao projeto</button>
      <h1>Construção de {name}</h1>
      {launch&&steps.some(s=>s.action==="finish")&&<button disabled={busy} className="primary" onClick={()=>mayLeave()&&launch()}>Abrir aplicativo atual</button>}
    </div>
    {offline&&<p role="alert">O histórico não pôde ser atualizado. Tentaremos novamente em instantes.</p>}
    {log&&<p>Escolha uma etapa para ver o pedido e o que mudou. {busy||rating||note?"Atualização pausada durante a avaliação.":"O histórico se atualiza a cada 10 segundos."}</p>}
    {!log&&!offline&&<p role="status">Lendo as versões…</p>}
    {log&&!step&&<p>Envie a primeira mensagem no Studio para iniciar o histórico.</p>}
    {error&&<p role="alert">{error}</p>}
    {step&&<>
      <div className="review-nav">
        <button disabled={!index||busy} onClick={()=>move(index-1)}>← Anterior</button>
        <span aria-live="polite">Etapa {index+1} de {steps.length}</span>
        <button disabled={index===steps.length-1||busy} onClick={()=>move(index+1)}>Próxima →</button>
      </div>
      <div className="review-body">
        <nav aria-label="Etapas registradas">{steps.map((s,i)=>
          <button key={s.id} disabled={busy} aria-current={i===index?"step":undefined} onClick={()=>move(i)}>
            <span>{i+1}</span><div>{s.action==="say"&&s.version&&s.version!==steps[i-1]?.version
              ?changes(steps[i-1]?.version?log?.layouts[steps[i-1].version!]:undefined,log!.layouts[s.version])[0]||title(s,steps[i-1])
              :title(s,steps[i-1])}
              <small>{s.version?"Frontend v"+s.version+" · ":""}{when(s.created)}{s.feedback.length?" · Avaliada":""}</small>
            </div>
          </button>)}
        </nav>
        <section key={step.id} className="review-step">
          <h2>{title(step,previous)}</h2>
          {step.answer&&<p className="request-text">{step.answer}</p>}
          {step.reply&&<p>{step.reply}</p>}
          {diff.length>0&&<ul>{diff.map(line=><li key={line}>{line}</li>)}</ul>}
          {step.action==="finish"&&<p>A versão {step.version} do frontend foi aprovada e vinculada ao plano {step.blueprint}. O aplicativo atual usa dados persistentes.</p>}
          {step.action==="finish"&&layout?.pages.some(p=>p.id==="pedidos"&&p.fields.some(f=>f.id==="corte"))&&
            <p><b>Experimente</b> abrir o aplicativo atual e localizar um pedido com corte. Confira a quantidade e volte à construção para registrar sua experiência.</p>}
          {step.work&&<details><summary>Ver entregas de engenharia</summary>
            {step.work.tasks.map(t=><p key={t.role}><b>{t.role}</b> · {t.result}</p>)}</details>}
          {layout&&<>
            <p>Esta réplica usa exemplos. Alterações aqui não afetam os registros salvos.</p>
            <Surface layout={layout} name={name} owner={false}/>
          </>}
          {owner&&<form className="survey" onSubmit={save}>
            <fieldset disabled={busy} className="motions">
              <legend>Como foi usar esta etapa?</legend>
              {Object.entries(ratings).map(([value,text])=><label key={value}>
                <input type="radio" name="rating" checked={rating===value} onChange={()=>{setRating(value as Note["rating"]);setDone(false)}}/>{text}
              </label>)}
            </fieldset>
            <label>Observações (opcional)<textarea maxLength={1200} rows={2} disabled={busy}
              placeholder="O que você esperava que acontecesse?" value={note} onChange={e=>setNote(e.target.value)}/></label>
            <button disabled={!rating||busy} className="primary">{busy?"Salvando…":"Salvar avaliação"}</button>
            <p role="status">{done?"Avaliação salva.":""}</p>
          </form>}
          {step.feedback.map((f,i)=><p key={i}><b>{ratings[f.rating]}</b> · {when(f.created)}<br/>{f.note}</p>)}
        </section>
      </div>
    </>}
  </section>
}
