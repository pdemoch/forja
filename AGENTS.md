# Instruções de implementação — FORJA Protheus

Leia FORJA_MASTER_PLAN.md e protheus_mvp/README.md antes de alterar o projeto.

- Escopo exclusivo TOTVS Protheus, planejamento industrial. Não construir uma fábrica genérica de agentes.
- Preservar a base fictícia e seus resultados de controle; executar testes antes/depois de mudanças e registrar o que realmente foi executado.
- Nenhum código de filial, armazém, tipo, status, nome físico de tabela ou campo específico de empresa deve ser embutido no motor de planejamento. Resolver por perfil validado. Não assumir que campos MVP_* são nativos.
- Manter cálculo MPS/MRP determinístico e auditável. LLM local é camada de consulta, interpretação e explicação, nunca fonte de saldo, quantidade, data ou decisão matemática.
- Não enviar credenciais, dados reais, arquivos de ERP ou conhecimento privado para GitHub público. Somente leitura; não emitir OP ou PC no MVP/POC.
- Não alterar o Nexus nem seus volumes, bancos, arquivos ou serviços.
- Não limpar ambientes locais, Docker ou modelos Ollama. Inventário de hardware/benchmark apenas com autorização e medição real.
- Interface em português, centrada em decisões humanas, sem JSON como experiência principal. Validar acessibilidade e fluxos reais de navegador; não declarar Playwright/Impeccable executados sem evidência.
- Implementar fases incrementalmente, com testes de equivalência entre empresas, limites explícitos e falhas fechadas.
