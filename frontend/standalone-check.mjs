// Only run this against a new local export of the Horizonte demonstration.
import assert from "node:assert/strict"
import {readFileSync} from "node:fs"
import {chromium} from "playwright-core"
import {clientes,produtos,pedidos} from "./sample-orders.mjs"
import {checkSurface} from "./ux-base.mjs"

const config=readFileSync(process.argv[2],"utf8")
const password=config.match(/^APP_PASSWORD=(.+)$/m)?.[1]
assert(password&&config.match(/^APP_PORT=8020$/m))
const origin="http://127.0.0.1:8020"
const base=origin+"/api/v1/apps/local"
assert.equal((await fetch(base)).status,401)
const browser=await chromium.launch({channel:"msedge",headless:true})
try{
  const ctx=await browser.newContext({httpCredentials:{username:"admin",password,origin},viewport:{width:1250,height:860}})
  const get=async()=> (await ctx.request.get(base)).json()
  const page=await ctx.newPage()
  const requests=new Set()
  page.on("request",r=>requests.add(new URL(r.url()).origin))
  const btn=name=>page.getByRole("button",{name,exact:true})
  const click=name=>btn(name).click()
  const before=await get()
  assert.equal(before.name,"Horizonte · Pedidos")
  assert.equal(before.version,4)
  await page.route("**/api/v1/apps/local",async route=>{
    await page.getByText("Abrindo aplicativo…").waitFor()
    await route.fulfill({status:503,json:{detail:"Teste"}})
  },{times:1})
  await page.goto(origin)
  await page.getByRole("alert").waitFor()
  await checkSurface(page,"falha de leitura")
  await click("Tentar novamente")
  await btn("Pedidos").focus()
  await page.keyboard.press("Tab")
  assert(await page.locator(":focus-visible").count())
  await click("Pedidos")
  if(!before.records.pedidos.length){
    assert.deepEqual(before.records,{pedidos:[],clientes:[],produtos:[]})
    await page.getByText(/Ainda não há dados/).waitFor()
    await checkSurface(page,"instalação vazia")
    for(const [key,rows] of Object.entries({clientes,produtos,pedidos})){
      for(const fields of rows){
        const res=await ctx.request.post(base+"/"+key,{headers:{"X-Forja":"studio"},data:{fields}})
        assert.equal(res.status(),201)
      }
    }
  }
  await page.reload()
  await page.getByText("10%",{exact:true}).waitFor()
  await checkSurface(page,"painel independente")
  if(process.env.FORJA_CAPTURE)await page.screenshot({path:process.env.FORJA_CAPTURE,animations:"disabled"})
  await click("Pedidos")
  await click("Só com corte")
  assert.equal(await page.locator("tbody tr").count(),3)
  await click("+ Novo registro")
  await page.locator(".live-grid input").first().fill("TEMP-1")
  await click("Salvar registro")
  await click("TEMP-1")
  await page.locator(".live-grid input").first().fill("TEMP-2")
  await click("Salvar registro")
  await page.getByText(/Registro salvo/).waitFor()
  await page.reload()
  await page.setViewportSize({width:360,height:800})
  await page.emulateMedia({reducedMotion:"reduce"})
  await click("Pedidos")
  await click("TEMP-2")
  assert.equal(await page.locator(".live-scene").evaluate(el=>getComputedStyle(el).animationName),"none")
  await checkSurface(page,"edição móvel")
  page.once("dialog",d=>d.accept())
  await click("Excluir registro")
  await page.getByText(/Registro excluído/).waitFor()
  assert.equal((await get()).records.pedidos.length,6)
  assert.deepEqual([...requests],[origin])
  console.log("Horizonte independente OK")
}finally{await browser.close()}
