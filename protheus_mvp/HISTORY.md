# Histórico operacional — SC7/SD1, SC2/SD3

Reconciliar ordens e movimentos anteriores ao snapshot, sem reaplicar histórico aos saldos. Cenário 90 dias MTS/MTO ganha três compras encerradas e duas OPs encerradas históricas, com movimentos fictícios. Os saldos originais são posição assumida já consolidada; nenhum saldo é recalculado a partir dos movimentos. Os novos registros encerrados não participam do MRP.

## Execução
```cmd
python -B -m unittest discover -v
python -B history.py empresa_a
python -B history.py empresa_b
```

## Critérios
SD1 vinculado por pedido/item, SKU e armazém; SD3 por OP concatenada, SKU, armazém e tipo de movimento configurado. Identidades de documento simplificadas do fixture, não chaves universais de Protheus. Somente movimentos positivos do fixture; estornos, devoluções, documentos com séries/fornecedores e histórico de status exigem integração validada. Data SD1 é digitação, SD3 é movimento. Corte exclusivo: anterior a 04/01/2027. Divergências de quantidade, tipo, vínculo ou cronologia são evidências para revisão. Data de produção anterior à programação atual não prova erro de execução, pois datas podem ter sido reprogramadas. Excluir registros inconsistentes dos indicadores.

Coorte: encerradas, vencimento previsto anterior ao snapshot, reconciliação sem divergências; canceladas, abertas e incompletas quanto a evidência ficam fora. Encerrada parcialmente com movimentos conciliados conta como não completa, nunca como saldo ativo. Medir completas no prazo da data prevista atual, não OTIF contratual. Lead time de compra: emissão até movimento que completa quantidade, em dias úteis ou corridos configurados; não usar entrega parcial como lead completo. Mediana comparada com SA5; mínimo inicial de 5 amostras completas, configurável, apenas sinalizar revisão. OP: desvio da conclusão registrada em relação ao fim previsto; não medir tempo real de fabricação sem início efetivo. Sem atualização automática de cadastro.

## Controles esperados
PC0101: 40 + 60 = 100 kg, primeira entrada 06/11/2026 e conclusão 09/11, prazo de 5 dias úteis. PC0102: 100 kg em 25/11, 7 dias úteis, 2 dias corridos após prazo. PC0103: encerrado com 60/100 kg; não completo. Coorte de resina/fornecedor: 3 encerradas, 2 completas, 1 completa no prazo atual; mediana 6 dias úteis vs cadastro 5, amostra de 2 insuficiente para sugerir revisão. OP0101 conclusão na data e OP0102 dois dias após. OP0001 apontamento anterior à programação atual sinalizado; OP0002 quantidade sem movimento correspondente sinalizada. Sete novos testes aguardam execução local. Não altera os bancos existentes.
