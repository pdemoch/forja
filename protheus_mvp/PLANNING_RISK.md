# Decisões de segurança, economia e incerteza

safety_economics.evaluate compara referência + até 7 políticas explícitas de segurança MTS, cada uma nas quatro hipóteses de compra existentes, usando o mesmo motor financeiro e fronteira Pareto de economic_portfolio. Respeita orçamento de candidatos, não aceita piora de compromisso comercial, backlog diário ou OP existente previamente viável frente à mesma hipótese de compra, bloqueia segurança acima do máximo explícito. Mantém eixos separados: capital, armazenagem, compromisso de compra, vencimento/descarte, caixa firme, contribuição e serviço. Não combina novas cotações/transferências nesta fatia, não é ótimo global, não aprova ou grava.

supply_uncertainty.lead_times recebe coorte declarada de recebimentos encerrados por SKU/fornecedor/loja, identidade única, expedição/recebimento completos antes do corte, prazo prometido em dias corridos. Média, frequência observada de atraso e P90 empírico com mínimo de 10 observações; não estima atrasos ainda abertos nem lead total. Sem importação automática ou atualização de prazo.

weighted_risk reusa stress_testing com pesos positivos explícitos que somam 1, por cenário mutuamente exclusivo e exaustivo declarado. Retorna probabilidade condicional de backlog final, backlog esperado por SKU/UM, quantidade-dias esperada, perda de OP antes viável e violação de compromisso quando política existe. Não ajusta probabilidades, não simula independência ou Monte Carlo, não reotimiza nem monetiza perdas.

Demonstração: python -B planning_risk_demo.py. 8 testes previstos; sem execução nesta rodada. Integração ao orquestrador via entradas tipadas opcionais, não via UI ou fonte automática.
