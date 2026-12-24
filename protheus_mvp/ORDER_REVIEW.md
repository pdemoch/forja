# Carteira de exceções SC7 / SC2

Revisão somente leitura dos registros ativos, encerrados e cancelados, inclusive datas vencidas e além do horizonte. Lê campos através do perfil. Quantidades acumuladas e datas previstas não comprovam histórico de execução real. Para análise histórica completa, incorporar SD1/SD3, apontamentos, datas efetivas e histórico de alterações validado no cliente.

## Executar
```cmd
python -B -m unittest -v test_fixture test_normalizer test_planner test_constraints test_order_review
python -B order_review.py empresa_a
python -B order_review.py empresa_b
```

## Política
Cada alternativa é avaliada isoladamente contra exposição do MRP sem novos recebimentos propostos, com demandas congeladas. Remover/mover recebimento firme uma única vez. Para OP, deslocar também empenhos por offset em dias corridos, sem assumir que roteiro, BOM ou capacidade permitem o novo prazo. Bloquear datas de componentes fora do horizonte ou não úteis. Uma compra pendente só entra na hipótese, nunca no saldo firme. Avaliar antecipação pela melhora do déficit sem piorar déficit diário de segurança em SKUs afetados; empate escolhe data mais tardia. Encerramento por excesso exige ausência de déficit de segurança nos SKUs afetados no horizonte, e continua sujeito a revisão de demanda posterior, execução e compromissos. Postergar apenas quando não agrava déficit diário de segurança. Ordens vencidas exigem reconciliação, nunca fechamento automático. Ordens fora do horizonte precisam de análise ampliada. A triagem anterior sinaliza OP bloqueada; não calcula nova data viável. Alternativas não são combináveis sem recálculo completo; redução parcial, otimização global, prioridades comerciais, impactos financeiros e histórico efetivo seguem pendentes. Sem escrita no ERP.

Controle da base: PC0002 pendente (500 kg de resina, 12/01) pode ser negociada para 07/01 antes de criar nova compra. Não significa que fornecedor consegue cumprir. PC0003 cancelado e OP0002 encerrada são histórico. Casos adicionais de atraso, excesso, atendimento total e postergação são simulados somente em bancos temporários de teste. Oito novos testes aguardam execução local.
