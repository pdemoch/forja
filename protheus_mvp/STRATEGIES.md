# Estratégias produtivas — MTS e MTO, cenário de 90 dias

O fixture original de 30 dias continua como controle de regressão de empresas equivalentes. Os novos cenários são separados: `strategy_demo.py` cria base temporária a partir do fixture original, acrescenta CSVs de carteira/demanda e calendário fictício, normaliza e calcula. Nenhum SQLite já existente é alterado. Configuração em strategy/*.json, aplicada sobre o perfil original. Os códigos PL e MVP_STATUS são sintéticos, NÃO são definição oficial de status Protheus. Cliente deverá mapear evidência confiável de OP sem explosão; ausência de SD4 por si só não prova que a OP não foi explodida.

## Alfa MTS
Plano mestre de seis OPs de acabados abertas e ainda não explodidas (630 unidades), janeiro a março de 2027, horizonte 04/01 a 03/04 (90 dias). A carteira existente é fonte de necessidades; previsão e pedidos projetam estoque comercial, mas não geram OPs acabadas adicionais automaticamente. Falta de acabado gera alerta para revisão PCP. OPs planejadas entram como recebimento alvo separado de entradas firmes; consumo virtual direto por SG1 na data de início, sem SD4 ou escrita. Necessidades intermediárias são líquidas e só o saldo não atendido gera nova sugestão, cuja estrutura é então explodida. OP já liberada usa empenhos SD4, nunca é reexplodida. OP declarada sem explosão com SD4 ativo ou apontamento é bloqueada. OP planejada vencida exige revisão antes de explosão. OP planejada que começa dentro do horizonte e termina fora ainda gera demanda de materiais.

## Beta MTO
Pedidos de venda em aberto são a demanda comercial do MRP. Forecast permanece disponível para análise, mas não dispara produção sozinho. Usa os parâmetros de estoque de segurança existentes; neste fixture os acabados têm segurança zero. Duas novas vendas em fevereiro/março e previsões isoladas demonstram a diferença. Política por empresa, não por SKU nesta versão.

## Executar
```cmd
python -B -m unittest discover -v
python -B strategy_demo.py empresa_a
python -B strategy_demo.py empresa_b
```

Os oito novos testes aguardam execução. Controle MTS: 450 PA-A, 180 PA-B planejados; consumo virtual direto de PI-BASE 1080 un e MP-EMB 630 un, além dos empenhos reais de 40 e 20 respectivamente. O MRP gera compras e intermediários por necessidade líquida, não soma explosão bruta em todos os níveis. A triagem das OPs planejadas usa os consumos virtuais, não considera recebimento de OP bloqueada. O cenário de negociação é condicional, não confirmação. A base MTS não executa automaticamente reprogramação, fechamento ou alteração de OP mestre. Capacidade simplificada, sem roteiros multioperações, validade, políticas por SKU ou calendário real. Não é validação da rotina nativa Protheus.
