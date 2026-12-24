# FORJA Protheus — Bases e motores sintéticos

Planejamento industrial exclusivo Protheus. Este diretório contém bases, motores e testes do MVP. Não contém dados reais, credenciais ou POC homologada. A descrição dos controles abaixo refere-se às fixtures originais de 30 dias; strategy/ amplia para 90 dias. Consulte ../FORJA_SPECS.md e ../FORJA_MASTER_PLAN.md para o estado corrente.

## Como executar

Python 3.10+ (somente biblioteca padrão):
```powershell
cd protheus_mvp
python build_db.py empresa_a
python build_db.py empresa_b
python -m unittest -v test_fixture
```
Gera dois bancos SQLite isolados e não sobrescreve arquivos existentes. CSVs são a fonte reproduzível. Não conectar diretamente ao ERP, nem importar estes CSVs no Protheus. Datas YYYYMMDD, códigos textuais (preservar zeros), exclusão lógica D_E_L_E_T_. Snapshot hipotético 04/01/2027; horizonte 30 dias. Cada empresa possui os mesmos seis SKUs, mas filial, armazéns, tipos e status diferentes. A usa parâmetros SB1, B usa SBZ.

## Configuração por empresa

O JSON em config/ define as fontes e campos de cada tabela, filial, exclusão lógica, papéis dos armazéns, tipos dos itens, estados elegíveis, origem de parâmetros e políticas. O normalizador por perfil já existe; a interface provisória oferece alguns complementos, não um editor completo de perfis. Na próxima etapa, a UI deverá permitir editar e validar cada mapeamento, simular impacto, publicar versão auditada e bloquear ausência/ambiguidade. O adaptador de ingestão não deve ter condições por empresa. A configuração real deve considerar compartilhamento por tabela, chaves, campos customizados, unidades, vigências, estados, fuso, calendários e regras de reservas; não presumir que nomes ou códigos de demonstração valem para o ERP.

## Tabelas e finalidade

- SB1 produtos, SB2 saldos, SG1 estruturas multinível, SC2 ordens, SD4 empenhos, SC7 pedidos, SC1 solicitações, SC5/SC6 pedidos de venda, SC4 previsão, SBZ indicadores filial.
- SB8 lotes/validade, NNR armazéns, SA2 fornecedores, SA5 produto/fornecedor, SG2 roteiro, SD1/SD2/SD3 históricos de entrada/saída/movimento.
- MVP_CALENDAR calendário/capacidade simplificados (não é tabela nativa).

Campos MVP_* são deliberadamente sintéticos; nomes e semântica de campos nativos precisam ser validados no SX3 do cliente, especialmente status, SC4, parâmetros, lote e roteiros. Não é cópia de dicionário completo nem garantia de compatibilidade de release. SB8 cobre apenas o item rastreado do exemplo, não é saldo adicional. Não há dados pessoais.

## Cenários de controle

Os dados incluem estoque bloqueado, exclusão lógica, BOM vencida, demanda cancelada, previsão sobreposta ao pedido, OP parcialmente apontada, compra parcialmente recebida, compra pendente, compra cancelada, solicitação sem garantia, componente compartilhado e capacidade limitada por calendário. O controle PA-A: estoque elegível 20, pedido em aberto 120, previsão 100 (consumida pelo pedido), OP aberta restante 20, necessidade 80, lote múltiplo 50 -> 100 unidades sugeridas, ainda sem viabilidade de materiais/capacidade. MP-RES: estoque elegível 100, recebimento confirmado 50; 900 em armazém bloqueado excluídos. SD4 40 PI-BASE e 20 MP-EMB para OP existente; não descontar novamente B2_QEMP se SD4 é demanda datada. Não reexplodir OP existente que já tem empenhos. Históricos não devem ser somados novamente ao snapshot. expected.json define controles, não plano final.

## Referências oficiais iniciais

- TOTVS: https://centraldeatendimento.totvs.com/hc/pt-br/articles/360052451914 (MRP multiempresa / SB1 e SBZ)
- TOTVS: https://centraldeatendimento.totvs.com/hc/pt-br/articles/4418117626391 (MV_ARQPROD)
- TOTVS: https://centraldeatendimento.totvs.com/hc/pt-br/articles/1500011569822 (D4_DATA)
- TOTVS: https://centraldeatendimento.totvs.com/hc/pt-br/articles/360033239614 (saldo SD4)
- TOTVS: https://centraldeatendimento.totvs.com/hc/pt-br/articles/56863692163091 (saldo pendente SC7)

## Próximos passos

1. Normalizador configurável + validação de contratos e qualidade; tela de configuração por empresa.
2. MPS/MRP diário, explosão multinível, pegging, estoque disponível, datas de ruptura, necessidade de aquisição, atraso e restrições; testes numéricos de ponta a ponta.
3. Capacidade finita e calendário real, sincronização incremental, UI de decisões, RAG/LLM local explicando resultados.
4. POC somente leitura com APIs reais e comparação com planejamento do cliente. Não publicar OP/PC automaticamente.

Verificações de geração: os controles de saldo/demanda/OP/recebimento foram checados no momento de gerar CSVs. O unittest Python foi escrito, mas não executado no ambiente local.

## Regressão e demonstrações atuais
Execute pelo CMD, dentro de protheus_mvp: python -B -m unittest discover -v. Último log confirmado: 208 testes no commit 46aef5b. Consulte README raiz para demos procurement_demo, financial, lot_tradeoff e benefits. Não misturar fixture legada com cenário ampliado ou dados de cliente.
