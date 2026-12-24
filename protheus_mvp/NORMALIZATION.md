# F1 — Normalização industrial inicial
O motor lê SQLite sintético em modo somente leitura, por perfil configurado. Fonte física, campos, filial, exclusão lógica, papéis de armazéns, classificação de produtos, elegibilidade MRP e estados são resolvidos no perfil. O modelo canônico é independente dos códigos de empresa. Uma filial física por tabela nesta versão; filiais compartilhadas podem ser mapeadas explicitamente, não há planejamento multi-filial consolidado. O perfil identifica a política implementada; políticas alternativas são bloqueadas, não implementadas implicitamente.

## Execução (CMD, na pasta protheus_mvp)
```cmd
python -B -m unittest -v test_fixture test_normalizer
python -B normalizer.py empresa_a
python -B normalizer.py empresa_b
```

Mantém bancos existentes, sem alterar CSVs. Os testes criam bancos temporários. Relatório em linguagem humana, sem interface web ainda. Perfil SHA256 identifica configuração, não o conteúdo do banco.

## Contrato
Produtos, parâmetros, estoque físico elegível e excluído, BOM vigente no horizonte, OPs abertas, empenhos datados, carteira, previsão, demanda efetiva por data, compras confirmadas e pendentes e solicitações. Quantidades em Decimal, unidade de cadastro; datas ISO. Exclui registros lógicos e pedidos cancelados. Não soma históricos ao saldo. B2_QEMP é controle e SD4 é demanda datada, não um desconto duplicado. Divergência de empenho bloqueia nesta política fictícia; reservas adicionais bloqueiam até definição explícita. A validação verifica mapeamentos, cadastros, estados, quantidades, datas e algumas chaves. O modelo não garante cobertura de todos os tipos de transação Protheus. Origem de cada grupo de dados no audit; rastreabilidade por linha e versionamento de snapshots ainda pendentes.

## Limites
Não é MPS/MRP; não gera quantidades de produção ou compras nem datas de ruptura. Ainda não trata unidades alternativas, lote/validade SB8, calendário, roteiros, capacidade, transferências, saldos negativos, múltiplas filiais, lead time por fornecedor, ciclos/alternativas de BOM, ou integrações reais. Não utilizar para POC ou decisões reais. Campos e códigos sintéticos requerem validação do dicionário SX3. Interface de configuração, validação com revisão e publicação de perfil estão pendentes. Os testes novos foram escritos para execução local; não afirmar aprovação antes do resultado.
