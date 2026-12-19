# Nexus 2.0 na FORJA

Levantamento de 19/12/2026. A referência é `Documents\nexus2`. A pasta `Documents\Nexus` contém o legado e parte dos caminhos que o Docker ainda usa. A análise cobriu código, contratos, rotas, testes, arquivos por extensão e estado dos contêineres. Os dados comerciais não foram lidos nem incorporados à FORJA.

## Estado observado

O ambiente de origem está indisponível. O PostgreSQL estava parado, a API estava marcada como não saudável e não respondeu em 8001. A interface e os processos de extração reiniciavam repetidamente. A API e os workers montavam `Documents\Nexus\nexus2\data` em `/data`. A interface montava `Documents\Nexus\nexus2\frontend` em `/web`, sem o package.json do frontend atual. O volume PostgreSQL identificado foi `nexus2_nexus2_pgdata`. O diretório atual `Documents\nexus2\data\bronze` tinha 19.591 arquivos .gz e um .xlsx. A contagem não confirma a consistência com o banco.

O relatório de 17/12 descreve uma instalação então saudável, com revisão Alembic 0017 e 18 workers. A revisão presente no banco não pôde ser reconfirmada. O caminho divergente não explica sozinho a parada do PostgreSQL. Não houve inicialização de serviços da origem, execução de migrações, consulta à Gobi, alteração no servidor ou importação de dados.

## O que o usuário consegue fazer quando o sistema está operacional

| Área | Ações e resultado |
|---|---|
| Extrações | Selecionar relatórios da Gobi, definir período, enfileirar, acompanhar progresso, falhas, volume e duração. Inspecionar diferenças entre publicações de uma partição. |
| Excel | Importar o XLSX de Padronização, consultar histórico e visualizar linhas da aba Plano de paletização. |
| Validação | Consultar fontes e períodos, observar colunas, tipos, contagens e linhas paginadas. Exportar um período de um relatório para XLSX. |
| Planejamento anual | Escolher o ano, simular o impacto de alterações por segmento, categoria e SKU, salvar ou descartar alterações, aprovar o portfólio, calcular a previsão, editar o orçamento mensal e aprová-lo separadamente. |

### Extração e retenção

O catálogo de `backend/app/modules/bronze/application/catalog.py` reúne 16 relatórios.

| Retenção | IDs e conteúdo |
|---|---|
| Por data, substituição limitada ao período selecionado | 150 pedidos e vendas, 589 notas de entrada, 590 contas a pagar, 592 movimentação bancária, 595 notas de saída, 596 contas a receber, 617 movimentos de estoque, 619 saldos de estoque, 629 vendas do site |
| Última captura válida | 152 produtos, 188 cadastro e hierarquia de clientes, 591 estrutura de produtos, 611 clientes, 614 fornecedores |
| Última captura válida por dia local | 624 saldo por lote e 625 custo por posição, independentes |

A camada Bronze conserva as respostas originais em JSONL comprimido, com leitura incremental. Metadados, execuções e comparações ficam em PostgreSQL. O processamento cria tarefas persistentes por data, alternando início e fim do intervalo. Cada worker assume uma tarefa por vez e renova sua reserva. Há recuperação de tarefas expiradas e limites de tentativas. Uma publicação incompleta ou captura vazia de snapshot preserva a anterior. As linhas repetidas e os valores nulos da origem são preservados.

O agendamento é opcional e precisa ser habilitado. O código percorre o catálogo e, para datas, usa do primeiro dia de três meses antes até hoje. Isso inclui o mês corrente. Não usar uma janela fixa de 90 dias. O agendador também prevê atualização Silver. O disparo automático deve permanecer desligado em novas instalações até configurar a fonte e validar o destino.

### Excel e transformação

A entrada Excel de Padronização exige a aba específica, até 25 MiB, 100 mil linhas de dados e 64 colunas. O módulo preserva o XLSX e as células com seus tipos e valores. Não há vínculo automático com o SKU do relatório 152 nem conversão automática de unidade. A exportação para Excel é um fluxo separado.

A camada Silver já transforma cinco fontes. O 152 produz catálogo com manifesto de conflitos, o 150 conserva as ocorrências de pedido, o 629 registra vendas do site separadamente, o 624 preserva lotes e o 625 registra custos sem quantidade. Os demais relatórios não possuem uma transformação Silver dedicada. O planejamento consulta também o snapshot 188. Faltam contratos para uma camada analítica Gold integrada e para consolidar movimentos entre fontes.

### Planejamento e dependências

1. O ano-base é o anterior ao ano do plano, limitado ao último mês fechado. Quantidades positivas em 150 ou 629 tornam um produto elegível. O cadastro 152 caracteriza os produtos. A tela oferece busca, paginação, agrupamento, seleção em lote e impacto em volume e valor.
2. A aprovação do portfólio libera o cálculo. Há validação de SKUs ativos ainda elegíveis, disponibilidade de dados e quantidades nulas ou negativas. A relação de cliente e loja com CPF/CNPJ vem do 188. Conflitos bloqueiam o cálculo e contas não resolvidas aparecem nos controles da execução.
3. O motor usa a quantidade pedida do 150 por produto e identidade fiscal, agrupada por mês. Não soma volumes de 629, pois a sobreposição com 150 ainda precisa ser esclarecida. Gera os 12 meses do ano de destino após o corte histórico.
4. Há modelos sazonais, média móvel de 12 meses, Croston-SBA para demanda intermitente e tratamento de demanda zero. Com 36 meses ou mais, compara previsões nos 12 meses finais e registra WAPE quando aplicável. O código conserva versão do algoritmo, referências de origem e resultados do cálculo.
5. A previsão cria orçamento quantitativo em rascunho. O usuário altera quantidades mensais e compara o orçamento com a previsão. A aprovação tem rota própria. O serviço bloqueia alterações e aprovação de uma versão desatualizada. Uma nova rodada substitui os rascunhos anteriores.

Os arquivos centrais são `frontend/src/features/planning/AnnualPlanningPanel.tsx`, `PortfolioImpactPanel.tsx`, `backend/app/modules/planning/application/service.py` e `forecasting.py`. Há oito rotas de planejamento em `backend/app/api/v1`. O código de aprovação do orçamento vai além da descrição resumida em `docs/project-status.md`. Nenhuma aprovação comercial real foi feita nesta revisão.

## O que uma entrega independente precisa preservar

| Parte | Condição para considerar a migração validada |
|---|---|
| Instalação | Código próprio, versões de dependências, migrações, frontend, API, workers, configuração por ambiente e serviços de observabilidade opcionais. A execução deve prescindir da FORJA e de caminhos do computador de origem. |
| Dados | Restaurar uma cópia compatível do PostgreSQL junto com Bronze e XLSX originais. Conferir referências do catálogo, arquivos, datas, contagens e registros sem correspondência. |
| Conectores | Configurar credenciais na instalação de destino. Testar com respostas simuladas e planilhas fictícias antes de permitir qualquer chamada externa. |
| Operação | Verificar retomada de tarefas, conflito entre execuções concorrentes, publicação interrompida, preservação de snapshots e comportamento do agendamento. |
| Planejamento | Reproduzir com exemplos controlados a elegibilidade de 150 e 629, o volume exclusivo de 150, o vínculo de 188, o corte temporal, a aprovação e a invalidação de versões. |
| Uso corporativo | Definir autenticação, permissões, hierarquia comercial, auditoria de decisões, cópias de segurança, recuperação e ambiente de hospedagem. O cadastro de hierarquia do 188 não cria as permissões do produto. |

A primeira ação de recuperação proposta é confirmar a identidade do volume e preservar uma cópia recuperável dos arquivos e do banco antes de reconfigurar os serviços. Depois, validar o banco isoladamente, a revisão de migrações e a fila, conferir os vínculos Bronze e testar API e interface com os caminhos atuais. O Compose de origem aplica migrações automaticamente. A cadeia inclui a revisão destrutiva 0011 e a revisão 0017 exige fila drenada. Não executar a pilha inteira para diagnosticar a parada.

## Evidência da revisão

O Python local do Nexus não tinha python-multipart disponível para coletar três módulos de teste. A imagem local nexus2-api foi usada para rodar uma cópia do código e dos testes sem montar .env ou dados da instalação. Passaram 89 testes sem rede externa e outros dois de integração da fila em PostgreSQL 16 temporário, com armazenamento em memória e rede isolada. O resultado cobre 91 testes do backend. Não cobre a interface no navegador, Gobi ao vivo, consistência do banco original ou implantação em produção.

O Horizonte independente demonstra a entrega de uma aplicação de cadastros aprovada. A exportação da FORJA 0.10 ainda não gera os conectores, as transformações e o motor de planejamento acima.
