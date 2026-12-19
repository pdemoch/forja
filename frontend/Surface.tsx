import React, {useState} from "react"
import {api} from "./api"
import "./surface.css"

type Field={id:string,label:string,type:"text"|"date"|"number"}
type Screen={id:string,title:string,fields:Field[]}
export type Layout={pages:Screen[],dashboard:boolean,light:boolean,accent:string,compact:boolean,motion:string}
type Values=Record<string,string>
type Row={id:string,revision:number,fields:Values}
export type Data=Record<string,Row[]>
const palette:Record<string,string>={azul:"#204fbb",verde:"#09614c",roxo:"#693d9b",violeta:"#693d9b",cobre:"#98471e",laranja:"#a84006",rosa:"#a52a64",vermelho:"#a12530"}

const examples:Record<string,string[]>={
  pedido:["P-1042","P-1043","P-1044"],cliente:["Mercado Aurora","Empório do Vale","Central Norte"],
  produto:["Arroz","Feijão","Café"],nome:["Aurora","Vale","Central"],quantidade:["120","80","160"],
  corte:["20","0","10"],valor:["1250","880","1640"],status:["Em análise","Concluído","Pendente"],
  regiao:["Sudeste","Sul","Norte"],cidade:["Campinas","Curitiba","Belém"],canal:["Varejo","Atacado","Distribuição"],
  tarefa:["Revisar pedido","Confirmar entrega","Atualizar prazos"],responsavel:["Clara","Paulo","Bia"],
  categoria:["Alimentos","Alimentos","Bebidas"],periodo:["Janeiro","Fevereiro","Março"],
}
function sample(layout:Layout):Data{
  return Object.fromEntries(layout.pages.map(page=>[page.id,[0,1,2].map(i=>({
    id:String(i),revision:1,fields:Object.fromEntries(page.fields.map(f=>[f.id,examples[f.id]?.[i]??
      (f.type==="number"?String(15+i*20):f.type==="date"?"2026-12-"+(10+i):f.label+" "+(i+1))]))
  }))]))
}

function OrderSummary({rows,Heading}:{rows:Row[],Heading:"h2"|"h3"}){
  let quantity=0,cut=0,invalid=0
  for(const {fields:f} of rows){
    const q=Number(f.quantidade),c=Number(f.corte)
    if(!f.quantidade?.trim()||!f.corte?.trim()||!Number.isFinite(q+c)||q<0||c<0||c>q){invalid++;continue}
    quantity+=q;cut+=c
  }
  const format=(n:number)=>n.toLocaleString("pt-BR")
  if(!rows.length)return null
  return <>
    <Heading>Cortes nos pedidos</Heading>
    <dl className="live-volume">
      <div><dt>Unidades pedidas</dt><dd>{format(quantity)}</dd></div>
      <div><dt>Unidades cortadas</dt><dd>{format(cut)}</dd></div>
      <div><dt>Percentual de corte</dt><dd>{quantity?format(100*cut/quantity)+"%":"—"}</dd></div>
    </dl>
    <p>O percentual divide as unidades cortadas pelas pedidas.</p>
    {invalid>0&&<p role="status">Fora do cálculo por dados incompletos ou inválidos — {invalid}. Confira Quantidade e Corte. Use 0 para pedidos sem corte.</p>}
  </>
}

function Overview({pages,data,open,Heading}:{Heading:"h2"|"h3",pages:Screen[],data:Data,open:(id:string)=>void}){
  return <div className="live-scene">
    {pages.some(p=>p.id==="pedidos"&&["quantidade","corte"].every(id=>p.fields.some(f=>f.id===id)))
      ?<OrderSummary Heading={Heading} rows={data.pedidos}/>:<Heading>Visão geral</Heading>}
    <p>Registros por tela</p>
    {pages.map(p=><button key={p.id} className="live-bar" onClick={()=>open(p.id)}>
      <b>{p.title}</b><meter min="0" max={Math.max(1,...pages.map(g=>data[g.id].length))}
        value={data[p.id].length} aria-label={p.title}/><span>{data[p.id].length} →</span>
    </button>)}
  </div>
}

type Props={standalone?:boolean,layout:Layout,appId?:string,initial?:Data,owner:boolean,name:string,
  focus?:string,onFocus?:(id:string)=>void}
export function Surface({standalone,layout,appId,initial,owner,name,focus,onFocus}:Props){
  const [data,setData]=useState<Data>(()=>initial??sample(layout))
  const [active,setActive]=useState(focus&&layout.pages.some(p=>p.id===focus)?focus:layout.dashboard?"":layout.pages[0].id)
  const [editing,setEditing]=useState<Row>()
  const [cuts,setCuts]=useState(false)
  const [query,setQuery]=useState("")
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState("")
  const [status,setStatus]=useState("")
  const page=layout.pages.find(p=>p.id===active)
  const filtered=(data[active]??[]).filter(r=>(!cuts||Number(r.fields.corte)>0)&&Object.values(r.fields).join(" ").toLowerCase().includes(query.toLowerCase().trim()))
  const Heading=standalone?"h2":"h3"
  const writable=!appId||owner
  function open(id:string){
    setActive(id);onFocus?.(id);setEditing(undefined);setQuery("");setCuts(false);setStatus("");setError("")
  }
  async function save(remove:boolean){
    if(!editing||!page||busy) return
    if(remove&&!window.confirm("Excluir este registro?")) return
    setBusy(true);setError("");setStatus("")
    try{
      const other=data[active].filter(r=>r.id!==editing.id)
      if(appId){
        const path="apps/"+appId+"/"+active+(editing.id?"/"+editing.id:"")
        const result=await api(path+(remove?"?revision="+editing.revision:""),
          remove?"DELETE":editing.id?"PUT":"POST",remove?undefined:{fields:editing.fields,revision:editing.revision})
        if(!remove)other.unshift({...editing,id:result.id,revision:editing.revision+1})
      }else if(!remove){
        other.unshift({...editing,id:editing.id||crypto.randomUUID()})
      }
      setData({...data,[active]:other});setQuery("");setCuts(false);setEditing(undefined)
      setStatus((remove?"Registro excluído.":"Registro salvo.")+(appId?"":" Apenas nesta simulação."))
    }catch(e){setError(e instanceof Error&&e.cause?e.message:"Não foi possível salvar. Reabra o aplicativo para conferir.")}
    finally{setBusy(false)}
  }
  return <section aria-label={appId?"Aplicativo local":"Prévia interativa"}
    className={"live"+(layout.light?" live-light":"")+(layout.compact?" live-small":"")}
    data-motion={layout.motion} style={{"--brand":palette[layout.accent]??palette.azul} as React.CSSProperties}>
    <div className="live-top">{standalone?<h1>{name}</h1>:appId?<h2>{name}</h2>:<b>{name}</b>}<small>{standalone?"Banco local":appId?"Dados salvos no projeto":"Simulação · Dados fictícios"}</small></div>
    <nav aria-label="Telas do aplicativo">
      {layout.dashboard&&<button disabled={busy} aria-pressed={!active} onClick={()=>open("")}>Visão geral</button>}
      {layout.pages.map(p=><button disabled={busy} key={p.id} aria-pressed={active===p.id} onClick={()=>open(p.id)}>{p.title}</button>)}
    </nav>
    {!page?<Overview Heading={Heading} pages={layout.pages} data={data} open={open}/>:editing?
      <form className="live-scene" onSubmit={e=>{e.preventDefault();void save(false)}}>
        <Heading>{editing.id?"Detalhes":"Novo registro"} · {page.title}</Heading>
        <div className="live-grid">{page.fields.map((f,i)=>
          <label key={f.id}>{f.label}{!i?" *":""}
            <input autoFocus={!i} maxLength={240} type={f.type} step={f.type==="number"?"any":undefined}
              required={!i} value={editing.fields[f.id]??""} disabled={busy||!writable}
              onChange={e=>setEditing({...editing,fields:{...editing.fields,[f.id]:e.target.value}})}/>
          </label>)}</div>
        <div className="live-actions">
          {writable&&<button className="live-cta" disabled={busy}>{busy?"Salvando…":"Salvar registro"}</button>}
          <button type="button" disabled={busy} onClick={()=>{setEditing(undefined);setError("")}}>Voltar à lista</button>
          {writable&&editing.id&&<button type="button" disabled={busy} onClick={()=>save(true)}>Excluir registro</button>}
        </div>
        {error&&<p role="alert">{error}</p>}
      </form>:
      <div key={active} className="live-scene">
        <div className="live-top"><Heading>{page.title}</Heading>
          {writable&&<button className="live-cta" onClick={()=>{setStatus("");setEditing({id:"",revision:0,fields:Object.fromEntries(page.fields.map(f=>[f.id,""]))})}}>+ Novo registro</button>}
        </div>
        <label>Buscar em {page.title}<input value={query} type="search" placeholder="Pesquisar em todos os campos" onChange={e=>setQuery(e.target.value)}/></label>
        {page.id==="pedidos"&&page.fields.some(f=>f.id==="corte")&&
          <button className="live-filter" aria-pressed={cuts} onClick={()=>setCuts(!cuts)}>Só com corte</button>}
        <p role="status">{status} {filtered.length} {filtered.length===1?"registro":"registros"}</p>
        {filtered.length===0?<p>{query||cuts?"Nenhum resultado para esta busca.":"Ainda não há dados. Adicione o primeiro registro."}</p>:
          <div className="table-pan" role="region" tabIndex={0} aria-label={"Dados de "+page.title}>
            <table><thead><tr>{page.fields.map(f=><th key={f.id}>{f.label}</th>)}</tr></thead>
              <tbody>{filtered.map(row=><tr key={row.id}>
                {page.fields.map((f,i)=><td key={f.id}>{i?row.fields[f.id]||"—":
                  <button onClick={()=>{setStatus("");setEditing(row)}}>{row.fields[f.id]||"Abrir"}</button>}</td>)}
              </tr>)}</tbody>
            </table>
          </div>}
      </div>}
  </section>
}
