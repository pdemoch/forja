# FORJA — Contrato de homologação do piloto

Escopo: camada de decisão exclusivamente Protheus; leitura autorizada, sem alteração no ERP. Nenhum campo candidato é promessa de existência em release, nem resultado sintético é validação de cliente. Primeiro escolher uma empresa/filial lógica, horizonte, armazéns, família de produtos e data-base; incluir insumos multinível e carteira real do escopo. Cliente nomeia responsáveis de TI, PCP, compras, comercial, qualidade e finanças. Aprovação por evidência, não por apresentação.

## Requisitos de integração
1. Inventário de fontes: Oracle/SQL Server somente sobre visões mapeadas autorizadas, API HTTPS de snapshot conforme API_CONNECTOR.md, ou bundle/SQLite. Validar corte consistente, credencial somente leitura, timeout, segregação, TLS quando aplicável, política de retenção e credenciais fora do código. Não afirmar que toda API padrão Protheus segue nosso contrato.
2. Exportar matriz do perfil: python -B requirements_matrix.py --perfil config/empresa_a.json --destino matriz_alfa.csv (exemplo fictício). O cliente usa seu perfil, não o perfil Alfa. O catálogo de referência inclui campos que não são exigidos em todas as configurações; a exportação lista exatamente colunas de leitura do layout ativo, inclusive filtros. Importar CSV como texto preservando zeros. Campo físico preenchido pelo perfil é candidato, não homologação. Valores ausentes não são zeros.
3. TI valida SX2/SX3/release, aliases, tipos, precisão, filiais compartilhadas, exclusão lógica, unidades, chaves e granularidade. Projeções MVP_* são derivadas/locais, nunca campos nativos obrigatórios. Registrar vínculo e regra de derivação, exemplo, evidência, responsável, data e status em cópia da matriz. Chaves de documento real podem precisar de série, tipo, fornecedor/cliente e loja: projetar identidade canônica inequívoca antes da extração. Não juntar apenas número do documento.
4. Homologar parâmetros e complementos: tipo SKU, armazéns, lead, segurança, MOQ/múltiplo, estratégia, status, calendário, roteiros/alternativas, qualidade, prioridades, prazo residual, condições comerciais e financeiras, custos e fontes. Ver DEMAND_FORECAST.md, PLANNING_RISK.md, FISCAL_SOURCES.md, PREMISES_REGISTRY.md e SX3_CATALOG.md. Histórico de demanda irrestrita e coorte de prazos são contratos separados; não inferir de faturamento sem correção de ruptura. Projeções fiscais devem ser completas e conciliadas, sem dupla contagem de pedidos/NF/títulos.
5. Atualizar versão ativa; comprovar integridade e data-base; bloquear ausência de dados obrigatórios; manter versão anterior explícita em falha, nunca fallback sintético. Uma filial física por alias, compartilhamento em branco explicitamente configurado. Rede multi-filial é cenário limitado separado.

## Critérios de aceite (a registrar por cenário)
| ID | Evidência | Responsável | Aceite proposto |
|---|---|---|---|
| P01 | Log de leitura, usuário, escopo, manifestos e hashes | TI | Nenhuma escrita ERP; isolamento e corte confirmados |
| P02 | Matriz, SX3 e exemplos reconciliados | TI + áreas | 100% dos campos obrigatórios do perfil homologados ou módulo explicitamente desabilitado |
| P03 | SB2/SB8 por SKU/local/lote | Logística/qualidade | Saldos reconciliados na UM base; exclusões e vencidos segregados |
| P04 | SC5/SC6/SC4, pedidos e forecast por dia | Comercial/PCP | Pedidos firmes preservados; sem dupla contagem; zeros documentados |
| P05 | BOM/OP/SD4 e cálculo manual independente | PCP/engenharia | Consumo e saldo remanescente conciliados; nenhum empenho duplicado |
| P06 | SC1/SC7/SD1 e datas de aquisição | Compras | Quantidades abertas reconciliadas; hipóteses não rotuladas firmes |
| P07 | Recurso/turno/calendário e triagem | PCP | Sem carga superior à disponibilidade; bloqueios explicados |
| P08 | Casos de FEFO/shelf e qualidade | Qualidade | Nenhum consumo indevido de lote bloqueado/vencido |
| P09 | Custeio, títulos, caixa, margem e CCC | CFO/controladoria | Ponte por documento ou premissa declarada; divergências tratadas; sem dupla contagem |
| P10 | Alternativas, riscos, aprovação e logs | PCP/CFO | Referência e hipóteses reproduzíveis; não aprovar opção inelegível |
| P11 | Oráculo, acesso cruzado e falha do modelo | CTO | Evidência rastreável; nenhuma ação ERP; falha IA não impede motores |
| P12 | Teste de falha de sincronização e restauração offline | CTO | Versão íntegra preservada; recuperação em destino isolado e revalidação |
| P13 | Benchmark no hardware e volume acordados | CTO | SLA/RPO/RTO definidos antes do teste, medidos e aprovados; sem promessa prévia |
| P14 | Fluxo operacional de ponta a ponta e browser | Operadores | Usuários executam tarefas acordadas e distinguem hipótese de compromisso |
| P15 | Comparação com planejamento atual e benefício | CEO/COO/CFO | Baseline congelada, método e responsáveis; ganho só após evidência de execução |

Para cada caso: ID, versão operacional, hash de perfil/motor/premissas, escopo, dado de entrada, expectativa independente, resultado, tolerância acordada antes do teste, status (pendente/aprovado/reprovado/não aplicável com motivo), evidência privada e aprovador. Não compensar falhas críticas com média de aprovação. A POC não é implantação em produção. Segurança remota (TLS, identidade/MFA, revisão externa), proteção de dados, interface definitiva e homologação real continuam gates separados.

## Entrega para o Codex
Preservar API e motores. UX/UI deve mostrar versão, origem, data-base, status, unidade, limitações, evidência e trilha de aprovação. Não esconder falhas ou fabricar disponibilidade. Validar navegador somente depois de congelar interfaces e regras. A entrega executiva deve separar exposição, projeção, benefício verificado, custo do programa e ROI.
