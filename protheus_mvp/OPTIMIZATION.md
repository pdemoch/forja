# Otimização integrada — comparação de alternativas
Primeira fatia de busca determinística limitada. 3 políticas (sem negociação, confirmação nas datas atuais, confirmação/antecipação) × 2 hipóteses de compras novas (sim/não) × 2 modos (datas fixas/recuperação de OPs propostas) = 12 alternativas. Cada hipótese recalcula MRP quando muda a negociação e verifica materiais e capacidade. A recuperação usa a mesma triagem diária ou horária, sem mover ordens existentes ou mestre, sem modificar quantidades ou compras, preservando OPs anteriormente viáveis e não aumentando demanda não atendida de qualquer SKU/dia. Limite configurável de replays por política de compra; sinaliza busca truncada. Não garante ótimo global.

Fronteira de Pareto: menos demanda efetiva não atendida por SKU/dia; subconjunto de OPs existentes/mestre bloqueadas; menos compras novas assumidas por SKU, menos saldo de compras a negociar por SKU, menor quantidade-dias de antecipação por SKU. Um candidato domina outro apenas se não piora nenhum desses critérios e melhora ao menos um. Empates permanecem; contagem de OPs propostas bloqueadas é informativa porque identificadores diferem após novo MRP. Não soma unidades diferentes, não calcula custo sem dados, não seleciona uma alternativa como melhor universal. Compras são hipóteses, inclusive as que aparecem na fronteira. Não confundir compras novas incluídas na simulação com necessidades teóricas totais. Sem restrições de fornecedor, preço, lote de compra pós-reprogramação, ajuste de quantidade, reprogramação da carteira mestre, qualidade ou atualização ERP.

```cmd
python -B -m unittest discover -v
python -B optimization.py empresa_a
python -B optimization.py empresa_b
python -B optimization.py empresa_a --turnos turnos_demo.json
```
Opcional --max-tentativas 100 (por hipótese de abastecimento); --cadastros forja_cadastros.sqlite usa os cadastros locais. Sem escrita no ERP. Interface de comparação e políticas econômicas pendentes. Seis testes novos aguardam validação local.
