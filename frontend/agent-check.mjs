import {chromium} from "playwright-core"
import {AxeBuilder} from "@axe-core/playwright"
import assert from "node:assert/strict"
const browser=await chromium.launch({channel:"msedge",headless:true})
try {
  const ctx=await browser.newContext({viewport:{width:1366,height:880}})
  const page=await ctx.newPage()
  const errors=[]
  page.on("pageerror",e=>errors.push(e.message))
  page.setDefaultTimeout(24000)
  const agent=page.locator("forja-agent")
  const dialog=agent.getByRole("dialog")
  const btn=name=>agent.getByRole("button",{name,exact:true})
  const click=name=>btn(name).click()
  const open=async()=>{
    await click("Abrir FORJA")
    await agent.locator("#send:enabled").waitFor()
  }
  const ask=async text=>{
    await agent.getByRole("textbox").fill(text)
    await click("Enviar")
    await agent.locator("#send:enabled").waitFor({timeout:65000})
    assert.equal(await agent.getByRole("alert").textContent(),"")
  }
  const check=async label=>{
    const issues=(await new AxeBuilder({page}).include("forja-agent").analyze()).violations
    console.log(label,JSON.stringify(issues.map(i=>[i.id,i.nodes.map(n=>[n.target,n.failureSummary])])))
    assert.equal(issues.length,0)
    assert(await dialog.evaluate(d=>d.scrollWidth<=d.clientWidth&&d.getBoundingClientRect().right<=innerWidth))
  }
  const close=async()=>{await page.keyboard.press("Escape");await dialog.waitFor({state:"hidden"})}
  const clear=async()=>{
    page.once("dialog",d=>d.accept())
    await click("Limpar conversa")
    await agent.locator("h3").waitFor()
  }
  await page.goto("http://127.0.0.1:8030/")
  await page.getByRole("button",{name:"Planejamento anual",exact:true}).click()
  await page.getByText("Laboratório",{exact:true}).first().waitFor()
  await btn("Abrir FORJA").focus()
  await page.keyboard.press("Enter")
  await agent.locator("#send:enabled").waitFor()
  assert.equal(await agent.locator("article").count(),0,"Use uma cópia do laboratório com o histórico de teste vazio")
  await agent.getByText(/Nexus 2.0 · Planejamento anual/).waitFor()
  assert(await agent.getByRole("textbox").evaluate(el=>el.matches(":focus")))
  await check("chat vazio")
  await page.route("**/__forja/planning/ask",async r=>{
    await agent.getByText(/Analisando a solicitação/).waitFor()
    await r.fulfill({status:503,json:{detail:"Falha simulada"}})
  },{times:1})
  await agent.getByRole("textbox").fill("Como o forecast usa os relatórios 150 e 629?")
  await click("Enviar")
  await agent.getByText("Falha simulada").waitFor()
  assert.match(await agent.getByRole("textbox").inputValue(),/629/)
  await check("erro")
  await click("Enviar")
  await agent.getByText(/mesma venda duas vezes/).waitFor()
  await check("regras")
  await close()
  assert(await btn("Abrir FORJA").evaluate(el=>el.matches(":focus")))
  await page.getByRole("button",{name:"Validação de dados",exact:true}).click()
  await open()
  await agent.getByText(/Nexus 2.0 · Validação de dados/).waitFor()
  assert.equal(await agent.locator("article").count(),0)
  await close()
  await page.getByRole("button",{name:"Planejamento anual",exact:true}).click()
  await open()
  await agent.getByText(/mesma venda duas vezes/).waitFor()
  await ask("Mude o título para Plano de demanda")
  await check("aprovação")
  await page.screenshot({path:".local/forja-agente.png",animations:"disabled"})
  const download=page.waitForEvent("download")
  await agent.getByText("Baixar alteração").click()
  assert.equal(await (await download).failure(),null)
  await click("Aplicar na cópia")
  await btn("Desfazer na cópia").waitFor()
  await page.locator(".topbar h1").filter({hasText:"Plano de demanda"}).waitFor()
  await page.setViewportSize({width:360,height:800})
  await page.emulateMedia({reducedMotion:"reduce"})
  await check("aplicada no celular")
  assert.equal(await dialog.evaluate(el=>getComputedStyle(el).animationName),"none")
  await click("Desfazer na cópia")
  await agent.getByText("Alteração desfeita.").waitFor()
  await page.locator(".topbar h1").filter({hasText:"Planejamento anual"}).waitFor()
  await ask("Quais tabelas esta tela usa?")
  await agent.getByText(/annual_budget_line/).waitFor()
  await check("mapa de tabelas")
  await clear()
  if(process.argv.includes("--model")){
    await ask("Quero melhorar a leitura do orçamento. Sugira uma mudança simples e um teste.")
    assert.equal(await agent.locator(".who").last().textContent(),"Sugestão do Qwen local")
    await clear()
  }
  await close()
  assert.deepEqual(errors,[])
  console.log("FORJA integrada OK")
}finally{await browser.close()}
