import assert from "node:assert/strict"
import {AxeBuilder} from "@axe-core/playwright"

export async function checkSurface(page,state){
  const issues=(await new AxeBuilder({page}).analyze()).violations
  console.log(state, JSON.stringify(issues.map(i=>[i.id,i.nodes.map(n=>[n.target,n.failureSummary])])))
  assert.equal(issues.length,0)
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
}