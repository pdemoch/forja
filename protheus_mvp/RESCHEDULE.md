# F3b — Recuperação de datas de OPs propostas

Heurística determinística de reprogramação para frente, somente leitura. Mantém ordens existentes, quantidades do MRP, datas das compras e hipóteses de suprimento. Reexecuta a triagem integral para cada data candidata, inclusive consumo de componentes, capacidade e demanda comercial. Não altera o ledger original do MRP, que permanece referência das necessidades originais.

Aceita uma data posterior se a OP passar, todas as OPs anteriormente aprovadas continuarem aprovadas e nenhum SKU/dia apresentar aumento de backlog comercial. Em caso de empate utiliza a primeira data aceita pela heurística, percorrendo as OPs por fim/início original. Revisa bloqueios novamente após progresso. Exige BOM vigente com os mesmos consumos do plano; se mudou, exige novo MRP. O resultado não é ótimo global e não garante que uma combinação diferente não seja melhor.

## Execução no CMD
```cmd
python -B -m unittest discover -v
python -B reschedule.py empresa_a
python -B reschedule.py empresa_b
```

## Controles esperados
- Compras confirmadas: PA-A 80 e PA-B 30 ainda em atraso ao final; sem mudança aceita.
- Compras novas sem negociação: PI-BASE 200 inicia 11/01 e conclui 12/01, PA-A 100 inicia 12/01 e conclui 13/01; PA-B mantém 12/01 a 13/01. PA-A apresenta 80 unidades em atraso por dois dias (160 unidade-dias), porém saldo final zero. Com LINHA01 limitada a 240 minutos em 12/01, preservar PA-B e postergar PA-A para 13/01 a 14/01.
- Negociação e compras residuais: todas as cinco OPs passam nas datas originais; sem backlog comercial no modelo.
- Seis novos testes aguardam execução local.

## Limites
Não modifica OP existente, não antecipa OP proposta, não fraciona lotes, não otimiza demanda, compras ou custos. A comparação é sobre demanda efetiva (carteira/previsão) do fixture, não OTIF realizado. Datas de lead time usam weekdays/calendar_days; calendário SG2/MVP controla minutos no início, não cronograma de operação intradiária. Quantidades e compras não são recalculadas após mover OPs; simulação conservadora de recuperação do plano existente. Qualidade/validade e restrições de fornecedor não modeladas. Sem escrita no ERP.
