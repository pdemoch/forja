# FORJA | Inteligência industrial e financeira para TOTVS Protheus

**O Protheus registra a operação. A FORJA compreende seus dados, projeta consequências e fundamenta decisões.**

Plataforma especializada exclusivamente em indústrias que usam Protheus. Não substitui o ERP, não é uma fábrica genérica de agentes e não exige IA para calcular o planejamento. Recomenda o que produzir e comprar, quanto, quando, por quê, quais ordens revisar e qual impacto operacional e econômico é esperado, respeitando restrições e aprovação humana.

## Estado de desenvolvimento — 25/12/2026
Última execução acumulada em 25/12/2026, commit 7577246: **353/354 testes aprovados**, 1 falha de ordenação na comparação MTO (quantidades/datas iguais). 26/27 etapas sem Ollama e 27/28 com Ollama; todas as demonstrações passaram. Correção do teste publicada, reexecução pendente. Último gate integral verde: be88312 (297 testes). Alfa/Beta (MTS/MTO) e Gama/Delta/Epsilon/Zeta são seis bancos industriais sintéticos integrados. Nenhum dado real ou POC. 
Motores validados no escopo sintético até be88312: normalização, conectores simulados e sincronização, MRP/triagem, negociação, economia e caixa, lote/validade/qualidade, rendimento, serviço, UM, fornecedores, transferências internas, custeio multinível, margem por item e condições documentais. No commit 7577246, demonstrações e testes de auditoria de perdas, manutenção/setup diário, workspace ativo, escala, Oráculo, acesso CLI, duas filiais e recuperação condicional passaram; estresse teve sete testes aprovados e uma falha de comparação de ordem, corrigida e aguardando reteste. Ollama qwen-otimizado real: local_selection, 1 chamada, 1171 tokens de entrada e 17 de saída, 34,985 s da etapa. Não é otimização global nem sistema homologado. 
Validação acumulada: [VALIDATION.md](protheus_mvp/VALIDATION.md), comando único no diretório protheus_mvp:
    python -B validate_all.py
Para Codex: [FORJA_SPECS.md](FORJA_SPECS.md), [FORJA_MASTER_PLAN.md](FORJA_MASTER_PLAN.md), [AGENTS.md](AGENTS.md), [matriz industrial](protheus_mvp/INDUSTRIAL_TEST_MATRIX.md). Front-end atual é bancada descartável. UI comercial, integração fiscal, segurança web, corpus completo, integração econômica de rede/recuperação e pacote POC seguem pendentes.

## Executar (Windows CMD, Python 3.10+)
    cd protheus_mvp
    python -B -m unittest discover -v
    python -B procurement_demo.py empresa_a
    python -B procurement_demo.py empresa_b
    python -B financial.py empresa_a --demo
    python -B financial.py empresa_b --demo
    python -B lot_tradeoff.py demo
    python -B benefits.py demo

Bancada local opcional: python -B decision_center.py (http://127.0.0.1:8501, Ctrl+C encerra). Não expor na rede. Dados temporários e fictícios; drivers de conectores reais são opcionais (requirements-connectors.txt). Não executar scripts destrutivos, não mexer em Nexus/Ollama.

## Documentação oficial do projeto
- [Especificação normativa e arquitetura](FORJA_SPECS.md): objetivo, contratos, regras, dados, módulos, critérios de aceite e trabalho para Codex.
- [Roadmap vivo](FORJA_MASTER_PLAN.md): ordem, dependências, estado e gates.
- [Instruções para agentes de código](AGENTS.md).
- [Base e comandos](protheus_mvp/README.md).
- [Matriz industrial](protheus_mvp/INDUSTRIAL_TEST_MATRIX.md).
- [Compras](protheus_mvp/PROCUREMENT.md), [trade-offs](protheus_mvp/LOT_TRADEOFF.md), [financeiro](protheus_mvp/FINANCIAL.md), [caixa](protheus_mvp/CASHFLOW.md), [ROI](protheus_mvp/BENEFITS.md), [sincronização](protheus_mvp/SYNCHRONIZATION.md), [banco](protheus_mvp/DB_CONNECTORS.md), [API](protheus_mvp/API_CONNECTOR.md).

## Contrato da POC
Desenvolver e testar integralmente o MVP com dados sintéticos antes da apresentação. Meta: instalar o produto já funcional, configurar conexão autorizada, perfil/dicionário, políticas e cadastros complementares, validar extração e iniciar análises sem programar novos motores durante a POC. Não significa compatibilidade automática com qualquer customização nem dispensa homologação do cliente. Dados desconhecidos bloqueiam o cálculo afetado; a ferramenta informa o que falta. A POC prova aderência e benefícios reais com evidência, não é fase para inventar regras fundamentais. Sem escrita ERP, sem segredos ou dados reais no Git.

Entrega: planilha por tabela e fonte FORJA, justificativa por campo, chaves/cardinalidade, fluxos técnicos e executivos, critérios de aceite; apresentação CEO/COO/CFO/CTO com demonstração funcional e antes/depois fictício claramente identificado.

## Entregas em validação local após a referência de 208 testes
- [LOT_INVENTORY.md](protheus_mvp/LOT_INVENTORY.md): FEFO, lotes e qualidade no MRP/triagem, variantes Alfa/Beta. Demos: python -B lot_demo.py empresa_a e empresa_b.
- [SUPPLIER_PORTFOLIO.md](protheus_mvp/SUPPLIER_PORTFOLIO.md): quatro bancos integrados adicionais com novos SKUs, comparação limitada de fornecedores. Demo: python -B industrial_integrated.py all.
- 236 testes previstos no conjunto, ainda não confirmados. A seção de estado acima descreve a última evidência confirmada, não a totalidade dos módulos publicados. Sem mudança de frontend.

- [MANUFACTURING_YIELD.md](protheus_mvp/MANUFACTURING_YIELD.md): rendimento e quantidade bruta/boa no MRP/triagem, demos python -B yield_demo.py empresa_a e empresa_b. Oito testes novos previstos.

Validação parcial: demos lot_demo e yield_demo executadas com sucesso em Alfa/Beta; gerador industrial corrigido após erro de quantidade de placeholders em SB1. Reexecutar industrial_integrated.py all e a suíte de 236 testes antes de avançar.

Validação local no commit 8920603: 236 testes OK em 30,038 s; quatro bancos industriais executados. Nova entrega [COMMERCIAL_SERVICE.md](protheus_mvp/COMMERCIAL_SERVICE.md), demo python -B service_demo.py all, 246 testes previstos (10 novos, não executados).

Revisão da trilha comercial: 247 testes previstos (11 novos desde 236 confirmados); atendimento por item reconciliado com saldo diário antes do caixa.

Validação 14aa700: 247 testes OK (25,624 s) e quatro demos de compromissos comerciais. Nova entrega [UNIT_CONVERSION.md](protheus_mvp/UNIT_CONVERSION.md), demo python -B unit_demo.py all, 257 testes previstos, ainda não executados.

Validação b04c710: 257 testes OK em 24,453 s, unit_demo all equivalente em Alfa/Beta. Nova entrega [TRANSFER_PORTFOLIO.md](protheus_mvp/TRANSFER_PORTFOLIO.md), demo python -B transfer_demo.py all; 265 testes previstos. Transferência condicional na mesma filial, não multi-filial.

Validação 8acdaa0: 265 testes OK em 19,991 s; transfer_demo all executado. Nova entrega [ECONOMIC_PORTFOLIO.md](protheus_mvp/ECONOMIC_PORTFOLIO.md), comparação conjunta de alternativas e piso de caixa, demo python -B economic_demo.py all. 273 testes previstos, ainda não executados.

Validação b178191: 273 testes OK (30,491 s), economic_demo all e Alfa sem caixa executados (108 combinações; fronteira vazia com caixa zero). Nova entrega [LOT_COSTING.md](protheus_mvp/LOT_COSTING.md), demo python -B lot_cost_demo.py all, 281 testes previstos, ainda não executados. Valoração por lote é projetada e não CMV real.

Validação 13505dc: 281 testes OK em 31,990 s e lot_cost_demo all (72 cenários). Nova entrega [MANUFACTURING_COSTING.md](protheus_mvp/MANUFACTURING_COSTING.md), demo python -B manufacturing_cost_demo.py all, 289 testes previstos, ainda não executados. Custeio multinível e margem por item projetados; não contabilidade real.

Validação 6aba132: 289 testes OK em 25,964 s; manufacturing_cost_demo all (72 cenários). Nova entrega [DOCUMENT_FINANCE.md](protheus_mvp/DOCUMENT_FINANCE.md), demo python -B document_finance_demo.py all; 297 testes previstos, não executados. Preço e parcelas por documento, conciliação de receita firme projetada e caixa; não é conciliação fiscal automática.

Validação be88312: 297 testes OK em 24,979 s e document_finance_demo all (72 cenários). Nova entrega [INDUSTRIAL_LOSSES.md](protheus_mvp/INDUSTRIAL_LOSSES.md), demo python -B industrial_loss_demo.py all; 306 testes previstos, ainda não executados. Auditoria de desvios históricos, não ROI realizado nem extração contábil automática.

Nova entrega [RESOURCE_POLICY.md](protheus_mvp/RESOURCE_POLICY.md): manutenção diária e setup sequencial adicional, demo python -B resource_demo.py all. 314 testes previstos desde 297 confirmados (306 após perdas, +8); execução acumulada pendente por opção do usuário.

Nova entrega [STRESS_TESTING.md](protheus_mvp/STRESS_TESTING.md): choque de demanda, fornecedor, máquina e combinado sobre plano congelado, demo python -B stress_demo.py all. 322 testes previstos (297 confirmados, 25 novos acumulados).

Nova entrega [ACTIVE_WORKSPACE.md](protheus_mvp/ACTIVE_WORKSPACE.md): versão ativa com cadastros arquivados, verificação e recálculo, sem fallback para demo. 327 testes previstos desde 297 confirmados; execução acumulada pendente.

Nova entrega [SCALE.md](protheus_mvp/SCALE.md): banco SQLite de escala com 1006 SKUs por empresa por padrão e otimizações de índices; demo python -B scale_demo.py all --pares 500. 332 testes previstos, execução acumulada pendente.

Nova entrega [ORACLE_LOCAL.md](protheus_mvp/ORACLE_LOCAL.md): base inicial TOTVS e FORJA, especialistas determinísticos, seleção de evidências por Ollama opcional, autenticação CLI por empresa e memória escopada. 340 testes previstos, não executados. Demo python -B oracle_local.py empresa_a "estoque e compras MP-RES" --demo.

Nova entrega [BRANCH_NETWORK.md](protheus_mvp/BRANCH_NETWORK.md): dois planejamentos independentes com transferência rastreada e proteção do cedente, demo python -B branch_demo.py. 345 testes previstos, não executados; rede global e fiscal ainda abertas.

Nova entrega [QUALITY_RECOVERY.md](protheus_mvp/QUALITY_RECOVERY.md): recuperação condicional de quarentena com capacidade reservada, refugo e validade, demo python -B quality_recovery_demo.py all. 351 testes previstos, execução acumulada pendente.

[VALIDATION.md](protheus_mvp/VALIDATION.md): executor único validate_all.py, 354 testes previstos; sem execução nesta rodada.

Evidência 25/12/2026: benchmark sintético de 1006 SKUs por empresa, 90 dias, 4 cenários, tempos de cálculo 5,800 s Alfa / 6,306 s Beta (segunda execução). Não é SLA. Correção de comparação MTO por multiset de SKU/data/pedido/quantidade preserva duplicatas; motor inalterado. Reexecutar `python -B -m unittest discover -v` para fechar o gate.

25/12/2026 — Nova fatia [FISCAL_RECONCILIATION.md](protheus_mvp/FISCAL_RECONCILIATION.md): valida automaticamente saldos não faturados vs extrato de NF/item e título/parcela/baixa, integrado opcionalmente ao motor econômico. Não extrai automaticamente SD1/SD2/SE1/SE2 nem apura tributos; exige extrato normalizado completo e homologado. 8 testes novos previstos, 362 acumulados; 353/354 aprovados no último log, correção de ordenação pendente de reteste. Demo incluída em validate_all.py.

25/12/2026 — [ACQUISITION_VALUE.md](protheus_mvp/ACQUISITION_VALUE.md): custo de aquisição separado de valor a pagar, por PC, SKU e cotação, com ponte financeira e preservação de custeio/margem. Não apura tributos nem realiza créditos fiscais. 6 testes novos previstos (368 acumulados), execução pendente. Demo no executor acumulado. Conciliação fiscal anterior e correção de ordenação ainda aguardam reteste.

25/12/2026 — [DECISION_REGISTRY.md](protheus_mvp/DECISION_REGISTRY.md): proposta econômica calculada e versionada, parâmetros arquivados, SHA256, autorização por empresa/papel, revisão humana segregada e gate de versão/viabilidade/fronteira. Sem execução ERP, assinatura externa ou segurança web. 5 testes novos previstos, 373 acumulados; execução pendente. Demo no executor acumulado.

25/12/2026 — RECOVERY_FINANCE.md: custeio de recuperação, valor de origem, refugo, conversão, caixa incremental e fronteira econômica isolada, sem combinar transferências/cotações; 5 testes previstos (378 acumulados), sem execução. Não é contabilização nem liberação de qualidade.

25/12/2026 — BRANCH_FINANCE.md: comparação econômica de duas filiais, custo de origem preservado, eliminação do valor interno em balanço gerencial, frete uma vez e pisos de caixa separados. Não é consolidação contábil, fiscal ou rede global. 5 testes novos previstos, 383 acumulados. Sem execução; 353/354 efetivamente aprovados no log anterior e correção pendente de reteste. Recuperação financeira e rede adicionadas ao executor acumulado.

25/12/2026 — SX3_CATALOG.md: extrato de metadados SX3 da instalação ligado a empresa, corte, versão e perfil, auditoria de cobertura por campo e vínculo explícito, físico/virtual/local/derivado. Sem inferência automática ou leitura direta de SX3; 6 testes novos previstos (389 acumulados), execução pendente. Base inicial ampliada com referência oficial SX3.

25/12/2026 — ORCHESTRATION.md: orquestração sequencial de 11 especialistas permitidos, até 10 por consulta, status e avisos independentes, escopo e papéis, telemetria local, uma chamada Ollama opcional que destaca IDs sem ocultar evidências. SX3 e catálogo inicial ampliado (24 cartões). 8 testes novos previstos (397 acumulados), execução pendente; último log 353/354, correção pendente de reteste. Sem autonomia, RAG semântico integral ou segurança web. Executor acumulado inclui demonstração determinística e teste real opcional do orquestrador.

25/12/2026 — SERVICE_API.md: primeira API HTTP exclusivamente loopback, sessões voláteis, validação Host/Origin/CSRF, autorização por empresa/papel a cada requisição, contexto financeiro fixado à versão, endpoints de estoque/MRP/Oráculo/financeiro/propostas, reautenticação para publicar/revisar. Não é backend remoto de produção, não possui TLS/MFA, não expõe todos os motores. 10 novos testes previstos (407 acumulados); execução pendente. Demo HTTP no executor; interface comercial preservada.

25/12/2026 — WEB_INTERFACE.md: primeira interface comercial local com identidade de forja, login, central industrial, estoque/MRP, compras, produção, capacidade, finanças, decisões e Oráculo, integridade e versão. API /operations paginada, assets locais e CSP; demo isolado web_app_demo.py com senha temporária e indicação de dados fictícios. Bancada anterior preservada. 5 novos testes HTTP previstos (412 acumulados), ainda não executados; validação real de navegador pendente. Backend loopback somente, sem TLS/MFA e sem cobertura de todos os motores. Não é POC homologada. Próximo gate: validar regressão acumulada, demo e browser; corrigir falhas, completar requisitos/fluxos/apresentação e pacote de implantação.

### Abrir a nova FORJA localmente
No diretório `protheus_mvp`: `python -B web_app_demo.py` (ou `python -B web_app_demo.py --modelo qwen-otimizado`). Acesse http://127.0.0.1:8765, use empresa_a ou empresa_b, usuário administrador e a senha temporária exibida no terminal. Ctrl+C encerra a demo. Nunca expor HTTP local à rede.

25/12/2026 — FUTURE_RESERVATION.md: proteção opt-in do saldo atual para pedidos obrigatórios futuros, com shelf e lote, sem antecipar embarque ou duplicar reserva; triagem de OP e atendimento opcional respeitam saldo livre. Conservadora, sem crédito de entradas futuras nem otimização global. 7 testes novos previstos (419 acumulados), validação pendente. Interface/design não alterados; UX/UI será trabalhado pelo usuário no Codex, teste visual no final.

25/12/2026 — PREMISES_REGISTRY.md: revisões de premissas por empresa/versão, validação de contratos e cálculo, SHA256, publicação CAS com autor/motivo, histórico e opção de consumo pela API. Proposta vinculada à revisão não pode ser aprovada se substituída. 6 testes novos previstos (425 acumulados); execução pendente. Sem alteração de design/UI. Não é transação distribuída ou assinatura digital.

25/12/2026 — FISCAL_SOURCES.md: três projeções fiscais mapeadas no mesmo snapshot, extração pelos conectores de layout, conciliação automática na cópia, bloqueio econômico se fonte opt-in falhar e preservação do planejamento operacional. Requer views/projeções e chaves homologadas; não é leitura nativa universal ou apuração tributária. 6 testes novos previstos (431 acumulados); execução pendente. Design/UI preservados; UX/UI pelo usuário no Codex.

25/12/2026 — Marco validado pelo log local forja-validacao-20261225-144132-425398.log: 437/437 testes em 97,760 s; 38/38 etapas (36 determinísticas + 2 Ollama real) com código de saída 0; soma dos tempos 228,398 s. Python 3.12 Windows. Orquestrador local_selection, 1 chamada, 1135 tokens de entrada/17 de saída, 37,312 s; Oráculo local_selection, 1 chamada, 1171/17, 31,978 s. Referência de código cf5f3b984480a0a54f7ae0dbd58d055d2f071022 (último commit solicitado; log não contém SHA). Corrigida e retestada regressão de ordenação. Nenhum dado real, homologação de ERP, SLA, teste visual de navegador ou garantia geral de IA. CI hospedada ainda sem log/etapas; validação comprovada é local. A evidência registra somente agregados, não copia caminho de usuário ou log privado para o repositório público.

25/12/2026 — DEMAND_FORECAST.md: previsão diária opt-in com histórico irrestrito e completo, quatro modelos, seleção temporal sem uso do holdout, WMAPE/BIAS/MAE/FVA vs naive e prévia explícita de complemento no MRP sem alterar pedidos, ERP ou UI. MTO preserva demanda firme. Não há extração automática da série nem publicação/autorização comercial; 8 testes novos previstos (445 acumulados), ainda não executados. Executor acumulado agora prevê 39 etapas com Ollama.
