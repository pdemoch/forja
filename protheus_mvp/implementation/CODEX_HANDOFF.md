# FORJA — Handoff para Codex | UX/UI

## Missão e ponto de partida
Você está assumindo a experiência de uso de um MVP industrial para TOTVS Protheus, não construindo um ERP novo. O FORJA responde o que, quanto e quando produzir/comprar, quais pedidos renegociar, quais riscos existem e quais alternativas preservam serviço, margem e caixa. O ERP é fonte oficial, exclusivamente leitura. O motor determinístico calcula; o Oráculo organiza evidências. Aprovação é decisão humana local, nunca emissão de OP/PC no ERP.

Baseline: 788a1029297ac79cf00c5a708c24b113425cab14; 482/482 testes e 42/42 etapas em Windows/Python 3.12.6 com Ollama real. Ver VALIDATION.md e implementation/LOGIC_RELEASE_GATE.md. Preservar esta referência; o commit documental posterior não modifica código.

## Antes de implementar
Leia FORJA_MASTER_PLAN.md e FORJA_SPECS.md na raiz, SERVICE_API.md, WEB_INTERFACE.md, MASTER_PREVIEW.md, PLANNING_RISK.md, DEPLOYMENT_LOCAL.md, implementation/POC_ACCEPTANCE.md. Inspecione service_api.py, web_app_demo.py, assets da interface e seus testes reais. Inventarie as rotas e schemas efetivamente existentes; não deduza campos JSON a partir de rótulos. Identifique lacunas da API e não invente endpoints. Proponha a navegação e aguarde as diretrizes visuais do proprietário antes de substituir a interface.

## Limites invioláveis
- Não reimplementar fórmulas em JS, não mudar parâmetros, algoritmos, fontes, isolamento, permissões ou registro de aprovação por conveniência visual. Qualquer extensão de API necessária deve ser explicitada, revisada e testada separadamente; preserve compatibilidade.
- Nenhuma escrita no Protheus, SQL arbitrário, caminho de arquivo fornecido pelo navegador, bypass de sessão, senha registrada ou segredo no frontend. API HTTP apenas 127.0.0.1, mesma origem, CSRF, CSP, papéis validados no servidor; não expor por LAN/túnel/proxy.
- Dados fictícios rotulados; sem fallback silencioso. Sem valor inventado, zero para indisponível, soma de UM distintas ou confusão entre confirmado e hipótese. Valores Decimal vindos da API são strings, preserve precisão.
- Diferenciar risco/exposição, cenário, proposta, aprovação local e benefício verificado. Não representar simulação não publicável como decisão aprovada; novas prévias não estão todas disponíveis na API.
- Não ocultar motivo de bloqueio, data-base, origem, versão, unidade, validade de premissas e evidência. Preservar avisos mesmo quando IA destaca poucos fatos.
- Sem alterar testes para acomodar regressão. Não copiar logs privados ao GitHub.

## UX funcional: proposta inicial, não design final
1. Entrada e contexto: login, empresa/filial autorizada, identidade/papel, validade de sessão; estado de fonte e versão ativa.
2. Central executiva: prioridades acionáveis, exposição financeira e serviço, horizonte, restrição e ação sugerida. Comparação dos quatro cenários de compra (somente confirmado, novas compras, negociação, combinação). Navegar do resumo ao SKU/documento/evidência. Não criar KPI sem fonte.
3. PCP: MRP por SKU/dia, estoque e necessidades, MPS/OPs, BOM e motivo de bloqueio, triagem por material/capacidade. Mostrar datas necessárias vs possíveis, ordens existentes vs propostas. Não confundir triagem com ótimo global.
4. Compras: quantidade, UM, lote/múltiplo, data limite, entrega, PC existente/negociação hipotética; impacto e motivo; filtros e paginação.
5. Estoque/qualidade: saldo elegível vs físico quando disponível, validade, FEFO, bloqueios, ruptura, excesso e recuperação condicional.
6. Finanças/controladoria: margem, caixa, custo, exposição, alternativas e decisões com restrições; só exibir métricas disponíveis para o papel. ROI realizado só com evidência.
7. Oráculo: pergunta, contexto, seleção de fatos, links/referências, modo determinístico/IA, erro/indisponibilidade. Não anunciar autonomia, nem cobertura universal de Protheus.
8. Decisões: alternativas elegíveis/não elegíveis e motivos, publicação e revisão locais com reautenticação, histórico e separação de papéis. Não permitir aprovação do candidato bloqueado.
9. Integridade: versão, sincronização, fonte, atualização pendente, erros e recuperação. Cadastro administrativo atual permanece CLI; ações não expostas não devem parecer funcionais.

A identidade visual medieval (metal, bigorna, forja, proteção) é direção conceitual; o proprietário definirá seu design no Codex. Priorize legibilidade industrial, acessibilidade, latência percebida e tarefas reais; não impor animações pesadas. Suportar reduced-motion, teclado, foco visível, contraste, mensagens de erro, responsividade. Sem dados/ações decorativas falsas.

## API a conferir no código
Prefixo /api/v1: login, session, status, overview, products, sku, operations, oracle, financial, decisions, decisions/read, decisions/publish, decisions/review, logout. GET/POST conforme SERVICE_API.md e service_api.py. POST autenticado exige Origin correto e X-CSRF-Token; credencial de reautenticação nas operações exigidas. Paginação de produtos/operations, sessão vinculada à empresa/papel. Contexto/premissas configurados no servidor e vinculados à versão. Não usar CORS ou sessão em localStorage.

## Execução e aceite
No CMD em protheus_mvp:
```cmd
git pull --ff-only origin main
python -B web_app_demo.py --modelo qwen-otimizado
```
Demo cria bancos temporários fictícios e imprime credenciais temporárias. Não reaproveitar dados ou senhas em instalação real; Ctrl+C encerra. Ver WEB_INTERFACE.md.

Validar em navegador real (Playwright se disponível): login e logout, troca de empresa apenas autorizada, permissões negativas, filtros, paginação, detalhes de SKU, cenário, gráficos, compra/OP bloqueada, finanças, Oráculo com e sem modelo, proposta/revisão, erro de versão e sessão expirada; larguras 375/768/1440, teclado e reduced-motion. Testar dados vazios, indisponíveis, requisição lenta e falha; nenhuma chamada externa inesperada. Assegurar que evidências e restrições não sejam perdidas. Medir tempos observados sem prometer SLA. Executar novamente python -B validate_all.py --modelo qwen-otimizado, reportar novo SHA limpo, contagem e falhas. Preservar baseline 482 testes, acrescentar os necessários para alterações. Não declarar teste de navegador executado se não executou.

## Entregáveis
Mapa das telas e tarefas por papel, inventário de componentes/rotas, implementação após diretriz visual do proprietário, testes de navegador e regressão, instruções de execução e lista explícita de lacunas. Gate B é experiência local validada; Gate C continua exigindo conciliação Protheus real, SX3, segurança, privacidade e aceite do cliente. Não anunciar produto de produção homologado.
