import React,{useEffect,useRef,useState} from "react"
import {api} from "./api"
import {Surface, type Layout,type Data} from "./Surface"
import {Journey} from "./Journey"
import "./studio.css"

const roles={discovery:"Descoberta",prototype:"Frontend e UX",engineering:"Engenharia"}
type Stage=keyof typeof roles
type Command="reset"|"delete"|"say"|"prototype"|"finish"|"reopen"|"refactor"|"undo"
type Message={seq:number,stage:Stage,question:string,answer:string,reply:string|null,kind:string}
type App={id:string,version:number,blueprint:number,active:boolean,created:string,
  work:{tasks:{role:string,result:string}[],checks:string[]}}
type State={stage:Stage,token:string,revision:number,goal:string,question:string,
  messages:Message[],design:{version:number,layout:Layout}|null,apps:App[],
  findings:{category:string,text:string,refs:number[]}[]}
type Props={id:string,name:string,owner:boolean,leave:(deleted?:boolean)=>void}
const examples={
  discovery:["Quero um painel de pedidos, clientes e produtos.","Preciso de uma agenda e uma lista de tarefas."],
  prototype:["Use tema escuro e botões verdes.","Adicione a tela de fornecedores.","Crie um painel."],
  engineering:["Como posso evoluir o sistema?"]
}
const labels={reset:"Zerar contexto",delete:"Excluir projeto",finish:"Concluir frontend"}
type Decision=keyof typeof labels

export function Studio({id,name,owner,leave}:Props){
  const url="projects/"+id+"/studio"
  const [state,setState]=useState<State>()
  const [text,setText]=useState("")
  const [error,setError]=useState("")
  const [busy,setBusy]=useState("")
  const [decision,setDecision]=useState<Decision>()
  const [confirm,setConfirm]=useState("")
  const [focus,setFocus]=useState("")
  const [question,setQuestion]=useState("")
  const [reviewing,setReviewing]=useState(false)
  const [running,setRunning]=useState<{app:App,layout:Layout,records:Data}>()
  const dialog=useRef<HTMLDialogElement>(null)
  const feed=useRef<HTMLDivElement>(null)
  const composer=useRef<HTMLTextAreaElement>(null)
  const [notice,setNotice]=useState("")
  const stage=state?.stage??"discovery"
  const current=state?.apps.find(app=>app.active)
  const design=state?.design
  const pages=design?.layout.pages??[]
  const canBuild=!!(state?.goal||state?.messages.some(m=>m.kind==="requirement"||m.kind==="fact"))
  async function run(label:string,job:()=>Promise<void>){
    if(busy)return
    setBusy(label);setError("");setNotice("")
    try{await job()}
    catch(e){setError(e instanceof Error&&e.cause?e.message:"A operação não foi confirmada. Atualize antes de tentar novamente.")}
    finally{setBusy("")}
  }
  function load(){
    void run("load",async()=>{setState(await api(url));setQuestion("")})
  }
  useEffect(()=>{load()},[id])
  useEffect(()=>{
    if(feed.current) feed.current.scrollTop=feed.current.scrollHeight
  },[state?.token,question])
  function ask(action:Decision){
    setDecision(action);setConfirm("");setError("")
    dialog.current?.showModal()
  }
  function send(action:Command){
    if(!state)return
    void run(action,async()=>{
      const data=await api(url,"POST",{token:state.token,action,text:action==="say"?text.trim():"",
        design:design?.version,focus,confirm:action==="finish"?"approve":confirm})
      dialog.current?.close();setDecision(undefined)
      if(data.deleted){leave(true);return}
      if(action==="say"||action==="reset")setText("")
      if(action==="reset"){setFocus("");setNotice("Contexto zerado. Comece uma nova conversa.")}
      if(action==="reopen")setNotice("A versão anterior continua em uso até a próxima aprovação.")
      setState(data);setQuestion("")
    })
  }
  function remove(row:Message,keep:boolean){
    if(!state||!window.confirm((keep?"Retirar a função e manter o texto como anotação?":"Excluir esta mensagem e a resposta da FORJA?")+" Planos já salvos não mudam."))return
    void run("remove",async()=>{
      await api("projects/"+id+"/discovery/"+row.seq+"?revision="+state.revision+"&keep_answer="+keep,"DELETE")
      setState(await api(url));setQuestion("")
    })
  }
  function open(app:App){
    void run("open",async()=>setRunning({...await api("apps/"+app.id),app}))
  }
  function download(app:App){
    void run("download",async()=>{
      const response=await fetch("/api/v1/apps/"+app.id+"/source",{signal:AbortSignal.timeout(30000)})
      if(!response.ok)throw new Error("Não foi possível baixar o projeto. Atualize a página e tente novamente.",{cause:response.status})
      const link=document.createElement("a")
      link.href=URL.createObjectURL(await response.blob())
      link.download="aplicativo-"+app.id+"-v"+app.version+".zip"
      link.click()
      setTimeout(()=>URL.revokeObjectURL(link.href),30000)
      setNotice("Download solicitado. Extraia o ZIP e abra o README.md para executar em outro computador.")
    })
  }
  function suggest(){
    void run("suggest",async()=>{
      const result=await api("projects/"+id+"/discovery/suggest","POST")
      setQuestion(result.model+" · "+result.question)
    })
  }
  if(running)return <section className="studio">
    <div className="studio-head"><button onClick={()=>{setRunning(undefined);load()}}>{reviewing?"← Voltar à construção":"← Voltar ao projeto"}</button>
      <h1>{name} · v{running.app.version}</h1></div>
    <Surface name={name} owner={owner} layout={running.layout} initial={running.records} appId={running.app.id}/>
  </section>
  if(reviewing)return <>
    {error&&<p role="alert">{error}</p>}
    {busy&&<p role="status">Abrindo aplicativo…</p>}
    <Journey id={id} name={name} owner={owner} back={()=>{setReviewing(false);load()}}
      launch={!busy?()=>void run("open",async()=>{
        const updated:State=await api(url)
        setState(updated)
        const app=updated.apps.find(a=>a.active)
        if(!app){setError("O aplicativo ainda não está disponível.");return}
        setRunning({...await api("apps/"+app.id),app})
      }):undefined}/>
  </>
  const locked=!!busy
  const errorBox=error&&<p role="alert">{error}</p>
  return <section className="studio">
    <div className="studio-head">
      <button disabled={locked} onClick={()=>leave()}>← Projetos</button>
      <h1>{name}</h1>
      <div className="studio-tools">
        <button disabled={locked||!state} onClick={()=>setReviewing(true)}>Acompanhar construção</button>
        <button disabled={locked} onClick={load}>Atualizar</button>
        {state&&owner&&<details>
          <summary>Gerenciar projeto</summary>
          <div><button disabled={locked} onClick={()=>ask("reset")}>Zerar contexto</button>
          <button disabled={locked} onClick={()=>ask("delete")}>Excluir projeto</button></div>
        </details>}
      </div>
    </div>
    {!decision&&errorBox}
    <div role="status">{notice||({load:"Abrindo projeto…",prototype:"Desenhando as telas…",say:"Analisando mensagem…",
      finish:"Conferindo a estrutura e preparando o aplicativo…",suggest:"Consultando o Ollama local…",open:"Abrindo aplicativo…",download:"Preparando arquivos…"} as Record<string,string>)[busy]}</div>
    {state&&<>
      <div className="journey">{Object.entries(roles).map(([id,title])=>
        <span key={id} aria-current={stage===id?"step":undefined}>{title}</span>)}</div>
      <div className="studio-grid">
        <section className="studio-chat">
          <h2>Conversa</h2>
          <div className="feed" ref={feed} role="log" tabIndex={0} aria-label="Mensagens do projeto">
            <div className="bot"><b>Descoberta</b>
              <p>{state.goal?"Vamos trabalhar no seu objetivo — "+state.goal:"Conte o que você precisa resolver. Quem vai usar o sistema e o que precisa conseguir fazer?"}</p>
            </div>
            {state.messages.map(m=><React.Fragment key={m.seq}>
              {m.question!=="Mensagem livre"&&<div className="bot"><b>{roles[m.stage]}</b><p>{m.question}</p></div>}
              <div className="mine"><b>Você</b><p>{m.answer}</p>
                {owner&&stage==="discovery"&&<details><summary>Opções da mensagem {m.seq}</summary>
                  {m.kind==="requirement"&&<button disabled={locked} onClick={()=>remove(m,true)}>Remover requisito</button>}
                  <button disabled={locked} onClick={()=>remove(m,false)}>Excluir resposta</button>
                </details>}
              </div>
              {m.reply&&<div className="bot"><b>{roles[m.stage]}</b><p>{m.reply}</p></div>}
            </React.Fragment>)}
            {question&&<div className="bot"><b>Pergunta sugerida</b><p>{question}</p></div>}
          </div>
          {owner&&<form className="write" onSubmit={e=>{e.preventDefault();if(text.trim()&&!locked)send("say")}}>
            <label htmlFor="studio-text">{stage==="prototype"?"O que quer mudar na tela?":stage==="engineering"?"Fale sobre a próxima mudança":"Descreva sua ideia"}</label>
            <textarea id="studio-text" ref={composer} rows={3} maxLength={1800} value={text} disabled={locked}
              placeholder={examples[stage][0]} onChange={e=>setText(e.target.value)}
              onKeyDown={e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();e.currentTarget.form?.requestSubmit()}}}/>
            <div className="actions">
              <details><summary>Exemplos</summary>
                {examples[stage].map(s=><button type="button" key={s} disabled={locked||!!text} onClick={()=>{setText(s);composer.current?.focus()}}>{s}</button>)}
              </details>
              <button type="submit" className="primary" disabled={locked||!text.trim()}>Enviar</button>
            </div>
            {stage==="discovery"&&<button className="quiet" type="button" disabled={locked} onClick={suggest}>Pedir uma pergunta à IA local</button>}
          </form>}
        </section>
        <section className="studio-canvas">
          {stage==="discovery"&&<>
            <h2>Da ideia à primeira tela</h2>
            <p>Converse até sentir que a FORJA entendeu seu objetivo. Você decide quando experimentar. Pode pedir várias telas em uma mensagem.</p>
            {owner&&<button className="primary" disabled={locked||!canBuild||!!text.trim()} onClick={()=>send("prototype")}>Criar protótipo</button>}
            {text.trim()&&<p>Envie a mensagem para incluí-la no protótipo.</p>}
            <h3>O que acontece depois?</h3>
            <p>Você recebe telas navegáveis com exemplos fictícios. Use o mesmo chat para mudar cores, campos e telas. Só depois da sua aprovação os cadastros passam a salvar dados.</p>
            <h3>Funções identificadas</h3>
            {!state.messages.some(m=>m.kind==="requirement")&&<p>Os pedidos aparecem aqui conforme a conversa avança.</p>}
            <ul>{state.messages.filter(m=>m.kind==="requirement").map(m=><li key={m.seq}>{m.answer}</li>)}</ul>
            {state.findings.length>0&&<details><summary>Pontos para conferir</summary>
              {state.findings.map((f,i)=><p key={i}>Mensagem {f.refs.join(" e ")} · {f.text}</p>)}
            </details>}
          </>}
          {stage==="prototype"&&design&&<>
            <div className="actions"><h2>Protótipo · v{design.version}</h2>
              {owner&&<button disabled={locked||!!text.trim()} className="primary" onClick={()=>ask("finish")}>Concluir frontend</button>}
            </div>
            <p>Experimente a busca e os cadastros. Os exemplos se perdem ao alterar a prévia. Pedidos de ajuste vão no chat.</p>
            {owner&&<div className="actions">
              {design.version>1&&<button disabled={locked} onClick={()=>send("undo")}>Desfazer ajuste</button>}
              <button disabled={locked} onClick={()=>send("refactor")}>Revisar estrutura</button>
            </div>}
            <Surface key={design.version} name={name} owner={owner} layout={design.layout} focus={focus} onFocus={setFocus}/>
          </>}
          {stage==="engineering"&&current&&<>
            <h2>Aplicativo local pronto</h2>
            <p>Frontend v{current.version} · Plano v{current.blueprint}. Esta versão usa a conta da FORJA e salva dados no PostgreSQL local.</p>
            <div className="actions">
              <button className="primary" disabled={locked} onClick={()=>open(current)}>Abrir aplicativo</button>
              {owner&&<button disabled={locked||!!text.trim()} onClick={()=>send("reopen")}>Editar frontend</button>}
            </div>
            {owner&&<details className="saved-apps">
              <summary>Usar fora da FORJA</summary>
              <p>Leve a versão {current.version} para outro computador com Docker. O ZIP inclui código, banco vazio e instruções. Contas, conversas e registros ficam aqui. As duas cópias funcionam separadamente.</p>
              <button disabled={locked} onClick={()=>download(current)}>Baixar código e instruções</button>
            </details>}
            <h3>Trabalho da engenharia</h3>
            {current.work.tasks.map(t=><div className="job" key={t.role}><b>{t.role}</b><p>{t.result}</p></div>)}
            <details><summary>O que testar agora</summary>
              <ul>{current.work.checks.map(c=><li key={c}>{c}</li>)}</ul>
            </details>
          </>}
          {state.apps.some(a=>!a.active||stage!=="engineering")&&<details className="saved-apps">
            <summary>Aplicativos salvos</summary>
            <p>O contexto atual não usa os dados dos aplicativos anteriores.</p>
            {state.apps.filter(a=>!a.active||stage!=="engineering").map(app=>
              <button key={app.id} disabled={locked} onClick={()=>open(app)}>Abrir v{app.version} · {new Date(app.created).toLocaleString("pt-BR")}</button>)}
          </details>}
        </section>
      </div>
    </>}
    <dialog ref={dialog} aria-labelledby="confirm-title" onCancel={e=>{if(locked)e.preventDefault()}}
      onClose={()=>{setDecision(undefined);setConfirm("")}}>
      {decision&&<form onSubmit={e=>{e.preventDefault();send(decision)}}>
        <h2 id="confirm-title">{labels[decision]}</h2>
        {decision==="finish"?<>
          <p>Aprovar a versão {design?.version} de {name} e criar o aplicativo local com estas telas?</p>
          <ul>{pages.map(p=><li key={p.id}><b>{p.title}</b> · {p.fields.map(f=>f.label).join(", ")}</li>)}</ul>
          <p>O aplicativo terá busca e cadastros. A aprovação cobre apenas as funções exibidas. Não inclui integrações, previsão, regras específicas nem publicação na internet.</p>
          <p>Os exemplos não serão copiados. Registros existentes no mesmo contexto serão mantidos nos campos correspondentes.</p>
        </>:<>
          <p>{decision==="reset"?"Apaga o objetivo, todas as mensagens, as preferências de interface, os planos, os protótipos e as avaliações das etapas. Mantém o nome, os aplicativos salvos e seus dados.":
            "Apaga o projeto, todo o contexto, todos os aplicativos locais e os registros cadastrados neles."}</p>
          <p>Esta ação não pode ser desfeita.</p>
          <label>Digite <b>{name}</b> para confirmar<input autoComplete="off" value={confirm} onChange={e=>setConfirm(e.target.value)}/></label>
        </>}
        {errorBox}
        <div className="actions"><button type="button" disabled={locked} onClick={()=>dialog.current?.close()}>Cancelar</button>
          <button className={decision==="finish"?"primary":"danger"} disabled={locked||(decision!=="finish"&&confirm!==name)}>
            {decision==="finish"?"Aprovar e construir":labels[decision]}</button></div>
      </form>}
    </dialog>
  </section>
}
