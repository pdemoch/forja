const clientes=[
  ["Mercado Aurora","Campinas","Varejo"],["Armazém Ipê","Curitiba","Atacado"],["Central Norte","Belém","Distribuição"]
].map(([nome,cidade,canal],i)=>({nome,cidade,canal,"e-mail":"cliente"+(i+1)+"@example.invalid"}))
const produtos=[
  ["Arroz","Alimentos","24","400"],["Feijão","Alimentos","12","300"],["Café","Bebidas","30","270"]
].map(([produto,categoria,preco,estoque])=>({produto,categoria,preco,estoque}))
const pedidos=[
  [0,0,120,0],[1,1,80,10],[2,2,160,40],[0,1,100,0],[2,0,60,0],[1,2,80,10]
].map(([c,p,q,cut],i)=>({
  pedido:"P-"+(1001+i),cliente:clientes[c].nome,produto:produtos[p].produto,
  quantidade:String(q),corte:String(cut),valor:String(q*Number(produtos[p].preco)),
  data:"2026-12-"+(10+i),status:cut?"Em análise":"Concluído",regiao:["Sudeste","Sul","Norte"][c]
}))
export {clientes,produtos,pedidos}
