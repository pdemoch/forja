// Same-origin, opt-in web component. Reads only the configured navigation marker.
const endpoint="/__forja/"
async function request(path,method="GET",body){
  const response=await fetch(endpoint+path,{method,cache:"no-store",signal:AbortSignal.timeout(65000),
    headers:{"Content-Type":"application/json","X-Forja":"local"},body:JSON.stringify(body)})
  const data=await response.json().catch(()=>null)
  if(!response.ok||!data)throw new Error(typeof data?.detail==="string"?data.detail:"Conexão indisponível. Tente novamente.")
  return data
}
const icon=(d)=>'<svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+d+'"/></svg>'
const mark=icon("M3 4h18l-4 4H7v3h9l-4 4H7v3l-4 3z")
const css=`
:host{display:inline-flex;color:var(--ink);font:15px/1.48 var(--font);text-align:left;letter-spacing:normal}
*{box-sizing:border-box}
::selection{background:var(--ink);color:white}
button,a,textarea{font:inherit;color:inherit;letter-spacing:normal}
button,a{display:inline-flex;gap:8px;align-items:center;justify-content:center;min-height:44px;padding:8px 14px;border:1px solid #b7c9c7;border-radius:10px;background:white;cursor:pointer;font-weight:600;font-size:14px;text-decoration:none;transition:transform .15s ease-out,background-color .15s}
button:enabled:hover,a:hover{background:#edf5f3;transform:translateY(-1px)}
button:active{transform:scale(.97)}
button:disabled{cursor:wait;opacity:.64}
:focus-visible{outline:3px solid #2264a8;outline-offset:2px}
.primary{background:var(--accent);border-color:var(--accent);color:white}
.primary:enabled:hover{background:var(--ink)}
#open{border-radius:11px;letter-spacing:.045em;font-size:13px}
dialog{padding:0;position:fixed;inset:12px 12px 12px auto;width:min(474px,calc(100vw - 24px));height:calc(100dvh - 24px);max-height:none;max-width:none;margin:0;border:0;border-radius:16px;color:var(--ink);background:white;overflow:hidden;box-shadow:0 20px 60px #09243630}
dialog[open]{display:flex;flex-direction:column;animation:open .24s cubic-bezier(.16,1,.3,1)}
dialog::backdrop{background:#0c28374a}
@keyframes open{from{transform:translateX(36px);opacity:.55}}
header,footer,.actions{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
header{padding:15px 20px;border-bottom:1px solid #dbe5e4}
h2,h3,p{margin:0;overflow-wrap:anywhere}
h2{font-size:19px;letter-spacing:-.025em}
h3{font-size:21px;line-height:1.25;letter-spacing:-.02em;margin:10px 0}
small,summary,.muted,label{font-size:13px;color:#415e6b}
#close{border:none;padding:10px;min-width:44px}
#log{flex:1;overflow:auto;min-height:100px;padding:20px 22px;scrollbar-color:#839799 transparent;scrollbar-width:thin}
#log>article+article{margin-top:22px}
article p{white-space:pre-wrap}
.mine{background:#ebf5f0;border-radius:13px 13px 3px 13px;margin:0 0 16px 21px;padding:12px 15px}
.who{font-size:13px;font-weight:700;color:var(--accent);display:flex;align-items:center;gap:7px;margin:10px 0 6px}
.suggest{width:100%;text-align:left;justify-content:flex-start;line-height:1.45;padding:12px 13px;margin-top:10px}
.suggest:first-of-type{margin-top:22px}
summary{cursor:pointer;line-height:44px;font-weight:600}
details p{font-size:13px;padding-bottom:8px}
pre{margin:8px 0;padding:12px;background:#f0f4f6;overflow-wrap:anywhere;white-space:pre-wrap;font:13px/1.6 Consolas,monospace}
form{padding:12px 20px 15px;border-top:1px solid #dbe5e4}
textarea{display:block;width:100%;resize:vertical;min-height:70px;max-height:22dvh;padding:10px 12px;margin:6px 0 10px;border:1px solid #849eaa;border-radius:10px;background:white;caret-color:var(--accent);font-size:16px}
textarea::placeholder{color:#556c77}
footer button#clear{font-size:13px;border:none;padding:4px 2px}
[role=alert]:not(:empty){color:#9d3128;font-size:14px;margin-bottom:8px}
[role=status]:not(:empty){font-size:14px;color:var(--accent);margin:8px 0}
@media(max-width:600px){
dialog{inset:0;width:100vw;height:100dvh;border-radius:0}
header,#log,form{padding:12px 16px}
#open{min-width:44px;padding:8px}
#open span{display:none}
}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}button:enabled:hover,button:active,a:hover{transform:none}}
`
function element(tag,text,cls){
  const node=document.createElement(tag)
  if(cls)node.className=cls
  node.textContent=text
  return node
}
class ForjaAgent extends HTMLElement{
  constructor(){
    super()
    this.attachShadow({mode:"open"})
    this.shadowRoot.innerHTML='<style>'+css+'</style><button class="primary" id="open" aria-label="Abrir FORJA" aria-haspopup="dialog">'+mark+'<span>FORJA</span></button>'+
    '<dialog aria-labelledby="heading"><header><div><h2 id="heading">FORJA</h2><small id="context"></small></div><button id="close" aria-label="Fechar FORJA">'+icon("M6 6l12 12M18 6L6 18")+'</button></header>'+
    '<section id="log" aria-label="Conversa desta tela" tabindex="0"></section>'+
    '<form><div role="status"></div><div role="alert"></div><label for="prompt">Converse sobre esta tela</label>'+
    '<textarea id="prompt" rows="2" placeholder="O que você quer entender ou mudar?" maxlength="1400" required></textarea>'+
    '<footer><button id="clear" type="button">Limpar conversa</button><button class="primary" id="send">Enviar '+icon("M12 20V4M5 11l7-7 7 7")+'</button></footer></form></dialog>'
    const $=q=>this.shadowRoot.querySelector(q)
    this.dialog=$("dialog");this.log=$("#log");this.input=$("textarea")
    this.status=$("[role=status]");this.error=$("[role=alert]")
    this.trigger=$("#open")
    this.trigger.onclick=()=>this.show()
    $("#close").onclick=()=>this.dialog.close()
    this.dialog.onclose=()=>this.trigger.focus()
    this.input.onkeydown=e=>{
      if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();$("form").requestSubmit()}
    }
    $("form").onsubmit=e=>{
      e.preventDefault()
      const text=this.input.value.trim()
      if(text)this.run("Analisando a solicitação…",async()=>{
        await request(this.key+"/ask","POST",{text})
        this.input.value=""
      })
    }
    $("#clear").onclick=()=>{
      if(confirm("Apagar o histórico da FORJA apenas nesta tela?"))this.run("Limpando…",()=>request(this.key+"/history","DELETE"))
    }
    this.drafts={}
  }
  configure(config){
    this.config=config
    for(const [name,value] of Object.entries(config.theme))this.style.setProperty("--"+name,value)
  }
  async show(){
    if(this.busy)return
    const nav=document.querySelector(this.config.current)
    const label=nav?.getAttribute(this.config.labelAttribute)
    const key=this.getAttribute("screen")||Object.keys(this.config.screens).find(k=>this.config.screens[k].label===label)
    if(this.key)this.drafts[this.key]=this.input.value
    this.key=key
    this.input.value=this.drafts[key]||""
    this.log.replaceChildren()
    this.error.textContent=""
    this.shadowRoot.querySelector("#context").textContent=this.config.name+" · "+(this.config.screens[key]?.label||"Sem contexto")
    this.dialog.showModal()
    if(!this.config.screens[key]){
      this.error.textContent="Esta tela ainda não foi vinculada ao projeto."
      return
    }
    await this.run("Lendo a conversa…")
  }
  async run(message,work){
    if(this.busy)return
    this.busy=true
    this.status.textContent=message
    this.error.textContent=""
    this.input.readOnly=true
    const controls=this.shadowRoot.querySelectorAll("button:not(#close)")
    controls.forEach(b=>b.disabled=true)
    try{
      if(work)await work()
      this.render(await request(this.key+"/history"))
      this.status.textContent=work?"Conversa atualizada.":""
    }catch(e){
      this.error.textContent=e.name==="TimeoutError"?"A consulta demorou demais. Reabra a conversa para conferir.":e.message
      this.status.textContent=""
    }finally{
      this.busy=false
      controls.forEach(b=>b.disabled=false)
      this.input.readOnly=false
      if(this.dialog.open)this.input.focus({preventScroll:true})
    }
  }
  render(turns){
    this.log.replaceChildren()
    if(!turns.length){
      const screen=this.config.screens[this.key]
      this.log.append(element("h3","O que vamos melhorar?"),
        element("p","Posso explicar as regras, localizar os arquivos e testar um novo título nesta cópia. O projeto original fica intacto."))
      for(const suggestion of [screen.question,"Quais tabelas esta tela usa?","Mapear os arquivos desta tela","Mude o título para "+screen.label+" · Revisão"]){
        const b=element("button",suggestion,"suggest")
        b.onclick=()=>{this.input.value=suggestion;this.input.focus()}
        this.log.append(b)
      }
      return
    }
    for(const turn of turns){
      const article=element("article","")
      article.append(element("p",turn.question,"mine"),element("p",turn.kind,"who"),element("p",turn.answer))
      if(turn.refs.length){
        const detail=element("details","")
        detail.append(element("summary","Arquivos consultados ("+turn.refs.length+")"))
        for(const r of turn.refs)detail.append(element("p",r.file+" · linha "+r.line+" de "+r.lines))
        article.append(detail)
      }
      if(turn.edit){
        const e=turn.edit
        article.append(element("pre",e.file+"\n− "+e.before+"\n+ "+e.after))
        const actions=element("div","","actions")
        const applied=turn.status==="applied"
        if(turn.status==="undone"){
          actions.append(element("p","Alteração desfeita.","muted"))
        }else{
          const b=element("button",applied?"Desfazer na cópia":"Aplicar na cópia","primary")
          b.onclick=()=>this.run(applied?"Desfazendo…":"Atualizando a prévia…",()=>request(this.key+"/change","POST",{id:turn.id,undo:applied}))
          actions.append(b)
          const a=element("a","Baixar alteração")
          a.href=endpoint+this.key+"/"+turn.id+"/patch"
          actions.append(a)
          if(applied)article.append(element("p","Aplicada na prévia. Feche o painel para conferir.","muted"))
        }
        article.append(actions)
      }
      this.log.append(article)
    }
    this.log.scrollTop=this.log.scrollHeight
  }
}
async function mount(){
  const config=await request("context")
  if(!customElements.get("forja-agent"))customElements.define("forja-agent",ForjaAgent)
  function attach(){
    const parent=document.querySelector(config.mount)
    if(!parent||parent.querySelector("forja-agent"))return
    const component=document.createElement("forja-agent")
    component.configure(config)
    parent.prepend(component)
  }
  attach()
  new MutationObserver(attach).observe(document.body,{childList:true,subtree:true})
}
mount().catch(()=>console.warn("FORJA local indisponível."))
