# Rendimento de produção — primeira fatia integrada
Política opcional production_yield.items por SKU fabricado: unit, yield_rate (fração >0 e <=1), process_multiple >0, bom_basis=gross_started, existing_capacity_basis=remaining_good, source. Homologar que BOM é por unidade iniciada, que alvo de OP é saída boa e que tempos de processo são por unidade iniciada. Não aplicar a BOM que já inclui perdas (dupla contagem). Mesmo SKU/UM na quantidade boa/bruta; não representa conversão de UM, operação química de massa ou coproduto. Mínimo/múltiplo de proposta existente continua na saída boa; múltiplo bruto independente.

Bruto = teto(saída boa / rendimento / múltiplo bruto) × múltiplo bruto. Perda esperada = bruto × (1−rendimento); saída esperada acima do alvo por arredondamento fica explicitamente não creditada, sem inventar estoque. MRP explode bruto das OPs mestre/propostas; OPs existentes mantêm SD4 importado exatamente uma vez, apenas carga calculada sobre bruto quando política remaining_good homologada. Triagem de recursos diária, roteiros e intradiária e reprogramação usam bruto. Entrada apenas da saída boa alvo se a OP passar. Perda é hipótese, não movimento, baixa ou custo realizado; conversão financeira atual continua por unidade boa (precisa de custo homologado coerente), não somar perda de insumo novamente ao custo de materiais. Rendimento por operação, refugo real, retrabalho, variabilidade, coprodutos, capacidade de setup sequencial e custo de perda por lote continuam pendentes.

Testes e demo:
    python -B -m unittest discover -v
    python -B yield_demo.py empresa_a
    python -B yield_demo.py empresa_b

Oito testes previstos adicionais (236 no total a partir da referência confirmada de 208). Não afirmar execução sem log. Ajuste também na reconstrução do livro ideal de lotes: manter ordem de consumo de entradas comprometidas antes de propostas geradas no próprio dia. Requisitos: rendimento, unidade, múltiplo bruto, base BOM, base OP/tempo, fonte/vigência/qualidade, apontamento real e evidências de perda.
