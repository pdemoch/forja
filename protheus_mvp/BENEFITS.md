# Governança de benefícios e ROI — MVP
Registro SQLite local por empresa e ambiente fictício/real, separado do ERP. Identificado → aprovado → executado → verificado; rejeição antes de executar. Histórico de transições, ator declarado, data operacional, instante do registro, documento e memória de cálculo. Estimativas e verificações por natureza; não existe soma de todas as exposições. O painel financeiro lista oportunidades simuladas; não cria registros automaticamente. O CLI registra ações com JSON e permite emitir relatório por período. A demo é temporária e usa dados inteiramente fictícios.

Somente cost_reduction (base menos realizado) e incremental_contribution (realizado menos base) entram no ROI, após descontar custo incremental da ação, inclusive quando o resultado é negativo. Os demais tipos (purchase_commitment, revenue_exposure, margin_exposure, inventory_exposure, cash_recovery, capital_opportunity) ficam separados e não entram. ROI = (benefício líquido elegível verificado - custo do programa) / custo do programa × 100. Exige pelo menos uma mensuração elegível verificada, custo positivo e declaração de custos conciliados. Custos do programa não devem duplicar custos da ação. Período da mensuração inteiro deve estar contido no relatório e verificação datada até fim do relatório; não há rateio de períodos. Aprovação e execução não significam realização. Atestação de comparabilidade, ausência de sobreposição, evidência única e escopo exclusivo são obrigatórios. Não prova equivalência contábil: controlador deve congelar referência, tratar variação de volume/preço/mix e garantir que os escopos e evidências sejam economicamente disjuntos. Identidades ainda são declaradas (não autenticadas), não há assinatura, correções/reversões, auditoria inviolável ou aprovação web. Não usar como razão contábil.

## Contrato CLI
registrar --banco ARQUIVO --empresa ID --dados JSON: id,scope,kind,estimate,identified_date,period_start,period_end,actor,baseline_ref,action_ref,method.
aprovar/executar/rejeitar/verificar --banco ARQUIVO --empresa ID --id ID_OPORTUNIDADE --dados JSON: actor,event_date,reference. Aprovar inclui approved_estimate. Verificar inclui baseline_amount,actual_amount,action_cost,direction (increase/decrease),evidence,comparable_scope:true,no_overlap:true,reconciliation. Valor monetário BRL em centavos. Aprovação por ator diferente do proponente; verificação diferente de proponente e executor.
custo --banco ARQUIVO --empresa ID --dados JSON: id,date,amount,actor,evidence,description.
relatorio --banco ARQUIVO --empresa ID --inicio AAAA-MM-DD --fim AAAA-MM-DD [--custos-conciliados].
--ficticio separa os registros de demonstração; não misturar. Armazenar arquivo fora do GitHub, em diretório protegido.
Requisitos finais: identificador do benefício, versão/snapshot e cenário-base congelado, escopo/centro de custo/SKU/documentos, período e metodologia, responsável, aprovação, execução, evidência e conciliação da Controladoria, custos incrementais e custos da FORJA no mesmo período. Não há integração contábil nativa nesta etapa.

## Testes
```cmd
python -B -m unittest discover -v
python -B benefits.py demo
```
Oito novos testes previstos. Demo: R$ 1.100 de redução líquida verificada fictícia, R$ 500 de custo fictício do programa, ROI 120%; R$ 5.000 de compra evitável identificada excluída do ROI. Não representa resultado real.
