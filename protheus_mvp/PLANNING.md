# F2 — MPS/MRP diário (necessidades, capacidade infinita)

Primeira implementação determinística de MPS/MRP: usa snapshot normalizado, lotes múltiplos, estoque de segurança, ordens e recebimentos confirmados, empenhos datados, demanda efetiva e estruturas multinível. Não escreve no ERP. Não usa LLM.

## Execução no CMD
```cmd
python -B -m unittest -v test_fixture test_normalizer test_planner
python -B planner.py empresa_a --sku MP-RES
python -B planner.py empresa_b
```

## Políticas explícitas
- Base de dias configurável por perfil: weekdays (segunda a sexta, sem feriados) ou calendar_days. Não é o calendário produtivo real. Necessidades em dias não úteis antecipam recebimento teórico. Lead time retrocede dias conforme política, com 0 permitido.
- Pedidos/previsão são líquidos conforme normalizador. Apenas OPs e compras confirmadas entram como recebimentos; atrasos anteriores ao snapshot são excluídos e alertados, não considerados recebidos. Demanda vencida é transportada ao snapshot com alerta.
- Saldo físico elegível; SD4 é demanda datada e B2_QEMP não descontado novamente. Explode apenas OPs propostas. Ordenação topológica dos pais antes dos componentes, compartilha demanda. Bloqueia ciclos, vigências sobrepostas e ausência de BOM na fabricação. Usa BOM da data de início ou do snapshot se início vencido (provisório).
- A necessidade líquida repõe segurança e arredonda por múltiplo. Uma proposta por SKU/data de insuficiência. Não otimiza pedidos/antecipações existentes, não confirma capacidade, não resolve dependência de entrega atrasada.
- Três cenários diários: baseline (carteira atual e entradas firmes, nenhuma nova fabricação); exposure (inclui consumo das fabricações propostas, nenhuma entrada proposta); ideal (inclui também todos recebimentos propostos, inclusive os que exigem prazo vencido). Ideal é contrafactual, nunca promessa de atendimento. Primeira ruptura é saldo negativo, distinto de zero e abaixo de segurança.
- Prazo vencido: mostra data limite original e primeira conclusão/entrega teórica se começar no snapshot; não replaneja automaticamente os pais. Não confundir prazo individual com viabilidade da cadeia.

## Controle manual esperado (duas empresas)
Snapshot 04/01/2027. Produção: PA-A 100 un. concluir 11/01 (iniciar 08/01), PA-B 40 concluir 13/01 (iniciar 12/01), PI-BASE 200 concluir 08/01 (iniciar 07/01), PI-BASE 40 concluir 12/01 (iniciar 11/01).
Compras: MP-RES 200 kg receber 07/01 (emissão limite 31/12/2026, vencida; primeira entrega teórica 11/01), MP-RES 100 kg receber 11/01 (emissão 04/01); MP-EMB 100 un. receber 08/01 (emissão 05/01), MP-EMB 50 un. receber 12/01 (emissão 07/01). Exposição sem novas entradas: resina primeiro déficit 07/01 e máximo 210 kg; embalagem primeiro déficit 08/01 e máximo 110 un. Sem nova produção, carteira atual não gera déficit de resina. Todos valores são expectativas aritméticas do fixture, não plano viável. Os nove testes novos aguardam execução local.
