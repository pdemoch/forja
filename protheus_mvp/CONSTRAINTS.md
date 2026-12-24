# F3a — Triagem de materiais e capacidade (datas fixas)

Esta fatia complementa o MPS/MRP, sem substituir suas necessidades teóricas. Usa SG2 (roteiro sintético de uma operação) e MVP_CALENDAR (minutos por recurso/dia) com o Reader configurável e duas simulações: somente recebimentos confirmados e compras propostas condicionais (chegada não anterior ao lead time). Não cria pedidos, não altera datas do MRP, não é APS e não garante viabilidade real.

## Execução no CMD, em protheus_mvp

```cmd
python -B -m unittest -v test_fixture test_normalizer test_planner test_constraints
python -B constraints.py empresa_a
python -B constraints.py empresa_b
```

## Política
Todos os minutos de produção e um setup são reservados no dia de início, sem fracionamento. OPs existentes com saldo e empenhos datados no início têm prioridade sobre OPs propostas. Recebimentos antes do consumo do dia, demanda comercial antes dos inícios produtivos, prioridade de conclusão e identificador entre novas OPs. Materiais e capacidade são consumidos somente se todos os requisitos daquele início forem atendidos; OP bloqueada não produz recebimento fictício. A carteira não atendida acumula em backlog, sem saldo físico negativo. Não há reprogramação automática, nem otimização de prioridade, reserva de estoque de segurança, sequência intradiária ou suporte a roteiros de múltiplas operações. A triagem bloqueia ausência de evidência de materiais, OP com início vencido, início/fim no mesmo dia e empenhos fora do dia de início (política limitada do MVP). Calendário ausente não equivale a capacidade ilimitada. A carga-alvo inclui OPs bloqueadas, e a carga alocada inclui somente OPs que passaram. A capacidade do fixture é lida separadamente do snapshot, portanto requer base local imutável durante o cálculo.

## Controles esperados
- PI-BASE 200 em 07/01 bloqueada por resina: 300 kg necessários, 150 disponíveis. PA-A 100 em 08/01 bloqueada por PI-BASE: 200 necessários, zero disponível após empenho da OP existente. O backlog de PA-A permanece 80.
- OP existente de PA-A (20 unidades restantes) passa na triagem, consome os empenhos uma única vez, ocupa 70 min da LINHA01 em 07/01, entrega 20 em 08/01.
- Sem novas compras, a OP PA-B permanece bloqueada (embalagem insuficiente) e backlog 30. No cenário condicional, PI-BASE 40 em 11/01 e PA-B 40 em 12/01 passam na triagem; a compra atrasada de resina entra hipoteticamente em 11/01, sem reparar os inícios anteriores. PA-B ocupa 140 min; capacidade de 100 min bloqueia a OP.
- Sete testes novos verificam equivalência e esses controles; execução local pendente. O resultado representa triagem sintética, não uma programação industrial homologada.
