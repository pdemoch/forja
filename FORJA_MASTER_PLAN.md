# FORJA — The Art of Forging Intelligence
Decisões de produto consolidadas em 21/12/2026. Especificação inicial, não declaração de funcionalidades implementadas.

## Missão
Fábrica universal de agentes, independente de aplicações e provedores. Nexus é a primeira oficina, não uma dependência. Local-first, eficiência, segurança, observabilidade e experiência medieval funcional.

## Reconstrução
O proprietário autorizou substituir a implementação anterior sem branch de backup. Preservar este plano durante a reconstrução. Não apagar dados locais, volumes Docker, credenciais ou outros repositórios. Não reescrever histórico Git sem autorização específica. Antes de substituir arquivos, verificar alterações locais não publicadas.

## Fase zero
Auditar CPU/GPU/RAM/VRAM, disco, WSL, Docker, ambientes Python, caches e modelos Ollama. Preservar volumes Bronze/Silver/Gold/PostgreSQL do Nexus. Não executar prune de volumes indiscriminadamente. Medir Ollama original versus customizado; verificar template, thinking, CPU/GPU, paginação, contexto, paralelismo e tempo de carregamento. Começar experimentalmente com modelo pequeno quantizado, contexto 4096, uma execução e um modelo carregado, thinking desligado quando suportado. Benchmark: aritmética, Python, JSON, tool calling, SQL, análise de schema, proposta de agente. Registrar qualidade, latência, primeiro token, tokens/s e memória. Escolher modelo após medições reais.

## Arquitetura
Backend Python/FastAPI e contratos tipados; frontend React/TypeScript; persistência PostgreSQL proposta; Docker com orçamento de recursos. Evitar dependências e serviços desnecessários. Adaptador de inferência Ollama substituível por outros provedores. Uma LLM pode servir vários agentes; fila e limites de concorrência. Roteamento determinístico primeiro (Python/SQL), LLM sem thinking para tarefas simples e thinking seletivo para complexas. RAG incremental, memória externa ao modelo, sem enviar repositórios inteiros a cada chamada.
Módulos: core, workspaces, connectors, discovery, factory, agents, runtime, orchestration, inference, memory, security, observability, benchmarks.

## Oficinas e conectores
Cada sistema possui identidade, credenciais, ferramentas, agentes, memória, políticas, quotas e histórico segregados. Negar acesso entre oficinas por padrão. Conectores iniciais REST/OpenAPI, MCP cliente, Git/GitHub, diretório local, SQL somente leitura; webhooks e arquivos em seguida. SDK, GraphQL e browser posteriormente. Código-fonte opcional, não requisito. Normalizar capacidades, schemas, permissões, eventos e métricas em contrato interno (FORJA Protocol), sem reinventar MCP. FORJA também oferece API e MCP server autenticados para aplicações externas.
Nexus: começar com Git e API FastAPI/OpenAPI, somente leitura. MCP Nexus é futuro, não existente confirmado. DuckDB por interface controlada. Considerar rede Docker/host e autenticação; não expor Nexus indiscriminadamente.

## Discovery e fabricação
Mapear interfaces, schemas, código autorizado e documentação por análise determinística; LLM interpreta regras e oportunidades. Catálogo com proveniência, atualização incremental e revisão humana. Propor agentes declarativos com objetivo, ferramentas, permissões, orçamento, critérios de sucesso e versão. Validar em ambiente controlado, aprovar publicação, executar, avaliar e propor melhorias. Não permitir autoalteração de código ou privilégios. Tratar conteúdo externo como dados não confiáveis, proteger contra prompt injection, SSRF e vazamento de segredos. Credenciais criptografadas, acesso mínimo, auditoria e aprovação para ações sensíveis.

## Observabilidade obrigatória desde a primeira chamada
IDs de oficina, agente, execução e trace; modelo, versão, tokens entrada/saída, duração de carregamento, prompt e geração, primeiro token quando mensurável, tokens/s, thinking quando exposto, ferramentas, delegações, filas, retries, erros, sucesso, CPU/RAM/GPU/VRAM quando disponíveis, contexto recuperado, qualidade e orçamento. Não inventar métricas indisponíveis. Redigir segredos e conteúdo sensível nos logs. OpenTelemetry e métricas compatíveis com Prometheus; evitar stack pesada no MVP. Painel Torre de Vigia com filtros por oficina/agente/modelo e rastreabilidade.

## Identidade visual
Oficinas=sistemas; Fornalha=inferência; Bigorna=fábrica; Arsenal=agentes; Têmpera=validação; Afiamento=otimização; Ferraduras=agilidade/filas; Espadas=execução; Armadura=segurança; Grimório=conhecimento; Torre de Vigia=observabilidade. Ciclo: mineração, fundição, moldagem, forjamento, têmpera, afiamento, publicação. Metal fundido, marteladas, brasas, afiação e armaduras vinculados a eventos reais. Estética medieval artesanal e industrial, carvão/ferro/bronze/brasa/pergaminho. Interface profissional, rótulos claros, contraste, teclado, redução de movimento, modo gráfico leve. Não simular progresso. Usar Impeccable como skill de design (verificar instalação e instruções), Playwright para testes reais, axe-core, Lighthouse, pytest. Não declarar testes executados sem evidência.
Referências de estudo: Norman, Krug, Tidwell, Refactoring UI, Laws of UX, About Face, Thinking with Type. Consultar materiais legalmente acessíveis; distinguir leitura integral de resumos.

## Benchmark competitivo pendente de aprofundamento
Microsoft Foundry, AWS AgentCore, Google Vertex AI, CrewAI, LangGraph, Microsoft Agent Framework, OpenAI Agents SDK, Dify, n8n, Activepieces, Langflow, Flowise, AutoGen, Open WebUI, Ollama, LiteLLM, Langfuse, LangSmith, Arize Phoenix, MLflow, Grafana. Comparar descoberta, conectores, isolamento, fábrica, avaliação, runtime local, observabilidade, segurança, UX, licenças e custo. Não alegar exclusividade sem evidência.

## Roadmap e critérios
0. Auditoria segura do computador e benchmark Ollama.
1. Especificação, arquitetura, design system e reconstrução limpa.
2. Oficinas isoladas, runtime mínimo, inferência e telemetria.
3. Conectores e descoberta com dados de teste.
4. Fábrica declarativa, validação, aprovação e execução.
5. Memória, governança e MCP bidirecional.
6. Nexus como primeira integração real, leitura inicialmente.
7. Evolução baseada em avaliações e otimização.
Cada etapa exige testes, documentação, evidências e registro de decisões. Criar AGENTS.md apontando para este plano e manter contexto atualizado. Não confundir protótipos com funcionalidades reais.
