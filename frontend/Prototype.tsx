import React, {useRef, useState} from "react"
import "./prototype.css"

type Scope = {
  version:number
  approved_at:string|null
  document:{
    entries:{seq:number,kind:string,answer:string}[]
    criteria:Record<string,string>
    ux:{motion:string,visual:string}|null
  }
}

const orders = [
  {code:"P-1042",client:"Mercado Aurora",item:"Arroz",units:120,cut:20},
  {code:"P-1043",client:"Empório do Vale",item:"Feijão",units:80,cut:0},
]

function Directory({clients}:{clients:boolean}){
  const [query,setQuery]=useState("")
  const [active,setActive]=useState("")
  const label=clients?"cliente":"produto"
  const rows=orders.filter(o=>(clients?o.client:o.item).toLowerCase().includes(query.trim().toLowerCase()))
  const row=rows.find(o=>o.code===active)
  if(row) return <>
    <button onClick={()=>setActive("")}>← Voltar à lista</button>
    <h4>{clients?row.client:row.item}</h4>
    <p>{clients?row.item:row.client} · {row.units} unidades · Pedido {row.code}</p>
  </>
  return <>
    <label>Buscar {label}<input type="search" value={query} onChange={e=>setQuery(e.target.value)}/></label>
    <p role="status">Resultados · {rows.length}</p>
    {!rows.length && <button onClick={()=>setQuery("")}>Limpar busca</button>}
    {rows.map(o=><button key={o.code} className="order" onClick={()=>setActive(o.code)}>
      {clients?o.client:o.item}<span>Ver detalhes →</span>
    </button>)}
  </>
}

export function Prototype({source,draft=false}:{source:Scope,draft?:boolean}){
  const dialog=useRef<HTMLDialogElement>(null)
  const title=React.useId()
  const [screen,setScreen]=useState(0)
  const [query,setQuery]=useState("")
  const [selected,setSelected]=useState<typeof orders[number]>()
  const requirements=source.document.entries.filter(e=>e.kind==="requirement")
  const req=requirements[screen]
  if((!draft&&!source.approved_at) || !req) return null
  const orderScreen=/\bpedidos?\b/i.test(req.answer)
  const results=orders.filter(o=>[o.client,o.code,o.item].join(" ").toLowerCase().includes(query.trim().toLowerCase()))
  const ux=source.document.ux
  const accent=/azul/i.test(ux?.visual??"")?"#a7ccff":/verde/i.test(ux?.visual??"")?"#90e4bf":"#ffc096"
  return <>
    <button className="primary" onClick={()=>dialog.current?.showModal()}>{draft?"Ver prévia":"Explorar protótipo"}</button>
    <dialog ref={dialog} aria-labelledby={title} className="preview" data-motion={ux?.motion}
      style={{"--accent":accent} as React.CSSProperties}>
      <div className="previewHead"><h2 id={title}>{draft?"Prévia sem aprovação":"Protótipo · v"+source.version}</h2>
        <button onClick={()=>dialog.current?.close()}>Fechar protótipo</button></div>
      <p>Dados fictícios · Nenhuma operação altera o sistema real.</p>
      <nav aria-label="Funções">{requirements.map((r,i)=>
        <button key={r.seq} aria-pressed={screen===i} onClick={()=>{
          setScreen(i);setSelected(undefined);setQuery("")
        }}>Requisito {r.seq}</button>)}</nav>
      <div className="scene" key={req.seq}>
        <h3>{req.answer}</h3>
        {orderScreen ? selected ? <>
          <button onClick={()=>setSelected(undefined)}>← Voltar à lista</button>
          <h4>{selected.code} · {selected.client}</h4>
          <dl>{Object.entries({"Produto":selected.item,"Unidades solicitadas":selected.units,
            "Unidades cortadas":selected.cut,"Percentual de corte":(selected.cut/selected.units).toLocaleString("pt-BR",{style:"percent",maximumFractionDigits:2})})
            .map(([key,value])=><div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl>
        </>:<>
          <label>Buscar pedido<input type="search" placeholder="Código, cliente ou produto"
            value={query} onChange={e=>setQuery(e.target.value)}/></label>
          <p role="status">Total de pedidos · {results.length}</p>
          {results.length===0 && <button onClick={()=>setQuery("")}>Limpar busca</button>}
          {results.map(row=><button className="order" key={row.code} onClick={()=>setSelected(row)}>
            <b>{row.code}</b> {row.client} <span>{row.units} un. →</span>
          </button>)}
        </> : /\b(clientes?|produtos?)\b/i.test(req.answer)
          ? <Directory clients={/\bclientes?\b/i.test(req.answer)}/>
          : <p>A prévia oferece consultas de pedidos, clientes e produtos. Ainda não há uma tela para esta função.</p>}
        {!draft && <><h4>Resultado esperado</h4><p>{source.document.criteria[req.seq]}</p></>}
      </div>
    </dialog>
  </>
}
