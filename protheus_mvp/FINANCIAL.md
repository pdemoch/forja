# Impacto financeiro — primeira etapa

Compara carteira confirmada, novas compras sem negociação e negociação + novas compras, mantendo a triagem existente. Valores sempre em BRL, por SKU e unidade, com data-base e fonte. Não confundir redução de compras novas com economia: o pedido existente ainda pode ter que ser pago. Receita líquida e margem de contribuição associadas à demanda final não atendida (inclui previsão MTS) são exposição, não venda perdida comprovada. Estoque elegível médio/final e excluído são ativos, não prejuízo. OP bloqueada é valor individual de referência, não somar níveis produtivos. Perdas históricas registradas são eventos informados com identificador, período, documento e fonte; não há validação contábil automática. Ausência de custo bloqueia o total afetado, mostra campos faltantes e não atribui zero. Não criar total de impacto somando receita, margem, compras e estoque.

Parâmetros por empresa em JSON (finance_demo.json como contrato): company_id, as_of, currency BRL, synthetic, items {sku:{unit,stock_unit_cost,purchase_unit_cost,sale_net_price,variable_unit_cost,source}}, recorded_losses null ou lista de eventos (id,date,category purchase/production/inventory/service,amount,evidence,source) e loss_period_start se houver lista. Preços líquidos e custos variáveis na unidade do produto; margem negativa exige política específica nesta versão. Fontes reais devem ser homologadas com Financeiro/Controladoria: preço líquido por pedido, custo de aquisição com critérios fiscais/frete, custo médio de estoque, custo variável de produção, perdas e documentos contábeis. Não exige campo fictício no Protheus. Adaptador financeiro nativo, cadastro pelo navegador, histórico de custo e análise de frete urgente, ociosidade, horas extras, descarte, custo de capital, ROI e fluxo de caixa são pendentes. Não publicar parâmetros reais no GitHub.

## Testar
```cmd
python -B -m unittest discover -v
python -B financial.py empresa_a --demo
python -B financial.py empresa_b --demo
python -B decision_center.py
```
Menu Impacto financeiro mostra apenas parâmetros fictícios nas empresas de demonstração. Para cópia mapeada: financial.py --origem PASTA_COPIA --parametros ARQUIVO_LOCAL.json. Não usar --demo com origem importada. Sete testes novos previstos. 

## Evolução
Consulte FINANCIAL_ADVANCED.md para custo de capital, armazenagem, excesso de estoque e valoração individual de ações de carteira; premissas opcionais e separadas dos valores realizados.

## Fluxo de caixa
Veja CASHFLOW.md: fluxo operacional parcial por cenário, títulos de abertura, prazos de recebimento/pagamento, custos desembolsáveis de conversão e CCC histórico independente.

## Tratamento de excedentes
Veja SURPLUS.md: retirada conjunta simulada, proteção da demanda/segurança/OPs, cotações independentes e valor de referência separado de caixa e perda.

## Governança de benefícios
Veja BENEFITS.md: registro local de oportunidades, aprovação, execução, conciliação e ROI sobre benefícios elegíveis comprovados; não soma exposições projetadas.

## Trade-offs de lote e validade
LOT_TRADEOFF.md: estudo econômico isolado com demanda datada, FEFO, custo de vencimento/descarte, alternativas e serviço obrigatório. Não adicionar ao ROI ou à projeção principal sem conciliação integrada.
