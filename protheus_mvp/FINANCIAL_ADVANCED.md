# Inteligência financeira avançada — exposição e manutenção de estoque
Camada opcional sobre financial.py. Se advanced estiver ausente, não calcula custos avançados. Contrato: annual_capital_rate em fração (0.15 significa 15% a.a.; intervalo 0–1 nesta versão), capital_rate_source, items por SKU com unit, max_stock (limite máximo aprovado, não inferior ao estoque de segurança), storage_unit_day (BRL por unidade/dia) e source. Custo de estoque vem dos parâmetros financeiros existentes, na mesma unidade. Políticas fictícias somente no demo. Nenhuma presunção para custos ou limites ausentes.

Custo de capital simples = soma dos saldos elegíveis de fechamento por SKU/dia × custo de estoque × taxa anual/365. Armazenagem = soma dos saldos × custo unitário diário. Estoque acima do limite = max(0,saldo-limite) × custo de estoque, no momento atual, no fim ou média dos dias. Não confundir custo de oportunidade com despesa realizada, estoque excedente com perda, custo alocado com caixa evitável. Não somar custos de capital e armazenagem se premissas sobrepostas; manter separados. Armazéns excluídos não integram essa valoração avançada; permanecem separados no módulo anterior. Falta de informação torna o total afetado não calculado, com subtotal conhecido e campos pendentes. Comparação principal: comprar sem negociar versus negociar + comprar, mesmo horizonte. Cada ação de revisão da carteira existente recebe valor bruto individual (saldo × custo de compra/estoque), não economia e não total de ações conjuntamente viáveis. Nenhum novo movimento é gravado.

Requisitos a incorporar à matriz final: SKU/filial/unidade, custo de estoque homologado, limite máximo por política e vigência, custo de armazenagem por unidade/dia e metodologia, taxa anual de oportunidade do capital e vigência, origem/responsável Controladoria/Finanças/PCP. Relacionar produto ao cadastro, estoque por local ao saldo elegível, OP/PC por documento/item ao saldo e custo, calendário ao horizonte. Estoque real com validade, fretes, compras emergenciais, perdas por descarte, custos reais de produção e caixa dependem de fontes e regras ainda pendentes. Não publica benefício realizado.

Executar:
```cmd
python -B -m unittest discover -v
python -B financial.py empresa_a --demo
python -B financial.py empresa_b --demo
```
Oito novos testes previstos, interface provisória Impacto financeiro atualizada. Dados reais permanecem fora do GitHub.
