# Simulação integrada de abastecimento

Fatia F2/F3: reaproveitar pedidos pendentes existentes antes de criar novas compras. Preserva recebimentos confirmados, aloca propostas de compra por SKU e data usando saldo pendente uma única vez e recalcula MRP e triagem de datas fixas. Não combina automaticamente ações de postergação/encerramento da carteira. Quantidades alocadas seguem múltiplos já sugeridos pelo MRP; não é uma otimização de lote ou custo. O pedido pode ter entregas fracionadas apenas como hipótese de negociação. Ordens vencidas ou além do horizonte continuam para revisão separada. Saldo não alocado continua pendente, não é cancelado.

## Executar
```cmd
python -B -m unittest -v test_fixture test_normalizer test_planner test_constraints test_order_review test_supply_scenarios
python -B supply_scenarios.py empresa_a
python -B supply_scenarios.py empresa_b
```

## Controle esperado
PC0002: alocar 200 kg de resina para 07/01 e 100 kg para 11/01; manter os 200 kg restantes sem alocação. PC0001 permanece confirmado em 06/01 (50 kg). Compras novas de resina: 300 -> 0 kg, embalagem: 150 -> 150 unidades. O cenário com negociação e novas compras residuais passa na triagem das cinco OPs, sem saldo comercial em atraso ao final do horizonte fictício. As entregas negociadas não são garantidas; o fornecedor pode não aceitar o fracionamento ou as datas. O cenário sem negociação ainda mostra os riscos reais modelados. Sete novos testes aguardam execução.

## Limites
Não há escrita no ERP. O snapshot original fica intacto. Recebimentos condicionais são separados dos confirmados no ledger MRP, mas os saldos do cenário incluem as hipóteses. Triagem sem reprogramação automática, sem otimização global, sem validade/qualidade, sem custos e sem capacidade do fornecedor. Antes de POC, validar janelas de negociação, restrições comerciais, lotes e calendário real; nenhum saldo sem alocação é recomendação automática de encerramento.
