# Matriz de homologação industrial — plano de testes vivo

Alfa e Beta: bancos integrados MTS/MTO. Preservar regressão. Gama, Delta, Epsilon e Zeta: 12 estudos isolados do módulo lot_tradeoff; ainda não são bancos ERP integrados. Cada novo banco deverá ter dicionário mapeado, dados sintéticos, resultado esperado independente, cálculos operacionais/financeiros, falhas deliberadas e rastreabilidade.

| Domínio | Casos | Estado |
|---|---|---|
| Estratégia | MTS, MTO, OP mestre, BOM multinível | integração inicial |
| Compra | lead agregado, mínimo/múltiplo, SC→PC, fornecedor escolhido | integração inicial, testes locais a confirmar |
| Compra | múltiplos fornecedores, MOQ por contrato, entrega parcial, atraso, capacidade, cotação | estudo isolado parcial; integrar |
| Perecíveis | vencimento inicial/futuro, FEFO, prazo residual cliente, lote mínimo inviável | estudo isolado; integrar |
| Qualidade | quarentena, rejeição, liberação parcial, rastreio, recall | quarentena isolada; integrar demais |
| Produção | mínimo, múltiplo, capacidade, alternativa, rota, calendário | integração inicial; validar setups e rendimento |
| Produção | rendimento variável, perdas, coprodutos, reprocesso, campanhas, manutenção, terceiros | pendente |
| Demanda | previsão/firmes, falta, multa, contrato obrigatório, sazonalidade, atraso tolerável/cancelamento | parcial; integrar políticas |
| Estoque | segurança, excedente, excluído, compromissos, múltiplas filiais e transferências | parcial; multi-filial pendente |
| Financeiro | custo, margem, exposição, caixa, CCC, ROI, descarte | parcial; trade-off isolado; conciliação real pendente |
| Integridade | ausência de fonte, duplicação, vínculo inválido, versão/corte, conexão | integração inicial |
| Escala | alto volume, picos, concorrência, recuperação, regressões aleatórias reproduzíveis | pendente |

Critérios: conservação física por SKU/unidade/lote; não consumir bloqueado ou vencido; não duplicar pedido/recebimento/benefício; não inventar custo, prazo ou capacidade; não violar serviço obrigatório em troca de valor; reprodutibilidade e isolamento; comparação financeira com escopo equivalente. Testar extremos. Revisão PCP, Compras, Qualidade, Logística, Controladoria e TI. Cobertura universal não pode ser prometida.

## Nova fatia — controle de lote integrado
LOT_INVENTORY.md: duas variantes integradas Alfa/Beta (quarentena, validade curta, shelf residual por SKU, SB2/SB8 reconciliados, FEFO no MRP/triagem, validade de PC e referência monetária de vencimento). Testes previstos, ainda não confirmados. Gama/Delta/Epsilon/Zeta continuam estudos isolados; genealogia, política por cliente, retirada por lote e otimização global pendentes.

## Nova fatia — bancos e seleção de fornecedores
industrial_integrated.py cria Gama/Delta/Epsilon/Zeta como bancos completos sintéticos derivados dos templates Alfa/Beta, 8 produtos cada e novos fluxos. supplier_portfolio recalcula candidatos e compara custo de novas compras, atraso, OPs bloqueadas e expiração. Testes ainda pendentes; não declarar cobertura setorial universal. Os 12 estudos isolados permanecem. Prioridade de integração seguinte: restrições por pedido, perdas/rendimento, margem/caixa por alternativa e escala.

## Nova fatia — rendimento homogêneo
MANUFACTURING_YIELD.md: quantidade boa/bruta, perda esperada, múltiplo bruto, BOM e carga de capacidade/reprogramação integradas; preservar SD4 existente. Variantes Alfa/Beta e 8 testes novos previstos, sem evidência de execução. Rendimento por operação, refugo/retrabalho real, coprodutos, conversões, custo por lote e setup de sequência permanecem abertos.

## Atendimento por pedido
COMMERCIAL_SERVICE.md: política por item, prioridade, prazo e shelf, fila firme/previsão, trilha de atendimento e gate de compromisso na seleção. MRP agregado e política de reserva/cancelamento ainda pendentes. 10 testes previstos, não confirmados.

## Conversão de unidades
UNIT_CONVERSION.md: duas fontes equivalentes por empresa Alfa/Beta (base e unidade alternativa) com compras/saldos/recebimentos em sacos, BOM em gramas, vendas em caixas. Conciliação após conversão, testes de equivalência e unidade desconhecida. 10 novos testes previstos; execução ainda pendente. Não implica conversões variáveis nem preço por embalagem automático.

## Transferência interna
TRANSFER_PORTFOLIO.md: variantes Alfa/Beta, lote liberado em armazém excluído, retenção, bloqueio de qualidade, chegada após lead, validade original, custo e replay dos motores. Oito testes previstos; multi-filial, disponibilidade por local elegível e demanda da origem ainda pendentes.

## Comparação econômica conjunta
ECONOMIC_PORTFOLIO.md: até 36 combinações na demo de cada Alfa/Beta; preço/termo de novas compras sem reprecificação de carteira, custo de transferência/descarte no caixa, piso firme e dados ausentes bloqueiam seleção, fronteira econômica sem soma indevida de métricas. 8 testes previstos, não executados. Custeio por lote, margem real, multi-filial e risco permanecem pendentes.

## Valoração projetada de lotes
LOT_COSTING.md: custo de abertura por lote, novas compras por cotação, carteira por referência, transferência mantém origem, produção por referência de saída boa; conservação monetária e quantidades conciliadas, falta de custo impede fronteira. 8 testes previstos. Não confundir consumo, vencimento e caixa; custeio real de OP e margem por pedido pendentes.

## Custeio industrial multinível
MANUFACTURING_COSTING.md: trilha de consumo por OP, FEFO/FIFO, custo propagado do PI ao PA, WIP das OPs simuladas, margem bruta por pedido, precisão em centavos, conservação e custos ausentes. 8 testes previstos, execução pendente. Não substitui contabilidade real.

## Financeiro por documento
DOCUMENT_FINANCE.md: PC/PV por item com parcelas, preço de PC original, receita firme conciliada com caixa e custo industrial, título anterior único, saldo não faturado declarado, centavos e limite de alocação. Oito novos testes previstos; não executados. Integração fiscal automática pendente.

## Perdas industriais históricas
INDUSTRIAL_LOSSES.md: OP encerrada conciliada, saída boa, primeira passagem, refugo e retrabalho, custo líquido observado informado versus padrão histórico; variância de quantidade/preço/conversão e despesas adicionais segregadas, cenários favoráveis/desfavoráveis, duplicidade de evidência, cobertura e integridade. 9 testes previstos; execução pendente. Não afirma perda contábil, evitabilidade nem ROI realizado.

## Manutenção e setup adicional
RESOURCE_POLICY.md: parada líquida, calendário bruto/neto, transições por família, reset diário, ausência de atualização em OP bloqueada. 8 testes previstos; execução pendente.

## Estresse operacional
STRESS_TESTING.md: choques isolados e combinados, plano congelado, quatro screens, perda de OP viável e backlog adicional, sem probabilidades. 8 testes novos previstos.

## Escala
SCALE.md: 12 pares adicionais na regressão, 500 pares/1006 SKUs por empresa no benchmark configurável, carga compartilhada, invariantes e equivalência determinística. 5 testes previstos, medição de escala pendente.

## Rede de filiais
BRANCH_NETWORK.md: duas filiais fictícias, retirada e chegada rastreada, limite por lote/retencao, não deteriorar origem, elegibilidade e custo proxy. 5 testes previstos, execução pendente.

## Recuperação e validação acumulada
QUALITY_RECOVERY.md: lote bloqueado, entrada/boa/refugo, capacidade, validade, custo incremental e zero recuperação; 6 testes previstos. ORACLE_LOCAL.md: busca, seleção, fallback, escopo e autenticação; 8 previstos. ACTIVE_WORKSPACE.md: 5 previstos. VALIDATION.md: executor de suíte/demos e log, 3 testes previstos. Total acumulado 354 previstos; 297 confirmados. Não houve execução nesta rodada.

## Evidência de execução — 25/12/2026
Commit testado 7577246: duas execuções de validate_all.py, suíte de 354 testes (30,589 s e 32,053 s), 353 aprovados e 1 falha idêntica, test_mto_demand_shock_does_not_invent_firm. Traceback compara listas com os mesmos quatro registros de demanda firme (SKU/data/quantidade), em ordem diferente. Corrigido teste para comparar multiset ordenado e verificar carteira intacta, previsão alterada e quantidade efetiva igual aos pedidos. Não houve alteração de cálculo, remoção de teste ou supressão de falha. Reexecução após correção pendente; 354 continua total previsto. 26/27 etapas sem modelo e 27/28 com modelo passaram, única falha regression. Todas as demos, incluindo seis empresas sintéticas e módulos novos, passaram. Benchmark segunda execução: Alfa 1006 SKUs, 505 vínculos BOM, 518 propostas, 503 alocações, 5,800 s de cálculo; Beta 1006 SKUs, 505 vínculos, 1015 propostas, 504 alocações, 6,306 s. Horizonte 90 dias, 4 screens; não é SLA nem validação de 5006 SKUs. Oráculo qwen-otimizado real aprovado (local_selection, 1 chamada, 1171 tokens entrada, 17 saída, 34,985 s da etapa). Não é validação geral de IA. Nenhum ERP real ou homologação. Próximo comando: python -B -m unittest discover -v. Não é necessário repetir demos ou Ollama para esta correção de teste.

25/12/2026 — Nova fatia [FISCAL_RECONCILIATION.md](protheus_mvp/FISCAL_RECONCILIATION.md): valida automaticamente saldos não faturados vs extrato de NF/item e título/parcela/baixa, integrado opcionalmente ao motor econômico. Não extrai automaticamente SD1/SD2/SE1/SE2 nem apura tributos; exige extrato normalizado completo e homologado. 8 testes novos previstos, 362 acumulados; 353/354 aprovados no último log, correção de ordenação pendente de reteste. Demo incluída em validate_all.py.

25/12/2026 — [ACQUISITION_VALUE.md](protheus_mvp/ACQUISITION_VALUE.md): custo de aquisição separado de valor a pagar, por PC, SKU e cotação, com ponte financeira e preservação de custeio/margem. Não apura tributos nem realiza créditos fiscais. 6 testes novos previstos (368 acumulados), execução pendente. Demo no executor acumulado. Conciliação fiscal anterior e correção de ordenação ainda aguardam reteste.

25/12/2026 — [DECISION_REGISTRY.md](protheus_mvp/DECISION_REGISTRY.md): proposta econômica calculada e versionada, parâmetros arquivados, SHA256, autorização por empresa/papel, revisão humana segregada e gate de versão/viabilidade/fronteira. Sem execução ERP, assinatura externa ou segurança web. 5 testes novos previstos, 373 acumulados; execução pendente. Demo no executor acumulado.

25/12/2026 — BRANCH_FINANCE.md: comparação econômica de duas filiais, custo de origem preservado, eliminação do valor interno em balanço gerencial, frete uma vez e pisos de caixa separados. Não é consolidação contábil, fiscal ou rede global. 5 testes novos previstos, 383 acumulados. Sem execução; 353/354 efetivamente aprovados no log anterior e correção pendente de reteste. Recuperação financeira e rede adicionadas ao executor acumulado.

25/12/2026 — SX3_CATALOG.md: extrato de metadados SX3 da instalação ligado a empresa, corte, versão e perfil, auditoria de cobertura por campo e vínculo explícito, físico/virtual/local/derivado. Sem inferência automática ou leitura direta de SX3; 6 testes novos previstos (389 acumulados), execução pendente. Base inicial ampliada com referência oficial SX3.

25/12/2026 — ORCHESTRATION.md: orquestração sequencial de 11 especialistas permitidos, até 10 por consulta, status e avisos independentes, escopo e papéis, telemetria local, uma chamada Ollama opcional que destaca IDs sem ocultar evidências. SX3 e catálogo inicial ampliado (24 cartões). 8 testes novos previstos (397 acumulados), execução pendente; último log 353/354, correção pendente de reteste. Sem autonomia, RAG semântico integral ou segurança web. Executor acumulado inclui demonstração determinística e teste real opcional do orquestrador.

25/12/2026 — SERVICE_API.md: primeira API HTTP exclusivamente loopback, sessões voláteis, validação Host/Origin/CSRF, autorização por empresa/papel a cada requisição, contexto financeiro fixado à versão, endpoints de estoque/MRP/Oráculo/financeiro/propostas, reautenticação para publicar/revisar. Não é backend remoto de produção, não possui TLS/MFA, não expõe todos os motores. 10 novos testes previstos (407 acumulados); execução pendente. Demo HTTP no executor; interface comercial preservada.

25/12/2026 — WEB_INTERFACE.md: primeira interface comercial local com identidade de forja, login, central industrial, estoque/MRP, compras, produção, capacidade, finanças, decisões e Oráculo, integridade e versão. API /operations paginada, assets locais e CSP; demo isolado web_app_demo.py com senha temporária e indicação de dados fictícios. Bancada anterior preservada. 5 novos testes HTTP previstos (412 acumulados), ainda não executados; validação real de navegador pendente. Backend loopback somente, sem TLS/MFA e sem cobertura de todos os motores. Não é POC homologada. Próximo gate: validar regressão acumulada, demo e browser; corrigir falhas, completar requisitos/fluxos/apresentação e pacote de implantação.

25/12/2026 — FUTURE_RESERVATION.md: proteção opt-in do saldo atual para pedidos obrigatórios futuros, com shelf e lote, sem antecipar embarque ou duplicar reserva; triagem de OP e atendimento opcional respeitam saldo livre. Conservadora, sem crédito de entradas futuras nem otimização global. 7 testes novos previstos (419 acumulados), validação pendente. Interface/design não alterados; UX/UI será trabalhado pelo usuário no Codex, teste visual no final.

25/12/2026 — PREMISES_REGISTRY.md: revisões de premissas por empresa/versão, validação de contratos e cálculo, SHA256, publicação CAS com autor/motivo, histórico e opção de consumo pela API. Proposta vinculada à revisão não pode ser aprovada se substituída. 6 testes novos previstos (425 acumulados); execução pendente. Sem alteração de design/UI. Não é transação distribuída ou assinatura digital.

25/12/2026 — FISCAL_SOURCES.md: três projeções fiscais mapeadas no mesmo snapshot, extração pelos conectores de layout, conciliação automática na cópia, bloqueio econômico se fonte opt-in falhar e preservação do planejamento operacional. Requer views/projeções e chaves homologadas; não é leitura nativa universal ou apuração tributária. 6 testes novos previstos (431 acumulados); execução pendente. Design/UI preservados; UX/UI pelo usuário no Codex.

25/12/2026 — Marco validado pelo log local forja-validacao-20261225-144132-425398.log: 437/437 testes em 97,760 s; 38/38 etapas (36 determinísticas + 2 Ollama real) com código de saída 0; soma dos tempos 228,398 s. Python 3.12 Windows. Orquestrador local_selection, 1 chamada, 1135 tokens de entrada/17 de saída, 37,312 s; Oráculo local_selection, 1 chamada, 1171/17, 31,978 s. Referência de código cf5f3b984480a0a54f7ae0dbd58d055d2f071022 (último commit solicitado; log não contém SHA). Corrigida e retestada regressão de ordenação. Nenhum dado real, homologação de ERP, SLA, teste visual de navegador ou garantia geral de IA. CI hospedada ainda sem log/etapas; validação comprovada é local. A evidência registra somente agregados, não copia caminho de usuário ou log privado para o repositório público.

25/12/2026 — DEMAND_FORECAST.md: previsão diária opt-in com histórico irrestrito e completo, quatro modelos, seleção temporal sem uso do holdout, WMAPE/BIAS/MAE/FVA vs naive e prévia explícita de complemento no MRP sem alterar pedidos, ERP ou UI. MTO preserva demanda firme. Não há extração automática da série nem publicação/autorização comercial; 8 testes novos previstos (445 acumulados), ainda não executados. Executor acumulado agora prevê 39 etapas com Ollama.
