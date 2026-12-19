import {clientes,produtos,pedidos} from "./sample-orders.mjs"
import {chromium} from "playwright-core"
import {randomUUID} from "node:crypto"
import {mkdirSync,writeFileSync,existsSync,readFileSync} from "node:fs"
import assert from "node:assert/strict"
import {checkSurface} from "./ux-base.mjs"

const demo=process.argv[2]==="--demo"
const base="http://127.0.0.1:"+(demo?"8010":"8011")
const file=new URL("../.local/acesso-demo.txt",import.meta.url)
const email=demo?"demo@forja.test":randomUUID()+"@example.invalid"
const resume=demo&&existsSync(file)
const password=resume?readFileSync(file,"utf8").trim().split("\n").at(-1).trim():randomUUID()
const name="Horizonte · Pedidos"
const browser=await chromium.launch({channel:"msedge",headless:true})
try{
  const ctx=await browser.newContext({viewport:{width:1280,height:900}})
  const page=await ctx.newPage()
  page.setDefaultTimeout(20000)
  const errors=[]
  page.on("pageerror",e=>errors.push(e.message))
  const button=name=>page.getByRole("button",{name,exact:true})
  const click=name=>button(name).click()
  const api=async(path,data)=>{
    const res=await ctx.request.fetch(base+"/api/v1/"+path,{method:data?"POST":"GET",data,headers:{"X-Forja":"studio"}})
    assert(res.ok(),path+" "+res.status())
    return res.json()
  }
  await page.goto(base)
  if(!resume){
    if(demo){
      mkdirSync(new URL("../.local/",import.meta.url),{recursive:true})
      writeFileSync(file,[base,email,"Senha da conta local",password].join("\n"),{flag:"wx",mode:0o600})
    }
    await click("Criar conta")
    await page.locator("[name=organization]").fill("Laboratório FORJA")
  }
  await page.locator("[name=email]").fill(email)
  await page.locator("[name=password]").fill(password)
  await click(resume?"Entrar":"Criar conta")
  await button("Novo projeto").waitFor()
  const existing=(await api("workspace")).projects.find(p=>p.name===name)
  if(existing)await page.goto(base+"/#"+existing.id).then(()=>page.reload())
  else{
    await click("Novo projeto")
    await page.locator("[name=name]").fill(name)
    await page.locator("[name=goal]").fill("Ajudar a equipe comercial a identificar pedidos com corte e conferir as quantidades pela manhã.")
    await click("Criar projeto")
  }
  const chat=page.locator("#studio-text")
  await chat.waitFor()
  const url="projects/"+new URL(page.url()).hash.slice(1)
  console.log(page.url())
  const send=async text=>{
    await chat.fill(text)
    await click("Enviar")
    await page.waitForFunction(()=>document.querySelector("#studio-text")?.value==="")
  }
  const steps=[
    ()=>send("Quero um painel de pedidos, clientes e produtos."),
    ()=>send("A equipe comercial confere os cortes toda manhã. Hoje copiamos os dados de uma planilha."),
    ()=>click("Criar protótipo"),
    ()=>send("Adicione a coluna Região em pedidos"),
    ()=>send("Use um tema claro e botões verdes"),
    ()=>send("Deixe o visual compacto"),
    ()=>click("Revisar estrutura"),
    async()=>{await click("Concluir frontend");await click("Aprovar e construir")}
  ]
  const log=await api(url+"/journey")
  for(const [i,action] of steps.entries()){
    if(i<log.steps.length)continue
    const saved=page.waitForResponse(r=>r.url().endsWith(url+"/studio")&&r.request().method()==="POST")
    await action()
    assert.equal((await saved).status(),200)
    console.log("Etapa",i+1)
  }
  await button("Abrir aplicativo").waitFor()
  if(!demo){
    await page.getByText("Usar fora da FORJA").click()
    await checkSurface(page,"exportação")
    const download=page.waitForEvent("download")
    await click("Baixar código e instruções")
    assert.equal(await (await download).failure(),null)
  }
  const state=await api(url+"/studio")
  assert.equal(state.design.version,4)
  assert(state.design.layout.compact&&state.design.layout.dashboard)
  assert.equal(state.design.layout.accent,"verde")
  const app="apps/"+state.apps[0].id
  const {records,layout}=await api(app)
  for(const [id,rows] of Object.entries({clientes,produtos,pedidos})){
    const keys=layout.pages.find(p=>p.id===id).fields.map(f=>f.id)
    assert.deepEqual([...keys].sort(),Object.keys(rows[0]).sort())
    for(const fields of rows){
      if(!records[id].some(r=>r.fields[keys[0]]===fields[keys[0]]))await api(app+"/"+id,{fields})
    }
  }
  if(!demo){
    const route="**/journey"
    await page.route(route,async r=>{
      await page.getByText("Lendo as versões…").waitFor()
      await r.fulfill({status:503,json:{detail:"Teste"}})
    },{times:1})
    await click("Acompanhar construção")
    await page.getByRole("alert").filter({hasText:"não pôde ser atualizado"}).waitFor()
    await click("← Voltar ao projeto")
  }
  await click("Acompanhar construção")
  await page.getByText("Etapa 1 de 8").waitFor()
  await checkSurface(page,"histórico")
  if(!demo){
    await page.getByLabel("Confuso").check()
    await page.locator(".survey textarea").fill("Teste de persistência")
    await page.route("**/journey/*",r=>r.fulfill({status:503,json:{detail:"Teste"}}),{times:1})
    await click("Salvar avaliação")
    await page.getByText(/Não foi possível salvar/).waitFor()
    await click("Salvar avaliação")
    await page.getByText("Avaliação salva.").waitFor()
    await page.reload()
    await click("Acompanhar construção")
    await page.getByText(/Teste de persistência/).waitFor()
  }
  await button("Próxima →").focus()
  await page.keyboard.press("Enter")
  await page.getByText("Etapa 2 de 8").waitFor()
  await click("Próxima →")
  await page.locator(".live").waitFor()
  await click("Pedidos")
  assert.equal(await page.getByRole("columnheader",{name:"Região"}).count(),0)
  await click("Próxima →")
  await click("Pedidos")
  await page.getByRole("columnheader",{name:"Região"}).waitFor()
  await checkSurface(page,"revisão do protótipo")
  if(process.env.FORJA_CAPTURE)await page.screenshot({path:process.env.FORJA_CAPTURE,animations:"disabled",fullPage:true})
  await page.setViewportSize({width:360,height:800})
  await page.emulateMedia({reducedMotion:"reduce"})
  await page.locator(".review-body nav").first().getByText("Aprovação e construção").click()
  await page.getByText("Etapa 8 de 8").waitFor()
  await page.getByText("Ver entregas de engenharia").click()
  assert.equal(await page.locator(".review-step").evaluate(el=>getComputedStyle(el).animationName),"none")
  await checkSurface(page,"aprovação no celular")
  await click("Abrir aplicativo atual")
  await page.getByText("10%",{exact:true}).waitFor()
  await checkSurface(page,"indicadores")
  await click("Pedidos")
  await click("Só com corte")
  assert.equal(await page.locator("tbody tr").count(),3)
  await page.getByRole("searchbox").fill("P-1003")
  assert.equal(await page.locator("tbody tr").count(),1)
  await click("P-1003")
  assert.equal(await page.getByLabel("Corte",{exact:true}).inputValue(),"40")
  await checkSurface(page,"pedido com corte")
  await click("← Voltar à construção")
  await page.getByText("Etapa 8 de 8").waitFor()
  await click("Sair")
  await button("Entrar").waitFor()
  assert.deepEqual(errors,[])
  console.log("Horizonte OK")
}finally{await browser.close()}
