# Laboratório de decisão — lote mínimo versus demanda e descarte
Módulo independente do MRP principal, com entrada explícita por SKU, unidade e horizonte. Compara não contratar novo lote, comprar e fabricar, incluindo alternativas com custo unitário maior e lote menor. Valida mínimo e múltiplo por entrega, quantidade máxima por alternativa, datas e validade. Datas de chegada e limites de fornecimento/produção são premissas externas: vincular ao lead time e capacidade na próxima integração. Sem escrita ERP.

FEFO: vence primeiro, sai primeiro, entre lotes liberados que atendem validade residual da demanda. Validade inclusiva; baixa simulada no dia seguinte. Bloqueado não é consumido nem baixado automaticamente. Pedidos obrigatórios têm prioridade; alternativa com falta obrigatória é inelegível independentemente do resultado. Demanda não atendida no dia não volta à fila (modelo de perda, não backlog); homologar regra. Previsão é sensibilidade separada, não demanda firme. Empates preservados. Se nenhuma alternativa atende, escalonar.

Resultado hipotético = contribuição antes do custo do item sobre unidades atendidas − custo de consumo − estoque vencido − custo de descarte − penalidade independente − armazenagem − custo fixo incremental. Compromisso novo separado, não descontado duas vezes. Saldo final permanece ativo de referência, não lucro ou perda; vencimento posterior exige horizonte ampliado. Custo comprado/fabricado completo e consistente; contribuição antes do item exclui esse custo e incorpora demais custos. Para insumo, contribuição incremental atribuível exige vínculo com demanda final, BOM, capacidade e alternativa comercial homologados, sem duplicar margem em níveis. Penalidade somente se independente e comprovável. Sem tributação, valor residual, risco probabilístico, retorno ou caixa completo. Não é DRE ou benefício realizado.

Contrato JSON: id,company,sku,unit,as_of,end,source,holding_unit_day; opening_lots [{id,quantity,expiry,unit_cost,disposal_unit_cost,quality released/blocked}]; demands [{id,due,quantity,kind firm/forecast,must_serve,min_remaining_days,contribution_before_item_unit,unserved_penalty_unit}]; options [{id,kind purchase/manufacture,supplier_or_resource,minimum_lot,lot_multiple,max_quantity,fixed_cost,source,deliveries [{id,quantity,release,arrival,earliest_arrival,expiry,unit_cost,disposal_unit_cost}]}]. BRL e unidade do estudo. no_action gerado automaticamente. Exemplos em industrial_cases.cases(). Não omitir custos desconhecidos. 12 casos isolados, não instalações completas Protheus.

## Validação
    python -B -m unittest discover -v
    python -B lot_tradeoff.py demo
    python -B lot_tradeoff.py demo --caso alimentos_moq_perda

12 novos testes previstos, somados aos 196 previstos anteriormente. Interface local: Trade-offs de lotes. Alfa/Beta intactos.

## Requisitos para integração industrial
Incluir na matriz final saldo por lote/local, unidade, fabricação/validade, qualidade e propriedade, validade mínima cliente/produto, demanda firme/previsão e regra de perda ou atraso, quantidade mínima/múltiplo por fornecedor/recurso e restrição por entrega/pedido, janela e capacidade de fornecimento, custo de compra/produção por lote, setup, descarte, armazenagem, penalidade independente, contribuição incremental e origem/aprovação. Relacionar produto/filial/local/lote com estoque, estrutura e consumo, fornecedor/loja, PC/item, OP/item, pedido de venda/item e documento de baixa. SB8 e movimentos candidatos; homologar campos no dicionário de cada cliente. Não exigir customização sem confirmação.
