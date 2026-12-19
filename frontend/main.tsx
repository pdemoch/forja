import {api} from "./api"
import {Studio} from "./Studio"
import React, {useEffect, useState} from "react"
import {Prototype} from "./Prototype"
import {createRoot} from "react-dom/client"
import "@fontsource-variable/unbounded/index.css"
import "@fontsource-variable/manrope/index.css"
import "./interaction.css"
import "./style.css"

type Project = {id:string, name:string, goal:string, stage:string, experience?:Experience}
type Space = {user:{organization:string,role:string}, projects:Project[]}
type Health = {services:Record<string,boolean>}

function Services(){
  const [health,setHealth]=useState<Health|null>(null)
  const [busy,setBusy]=useState(true)
  async function refresh(){
    setBusy(true)
    try {setHealth(await api("health"))} catch {setHealth(null)}
    finally {setBusy(false)}
  }
  useEffect(()=>{void refresh()},[])
  return <footer>
    <details><summary>{busy?"Verificando serviços…":health && Object.values(health.services).every(Boolean)?"Serviços disponíveis":"Verificar serviços"}</summary>
      <div aria-live="polite">{health ? ["API",...Object.keys(health.services)].map(k=>
        <p key={k}>{k} · {k==="API" || health.services[k]?"Disponível":"Indisponível"}</p>):"Sem conexão com a API"}</div>
      <button disabled={busy} onClick={refresh}>Verificar novamente</button>
    </details>
    <a href="/docs">Documentação da API ↗</a>
  </footer>
}

function Metal(){
  return <svg className="metal" aria-hidden="true" viewBox="0 0 440 400">
    <defs>
      <linearGradient id="face" x2="1" y2="1">
        <stop stopColor="#fff1ba"/><stop offset=".35" stopColor="#ed955d"/>
        <stop offset=".8" stopColor="#ae4927"/><stop offset="1" stopColor="#592410"/>
      </linearGradient>
      <linearGradient id="edge">
        <stop stopColor="#76351e"/><stop offset=".49" stopColor="#ffc299"/>
        <stop offset=".5" stopColor="#a04420"/><stop offset="1" stopColor="#431d12"/>
      </linearGradient>
    </defs>
    {[4,3,2,1,0].map(i=><g key={i} transform={`translate(0 ${i*38})`}>
      <g className="plate" style={{animationDelay:i*30+"ms"}}>
        <path fill="url(#edge)" d="M34 110v18l186 94 186-94v-18L220 204Z"/>
        <path fill="url(#face)" stroke="#ffc198" d="M34 110 220 16 406 110 220 204Z"/>
        <path fill="none" stroke="#592712" strokeWidth="14" d="M168 145l105-54-58-29-74 38 58 29m-17-9 50-25"/>
      </g>
    </g>)}
  </svg>
}

const questions = [
  ["audience","Quem vai usar o sistema?","Ex. Analistas de demanda e gerentes comerciais"],
  ["task","Qual é a tarefa mais importante?","Ex. Identificar pedidos com cortes e decidir prioridades"],
  ["devices","Onde e em quais dispositivos?","Ex. Computador no escritório e celular em visitas"],
  ["visual","Como deve ser a identidade visual?","Inclua cores, fontes, estilo ou referências"],
  ["interaction","Como a interface deve reagir?","Ex. Destacar filtros ativos e confirmar que os dados foram salvos"],
  ["accessibility","Quais necessidades de acessibilidade considerar?","Ex. Teclado, alto contraste, textos ampliados"]
] as const
const motions = {subtle:"Discreto", balanced:"Equilibrado", expressive:"Expressivo"}
type Experience = Record<typeof questions[number][0],string> & {
  revision:number, motion:keyof typeof motions
}

function Profile({project,owner}:{project:Project,owner:boolean}){
  const [saved,setSaved]=useState(project.experience)
  const [edit,setEdit]=useState(false)
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState("")
  const [done,setDone]=useState(false)
  const trigger=React.useRef<HTMLButtonElement>(null)
  function close(){
    setEdit(false)
    setError("")
    requestAnimationFrame(()=>trigger.current?.focus({preventScroll:true}))
  }
  async function submit(e:React.FormEvent<HTMLFormElement>){
    e.preventDefault()
    const data=Object.fromEntries(new FormData(e.currentTarget))
    setBusy(true);setError("")
    try{
      const profile=await api("projects/"+project.id+"/experience","PUT",
        {...data,revision:saved?.revision??0})
      setSaved(profile);setDone(true);close()
    }catch(e){
      setError(e instanceof Error && e.cause ? e.message : "Falha ao salvar. Confira a conexão e tente novamente.")
    }finally{setBusy(false)}
  }
  return <section className="profile">
    <h4>Experiência do usuário{saved && <small> · Versão {saved.revision}</small>}</h4>
    {!edit && (saved ? <dl>
      {questions.map(([key,label])=><div key={key}><dt>{label}</dt><dd>{saved[key]}</dd></div>)}
      <div><dt>Movimento</dt><dd>{motions[saved.motion]}</dd></div>
    </dl> : <p>Antes do protótipo, defina como as pessoas vão usar este sistema.</p>)}
    {owner && !edit && <button ref={trigger} className="primary" onClick={()=>{setEdit(true);setDone(false)}}>
      {saved?"Editar perfil":"Definir experiência"}</button>}
    <small role="status">{done?" Perfil salvo.":""}</small>
    {edit && <form onSubmit={submit}>
      <fieldset disabled={busy}>
        <legend>Contexto e preferências</legend>
        <div className="questions">{questions.map(([key,label,hint],i)=>
          <label key={key}>{label}<textarea name={key} autoFocus={i===0} required maxLength={400}
            defaultValue={saved?.[key]} placeholder={hint} rows={3}/></label>)}</div>
        <fieldset className="motions"><legend>Intensidade do movimento</legend>
          {Object.entries(motions).map(([key,title])=><label key={key}>
            <input type="radio" name="motion" value={key} required defaultChecked={saved?.motion===key}/>{title}
          </label>)}
        </fieldset>
        <p>A preferência de movimento reduzido do dispositivo sempre terá prioridade.</p>
        {error && <p role="alert">{error}</p>}
        <button className="primary">{busy?"Salvando perfil…":"Salvar perfil"}</button>
        <button type="button" onClick={close}>Cancelar</button>
      </fieldset>
    </form>}
  </section>
}

const kinds={fact:"Fato informado",requirement:"Requisito proposto",hypothesis:"Hipótese",gap:"Lacuna",note:"Anotação"}
type Kind=keyof typeof kinds
const labels={entities:"Entidades possíveis",gap:"Lacuna possível",rule:"Regra possível",requirement:"Requisito possível",conflict:"Possível contradição"}
type Conversation={revision:number,external:string|null,findings:{category:keyof typeof labels,text:string,refs:number[]}[],question:string,ux_revision:number|null,entries:{
  seq:number,question:string,answer:string,kind:Kind
}[]}

type Version={version:number,approved_at:string|null,document:{
  goal:string,entries:Conversation["entries"],criteria:Record<string,string>,ux:Experience|null
}}

function Blueprint({id,state,owner}:{id:string,state:Conversation,owner:boolean}){
  const url="projects/"+id+"/blueprints"
  const [list,setList]=useState<Version[]>()
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState("")
  const [review,setReview]=useState(false)
  const latest=list?.[0]
  const requirements=state.entries.filter(e=>e.kind==="requirement")
  async function run(action:"load"|"create"|"approve",criteria?:object){
    setBusy(true);setError("")
    try{
      if(action==="load") setList(await api(url))
      if(action==="create"){
        const version=await api(url,"POST",{criteria,previous:latest?.version??0,
          revision:state.revision,ux_revision:state.ux_revision})
        setList([version,...(list??[])])
      }
      if(action==="approve" && latest){
        const approved=await api(url+"/"+latest.version+"/approve","POST")
        setList([approved,...(list??[]).slice(1)])
      }
      setReview(false)
    }catch(e){
      setError(e instanceof Error && e.cause?e.message:"Falha na conexão. Reabra o Blueprint para conferir a versão.")
    }finally{setBusy(false)}
  }
  return <section className="blueprint">
    <button disabled={busy} aria-expanded={!!list} onClick={()=>list?setList(undefined):run("load")}>
      {busy?"Processando…":list?"Fechar plano":"Revisar plano"}</button>
    {list && <>
      <h4>Plano do projeto</h4>
      <p>Escreva um exemplo do resultado esperado para cada função. Salve uma versão para revisar e aprovar. Dúvidas e hipóteses ficam fora da aprovação.</p>
      {!requirements.length && <p>Registre um requisito proposto na conversa para criar a primeira versão.</p>}
      {list.map((v,i)=><details key={v.version} open={i===0}>
        <summary>Versão {v.version} · {v.approved_at?"Aprovada":"Rascunho"}</summary>
        <p>{v.document.goal}</p>
        {v.document.ux && <dl>{questions.map(([key,title])=><div key={key}>
          <dt>{title}</dt><dd>{v.document.ux?.[key]}</dd></div>)}
          <div><dt>Movimento</dt><dd>{motions[v.document.ux.motion]}</dd></div></dl>}
        {v.document.entries.map(entry=><div key={entry.seq} className="turn">
          <small>{kinds[entry.kind]} · Resposta {entry.seq}</small>
          <p>{entry.answer}</p>
          {entry.kind==="requirement" && <b>Critério de aceite — {v.document.criteria[entry.seq]}</b>}
        </div>)}
        {v.approved_at && <Prototype source={v}/>}
        {i===0 && owner && !v.approved_at && <>
          <label className="confirm"><input type="checkbox" checked={review}
            onChange={e=>setReview(e.target.checked)}/>Revisei os requisitos e critérios desta versão.</label>
          <button disabled={!review||busy} onClick={()=>run("approve")}>Aprovar versão {v.version}</button>
        </>}
      </details>)}
      {owner && requirements.length>0 && <form key={latest?.version??0} onSubmit={e=>{
        e.preventDefault()
        void run("create",Object.fromEntries(new FormData(e.currentTarget)))
      }}>
        <fieldset disabled={busy}><legend>Como conferir se cada função está pronta?</legend>
          {requirements.map(r=><label key={r.seq}>Requisito {r.seq} · {r.answer}
            <textarea name={String(r.seq)} required maxLength={600} rows={3}
              defaultValue={latest?.document.criteria[r.seq]} placeholder="Ex. Ao pesquisar Aurora, quero ver só os pedidos desse cliente."/>
          </label>)}
          <button className="primary">Criar versão {(latest?.version??0)+1}</button>
        </fieldset>
      </form>}
    </>}
    {error && <p role="alert">{error}</p>}
  </section>
}

function classify(text:string):Kind{
  if(/não sei|não sabemos|falta definir|a definir/i.test(text)) return "gap"
  if(/talvez|acho que|acredito que|provavelmente/i.test(text)) return "hypothesis"
  if(/\b(quero|preciso|precisamos|gostaria|deve|exibir|listar|filtrar|criar|mostrar|cadastrar|consultar|visualizar|monte|crie)\b/i.test(text)) return "requirement"
  return "note"
}

function Discovery({project,owner}:{project:Project,owner:boolean}){
  const url="projects/"+project.id+"/discovery"
  const [state,setState]=useState<Conversation>()
  const [answer,setAnswer]=useState("")
  const [kind,setKind]=useState<Kind|"">("")
  const [busy,setBusy]=useState("")
  const [error,setError]=useState("")
  const [proposal,setProposal]=useState("")
  const [origin,setOrigin]=useState("")
  const [message,setMessage]=useState("")
  const category=kind||classify(answer)
  const requirements=state?.entries.filter(row=>row.kind==="requirement")??[]
  async function remove(seq:number,keep:boolean){
    if(!state) return
    const action=keep?"Remover o requisito e manter a mensagem como anotação?":"Excluir a resposta e qualquer requisito associado desta conversa?"
    if(!window.confirm(action+" As versões já salvas do plano continuarão com o conteúdo original.")) return
    setBusy("remove");setError("");setMessage("")
    try{
      setState(await api(url+"/"+seq+"?revision="+state.revision+"&keep_answer="+keep,"DELETE"))
      setProposal("")
      setMessage(keep?"Requisito removido. A mensagem virou uma anotação.":"Resposta excluída da conversa.")
    }catch(e){
      setError(e instanceof Error && e.cause?e.message:"Não foi possível excluir. Atualize a conversa.")
    }finally{setBusy("")}
  }
  async function request(action:"load"|"save"|"suggest",destination=""){
    if(destination && !window.confirm("Enviar objetivo, tarefa e trechos das três respostas mais recentes para "+destination+" nesta consulta?")) return
    setBusy(action);setError("");setMessage("")
    try{
      if(action==="suggest"){
        const result=await api(url+"/suggest"+(destination?"?destination="+encodeURIComponent(destination):""),"POST")
        setProposal(result.question)
        setOrigin(destination||"IA local")
        setMessage("Sugestão de "+result.model+". Revise antes de responder.")
      }else{
        const data:Conversation=action==="load"?await api(url):await api(url,"POST",{
          revision:state?.revision,ux_revision:state?.ux_revision,
          question:proposal||state?.question,answer,kind:category
        })
        setState(data);setProposal("")
        if(action==="save"){
          setAnswer("");setKind("");setMessage("Mensagem salva.")
        }
      }
    }catch(e){
      setError(e instanceof Error && e.cause ? e.message : "Não foi possível concluir. Atualize a conversa antes de tentar novamente.")
    }finally{setBusy("")}
  }
  return <section className="profile discovery">
    <h4>Converse com a FORJA</h4>
    {!state && <p>Conte o que quer fazer. A FORJA organiza suas ideias e mostra uma prévia das telas disponíveis.</p>}
    <button disabled={!!busy} onClick={()=>request("load")}>
      {busy==="load"?"Carregando…":state?"Atualizar conversa":"Abrir conversa"}
    </button>
    {state && <>
      <details className="thread">
        <summary>Histórico · {state.entries.length} mensagens</summary>
        {!state.entries.length && <p>Suas mensagens aparecerão aqui.</p>}
        {state.entries.map(entry=><div className="turn" key={entry.seq}>
          <small>FORJA</small><p>{entry.question}</p>
          <div className="reply"><small>Você · {kinds[entry.kind]} · {entry.seq}</small>
          <b>{entry.answer}</b>
          {owner && <button disabled={!!busy} onClick={()=>remove(entry.seq,false)}>Excluir resposta</button>}</div>
        </div>)}
      </details>
      {!state.entries.length?null:<p className="last">Você · {state.entries[state.entries.length-1].answer}</p>}
      {owner && <form onSubmit={e=>{e.preventDefault();void request("save")}}>
        <fieldset disabled={!!busy}>
          <legend>{proposal?"Origem da pergunta — "+origin:"Pergunta guiada"}</legend>
          {proposal?<label>Revise a pergunta<textarea value={proposal} rows={3} maxLength={900}
            onChange={e=>setProposal(e.target.value)} required/></label>:<p className="prompt">{state.question}</p>}
          <label>Mensagem<textarea id={"response-"+project.id} name="answer" value={answer} required maxLength={1800} rows={3}
            placeholder="Ex. Quero uma tela para buscar pedidos por cliente."
            onChange={e=>setAnswer(e.target.value)}/></label>
          <p className="hint">Pode ignorar a pergunta e escrever outro pedido quando quiser.</p>
          <button disabled={!!busy||!answer.trim()} className="primary">{busy==="save"?"Enviando…":"Enviar mensagem"}</button>
          <details className="options" key={state.revision}>
            <summary>Registrar como {kinds[category].toLowerCase()} · alterar</summary>
            <p>Um requisito é uma função a construir. Use fato para algo conhecido, hipótese para uma suposição e lacuna para uma dúvida.</p>
            <fieldset className="motions"><legend>Tipo de mensagem</legend>
              {Object.entries(kinds).map(([id,title])=><label key={id}>
                <input type="radio" name="kind" checked={category===id} onChange={()=>setKind(id as Kind)}/>{title}
              </label>)}
            </fieldset>
          </details>
          <details><summary>Pedir outra pergunta à IA</summary>
          {proposal?<button type="button" onClick={()=>{setProposal("");setMessage("")}}>Voltar à pergunta guiada</button>:
          <button type="button" disabled={!!answer} onClick={()=>request("suggest")}>
            {busy==="suggest"?"Consultando o modelo…":"Sugerir pergunta com IA local"}</button>}
          {state.external && !proposal && <button disabled={!!answer} type="button"
            onClick={()=>request("suggest",state.external!)}>Consultar {state.external}</button>}
          <p className="hint">O modelo escolhido recebe o objetivo, a tarefa do perfil e trechos das últimas três respostas.</p>
          </details>
        </fieldset>
      </form>}
      <p role="status">{message}</p>
      <div className="scope">
        <h4>O que vamos construir</h4>
        {!requirements.length && <p>Comece com “Quero…” e descreva uma função. Você pode ajustar o tipo da mensagem antes de enviar.</p>}
        {requirements.map(row=><div className="feature" key={row.seq}><p>{row.answer}</p>
          {owner && <button disabled={!!busy} onClick={()=>remove(row.seq,true)}>Remover requisito</button>}
        </div>)}
        {requirements.length>0 && <p>Experimente a prévia com dados fictícios ou revise o plano para guardar uma versão.</p>}
        {requirements.length>0 && <Prototype key={state.revision} draft source={{version:0,approved_at:null,
          document:{entries:requirements,criteria:{},ux:project.experience??null}}}/>}
        <Blueprint key={state.revision+"-"+state.ux_revision} id={project.id} state={state} owner={owner}/>
      </div>
      {state.findings.length>0 && <details className="insights">
        <summary>Análise da conversa · {state.findings.length}</summary>
        <p>As sugestões usam palavras e padrões do texto. Confira as respostas de origem antes de registrar qualquer decisão.</p>
        <ul>{state.findings.map((item,i)=><li key={i}>
          <small>{labels[item.category]} · Origem {item.refs.join(" e ")}</small>{item.text}
          {owner && (item.category==="requirement"||item.category==="rule"||item.category==="gap") &&
            <div><button disabled={!!answer||!!busy||!!proposal} onClick={()=>{
              setAnswer(item.text);setKind(item.category==="gap"?"gap":"requirement")
              setOrigin("análise da conversa")
              setProposal("Como registrar o trecho da resposta "+item.refs.join(" e ")+" após revisão?")
              setMessage("Revise o texto e a classificação antes de registrar.")
              document.getElementById("response-"+project.id)?.focus()
            }}>Revisar trecho {i+1}</button></div>}
        </li>)}</ul>
      </details>}
    </>}

    {error && <p role="alert">{error}</p>}
  </section>
}

function ProjectRow({project,owner,enter}:{project:Project,owner:boolean,enter:()=>void}){
  const [open,setOpen]=useState(false)
  const [feedback,setFeedback]=useState("")
  async function copy(){
    try {
      await navigator.clipboard.writeText(project.goal)
      setFeedback("Objetivo copiado.")
    } catch {setFeedback("Selecione o texto e copie manualmente.")}
  }
  return <article>
    <h3><button className="row" data-id={project.id} onClick={enter}>
      <svg width="32" height="32" viewBox="0 0 32 32" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
        <path d="M2 10 16 3l14 7-14 7Z"/><path d="m2 16 14 7 14-7m-28 6 14 7 14-7"/>
      </svg>
      <span>{project.name}</span><i aria-hidden="true">→</i>
    </button></h3>
    <button className="documents" aria-expanded={open} aria-controls={project.id}
      onClick={()=>{setOpen(!open);setFeedback("")}}>Documentos e opções avançadas</button>
    <div className="expansion" id={project.id} inert={!open}>
      <div><h4>Objetivo</h4><p>{project.goal}</p>
        <button onClick={copy}>Copiar objetivo</button> <small role="status">{feedback}</small><Discovery project={project} owner={owner&&project.stage==="discovery"}/><Profile project={project} owner={owner&&project.stage==="discovery"}/>
      </div>
    </div>
  </article>
}

function App(){
  const [studio,setStudio]=useState(location.hash.slice(1))
  const [space,setSpace]=useState<Space|null>(null)
  const [register,setRegister]=useState(false)
  const [editing,setEditing]=useState(false)
  const [busy,setBusy]=useState(true)
  const [error,setError]=useState("")
  const [ready,setReady]=useState(false)
  const [notice,setNotice]=useState("")
  async function run(action:()=>Promise<void>){
    setBusy(true); setError(""); setNotice("")
    try {await action()}
    catch(e){
      if(e instanceof Error && e.cause===401){setSpace(null);setEditing(false)}
      setError(e instanceof Error && e.cause ? e.message : "Não foi possível conectar. Verifique os serviços e tente novamente.")
    } finally {setBusy(false);setReady(true)}
  }
  useEffect(()=>{void run(async()=>setSpace(await api("workspace")))},[])
  function view(id:string){
    history.replaceState(null,"",location.pathname+(id?"#"+id:""))
    setStudio(id)
    window.scrollTo(0,0)
  }
  const selected=space?.projects.find(p=>p.id===studio)
  function submit(e:React.FormEvent<HTMLFormElement>){
    e.preventDefault()
    const fields=Object.fromEntries(new FormData(e.currentTarget))
    void run(async()=>{
      if(space){
        const project=await api("projects","POST",fields)
        setSpace({...space,projects:[project,...space.projects]})
        setEditing(false);view(project.id)
      }else{
        await api("session","POST",fields)
        setSpace(await api("workspace"));setRegister(false)
      }
    })
  }
  const warning=error && <p role="alert">{error}</p>
  return <main onPointerDown={e=>{
      const button=(e.target as Element).closest("button")
      if(!button || button.disabled || matchMedia("(prefers-reduced-motion: reduce)").matches) return
      const rect=button.getBoundingClientRect()
      const pulse=document.createElement("i")
      pulse.className="pulse"
      pulse.style.left=e.clientX-rect.left+"px"
      pulse.style.top=e.clientY-rect.top+"px"
      button.appendChild(pulse)
      pulse.onanimationend=()=>pulse.remove()
    }}>
    <header><strong><svg width="31" height="31" viewBox="0 0 32 32" aria-hidden="true"><path fill="currentColor" d="M2 3h29l-5 7H9v4h14l-5 7H9v5l-7 5Z"/></svg>FORJA</strong>
      {space?<button disabled={busy} onClick={()=>run(async()=>{await api("session","DELETE");setSpace(null);view("");setEditing(false)})}>Sair</button>:<small>Ambiente local</small>}</header>
    {selected&&warning}
    {!ready?<p role="status">Abrindo ambiente…</p>:!space?
      <section className="access">
        <Metal/>
        <form className="account" onSubmit={submit}>
          <h1>{register?"Criar conta":"Entrar na FORJA"}</h1>
          <p>{register?"Crie uma organização para reunir seus projetos.":"Acesse os projetos da sua organização."}</p>
          {register && <label>Organização<input name="organization" autoComplete="organization" required maxLength={80}/></label>}
          <label>E-mail<input name="email" type="email" required autoComplete="email" maxLength={254}/></label>
          <label>Senha <small>· mínimo de 12 caracteres</small><input name="password" type="password" minLength={12} maxLength={128} required autoComplete={register?"new-password":"current-password"}/></label>
          {warning}
          <button className="primary" disabled={busy}>{busy?"Aguarde…":register?"Criar conta":"Entrar"}<span aria-hidden="true">→</span></button>
          <button type="button" className="switch" disabled={busy} onClick={()=>{setRegister(!register);setError("")}}>{register?"Já tenho conta":"Criar conta"}</button>
        </form>
      </section>:
      selected?<Studio key={selected.id} id={selected.id} name={selected.name} owner={space.user.role==="owner"}
        leave={(deleted)=>{view("");void run(async()=>{
          setSpace(await api("workspace"))
          if(deleted)setNotice("Projeto excluído.")
        })}}/>:<section className="workspace">
        <div className="mast" onPointerMove={e=>{
          const el=e.currentTarget
          const box=el.getBoundingClientRect()
          el.style.setProperty("--turn", ((e.clientX-box.left)/box.width-.5)*36+"deg")
          el.style.setProperty("--lift", ((e.clientY-box.top)/box.height-.5)*26+"px")
        }} onPointerLeave={e=>{e.currentTarget.removeAttribute("style")}}>
          <div><h1>{space.user.organization}</h1>
          <p>{space.projects.length===1?"1 projeto":space.projects.length+" projetos"}</p></div>
          <Metal/>
        </div>
        <div className="bar"><h2>Projetos</h2>
          {!editing && space.user.role==="owner" && <button className="primary" onClick={()=>{setEditing(true);setNotice("")}}>Novo projeto <span aria-hidden="true">+</span></button>}
        </div>
        {editing && <form className="editor" onSubmit={submit}>
          <label>Nome do projeto<input autoFocus name="name" required maxLength={80} placeholder="Ex. NEXUS 2"/></label>
          <label>Objetivo (opcional)<textarea name="goal" maxLength={600} rows={3} placeholder="Você também pode começar direto no chat."/></label>
          <button className="primary" disabled={busy}>{busy?"Salvando…":"Criar projeto"}</button>{" "}
          <button type="button" disabled={busy} onClick={()=>{setEditing(false);setError("")}}>Cancelar</button>
        </form>}
        {warning}<p role="status">{notice}</p>
        {!editing && !space.projects.length && <p>Nenhum projeto cadastrado nesta organização.</p>}
        {space.projects.map(p=><ProjectRow key={p.id} project={p} owner={space.user.role==="owner"} enter={()=>view(p.id)}/>)}
      </section>}
    <Services/>
  </main>
}
createRoot(document.getElementById("root")!).render(<App/>)
