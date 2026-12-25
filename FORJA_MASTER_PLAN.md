# FORJA — Roadmap vivo e contrato de implantação

Especificação normativa: [FORJA_SPECS.md](FORJA_SPECS.md). Base de evidência: commit 46aef5b e log local de 208 testes OK (15,549 s) e execução dos 12 estudos, informados em 24/12/2026. Dados fictícios. Não existe POC real. Estados: V = validado em teste sintético no escopo informado; P = parcial/isolado; A = aberto. Não usar percentual de conclusão como prontidão comercial.

## Objetivo
Plataforma exclusiva Protheus de decisão operacional/financeira, acima do ERP, somente leitura. Conectar dados, validar, planejar, comparar decisões, explicar causas, obter aprovação humana e medir resultados. POC deve ser implantação e homologação de produto existente, não construção dos motores. Customizações/release/semântica do cliente exigem mapeamento e conciliação; dados faltantes devem bloquear explicitamente. Sem dados reais agora.

| Fase | Estado e evidência | Trabalho restante / gate |
|---|---|---|
| 01 Fundação | V: perfil, normalização, chaves, estoque, BOM, status, complementos | P: vigência/versão/rollback do perfil; A: conversão de UM, multi-filial, híbrido por SKU |
| 02 Conectores | V simulado: CSV, SQLite, Oracle/SQL Server, API HTTPS GET, snapshot versionado | A: usar versão ativa na interface e finanças, arquivar insumos, SLA/data de negócio, credenciais, retenção, serviço, incremental quando suportado |
| 03 MPS/MRP | V: MTS/MTO, previsão consumida, OP mestre, BOM multinível, segurança, projeções e rupturas | P: prioridades, perda/backlog, cancelamento e cenários; A: híbrido, sazonalidade/forecast histórico, calendário real |
| 04 Compras | V: carteira, negociação condicional, histórico conciliado, MOQ/múltiplo, lead segmentado e SC→PC opcional | P: revisão conjunta e limites; A: alternativas de fornecedor, capacidade, entrega fracionada, preço/frete/moeda, qualidade, substitutos, carimbos aprovação/envio |
| 05 Produção | V: triagem finita diária/intradiária, rotas e recursos, setup fixo, reprogramação limitada, Pareto inicial | A: yield/refugo/retrabalho, manutenção, sequência/setup, terceiros, coprodutos, otimização global; nunca chamar triagem de APS global |
| 06 Estoque | V: elegível/excluído, excedente, retirada conjunta agregada; P: FEFO, validade, qualidade, shelf e trade-off em laboratório | Próximo: integrar SB8 e política de lote no MRP e capacidade, conciliar por local, bloquear vencidos/qualidade, rastrear consumo/expiração; A: transferência, recall, substituição |
| 07 Finanças | V: custo/margem/estoque, capital, armazenagem, caixa parcial, CCC histórico, ROI/benefícios local | P: trade-offs, perdas reais informadas, evidência manual; A: custo por lote/OP e urgência, integração títulos/contábil, caixa restritivo, margem negativa, conciliação |
| 08 Decisão | V: quatro cenários e busca limitada; P: laboratório econômico e compromisso obrigatório | A: simulação integrada, fronteira margem/caixa/estoque/serviço, risco de forecast, ação conjunta, escalonar inviabilidade |
| 09 Testes | V: 208 testes, 2 bancos completos, 12 estudos isolados | A: Gama/Delta/Epsilon/Zeta integradas, combinações adversas, escala, concorrência, recuperação, especialistas |
| 10 IA | V: assistente de regras; P: manual inicial | A: fontes oficiais versionadas, RAG, memória, ferramentas tipadas, Ollama opcional, avaliação e segurança |
| 11 Segurança | V: leitura ERP e segregação lógica inicial | A: autenticação/RBAC, autorização backend, auditoria, aprovação autenticada, segredo, backup, LGPD, operação |
| 12 UX | P: bancada descartável | A: front-end definitivo, identidade FORJA, fluxos operadores e diretoria, testes navegador |
| 13 Entrega | P: matriz inicial registrada; A: consolidação | A: planilha por tabela/campo/justificativa, cardinalidades, fluxogramas, apresentação CEO/COO/CFO/CTO, instalação e POC |

## Ordem de execução (não pular gates)
1. Integrar lotes/validade/qualidade ao MRP/triagem e criar fixtures adversas completas. 
2. Ampliar bancos e regras: fornecedores, yield, conversões, políticas de serviço, transferências, capacidade. 
3. Otimizar decisões em conjunto e integrar finanças, validar perdas/benefícios sem dupla contagem. 
4. Integrar snapshot ativo, configuração, sincronização, serviço e teste de escala/falha.
5. Oráculo RAG/Ollama com números do motor e fontes; segurança/autorização e implantação.
6. Reconstruir UX; somente depois finalizar requisitos, diagramas e apresentação. 
7. POC: conexão autorizada, perfil, dados complementares, homologação de amostras, comparação com planejamento atual, validação e medição.

## Gates de aceite
- G1: todos os módulos essenciais integrados em cenário sintético de ponta a ponta, com casos adversos, resultado independente, dados/versionamento, sem recomendações inviáveis rotuladas como executáveis.
- G2: conexão e configuração sem código de cliente; dados inválidos bloqueados, última versão válida preservada e distinguida de atual, relatórios reproduzíveis. Isolamento, desempenho e recuperação testados.
- G3: IA fundamentada e opcional, autorização e aprovação humana, sem SQL arbitrário/escrita ERP, segurança testada.
- G4: UX final, pacote de instalação, demonstração executável, planilha e apresentação prontas.
- G5: POC real só após G1–G4; escopo e campos homologados, evidência financeira, sem promessa de ganhos.

## Registro de documentos e implementação
Consultar README e arquivos em protheus_mvp (STRATEGIES, ROUTING, ORDER_REVIEW, CONNECTORS, DB_CONNECTORS, API_CONNECTOR, SYNCHRONIZATION, FINANCIAL, FINANCIAL_ADVANCED, CASHFLOW, SURPLUS, BENEFITS, PROCUREMENT, LOT_TRADEOFF, INDUSTRIAL_TEST_MATRIX). Cada commit deve atualizar este registro ou status relevante com testes efetivamente executados e pendências. Não substituir evidência por número previsto.

24/12/2026: consolidação normativa após 208 testes aprovados. Especificação FORJA_SPECS.md passa a guiar Codex e demais implementadores. Próxima implementação: lotes/FEFO no planejamento e capacidade.

24/12/2026: nova fatia de lotes integrada e opt-in (LOT_INVENTORY.md). SB8 reconciliado com SB2, quarentena/validade inicial, FEFO no MRP/triagem, vencimento futuro valorado por referência, 2 variantes de banco adversas. 12 testes previstos, ainda não executados. Próximo: regras por cliente/item, ampliação de bases, retirada por lote, fornecedores e trade-off global. Não alterar classificação para V até evidência.

24/12/2026: supplier_portfolio.py e industrial_integrated.py (SUPPLIER_PORTFOLIO.md). Comparação limitada de fornecedores por recálculo de MRP/triagem, MOQ, prazos, validade, custo de novas compras, limite total, Pareto de serviço/custo/expiração. Quatro bancos sintéticos adicionais derivados de Alfa/Beta com 8 SKUs cada; testes previstos (8 novos, 228 totais acumulados). Não confirmados. Margem/caixa/contratos obrigatórios integrados, capacidade diária de fornecedor, divisão de lotes e outros processos setoriais continuam abertos.

24/12/2026: manufacturing_yield.py e yield_demo.py (MANUFACTURING_YIELD.md). Rendimento homogêneo opt-in, saída boa/bruta, perdas esperadas, BOM e carga de capacidade/reprogramação. Ajuste de consistência do livro ideal FEFO. Oito testes novos previstos; 236 totais previstos, 208 confirmados. Próximo gate: validar regressão local, integrar política de serviço por pedido, economia/caixa das alternativas, conversões, demais restrições industriais, versão ativa e escala antes do Oráculo.

24/12/2026: logs locais de demonstração no commit 9218eb5 confirmaram etapas calculadas de lotes e rendimento em Alfa/Beta. industrial_integrated.py falhou ao inserir SB1 (12 colunas, 11 placeholders). Corrigido gerador com colunas explícitas, contagem automática e validação de schema para todas as 12 tabelas de inserção. Comparação estática das colunas com schema.json concluída; suíte completa e quatro bancos ainda aguardam execução local. Não atualizar contagem confirmada de testes sem log.

24/12/2026: validação local confirmada no commit 8920603: 236 testes OK (30,038 s), quatro bancos Gama/Delta/Epsilon/Zeta e candidatos de fornecedores executados. FEFO, rendimento e fornecedores validados no escopo sintético. Nova fatia commercial_service.py (COMMERCIAL_SERVICE.md): prioridade, prazo e shelf por item, atendimento rastreável, gate comercial nas fronteiras e caixa com trilha explícita. 10 testes previstos (246 totais), ainda pendentes. MRP agregado, reserva futura, multas e demais lacunas permanecem.

Revisão da fatia comercial: conciliação explícita dos eventos de atendimento com o backlog diário para proteger fluxo de caixa, teste adicional de adulteração; 247 testes previstos, 236 confirmados. Sem execução local nesta rodada.

24/12/2026: commit 14aa700 validado pelo usuário: 247 testes OK em 25,624 s e service_demo all executado em Gama/Delta/Epsilon/Zeta. Compromisso por pedido e trilha de caixa validados em ambiente sintético. Nova fatia UNIT_CONVERSION.md: conversões explícitas de quantidade por SKU/fonte/linha, Reader compartilhado pelo planejamento e histórico, 10 testes previstos (257 totais), ainda não executados. Preços/tempos/MOQ devem estar em UM base; conversões por lote ou de BOM pai não suportadas. Próximos: transferências entre armazéns/filiais, economia e caixa integrados, restrições de fabricação, escala e incerteza.

24/12/2026: commit b04c710 validado pelo usuário, 257 testes OK em 24,453 s; unit_demo all confirmou equivalência Alfa/Beta de MRP, capacidade, lotes e histórico. Nova fatia TRANSFER_PORTFOLIO.md: cenários condicionais de transferência intra-filial a partir de lote liberado em local excluído, proteção de saldo de origem, validade, prazo e custo, recálculo MRP/triagem, referência sem transferência. 8 testes previstos (265 totais), ainda não executados. Multi-filial e planejamento por armazém seguem abertos. Próximos: economia/caixa integrados, restrições produtivas, multi-filial, incerteza e escala.

25/12/2026: 265 testes OK em 19,991 s no commit 8acdaa0, transfer_demo all validado. Nova fatia ECONOMIC_PORTFOLIO.md: combinações limitadas fornecedor/transferência/política de compras, contribuição padrão, vencimento/descarte, custo de capital/estoque e restrição de caixa diário firme; cotação só altera PC novo. 8 testes novos previstos, 273 totais. Margem por lote, perdas reais, multi-filial, setup/manutenção, incerteza, escala e integração snapshot ativo permanecem abertas. Não afirmar ótimo global nem lucro comprovado.

25/12/2026: commit b178191 validado, 273 testes OK em 30,491 s; 108 cenários econômicos, caixa zero corretamente sem alternativa elegível. Nova fatia LOT_COSTING.md: valoração por lote baseada em trilha FEFO, abertura específica, cotação nova, referência PC existente, origem transferida e custo industrial de saída boa explícito; conciliação monetária, eixo de vencimento por lote e bloqueio de custo ausente. 8 testes novos previstos (281 totais). Custeio multinível da OP/WIP/CMV e margem por pedido não implementados; multi-filial, manutenção, incerteza, escala e snapshot ativo permanecem abertos. Sem alteração visual.

25/12/2026: 281 testes OK em 31,990 s e 72 cenários de lot_cost_demo confirmados no commit 13505dc. Nova fatia MANUFACTURING_COSTING.md: trilha de consumo de OP, valoração FEFO/FIFO, custo acumulado multinível, WIP das OPs simuladas, conversão restante, margem bruta projetada por item, conservação monetária. Oito testes previstos (289 totais), não executados. Caixa ainda por SKU, custo por documento, WIP bloqueado, perdas reais, multi-filial, manutenção, risco, escala, snapshot ativo e Oráculo abertos.

25/12/2026: 289 testes OK em 25,964 s, 72 cenários de manufacturing_cost_demo confirmados. Nova fatia DOCUMENT_FINANCE.md: condições por PC/PV item, parcelas em centavos, custo original preservado e receita firme conciliada com caixa; títulos anteriores exigem identidade e declaração de saldo não faturado. 8 testes novos previstos (297 totais). Conciliação fiscal automática SD1/SD2/SE1/SE2, custo capitalizável vs valor a pagar, perdas reais, multi-filial, manutenção, incerteza, escala e snapshot ativo continuam pendentes.

25/12/2026: 297 testes OK em 24,979 s, 72 cenários document_finance_demo validados no commit be88312. Nova fatia INDUSTRIAL_LOSSES.md: balanço físico refugo/retrabalho e saída boa conciliada com OP/SD3, desvios assinados de consumo/preço/conversão/descarte em padrão histórico explícito, evidências, cobertura e segregação do ROI. 9 novos testes previstos (306 totais), não executados. Fatos de consumo/custo/qualidade ainda fornecidos, não extraídos automaticamente. Retrabalho futuro, manutenção/setup, multi-filial, risco, escala, sincronização, RAG e interface pendentes.

25/12/2026: RESOURCE_POLICY.md: manutenção diária sobre calendário bruto, matriz de setup incremental por família, sequência de triagem e estado inicial diário explícito. Oito testes novos previstos, 314 acumulados (297 confirmados). Sem janela intradiária ou otimização global de setup. Usuário solicitou agrupar implementações e testar ao final.

25/12/2026: STRESS_TESTING.md: teste determinístico de estresse sobre plano congelado, quatro políticas de compras, atrasos, previsão e paradas, backlog/OPs perdidas/pior caso por SKU. 8 novos testes previstos, 322 acumulados. Não é risco probabilístico, reotimização nem caixa sob choque.

25/12/2026: ACTIVE_WORKSPACE.md: arquivo local_inputs versionado e verificado, recálculo fixado à versão ativa, bloqueio de desatualização e integridade, acesso a motores financeiros com cadastros preservados. 5 novos testes previstos (327 totais). Política econômica ainda não versionada/publicada automaticamente; interface e autenticação não integradas. Ajuste estático do teste MTO de estresse (compara demanda efetiva, não coluna informativa de previsão).

25/12/2026: SCALE.md: gerador SQLite com até 5006 SKUs, demanda/BOM/PC/OP/roteiros, benchmark real a executar, otimizações conservadoras de MRP e negociação. 5 novos testes previstos (332 totais). Sem garantia de desempenho industrial antes de medição; combinações econômicas em escala e memória ainda pendentes.

25/12/2026: ORACLE_LOCAL.md: base inicial com 7 cartões oficiais TOTVS e 7 especificações, busca lexical, especialistas determinísticos, Ollama local seleciona IDs com fallback, autenticação CLI scrypt por empresa e memória por versão/usuário, sem SQL/escrita. 8 testes novos previstos (340 totais). Não é base completa Protheus, RAG semântico, agente autônomo ou segurança web. Testes mockados; Ollama real ainda não validado.

25/12/2026: BRANCH_NETWORK.md: primeira fatia entre duas filiais independentes de titularidade declarada, lote transferido, replay conjunto e proteção de serviço/OP/segurança/compras na origem. 5 novos testes previstos (345 totais). Não é rede global, margem/caixa consolidados nem integração fiscal.

25/12/2026: QUALITY_RECOVERY.md: primeira fatia de recuperação futura de lote em quarentena sem componentes adicionais, capacidade reservada, saída boa/refugo e validade preservada. 6 novos testes previstos (351 totais). Custo incremental separado; caixa e margem da recuperação não integrados. Não equivale a liberação de qualidade.

25/12/2026: consolidado VALIDATION.md e validate_all.py; 354 testes previstos (297 confirmados), 57 novos acumulados. Executor segue todos os comandos mesmo quando um falha e registra log integral, escala configurável, seleção Ollama real opcional com gate de fallback. Próximo gate: executar e corrigir regressão acumulada quando chegar à validação final; integrar fiscal/contábil, recuperação e rede à decisão econômica, ampliar sequenciamento/risco, medir desempenho, ampliar KB/SX3 e segurança backend/versão financeira, reconstruir UI, documentação/POC. Nenhuma promessa de cobertura universal.

## Evidência de execução — 25/12/2026
Commit testado 7577246: duas execuções de validate_all.py, suíte de 354 testes (30,589 s e 32,053 s), 353 aprovados e 1 falha idêntica, test_mto_demand_shock_does_not_invent_firm. Traceback compara listas com os mesmos quatro registros de demanda firme (SKU/data/quantidade), em ordem diferente. Corrigido teste para comparar multiset ordenado e verificar carteira intacta, previsão alterada e quantidade efetiva igual aos pedidos. Não houve alteração de cálculo, remoção de teste ou supressão de falha. Reexecução após correção pendente; 354 continua total previsto. 26/27 etapas sem modelo e 27/28 com modelo passaram, única falha regression. Todas as demos, incluindo seis empresas sintéticas e módulos novos, passaram. Benchmark segunda execução: Alfa 1006 SKUs, 505 vínculos BOM, 518 propostas, 503 alocações, 5,800 s de cálculo; Beta 1006 SKUs, 505 vínculos, 1015 propostas, 504 alocações, 6,306 s. Horizonte 90 dias, 4 screens; não é SLA nem validação de 5006 SKUs. Oráculo qwen-otimizado real aprovado (local_selection, 1 chamada, 1171 tokens entrada, 17 saída, 34,985 s da etapa). Não é validação geral de IA. Nenhum ERP real ou homologação. Próximo comando: python -B -m unittest discover -v. Não é necessário repetir demos ou Ollama para esta correção de teste.

25/12/2026 — Nova fatia [FISCAL_RECONCILIATION.md](protheus_mvp/FISCAL_RECONCILIATION.md): valida automaticamente saldos não faturados vs extrato de NF/item e título/parcela/baixa, integrado opcionalmente ao motor econômico. Não extrai automaticamente SD1/SD2/SE1/SE2 nem apura tributos; exige extrato normalizado completo e homologado. 8 testes novos previstos, 362 acumulados; 353/354 aprovados no último log, correção de ordenação pendente de reteste. Demo incluída em validate_all.py.

25/12/2026 — [ACQUISITION_VALUE.md](protheus_mvp/ACQUISITION_VALUE.md): custo de aquisição separado de valor a pagar, por PC, SKU e cotação, com ponte financeira e preservação de custeio/margem. Não apura tributos nem realiza créditos fiscais. 6 testes novos previstos (368 acumulados), execução pendente. Demo no executor acumulado. Conciliação fiscal anterior e correção de ordenação ainda aguardam reteste.

25/12/2026 — [DECISION_REGISTRY.md](protheus_mvp/DECISION_REGISTRY.md): proposta econômica calculada e versionada, parâmetros arquivados, SHA256, autorização por empresa/papel, revisão humana segregada e gate de versão/viabilidade/fronteira. Sem execução ERP, assinatura externa ou segurança web. 5 testes novos previstos, 373 acumulados; execução pendente. Demo no executor acumulado.

25/12/2026 — RECOVERY_FINANCE.md: custeio de recuperação, valor de origem, refugo, conversão, caixa incremental e fronteira econômica isolada, sem combinar transferências/cotações; 5 testes previstos (378 acumulados), sem execução. Não é contabilização nem liberação de qualidade.

25/12/2026 — BRANCH_FINANCE.md: comparação econômica de duas filiais, custo de origem preservado, eliminação do valor interno em balanço gerencial, frete uma vez e pisos de caixa separados. Não é consolidação contábil, fiscal ou rede global. 5 testes novos previstos, 383 acumulados. Sem execução; 353/354 efetivamente aprovados no log anterior e correção pendente de reteste. Recuperação financeira e rede adicionadas ao executor acumulado.

25/12/2026 — SX3_CATALOG.md: extrato de metadados SX3 da instalação ligado a empresa, corte, versão e perfil, auditoria de cobertura por campo e vínculo explícito, físico/virtual/local/derivado. Sem inferência automática ou leitura direta de SX3; 6 testes novos previstos (389 acumulados), execução pendente. Base inicial ampliada com referência oficial SX3.

25/12/2026 — ORCHESTRATION.md: orquestração sequencial de 11 especialistas permitidos, até 10 por consulta, status e avisos independentes, escopo e papéis, telemetria local, uma chamada Ollama opcional que destaca IDs sem ocultar evidências. SX3 e catálogo inicial ampliado (24 cartões). 8 testes novos previstos (397 acumulados), execução pendente; último log 353/354, correção pendente de reteste. Sem autonomia, RAG semântico integral ou segurança web. Executor acumulado inclui demonstração determinística e teste real opcional do orquestrador.

25/12/2026 — SERVICE_API.md: primeira API HTTP exclusivamente loopback, sessões voláteis, validação Host/Origin/CSRF, autorização por empresa/papel a cada requisição, contexto financeiro fixado à versão, endpoints de estoque/MRP/Oráculo/financeiro/propostas, reautenticação para publicar/revisar. Não é backend remoto de produção, não possui TLS/MFA, não expõe todos os motores. 10 novos testes previstos (407 acumulados); execução pendente. Demo HTTP no executor; interface comercial preservada.
