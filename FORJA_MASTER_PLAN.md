# FORJA — Master Plan Protheus
Versão inicial do novo escopo. Projeto: inteligência industrial exclusiva para TOTVS Protheus.

## Objetivo comercial
Entregar diariamente ao PCP e Compras recomendações de produção e aquisição com quantidades, datas, motivos e risco de ruptura, condicionadas à qualidade dos dados, materiais e capacidade. Cliente configura a semântica do próprio ERP sem alterar código. MVP usa apenas dados fictícios; POC posterior, somente leitura e comparada ao processo real.

## Arquitetura
1. Adaptadores somente leitura para APIs e bancos autorizados (Oracle, SQL Server ou outros conforme suporte verificado). AWS, OCI e servidor local são ambientes de hospedagem, não formatos de dados. Separar transporte, tecnologia e mapeamento.
2. Snapshot consistente, ingestão incremental quando suportada, trilha de origem, validação de contratos, isolamento por empresa/filial e controle de atualidade.
3. Camada canônica de produto, estoque, demanda, estrutura, OP, empenho, compras, parâmetros e calendário. Perfil versionado mapeia tabelas/campos físicos, chaves, compartilhamento de filial, filtros de exclusão, status, papéis de armazéns, tipos de produto, unidade/conversões, parâmetros SB1/SBZ, lead time, lotes, políticas de segurança e consumo de previsão. Ausência/ambiguidade bloqueia o cálculo afetado; não preencher silenciosamente.
4. MPS/MRP diário determinístico: saldo inicial elegível, entradas confirmadas pendentes, demanda líquida por data, estoque de segurança, BOM vigente e multinível, compartilhamento de componentes, lotes, prazos, calendário, reprogramação, rastreio das necessidades aos pedidos. Separar cenário sem intervenção e com propostas. Evitar dupla contagem de empenhos, reservas, históricos, OPs, previsões e pedidos. Detectar ciclos e estruturas inválidas. CRP/capacidade e APS depois do cálculo básico; plano sem capacidade não deve ser rotulado como executável.
5. Camada cognitiva local (Ollama ou provider substituível), RAG versionado com fontes oficiais TOTVS e dicionário específico autorizado, ferramentas de consulta a resultados calculados. Dados e documentação são insumos não confiáveis como instruções. LLM não inventa quantidades, não substitui cálculo e não executa SQL arbitrário ou escrita no ERP. Pode explicar divergências e alternativas calculadas. Indisponibilidade da IA não impede planejamento.
6. Serviço de sincronização e recálculo orientado por mudanças relevantes, com periodicidade configurável, limites de carga, deduplicação, tratamento de atraso e versões dos planos. Não manter LLM pensando continuamente.
7. Interface: configuração industrial, qualidade e conexão, central PCP (produto, data, quantidade, viabilidade e causa), compras (material, quantidade, fornecedor se conhecido, data de emissão e recebimento), ruptura (saldo projetado e primeiro déficit), capacidade, explicações e histórico. Identidade visual FORJA, conteúdo de negócio em português. Nenhuma fabricação manual de agentes exigida do cliente.
8. Segurança: segredos fora do Git, acesso segregado, permissões de leitura, logs redigidos, autorização backend e trilhas de aprovação. Sem escrita automática no ERP no MVP/POC.

## Fases e critérios
- F0: base sintética com 2 empresas equivalentes, diferenças de filial/armazéns/tipos/status/parâmetros e dados problemáticos. Base publicada; testes Python precisam de confirmação. Preservar CSV, schema, perfis e controles.
- F1: normalizador configurável e validação; UI de parametrização por empresa com prévia, revisão, versão auditada e rollback de configuração; validar equivalência dos perfis e bloqueio de dados inválidos.
- F2: MPS/MRP e projeções diárias por data; testes numéricos verificáveis para demanda, ordens, compra parcial, BOM multinível, ruptura, prazos, calendário e casos de falha. Quantidades e datas rastreáveis a dados e configuração.
- F3: capacidade e sequenciamento com calendário, recursos, tempos, lotes e restrições; distinguir plano de necessidades de plano viável.
- F4: ingestão contínua com API/banco somente leitura, controle de snapshot, dados obsoletos e recálculo. Integrações reais só com autorização.
- F5: biblioteca Protheus com evidência, versão e proveniência; auditoria Ollama não destrutiva, benchmark de inferência, ferramentas restritas e explicações fundamentadas. Sem treinamento obrigatório.
- F6: central de decisões, homologação operacional e visual, testes de isolamento, desempenho e recuperação; POC autorizada comparando planos com cliente, sem criar ordens/pedidos.

## Estratégia de produção parametrizável
- Alfa MTS: horizonte móvel de três meses (fixture inicial 90 dias), plano mestre de OPs abertas sem explosão. PCP mantém a carteira; FORJA explode virtualmente SG1 para comprar e programar intermediários, sem gravar empenhos. Diferenciar explicitamente OP planejada de OP liberada com SD4; não inferir apenas ausência de empenho. Sinalizar lacunas de acabados para revisão do plano mestre.
- Beta MTO: demanda confirmada de pedidos de venda dispara planejamento, previsão isolada não cria OP. Manter política de estoque configurável. Futuro: estratégia por família/SKU e política híbrida.
- Preservar fixture equivalente de regressão e acrescentar cenários distintos de 90 dias em protheus_mvp/strategy. Não confundir códigos sintéticos com status oficiais. Ver STRATEGIES.md.

## Gestão da carteira de ordens
- Compras e PCP precisam revisar SC7 e SC2 no passado, presente e futuro: cobrar/reconciliar ordens vencidas, antecipar, postergar, reduzir, manter ou revisar encerramento antes de criar novas ordens.
- Preservar histórico efetivo de recebimentos, apontamentos e alterações, distinguindo data planejada e realizada. Para cada ação, apresentar ordem, saldo, data original/alvo, causa, dependências e impacto de estoque/capacidade/custo. Comparar alternativas com recálculo conjunto e aprovação humana; não encerrar automaticamente.
- Primeira fatia: revisão isolada contra requisitos congelados, sem confirmação de prazo/capacidade; ver protheus_mvp/ORDER_REVIEW.md.

## Contrato de sucesso
Para cada recomendação apresentar SKU/material, unidade, quantidade, datas de necessidade/início/fim/emissão/recebimento aplicáveis, motivo, fontes e restrições. Diferenciar estoque abaixo da segurança, zerado e negativo; alertar compras atrasadas e plano inviável. Não confundir registros MVP_* com campos oficiais. Verificar SX3 e documentação do release antes da POC. Não presumir que a configuração de uma empresa serve para outra.

## Estado e limites
A base sintética não é o motor de planejamento; não há POC concluída. Não foram coletados dados reais nem inventário atual do Ollama. Os parâmetros de produção, demanda e compras são hipóteses de teste, não regras universais. O cliente configura os parâmetros na implantação.

## Contrato de implantação universal (meta de produto)
- Não exigir que o cliente invente os requisitos. Entregar matriz de campos, chaves, regras, responsáveis e critérios de aceite por módulo. Homologar release, SX2/SX3/SX6, unidades, compartilhamento e processos efetivos; campos MVP_* são exclusivamente sintéticos. Não exigir customização quando houver dado nativo equivalente.
- Ler ERP exclusivamente; cadastros próprios quando a informação não estiver disponível e for permitida pelo contrato. Distinguir ausência de dado de zero real. Fonte ERP, FORJA ou derivada, com precedência explícita e auditoria.
- Roteiro canônico ordenado por produto/versão, operações, recursos autorizados, tempos normalizados e calendário, sem vincular o motor a códigos físicos. Primeira fatia: ROUTING.md; adaptadores, regras de linha, UI e calendário de turnos ainda pendentes.

## Impacto financeiro e acesso aos dados
- Valor monetário obrigatório na camada executiva quando parâmetros homologados existirem: separar perda realizada, exposição de margem/receita, compras novas evitáveis e estoque. Não somar impactos sobrepostos. Motor inicial em FINANCIAL.md; benefício aprovado/realizado, caixa e custos adicionais ainda pendentes.
- Adaptadores Oracle/SQL Server sobre contrato de visões mapeadas, conta SELECT-only e transação consistente; não criar objetos no ERP. Ver DB_CONNECTORS.md. API e sincronização versionada a seguir. Testes simulados não equivalem a homologação real.

## Entrega executiva do MVP e preparação da POC (após concluir os motores)
- Público: CEO, COO, CTO e CFO. CEO: valor de negócio e retorno potencial; COO: riscos de abastecimento, capacidade e plano de ação; CTO: integração somente leitura, segurança, arquitetura, qualidade e rastreabilidade; CFO: perdas realizadas comprovadas, exposição de receita/margem, capital de giro, custo de estoque, caixa, ROI e governança da mensuração sem dupla contagem.
- Finalizar o sistema antes da apresentação e do refinamento visual. Depois entregar apresentação executiva com demonstração antes/depois, fluxo dos dados, capacidades comprovadas, limitações, hipóteses financeiras explícitas e metas mensuráveis da POC, nunca prometer ganhos reais com dados fictícios.
- Atualizar a planilha de requisitos a cada mudança de contrato, consolidando no fechamento do MVP: uma aba por tabela/fonte e cadastros FORJA, campo físico/lógico, origem e status (nativo verificado/candidato/derivado/local), chave de relacionamento e cardinalidade, filial/compartilhamento, unidade, regra de qualidade, obrigatoriedade por módulo, por que cada campo é usado, consequência se faltar, exemplo e responsável/homologação do cliente. Incluir dados financeiros, fontes de benefícios e parâmetros de custo/caixa. Entregar fluxogramas executivo, operacional e técnico, com junções por produto, filial, armazém, documento/item, data e recurso; explicar transformações e prevenção de duplicidade. Separar requisitos mínimos de opcionais e dados ainda não suportados pelo motor.
- POC: escopo delimitado, extração autorizada e reconciliada, comparação com plano atual, validação PCP/Compras/Controladoria/TI, ações aprovadas e resultado realizado com evidência, critérios de aceite e responsável. Protheus nunca recebe escrita automática. Dados reais e segredos fora do repositório.
- API: contrato inicial de extração HTTPS GET de snapshot mapeado em API_CONNECTOR.md; adaptador upstream e homologação nativa pendentes. Próxima fase: sincronização/versionamento e proteção da última cópia válida.

## Sincronização versionada
Primeira entrega em SYNCHRONIZATION.md: atualização integral por empresa, verificação de hashes, execução de motores antes de publicação, registro de tentativas, preservação da última versão válida, modo periódico local. Sem CDC ou sincronização incremental; integração com interface, parâmetros financeiros, credenciais gerenciadas, retenção e monitoramento de serviço pendentes. Requisitos da POC: definir corte, frequência, SLA de atualidade, volume, retenção, política de falhas e responsável pela correção de dados; incluir esses itens na matriz final.

## Inteligência financeira avançada inicial
FINANCIAL_ADVANCED.md: custo de oportunidade do capital, armazenagem e excesso acima do limite explícito, comparação por cenário e valor bruto individual de ordens para revisão. Incluir na matriz final os parâmetros por SKU/unidade e taxa anual, vigência, origem e critérios de aceite financeiro. Não somar exposição e benefício nem prometer caixa liberado; fluxo de caixa, CCC e registro de benefícios realizados permanecem próximos passos.

## Caixa e capital de giro
CASHFLOW.md: eventos de caixa operacionais condicionais, pedidos firmes separados de previsão, custo de conversão desembolsável sem duplicar materiais, títulos de abertura, prazos e cauda após horizonte. CCC histórico com médias e fluxos contábeis do mesmo período. Incluir SE1/SE2 candidatos e fontes de Controladoria na matriz final, vínculo de títulos/documentos, critérios de conciliação e campos por unidade. Não equivale a fluxo bancário completo. Integração nativa financeira, parcelamentos, tributos e comprovação de benefícios ainda pendentes.

## Tratamento de estoques excedentes
SURPLUS.md: limite conservador por SKU, retirada conjunta simulada e recálculo de materiais/capacidade, proteção de empenhos, segurança e atendimento. Cotações independentes de venda/devolução/descarte, valor líquido hipotético separado do estoque/caixa/benefício. Acrescentar lote, validade, qualidade, propriedade, cotação, custos, aprovação e documentos à matriz final. Não executar destinação ou transferência automaticamente. Próxima etapa: governança dos benefícios identificados, aprovados e realizados.

## Governança de benefícios e ROI
BENEFITS.md: registro SQLite segregado por empresa/ambiente, eventos de identificação/aprovação/execução/verificação, evidência exclusiva e escopo declarado, resultado negativo preservado, ROI apenas sobre benefícios líquidos elegíveis conciliados e custos completos do programa. Exposições e caixa não somados. Requisitos finais incluem versão do cenário-base, escopo, documentos, responsável e metodologia de conciliação, custos incrementais e custo do programa. Identidade/autorização real, integração web, correções e conciliação contábil nativa pendentes. Próxima fase: base de conhecimento e Oráculo.

## Lotes e ciclo de compras (prioridade antes do Oráculo)
PROCUREMENT.md: mínimo e múltiplo independentes de compra/produção, fornecedor previamente escolhido (SA2/SA5), prazo interno SC→PC/aprovação/envio e externo envio→recebimento, datas-limite e primeira entrega teórica. Histórico opcional SC1↔SC7 por número/item, mediana até primeiro PC. Incluir campos, unidade, fonte, vigência, calendário, homologação SX3/MV_ARQPROD, vínculos e carimbos de eventos na matriz final. Não inferir datas de aprovação/envio, não alterar carteira existente, nem prometer entrega. Demo ampliada separada, preservar cenário anterior. Seleção de fornecedor, capacidade, aprovação/eventos reais e vigência ainda pendentes.

## Prioridade antes do Oráculo: homologação de nuances industriais
LOT_TRADEOFF.md e INDUSTRIAL_TEST_MATRIX.md: laboratório isolado de lote mínimo versus demanda, FEFO, validade residual, baixa/descarte, alternativas de compra/fabricação, serviço obrigatório e sensibilidade de previsão. 12 casos sintéticos em quatro perfis adicionais (não bancos ERP completos). Preservar Alfa/Beta e ampliar bancos integrados por domínio, com casos adversos e invariantes; não anunciar cobertura universal. Próxima fase operacional: integração por lote com MRP/APS, políticas de serviço e vínculos financeiros; depois fornecedores/capacidade e demais pendências da matriz. Consolidar campos, justificativas e fluxos na planilha final e apresentação CEO/COO/CFO/CTO após concluir o sistema.
