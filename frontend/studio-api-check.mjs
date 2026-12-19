import {request} from "playwright-core"
import assert from "node:assert/strict"
import {randomUUID} from "node:crypto"

const port=process.argv[2]??"8012"
assert(["8011","8012"].includes(port))
const baseURL="http://127.0.0.1:"+port+"/api/v1/"
async function account(){
  const client=await request.newContext({baseURL,extraHTTPHeaders:{"X-Forja":"studio"}})
  const res=await client.post("session",{data:{organization:"Demo",email:randomUUID()+"@example.invalid",password:randomUUID()}})
  assert.equal(res.status(),200)
  return client
}
const a=await account(),b=await account()
try{
  const name="Projeto piloto"
  const pid=(await (await a.post("projects",{data:{name}})).json()).id
  const url="projects/"+pid+"/studio"
  assert.equal((await b.get(url)).status(),404)
  const call=async (action,options={},expected=200,client=a)=>{
    const r=await client.post(url,{data:{token:state.token,action,...options}})
    const body=await r.text()
    assert.equal(r.status(),expected,action+" "+body.slice(0,250))
    if(expected===200)state=JSON.parse(body)
  }
  let state=await (await a.get(url)).json()
  await call("prototype",{},422)
  await call("finish",{},422)
  const stale=state.token
  await call("say",{text:"Preciso de um painel, pedidos e clientes"})
  await call("prototype",{token:stale},409)
  await call("prototype")
  assert.equal(state.design.layout.pages.length,2)
  await call("say",{text:"Adicione uma tela de produtos"})
  await call("say",{text:"Adicionar a coluna Região em pedidos"})
  await call("refactor")
  await call("finish",{confirm:"approve",design:1},422)
  await call("finish",{confirm:"approve",design:state.design.version})
  assert.equal(state.stage,"engineering")
  const journey="projects/"+pid+"/journey"
  const log=await (await a.get(journey)).json()
  assert.deepEqual(log.steps.map(s=>s.action),["say","prototype","say","say","refactor","finish"])
  assert.equal(log.steps.at(-1).version,state.design.version)
  assert.equal((await b.get(journey)).status(),404)
  const feedback=journey+"/"+log.steps[0].id
  assert.equal((await b.post(feedback,{data:{rating:"easy"}})).status(),404)
  assert.equal((await a.post(feedback,{data:{rating:"other"}})).status(),422)
  assert.equal((await a.post(feedback,{data:{rating:"blocked"}})).status(),201)
  const app="apps/"+state.apps[0].id
  assert.equal((await b.get(app)).status(),404)
  assert.equal((await b.get(app+"/source")).status(),404)
  const source=await a.get(app+"/source")
  assert.equal(source.status(),200)
  assert.equal(source.headers()["content-type"],"application/zip")
  const fields=Object.fromEntries(state.design.layout.pages[0].fields.map(f=>[f.id,""]))
  fields.pedido="P-019"
  const r=await a.post(app+"/pedidos",{data:{fields}})
  assert.equal(r.status(),201)
  const row=(await r.json()).id
  const edit={fields:{...fields,pedido:"P-020"},revision:1}
  assert.equal((await b.put(app+"/pedidos/"+row,{data:edit})).status(),404)
  assert.equal((await a.put(app+"/pedidos/"+row,{data:edit})).status(),200)
  assert.equal((await a.put(app+"/pedidos/"+row,{data:edit})).status(),409)
  await call("reopen")
  await call("say",{text:"Use tema escuro"})
  await call("undo")
  await call("finish",{confirm:"approve",design:state.design.version})
  const updated="apps/"+state.apps[0].id
  assert.equal((await (await a.get(updated)).json()).records.pedidos[0].fields.pedido,"P-020")
  assert.equal((await a.post(app+"/pedidos",{data:{fields}})).status(),409)
  await call("reset",{confirm:"errado"},422)
  await call("reset",{confirm:name},404,b)
  await call("reset",{confirm:name})
  assert.equal(state.stage,"discovery")
  assert.deepEqual(await (await a.get(journey)).json(),{steps:[],layouts:{}})
  assert.equal((await a.post(feedback,{data:{rating:"easy"}})).status(),404)
  assert.equal(state.messages.length,0)
  assert.equal(state.goal,"")
  assert.equal(state.design,null)
  assert.equal(state.apps[0].active,false)
  assert.equal((await (await a.get(updated)).json()).records.pedidos.length,1)
  await call("delete",{confirm:name},404,b)
  await call("delete",{confirm:name})
  assert.equal((await a.get(updated)).status(),404)
  assert.equal((await a.get(url)).status(),404)
  console.log("Studio API OK")
}finally{await a.dispose();await b.dispose()}
