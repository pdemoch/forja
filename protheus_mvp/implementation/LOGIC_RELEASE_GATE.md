# Fechamento técnico — candidato de MVP local

A missão é transformar os dados Protheus em recomendações industriais/financeiras auditáveis: o que produzir/comprar, quando, quanto, por quê, sob quais restrições e qual impacto. ERP é fonte oficial; o FORJA não grava nele. Motor determinístico é fonte dos números; IA interpreta a trilha, não inventa métricas. Aprovação humana é local, não ordem liberada no ERP.

## Fluxo e contratos
1. Perfil/configuração por empresa/filial → layout e conector somente leitura → bundle/snapshot consistente → normalização (Decimal, UM base, data, identidade, status, exclusões) → complementos versionados.
2. pipeline.run_pipeline → planner → supply_scenarios (quatro hipóteses) → constraints (materiais, capacidade e lotes) → alternativas de fornecedor/transferência/reprogramação → financial/economic_portfolio (caixa, margem, custeio e risco) → registry e decisão.
3. forecast, estoque de segurança, MPS complementar e sequências são replays explícitos; status simulation_only, hash derivado e referência do perfil base. Não intercambiar resultado teórico com plano confirmado. Segurança MTS sem MPS complementar pode mudar apenas alertas; não implica estoque efetivamente maior. Risco ponderado depende de hipóteses, não calibração automática.
4. Workspace ativo e premissas fixados por versão; falha não aciona fixture silenciosa. Oráculo usa evidência e papéis; interface local não expõe todos os motores. Registro de aprovação atual é para economic_portfolio; novas prévias não são publicáveis por ele.
5. Backup offline em diretório dedicado, verificação de integridade, restauração isolada. Sem proteção contra administrador malicioso nem serviço remoto de produção.

## Gate A — regressão em ambiente local
Windows CMD no diretório protheus_mvp: git pull --ff-only origin main ; git status --short ; python -B validate_all.py --modelo qwen-otimizado.
O executor retém log no TEMP com commit, estado limpo/sujo, hash do motor, Python e sistema antes/depois. Só atribuir resultado ao SHA limpo se corte verificado; não confundir código de saída com homologação. Registrar quantidade real de testes, etapas, falhas, latência e uso do modelo. 481 testes previstos, 42 etapas com modelo; a última comprovação anterior é 437/437 e 38/38. Novas implementações ainda não executadas. Falhas CI sem etapas não demonstram sucesso nem causa técnica específica.
Se falhar: identificar primeira exceção e regressões independentes, corrigir causa no código e repetir regressão completa. Não alterar expectativa para esconder falha.

## Gate B — handoff Codex
Somente depois da regressão: preservar motores, endpoints, contratos de dados, perfis, fixtures e testes. UX/UI poderá ser reconstruída; exibir dados em português, contexto de empresa/filial, versão/corte, unidades, evidência, alertas, hipótese vs confirmado, restrição, estado de acesso e falha. Nenhuma ação de escrita ERP. Não simular dados reais sem rótulo. Não expor a API loopback remotamente. Testar tarefas completas, erros, acessibilidade, responsividade e navegação real.

## Gate C — piloto em cliente
Aplicar implementation/POC_ACCEPTANCE.md e matriz por perfil. Requer credencial autorizada, mapeamento/SX3 e conciliação de dados reais, SLA medido, segurança e LGPD, plano de recuperação e responsáveis. Não se pode concluir aderência universal, APS ótimo global, aprendizado contínuo, benefício realizado ou disponibilidade comercial a partir de testes sintéticos.

## Pendências conscientemente separadas
Homologação real de conectores, extração automática de histórico irrestrito/coortes, probabilidades calibradas, otimização global, integração das novas prévias a toda API/registro de aprovação, UX/UI definitiva, segurança de produção remota e medição de ROI real. São limites de escopo atuais, não itens silenciosamente concluídos.

## Evidência da primeira execução e correções

25/12/2026 — Evidência local recebida: commit 1de8517aea44a6894e32893e9cb916e0b61bdb2e, Windows/Python 3.12.6, árvore limpa e hash do motor invariável, 481 testes em 79,795 s (479 aprovados, 2 falhas de asserção), 41/42 etapas, ambos os testes Ollama real aprovados. Falhas: sequência sintética do percentil tinha incrementos 1,1,2,...,9 em vez de 1..10; fixture mestre original tinha demanda coberta pelo plano existente. Correções mantêm motores intactos: números triangulares com percentil/rank explícito, casos MPS com/sem lacuna adicionada por complemento fictício, reconciliação da necessidade líquida e seleção por SKU não vazia. Um teste adicional previsto (482 acumulados). Regressão integral ainda necessária no novo commit; nenhum dado real de cliente nem UI alterada.
