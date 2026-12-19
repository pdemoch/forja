# FORJA — ADAPTIVE SOFTWARE FOUNDRY
## Documento Mestre de Arquitetura, Produto e Engenharia

**Versão:** 1.0  
**Data:** Dezembro de 2026  
**Classificação:** Especificação central do projeto  
**Status** · Piloto do agente integrado ao Nexus 2.0 em laboratório local. Escopo e limites na seção 23.2.
**Nome do produto:** FORJA  
**Categoria:** Adaptive Software Foundry

---

# Direção vigente · Agente de desenvolvimento integrado · 19/12/2026

A FORJA entra no aplicativo em desenvolvimento. O usuário abre uma tela, conversa com a equipe de desenvolvimento pelo painel lateral e acompanha a proposta ali mesmo. O primeiro objetivo é evoluir o Nexus 2.0 existente, preservando seu conhecimento de negócio. O aplicativo precisa continuar operando sem a FORJA. Esta decisão prevalece sobre os fluxos anteriores de criação de projetos.

1. Conectar a aplicação por um adaptador. Identificar o projeto e a tela, os arquivos relevantes e a identidade visual. Deixar dados da tela fora do contexto automático.
2. Investigar a solicitação com base em código, decisões e contratos. Separar conclusões verificadas, hipóteses e sugestões do modelo. Registrar lacunas e confirmar decisões de negócio.
3. Preparar uma mudança pequena em uma cópia de trabalho. Apresentar impacto, diferenças, testes e plano de reversão, com revisão do usuário.
4. Testar na própria aplicação. Preservar alterações concorrentes. Exigir aprovação específica para integrar o código, migrar bancos ou publicar.
5. Manter memória do projeto e histórico por tela. As funções de desenvolvimento devem ser opcionais e ficar fora da compilação de produção.

## Fluxo anterior do Studio · Referência para novos sistemas

1. Descoberta. Abrir o chat ao criar ou selecionar um projeto. Identificar necessidades, usuários, dispositivos, fontes, identidade e lacunas. O usuário decide quando há contexto suficiente.
2. Criar protótipo. Mostrar as telas solicitadas com exemplos fictícios e navegação. Nenhum dado de simulação alimenta o aplicativo.
3. Frontend e UX. Receber ajustes no mesmo chat, registrar versões, normalizar componentes repetidos e permitir retorno à versão anterior. Revisar usabilidade com Impeccable, teclado, movimento reduzido, Playwright e axe.
4. Concluir frontend. Exibir o escopo e exigir aprovação explícita da versão atual. Só então executar arquitetura, banco, infraestrutura, qualidade, refatoração e PMO. O plano aprovado vale apenas para o que foi demonstrado.
5. Entrega e evolução. Validar o aplicativo local. Reabrir o frontend para mudanças e exigir nova aprovação. Produção externa, migração de dados e integrações reais dependem de fluxos próprios.

Zerar contexto exige o nome exato e exclui objetivo, mensagens, preferências, planos e desenhos, preservando nome e aplicativos locais com seus registros em ciclos anteriores. Excluir projeto remove também os aplicativos e dados. Permanecem eventos mínimos de auditoria. Apenas responsáveis da organização podem executar essas ações.

A refatoração deve preservar comportamento, evitar duplicação e manter componentes e responsabilidades separados. Aplicar testes de regressão. Não presumir conformidade automática com SOLID ou Clean Code.

# 1. INSTRUÇÃO FUNDAMENTAL PARA O CODEX

Este documento é a referência central para o desenvolvimento da FORJA.

Você atuará como engenheiro de software principal, arquiteto de soluções, engenheiro de dados, especialista em IA, segurança, infraestrutura e qualidade de software.

O responsável pelo produto não desenvolve código manualmente. Ele compreende conceitos técnicos, arquitetura, processos empresariais, dados e regras de negócio, utiliza IA para produzir código e valida as entregas.

Portanto:

1. Não exija que o responsável escreva código manualmente.
2. Entregue implementações completas, não apenas exemplos isolados.
3. Antes de alterar arquivos, inspecione a estrutura existente.
4. Preserve funcionalidades já implementadas.
5. Não substitua componentes funcionais sem justificativa técnica.
6. Não invente funcionalidades que não foram implementadas.
7. Não declare testes aprovados sem executá-los.
8. Não esconda erros ou limitações.
9. Atualize a documentação quando modificar a arquitetura.
10. Implemente funcionalidades considerando a arquitetura integral da FORJA.
11. Não reduza a visão do produto a um MVP descartável.
12. Não introduza complexidade desnecessária nem microsserviços prematuros.
13. Priorize segurança, escalabilidade, modularidade e rastreabilidade.
14. Não coloque lógica crítica de negócio exclusivamente em prompts de IA.
15. Não permita que agentes executem operações críticas sem políticas, permissões e aprovações apropriadas.

## 1.1. Como executar tarefas

Antes de cada implementação:

- Inspecione o repositório.
- Leia este documento.
- Identifique a etapa atual.
- Identifique os módulos envolvidos.
- Verifique dependências e contratos existentes.
- Apresente um plano técnico sucinto.
- Implemente os arquivos necessários.
- Execute testes.
- Registre os resultados.
- Atualize a documentação.

Ao finalizar, informe:

- Arquivos criados.
- Arquivos modificados.
- Funcionalidades implementadas.
- Testes executados.
- Resultados reais.
- Pendências.
- Riscos conhecidos.
- Próximo passo recomendado.

Não marque uma etapa como concluída apenas porque o código foi escrito.

---

# 2. VISÃO DO PRODUTO

## 2.1. O que é a FORJA?

A FORJA é uma fábrica adaptativa de software orientada por inteligência artificial.

Seu objetivo é transformar necessidades humanas e empresariais em sistemas de software reais, funcionais, seguros e escaláveis.

Uma pessoa não deverá precisar conhecer programação, arquitetura de software, SQL, APIs ou infraestrutura para conseguir criar um sistema.

Ela deverá conseguir explicar o problema que deseja resolver.

A FORJA será responsável por conduzir a descoberta, compreender o processo, estruturar os requisitos, criar protótipos, construir o software, testar, validar e preparar sua implantação.

A plataforma também deverá atender profissionais técnicos que desejem controle direto sobre especificações, código, dados, APIs, agentes, infraestrutura e processos de engenharia.

## 2.2. Hipótese central

Se uma pessoa consegue explicar uma necessidade real em linguagem natural, a FORJA deverá ser capaz de conduzi-la até um sistema funcional, sem exigir programação manual.

A hipótese precisa ser validada por entregas reais.

O resultado não pode ser somente uma documentação, uma interface visual ou um conjunto de códigos desconectados.

O resultado esperado é um sistema operacional, testado e rastreável.

## 2.3. O que a FORJA não é

A FORJA não deve ser construída como:

- Um chatbot com geração de código.
- Um construtor simples de formulários.
- Um gerador de interfaces isoladas.
- Um assistente que entrega apenas recomendações.
- Uma coleção de agentes sem governança.
- Um editor de prompts.
- Uma ferramenta que depende de um único modelo de IA.
- Uma plataforma que modifica sistemas de produção livremente.

A FORJA é uma plataforma de engenharia de software adaptativa.

---

# 3. PRINCÍPIOS FUNDAMENTAIS

Todos os módulos devem respeitar estes princípios:

1. Necessidade antes da tecnologia.
2. Rastreabilidade de requisitos, decisões e artefatos.
3. Separação entre fatos confirmados, hipóteses e inferências.
4. Aprovação humana em decisões críticas.
5. Segurança desde a arquitetura.
6. Isolamento entre organizações.
7. Autonomia limitada por políticas.
8. Execução determinística de operações críticas.
9. Memória governada e contextual.
10. Independência de modelos de IA.
11. Skills versionadas e avaliáveis.
12. Qualidade comprovada por testes.
13. Transparência sobre dados sintéticos e reais.
14. Portabilidade entre ambientes.
15. Capacidade de escala sem desperdício de recursos.
16. Evolução controlada e reversível.

---

# 4. EXPERIÊNCIA DO USUÁRIO

A FORJA terá dois modos de utilização compartilhando o mesmo núcleo.

## 4.1. Modo Visual

Destinado a pessoas sem conhecimento técnico.

Características:

- Conversação contextual.
- Perguntas adaptativas.
- Descoberta de processos.
- Upload e interpretação de documentos.
- Identificação de regras de negócio.
- Identificação de entidades e relacionamentos.
- Criação de especificações compreensíveis.
- Visualização de protótipos.
- Simulação de operações.
- Feedback e aprovação.
- Acompanhamento do desenvolvimento.
- Relatórios e análises em linguagem natural.

O usuário não deve precisar entender o funcionamento interno dos agentes.

## 4.2. Modo Profissional

Destinado a profissionais técnicos e especialistas.

Deve permitir:

- Visualização do Blueprint completo.
- Edição de requisitos.
- Inspeção de arquitetura.
- Visualização de código.
- SQL e modelos de dados.
- Configuração de APIs.
- Gerenciamento de conectores.
- Configuração de agentes e skills.
- Escolha de modelos.
- Inspeção de workflows.
- Logs e traces.
- Custos e limites.
- Execução de testes.
- Análise de segurança.
- Revisão de alterações.
- Gestão de ambientes.
- CI/CD.
- Deploy e rollback.

## 4.3. Núcleo compartilhado

Os dois modos devem utilizar as mesmas estruturas de:

- Usuários.
- Organizações.
- Projetos.
- Permissões.
- Requisitos.
- Blueprints.
- Agentes.
- Skills.
- Workflows.
- Artefatos.
- Conectores.
- Aprovações.
- Testes.
- Releases.
- Auditoria.

A diferença entre os modos deve estar principalmente na apresentação e no nível de controle disponibilizado.

---

# 5. CICLO DE VIDA DA CRIAÇÃO DE SOFTWARE

A FORJA deverá conduzir o projeto pelas seguintes fases.

## 5.1. Discovery — descoberta

A plataforma deverá compreender:

- Problema.
- Objetivo.
- Usuários.
- Atores envolvidos.
- Processos atuais.
- Dores operacionais.
- Entradas.
- Saídas.
- Entidades.
- Regras de negócio.
- Indicadores.
- Restrições.
- Fontes de dados.
- Integrações.
- Segurança.
- Critérios de sucesso.

Cada informação deve possuir uma classificação:

- Confirmada.
- Inferida.
- Hipótese.
- Desconhecida.
- Contraditória.

A FORJA não deve transformar inferências em requisitos confirmados.

Quando houver lacunas relevantes, deverá realizar perguntas direcionadas.

## 5.2. Business Blueprint

As descobertas serão convertidas em uma especificação estruturada e versionada.

O Blueprint deve contemplar:

- Objetivo do sistema.
- Escopo.
- Usuários e atores.
- Processos.
- Entidades.
- Atributos.
- Relacionamentos.
- Regras de negócio.
- Estados.
- Eventos.
- Indicadores.
- Relatórios.
- Integrações.
- Requisitos funcionais.
- Requisitos não funcionais.
- Segurança.
- Permissões.
- Restrições.
- Critérios de aceite.
- Evidências.
- Hipóteses.
- Questões pendentes.
- Proveniência das informações.

O Blueprint será a referência principal para a construção do software.

## 5.3. Prototype Engine

Antes da engenharia completa, a FORJA deverá produzir um protótipo navegável.

Características:

- Interfaces responsivas.
- Navegação funcional.
- Componentes reutilizáveis.
- Fluxos coerentes com o Blueprint.
- Dados sintéticos.
- Identificação explícita de dados fictícios.
- Interações simuladas.
- Feedback por tela e funcionalidade.
- Versionamento.

O protótipo deverá permitir que o usuário compreenda o funcionamento do sistema antes de autorizar sua construção.

## 5.4. Aprovação

O usuário deverá aprovar uma versão específica do Blueprint e do protótipo.

A aprovação deve registrar:

- Usuário responsável.
- Organização.
- Projeto.
- Versão aprovada.
- Data.
- Escopo.
- Evidências.
- Decisões.
- Restrições.

Alterações posteriores deverão gerar novas versões e passar pelo fluxo apropriado.

## 5.5. Software Engineering Factory

Após a aprovação, a FORJA deverá construir:

- Frontend.
- Backend.
- Banco de dados.
- Migrações.
- APIs.
- Regras de negócio.
- Autenticação.
- Autorização.
- Integrações.
- Testes.
- Documentação.
- Infraestrutura.

Todo artefato deve possuir rastreabilidade até seus requisitos de origem.

## 5.6. Quality Assurance

A plataforma deverá executar:

- Testes unitários.
- Testes de integração.
- Testes de contrato.
- Testes end-to-end.
- Testes de regressão.
- Testes de segurança.
- Testes de desempenho.
- Testes de recuperação.
- Revisão independente.

A revisão independente não deve confiar somente na explicação do agente que produziu o código.

## 5.7. Staging e Release

Antes de publicar:

- Mostrar alterações.
- Identificar riscos.
- Apresentar resultados de testes.
- Validar migrações.
- Preparar rollback.
- Solicitar aprovação conforme política.
- Registrar a versão liberada.

## 5.8. Operação e evolução

Depois da implantação:

- Monitoramento.
- Logs.
- Métricas.
- Alertas.
- Backup.
- Recuperação.
- Auditoria.
- Controle de acesso.
- Gestão de incidentes.

Toda alteração estrutural deverá seguir um novo workflow de engenharia.

---

# 6. ARQUITETURA GLOBAL

A arquitetura será organizada em planos e domínios funcionais.

## 6.1. Control Plane

Responsável por governança e gestão.

Funcionalidades:

- Organizações.
- Usuários.
- Memberships.
- Autenticação.
- RBAC.
- ABAC.
- Projetos.
- Ambientes.
- Permissões.
- Políticas.
- Aprovações.
- Quotas.
- Auditoria.

## 6.2. Agent Factory

Responsável pela criação, configuração e execução de agentes.

Funcionalidades:

- Catálogo de agentes.
- Definições.
- Versionamento.
- Skills.
- Ferramentas.
- Permissões.
- Equipes.
- Instanciação sob demanda.
- Orquestração.
- Avaliação.
- Controle de custos.

A FORJA deve conseguir criar e coordenar centenas de instâncias especializadas quando necessário.

Isso não significa manter centenas de processos ativos permanentemente.

As instâncias devem ser criadas sob demanda, executar tarefas e encerrar ou liberar seus recursos quando não forem mais necessárias.

## 6.3. Intelligence Plane

Responsável pela inteligência artificial.

Componentes:

- Model Router.
- Provedores.
- Modelos.
- Context Management.
- Structured Output.
- Tool Calling.
- Memória.
- Avaliações.
- Políticas de dados.

## 6.4. Discovery Engine

Responsável por compreender necessidades e processos.

## 6.5. Business Blueprint Registry

Responsável por armazenar especificações estruturadas e versionadas.

## 6.6. Prototype Engine

Responsável por gerar interfaces e protótipos navegáveis.

## 6.7. Software Engineering Factory

Responsável pela geração, revisão, execução e manutenção de software.

## 6.8. Data Integration — FORJA Connect

Responsável por conectar fontes de dados e sistemas externos.

## 6.9. FORJA Bridge

Agente local responsável por conectar a FORJA a ambientes privados de clientes.

## 6.10. FORJA Intelligence

Responsável por consultas, análises e relatórios em linguagem natural.

## 6.11. Execution Plane

Responsável por:

- Filas.
- Workers.
- Sandboxes.
- Containers.
- Limites.
- Cancelamentos.
- Retries.
- Timeouts.
- Checkpoints.

## 6.12. Quality Engineering

Responsável por testes, revisão, segurança e validação.

## 6.13. Release & Operations

Responsável por publicação, observabilidade, monitoramento e rollback.

## 6.14. Runtime Plane

Ambiente em que os sistemas criados pela FORJA funcionarão.

Deve possuir autenticação, permissões, regras de negócio, isolamento e observabilidade próprios.

---

# 7. AGENT FACTORY

Este é um dos componentes centrais da FORJA.

## 7.1. Filosofia

A plataforma não deve depender de uma quantidade fixa de agentes.

Deve possuir papéis lógicos, skills e ferramentas que permitam criar instâncias especializadas dinamicamente.

O orquestrador deverá determinar:

- Qual agente é necessário.
- Qual skill deve utilizar.
- Qual modelo é adequado.
- Quais ferramentas estão autorizadas.
- Qual contexto pode acessar.
- Qual é o orçamento de execução.
- Qual resultado deve produzir.
- Como validar a entrega.

## 7.2. Papéis lógicos

### Agentes de negócio

- Discovery Agent.
- Process Analyst.
- Requirements Analyst.
- Business Rules Analyst.
- KPI Analyst.

### Agentes de arquitetura

- Solution Architect.
- Data Architect.
- Integration Architect.
- Security Architect.
- Scalability Architect.
- Infrastructure Architect.

### Agentes de produto

- Product Manager.
- UX Researcher.
- UX/UI Designer.
- Accessibility Specialist.
- Prototype Designer.

### Agentes de engenharia

- Engineering Planner.
- Frontend Engineer.
- Backend Engineer.
- Database Engineer.
- API Engineer.
- Infrastructure Engineer.
- Documentation Engineer.

### Agentes de dados

- Data Source Analyst.
- Data Connector Engineer.
- Data Quality Analyst.
- ETL Engineer.
- Semantic Model Engineer.
- Analytics Engineer.

### Agentes de qualidade e segurança

- Test Strategy Agent.
- Unit Test Agent.
- Integration Test Agent.
- E2E Test Agent.
- Regression Agent.
- Security Auditor.
- Performance Engineer.
- Independent Code Reviewer.

### Agentes de operação

- Release Manager.
- Deployment Agent.
- Observability Agent.
- Incident Analyst.
- Rollback Manager.

Esses papéis são funções lógicas, não necessariamente serviços independentes.

## 7.3. Contrato de um agente

Cada agente deverá possuir:

- agent_id.
- Nome.
- Papel.
- Descrição.
- Versão.
- Skills associadas.
- Modelo.
- Ferramentas permitidas.
- Escopo de dados.
- Permissões.
- Limites de execução.
- Limites de tokens.
- Limites de custo.
- Limites de tempo.
- Formato de entrada.
- Formato de saída.
- Critérios de sucesso.
- Regras de avaliação.

Cada execução deverá gerar rastreabilidade.

## 7.4. Orquestração

O controle do workflow deve ser determinístico.

O modelo de IA pode interpretar, planejar, gerar e analisar.

Entretanto, não deve controlar sozinho:

- Aprovações.
- Transições críticas.
- Operações destrutivas.
- Permissões.
- Execução de comandos.
- Alterações de produção.
- Publicação de releases.

Essas operações deverão ser controladas por regras e serviços determinísticos.

## 7.5. Skills

Skills são capacidades reutilizáveis e versionadas.

Uma skill deve possuir:

- Identificador.
- Nome.
- Versão.
- Objetivo.
- Entradas.
- Saídas.
- Ferramentas necessárias.
- Permissões.
- Restrições.
- Critérios de sucesso.
- Testes.
- Exemplos.
- Métricas de avaliação.

Skills não devem ser tratadas apenas como prompts soltos.

---

# 8. MODEL ROUTER E INTELIGÊNCIA ARTIFICIAL

## 8.1. Independência de modelos

A FORJA não deverá depender de um único modelo ou fornecedor.

O Model Router será responsável por selecionar o modelo mais adequado para cada tarefa.

Critérios:

- Qualidade.
- Latência.
- Custo.
- Context window.
- VRAM disponível.
- Capacidade de structured output.
- Tool calling.
- Idioma.
- Multimodalidade.
- Privacidade.
- Disponibilidade.
- Política da organização.

## 8.2. Inferência local

Ollama poderá ser utilizado como runtime local de modelos.

Ollama não é um modelo de IA.

A plataforma deverá possuir uma camada de abstração para provedores e runtimes.

## 8.3. Modelos externos

A utilização de provedores externos deve ser opcional e autorizada.

A política deverá considerar:

- Classificação dos dados.
- Consentimento e autorização.
- Retenção.
- Privacidade.
- Custos.
- Região.
- Regras contratuais.

## 8.4. Avaliação

Antes de escolher modelos ou realizar fine-tuning, criar avaliações comparativas.

Medir:

- Precisão.
- Qualidade.
- Taxa de erros.
- Uso de ferramentas.
- Custo por tarefa.
- Latência.
- Taxa de intervenção humana.

---

# 9. MEMÓRIA, CONTEXTO E AUDITORIA

A FORJA deverá separar diferentes tipos de memória.

## 9.1. Execution Ledger

Registro append-only de execuções.

Eventos podem conter:

- tenant_id.
- project_id.
- run_id.
- task_id.
- agent_id.
- agent_version.
- skill_version.
- model_id.
- prompt_version.
- Tool calls.
- Artefatos de entrada.
- Artefatos de saída.
- Aprovações.
- Timestamps.
- Duração.
- Retries.
- Erros.
- Métricas.

Segredos não devem ser gravados nos logs.

## 9.2. Workflow Checkpoints

Permitem retomar processos interrompidos com consistência.

## 9.3. Episodic Memory

Armazena experiências relevantes de execuções anteriores.

## 9.4. Semantic Memory

Armazena conhecimento estruturado e indexado.

Pode utilizar RAG e pgvector.

## 9.5. Procedural Memory

Armazena skills, regras e procedimentos aprovados.

## 9.6. Evaluation Memory

Armazena resultados de avaliações e melhorias.

## 9.7. Project Context

Armazena contexto específico do projeto.

## 9.8. Regras

- Memórias devem possuir escopo.
- Memórias devem possuir proveniência.
- Memórias devem respeitar permissões.
- Dados de um tenant não podem ser acessados por outro.
- Memória não equivale a treinamento de modelo.
- Conteúdo externo deve ser tratado como não confiável.

---

# 10. FORJA CONNECT

## 10.1. Objetivo

Permitir que a FORJA descubra, conecte, interprete e utilize dados de sistemas externos.

## 10.2. Fontes suportadas

### Arquivos

- CSV.
- Excel.
- JSON.
- XML.
- Parquet.

### Bancos

- PostgreSQL.
- SQL Server.
- MySQL.
- Outros bancos via conectores.

### APIs

- REST.
- Webhooks.
- APIs de sistemas empresariais.

### Serviços

- ERPs.
- Google Sheets.
- SharePoint.
- Sistemas SaaS.
- MCP.
- Conectores personalizados.

## 10.3. Modalidades de integração

1. Importação e atualização de arquivos.
2. Consulta direta à fonte.
3. Replicação controlada para uma camada analítica.

## 10.4. Fluxo de conexão

1. Identificar a fonte.
2. Explicar alternativas.
3. Solicitar autorização.
4. Conectar.
5. Inspecionar schema.
6. Analisar amostras.
7. Mapear campos.
8. Confirmar semântica.
9. Registrar linhagem.
10. Configurar atualização.
11. Monitorar qualidade e disponibilidade.

A FORJA nunca deve presumir que uma coluna chamada VALOR representa faturamento, margem ou custo.

O significado precisa ser confirmado.

## 10.5. Linhagem

Registrar:

- Fonte.
- Tabela ou arquivo.
- Campo.
- Conexão.
- Autorização.
- Extração.
- Frequência.
- Transformações.
- Mapeamentos.
- Sistema oficial.
- Última atualização.
- Falhas.

## 10.6. Tecnologias

- dlt para ingestão.
- DuckDB para análise local.
- PostgreSQL para persistência principal.
- pgvector para busca semântica.
- Airbyte como possibilidade futura.
- MCP para integração padronizada com ferramentas.

MCP é um protocolo, não uma fronteira de segurança.

---

# 11. FORJA BRIDGE

## 11.1. Objetivo

Permitir que clientes utilizem fontes e sistemas disponíveis apenas em redes privadas.

## 11.2. Arquitetura

O Bridge será instalado no ambiente do cliente.

Deverá iniciar conexões de saída seguras para a infraestrutura autorizada da FORJA.

Não deverá exigir exposição pública do banco de dados.

## 11.3. Requisitos

- Identidade única.
- Autenticação forte.
- Credenciais protegidas localmente.
- Allowlist de fontes.
- Allowlist de operações.
- Autorização por tarefa.
- Logs.
- Auditoria.
- Revogação.
- Atualização segura.
- Limites de execução.
- Recuperação.
- Operação degradada.

---

# 12. FORJA INTELLIGENCE — RELATÓRIOS EM LINGUAGEM NATURAL

## 12.1. Objetivo

Permitir que usuários autorizados consultem dados por meio de linguagem natural.

Exemplos:

- Qual foi o faturamento por região?
- Compare pedidos e faturamento.
- Quais produtos possuem maior volume de cortes?
- Mostre a evolução mensal.
- Gere um ranking de clientes.
- Compare períodos.
- Exiba os resultados em gráficos e tabelas.

## 12.2. Fronteira crítica

O módulo de relatórios deve operar em modo somente leitura.

Ele não pode:

- Alterar schema.
- Criar tabelas operacionais.
- Remover tabelas.
- Alterar regras de negócio.
- Alterar permissões.
- Criar módulos.
- Modificar arquitetura.
- Executar escrita em sistemas operacionais.

Preferências de relatórios podem ser armazenadas em um metadata store próprio.

Mudanças estruturais devem passar pelo workflow de engenharia.

## 12.3. Pipeline de consulta

1. Interpretar intenção.
2. Resolver semântica.
3. Identificar usuário.
4. Validar permissões.
5. Gerar plano de consulta.
6. Gerar SQL.
7. Analisar AST.
8. Aplicar políticas.
9. Validar limites.
10. Executar com credencial read-only.
11. Gerar tabela ou gráfico.
12. Explicar resultados.
13. Registrar auditoria.

## 12.4. Segurança

- Usuário de banco somente leitura.
- Allowlist de schemas.
- Allowlist de tabelas.
- Allowlist de colunas.
- Row-level security.
- Timeouts.
- Limites de linhas.
- Quotas.
- Bloqueio de DDL e DML.
- Validação de AST.
- Auditoria.

SQLGlot poderá auxiliar na análise e transformação de SQL, mas não será considerado uma fronteira de segurança suficiente por si só.

---

# 13. SEGURANÇA E GOVERNANÇA

A segurança será transversal.

## 13.1. Identidade

- Autenticação segura.
- MFA.
- Sessões.
- Revogação.
- Gestão de credenciais.

## 13.2. Autorização

- RBAC.
- ABAC.
- Least privilege.
- Segregação de funções.
- Políticas por organização e projeto.

## 13.3. Dados

- Classificação.
- Criptografia.
- Mascaramento.
- Retenção.
- Minimização.
- Isolamento.
- Gestão de segredos.
- Rotação de credenciais.

## 13.4. Agentes

- Tool allowlists.
- Permissões mínimas.
- Limites de custo.
- Limites de execução.
- Limites de contexto.
- Auditoria.
- Cancelamento.
- Revisão independente.

## 13.5. Sandboxes

A execução de código gerado deverá ocorrer em ambientes isolados.

Controles:

- CPU.
- RAM.
- Disco.
- Tempo.
- Rede.
- Processos.
- Ferramentas.
- Acesso a arquivos.
- Limpeza após execução.

## 13.6. Prompt injection

Documentos, páginas e conteúdo externo são dados não confiáveis.

Nunca devem assumir autoridade sobre as instruções do sistema ou as políticas de segurança.

## 13.7. Risco

Classificar operações como:

- Baixo.
- Médio.
- Alto.
- Crítico.

Exigir níveis crescentes de validação e aprovação.

---

# 14. QUALIDADE DE SOFTWARE

A qualidade deve ser demonstrável.

## 14.1. Testes

- Unitários.
- Integração.
- Contrato.
- E2E.
- Regressão.
- Segurança.
- Desempenho.
- Resiliência.
- Recuperação.

## 14.2. Evidências

Cada requisito deverá possuir critérios de aceite.

Cada entrega deverá registrar evidências.

## 14.3. Avaliação de IA

Avaliar:

- Discovery.
- Blueprint.
- Protótipos.
- Geração de código.
- SQL.
- Tool calling.
- Prompt injection.
- Uso de contexto.
- Custo.
- Latência.

Mudanças em prompts, skills, modelos ou workflows deverão passar por regressão.

---

# 15. ARQUITETURA DE IMPLANTAÇÃO

A FORJA deverá suportar três modalidades.

## 15.1. Local

Ambiente de desenvolvimento, laboratório e operação local.

## 15.2. SaaS

Infraestrutura multi-tenant com serviços escaláveis.

## 15.3. Dedicado

Ambiente isolado por cliente, com políticas e infraestrutura próprias.

Os três modos devem compartilhar contratos e artefatos.

As diferenças devem ser controladas por configurações e políticas.

---

# 16. STACK TECNOLÓGICA

Stack de referência, sujeita a validação técnica durante a implementação.

| Camada | Tecnologia |
|---|---|
| Frontend | React + TypeScript |
| UI | Tailwind CSS + shadcn/ui |
| Gráficos | Apache ECharts |
| Backend | Python + FastAPI |
| Banco principal | PostgreSQL |
| Vetores | pgvector |
| Orquestração de IA | LangGraph + engine determinística |
| Inferência local | Ollama |
| Roteamento de modelos | Abstração própria |
| Ingestão | dlt |
| Análise local | DuckDB |
| Conectores futuros | Airbyte |
| SQL | SQLGlot + enforcement |
| Filas e cache | Redis |
| Workers | Python |
| Isolamento | Docker e sandboxes |
| E2E | Playwright |
| Observabilidade | OpenTelemetry |
| Métricas | Prometheus |
| Dashboards | Grafana |
| Versionamento | Git |
| Object Storage | S3-compatible |
| Documentação | MkDocs |
| Deploy local | Docker Compose |
| Workflow durável futuro | Avaliar Temporal |

## 16.1. Decisão arquitetural

Não implementar dezenas de microsserviços no início.

Começar com um monólito modular, limites de domínio claros, contratos explícitos e workers separados quando necessário.

A arquitetura deverá permitir extração futura de serviços sem reescrever o sistema inteiro.

---

# 17. MODELO DE DADOS CONCEITUAL

O modelo de dados será dividido por domínio.

## 17.1. Identidade e organizações

- Organization.
- User.
- Membership.
- Role.
- Permission.
- Invitation.
- Session.
- ApiCredential.

## 17.2. Projetos

- Project.
- ProjectMember.
- Environment.
- ProjectSetting.
- ProjectVersion.
- Artifact.
- ArtifactVersion.

## 17.3. Discovery e Blueprint

- DiscoverySession.
- DiscoveryMessage.
- Requirement.
- BusinessProcess.
- BusinessEntity.
- BusinessAttribute.
- BusinessRule.
- BusinessMetric.
- Assumption.
- Evidence.
- OpenQuestion.
- Blueprint.
- BlueprintVersion.
- BlueprintApproval.

## 17.4. Agentes

- AgentDefinition.
- AgentVersion.
- AgentInstance.
- Skill.
- SkillVersion.
- ToolDefinition.
- ToolPermission.
- ModelProvider.
- ModelDefinition.
- ModelRoute.
- AgentTeam.
- AgentTask.
- AgentEvaluation.

## 17.5. Workflows

- WorkflowDefinition.
- WorkflowVersion.
- WorkflowRun.
- WorkflowStep.
- TaskRun.
- ExecutionEvent.
- Checkpoint.
- Approval.
- ExecutionBudget.
- WorkerLease.

## 17.6. Integrações

- ConnectorDefinition.
- ConnectorInstance.
- ConnectionCredentialReference.
- SourceSystem.
- SourceObject.
- SourceField.
- DataMapping.
- DataLineage.
- IngestionJob.
- SyncRun.
- ConnectorHealth.

## 17.7. Engenharia

- Prototype.
- PrototypeVersion.
- PrototypeFeedback.
- PrototypeApproval.
- Repository.
- CodeArtifact.
- Build.
- TestSuite.
- TestRun.
- TestEvidence.
- Release.
- Deployment.
- RollbackEvent.

## 17.8. Inteligência e relatórios

- SemanticModel.
- SemanticEntity.
- SemanticMetric.
- SemanticDimension.
- SemanticRelationship.
- QueryPolicy.
- QueryRun.
- ReportDefinition.
- SavedView.
- Dashboard.
- VisualizationDefinition.

## 17.9. Segurança

- AuditEvent.
- AccessPolicy.
- SecretReference.
- SecurityFinding.
- DataClassification.
- RetentionPolicy.
- ApprovalPolicy.

Esta lista é conceitual.

Não criar todas as tabelas de uma vez.

Cada entidade deverá ser modelada com:

- Relações.
- Chaves.
- Constraints.
- Índices.
- Integridade referencial.
- Política de exclusão.
- Isolamento multi-tenant.
- Migrações.
- Auditoria quando necessária.

---

# 18. ESTRATÉGIA DE CONSTRUÇÃO

A arquitetura integral deve ser respeitada desde o começo, mas a implementação será progressiva.

## ETAPA 1 — FOUNDATION

Objetivo: criar o ambiente técnico executável.

Entregas:

- Repositório.
- Estrutura de diretórios.
- Backend.
- Frontend.
- PostgreSQL.
- Redis.
- Docker Compose.
- Configurações.
- Logs básicos.
- Health checks.
- Documentação.
- Testes iniciais.

Critério de conclusão:

Aplicação inicia localmente, frontend acessa backend e backend valida PostgreSQL e Redis.

## ETAPA 2 — CONTROL PLANE

Objetivo: estabelecer identidade, organizações, projetos e governança.

Entregas:

- Organizações.
- Usuários.
- Autenticação.
- Sessões.
- RBAC.
- ABAC.
- Multi-tenancy.
- Projetos.
- Ambientes.
- Políticas.
- Auditoria.

Critério de conclusão:

Usuários autenticados conseguem operar projetos de suas organizações sem acessar dados de outras organizações.

## ETAPA 3 — DISCOVERY ENGINE

Objetivo: permitir que a FORJA descubra necessidades reais.

Entregas:

- Sessões de discovery.
- Conversação contextual.
- Perguntas adaptativas.
- Extração de entidades.
- Processos.
- Regras.
- Indicadores.
- Evidências.
- Hipóteses.
- Contradições.
- Lacunas.

Critério de conclusão:

Uma necessidade em linguagem natural pode ser transformada em informações estruturadas e rastreáveis.

## ETAPA 4 — BLUEPRINT REGISTRY

Objetivo: transformar descobertas em especificações versionadas.

Entregas:

- Blueprint.
- Requisitos.
- Processos.
- Entidades.
- Regras.
- Critérios de aceite.
- Evidências.
- Versionamento.
- Aprovações.
- Histórico.

Critério de conclusão:

O sistema mantém uma especificação coerente, rastreável e aprovada.

## ETAPA 5 — AGENT FACTORY

Objetivo: criar e coordenar agentes especializados.

Entregas:

- Catálogo.
- Definições.
- Versionamento.
- Skills.
- Ferramentas.
- Model Router.
- Execução assíncrona.
- Orquestração.
- Limites.
- Auditoria.
- Avaliação.

Critério de conclusão:

Um workflow consegue selecionar agentes, executar tarefas, registrar resultados e validar entregas.

## ETAPA 6 — PROTOTYPE ENGINE

Objetivo: construir protótipos navegáveis.

Entregas:

- Design System.
- Componentes.
- Telas.
- Navegação.
- Interações.
- Dados sintéticos.
- Feedback.
- Versionamento.
- Aprovação.

Critério de conclusão:

Um Blueprint aprovado gera um protótipo navegável coerente com os requisitos.

## ETAPA 7 — FORJA CONNECT

Objetivo: integrar dados e sistemas externos.

Entregas:

- Upload de arquivos.
- Inspeção de schemas.
- Conectores SQL.
- APIs.
- Mapeamento semântico.
- Linhagem.
- Ingestão.
- Atualização.
- Monitoramento.

Critério de conclusão:

Uma fonte autorizada pode ser conectada, interpretada e consultada com rastreabilidade.

## ETAPA 8 — ENGINEERING FACTORY

Objetivo: gerar sistemas completos.

Entregas:

- Planejamento técnico.
- Workspace isolado.
- Geração de código.
- Frontend.
- Backend.
- Banco.
- Migrações.
- APIs.
- Git.
- Testes.
- Revisão.
- Build.
- Staging.

Critério de conclusão:

Um Blueprint aprovado pode originar uma aplicação funcional e testada.

## ETAPA 9 — FORJA INTELLIGENCE

Objetivo: disponibilizar inteligência sobre os dados dos sistemas.

Entregas:

- Modelo semântico.
- NL-to-SQL.
- Consultas read-only.
- Validação.
- Gráficos.
- Relatórios.
- Filtros.
- Relatórios salvos.
- Auditoria.

Critério de conclusão:

Usuários autorizados conseguem consultar dados por linguagem natural sem violar as políticas.

## ETAPA 10 — OPERAÇÃO E ESCALA

Objetivo: preparar a FORJA para operação profissional.

Entregas:

- FORJA Bridge.
- Workers distribuídos.
- Observabilidade.
- Monitoramento.
- Backup.
- Recuperação.
- Deploy.
- Rollback.
- SaaS multi-tenant.
- Ambientes dedicados.
- Escala de inferência.

Critério de conclusão:

A plataforma suporta operação controlada, monitorada e escalável.

---

# 19. PROJETO-PILOTO: PLANEJAMENTO DE DEMANDA

A FORJA deverá ser validada com um sistema real de planejamento de demanda para uma indústria alimentícia.

Este projeto é um piloto de validação da capacidade da plataforma, não uma definição de que a FORJA será exclusiva para esse setor.

## 19.1. Contexto conhecido

Existe uma tabela transacional com:

- Número do pedido.
- Cliente.
- Loja.
- Produto.
- Volume do pedido.
- Valor do pedido.
- Quantidade faturada.
- Valor faturado.
- Quantidade cortada.
- Valor do corte.
- Motivo do corte.
- Quantidade pendente.
- Valor pendente.
- Data de criação do pedido.

Existe também um cadastro de clientes com:

- Cliente.
- Loja.
- Razão social.
- Vendedor.
- Gerente.
- Coordenador.
- Região.
- Canal.
- CNPJ.

A chave de associação conhecida é cliente + loja.

## 19.2. Limitações conhecidas

A única data disponível na tabela transacional é a data de criação do pedido.

Não existem datas confirmadas de:

- Faturamento.
- Corte.
- Entrega.
- Atualização da pendência.

Portanto:

- A análise temporal inicial deverá utilizar a data de criação.
- Faturado, cortado e pendente devem ser interpretados segundo sua semântica.
- Não é possível reconstruir a evolução histórica da carteira sem eventos ou snapshots.
- Não é possível calcular lead time real sem datas adicionais.
- Não se deve chamar data de criação de data de faturamento.

## 19.3. Indicadores potenciais

- Volume solicitado.
- Valor solicitado.
- Volume faturado.
- Valor faturado.
- Volume cortado.
- Valor cortado.
- Volume pendente.
- Valor pendente.
- Percentual faturado.
- Percentual cortado.
- Percentual pendente.
- Pedidos por período de criação.
- Cortes por motivo.
- Resultados por cliente.
- Resultados por loja.
- Resultados por produto.
- Resultados por vendedor.
- Resultados por gerente.
- Resultados por coordenador.
- Resultados por região.
- Resultados por canal.

## 19.4. Informações ainda necessárias

- Granularidade da tabela.
- Chave única da linha.
- Cadastro de produtos.
- Unidades de medida.
- Calendário.
- Histórico de vendas.
- Estoques.
- Reservas.
- Produção.
- Ordens.
- Compras.
- Lead times.
- Políticas de estoque.
- MOQ e múltiplos.
- Shelf life.
- Capacidade produtiva.
- Matérias-primas.
- Forecast atual.
- Promoções.
- Sazonalidade.
- Hierarquia de SKUs.
- Processo de consenso S&OP.
- Horizonte de planejamento.
- Frequência de atualização.
- Responsáveis.

A FORJA deve identificar essas lacunas durante o Discovery, sem inventar informações.

---

# 20. MÉTRICAS DE SUCESSO DA FORJA

## 20.1. Métricas de produto

- Tempo da necessidade ao Blueprint.
- Tempo do Blueprint ao protótipo.
- Tempo do protótipo ao sistema funcional.
- Percentual de requisitos rastreados.
- Taxa de aprovação de protótipos.
- Defeitos.
- Regressões.
- Incidentes.
- Tempo de recuperação.
- Adoção.

## 20.2. Métricas de agentes

- Sucesso por tarefa.
- Retrabalho.
- Intervenção humana.
- Precisão no uso de ferramentas.
- Erros de permissão.
- Alucinações.
- Custo.
- Latência.
- Throughput.
- Falhas.
- Qualidade por modelo.
- Qualidade por skill.

## 20.3. Métricas de negócio

- Custo de criação.
- Custo operacional por cliente.
- Margem.
- Retenção.
- Time-to-value.
- Conversão de protótipos.
- Receita recorrente.

---

# 21. PRINCIPAIS RISCOS E MITIGAÇÕES

| Risco | Mitigação |
|---|---|
| Escopo amplo sem execução | Entregas verticais verificáveis |
| Agentes descoordenados | Workflows determinísticos |
| Dependência de modelo | Model Router |
| GPU insuficiente | Benchmark e filas |
| Prompt injection | Trust boundaries e allowlists |
| SQL inseguro | Read-only, validação e permissões |
| Semântica incorreta | Dicionário e confirmação |
| Dados incompletos | Proveniência e limitações |
| Protótipo desconectado | Blueprint versionado |
| Mudança silenciosa | Diff, aprovação e rollback |
| Acoplamento | Contratos entre domínios |
| Isolamento insuficiente | Multi-tenancy e testes |
| Complexidade prematura | Modularidade sem microsserviços artificiais |
| Memória contaminada | Tipos, escopo e proveniência |

---

# 22. DEFINIÇÃO DE PRONTO

Uma funcionalidade só será considerada concluída quando:

1. O artefato existir.
2. O caminho do arquivo estiver confirmado.
3. A configuração estiver documentada.
4. Os testes relevantes tiverem sido executados.
5. Os resultados tiverem sido verificados.
6. As limitações estiverem registradas.
7. A documentação estiver atualizada.
8. As dependências estiverem identificadas.
9. Os controles de segurança estiverem implementados quando aplicáveis.
10. A integração com o restante da plataforma estiver validada.

Código escrito não equivale a funcionalidade concluída.

---

# 23. ESTADO REAL DO PROJETO

Esta seção deve ser atualizada pelo Codex sempre que o estado do projeto mudar.

## 23.1. Decisões confirmadas

- Nome: FORJA — Adaptive Software Foundry.
- Plataforma de criação adaptativa de software.
- Modos Visual e Profissional.
- Arquitetura completa desde o desenho.
- Agentes dinâmicos sob demanda.
- Suporte local, SaaS e dedicado.
- Ciclo de vida completo de software.
- Business Blueprint versionado.
- Prototype Engine.
- Agent Factory.
- FORJA Connect.
- FORJA Bridge.
- FORJA Intelligence.
- Consultas de runtime somente leitura.
- Segurança, governança e auditoria.
- Projeto-piloto de planejamento de demanda.

## 23.2. Estado de implementação conhecido



Em 19/12/2026, Foundation validada e Control Plane parcial em http://127.0.0.1:8010.
A vers?o 0.2 local oferece cadastro de respons?vel e organiza??o, sess?o de oito horas, sa?da, cria??o e listagem de projetos por organiza??o e eventos de auditoria no PostgreSQL. Uma organiza??o por conta. Pendentes gest?o de membros, pol?ticas avan?adas, consulta ? auditoria e recupera??o de conta.

A FORJA usa grafite e cobre, anima??es breves e foco vis?vel. Na FORJA e nos produtos gerados, aplicar Impeccable desde a defini??o do produto, personalizar a identidade e testar teclado, telas estreitas, estados de intera??o e redu??o de movimento. Reutilizar frontend/interaction.css e frontend/ux-base.mjs. A integra??o autom?tica depende do gerador futuro.

Testes locais no Edge com duas organiza??es sint?ticas comprovaram isolamento na listagem, persist?ncia ap?s novo login e encerramento da sess?o. Axe n?o detectou viola??es no acesso, formul?rio de projeto e lista preenchida. Detector Impeccable executado manualmente. PostgreSQL e Redis dispon?veis. Teste unit?rio com quatro cen?rios simulados aprovado.

O primeiro piloto é o Nexus 2.0 existente. Consulte o fluxo vigente no início deste documento.

A versão 0.3 inicia o Discovery com um perfil de UX versionado e auditado por projeto. Antes de prototipar, identificar público, tarefa principal, dispositivos, identidade visual e tipografia, interações, acessibilidade e movimento. Vincular a versão confirmada ao Blueprint e revalidar alterações no contexto de uso. O gerador futuro deverá aplicar essas decisões e verificar a interface com Impeccable, Playwright e axe. A coleta atual é orientada por formulário.

Validação no Edge com dados sintéticos em 19/12/2026. Sete estados sem violações detectadas pelo axe. Verificados edição, persistência, conflito de revisão, isolamento entre organizações, teclado, movimento reduzido e eventos de animação. Detector Impeccable sem apontamentos.

Atualização 0.4 de 19/12/2026. A descoberta inclui conversa guiada por regras e histórico persistido por projeto. O responsável classifica cada resposta como fato informado, requisito proposto, hipótese ou lacuna. O perfil de UX inicial alimenta a primeira pergunta. O Ollama local com qwen2.5:0.5b pode sugerir perguntas sob demanda. A saída é revisável e pode ser redundante. Não há aprovação automática nem geração do Blueprint.

Validação com dados sintéticos em banco separado. Três testes unitários aprovados, nove estados sem violações detectadas pelo axe, detector Impeccable sem apontamentos, persistência entre sessões, rejeição de revisão desatualizada, isolamento entre organizações e sugestão via API autenticada verificados.

Atualização 0.5 de 19/12/2026. O Blueprint registra versões do objetivo, UX, respostas classificadas e critérios de aceite por requisito. Apenas o responsável aprova a versão mais recente e atualizada. A aprovação não autoriza implantação. A avaliação em MODELOS.md mantém o Qwen 0,5B como padrão configurável. Extração automática, roteamento por tarefa, resolução de lacunas e prototipação permanecem pendentes.

Atualização 0.6 de 19/12/2026. Discovery extrai sugestões por padrões em português com referência às respostas. A detecção de contradição compara frases com negação explícita. O roteador experimental usa o Qwen 1,5B para lacunas, hipóteses e respostas longas. Em teste real sobre atrasos, o modelo perguntou pelo tempo de agendamento e não resolveu a lacuna. O adaptador HTTPS externo ficou desativado e foi testado com simulação.

O primeiro protótipo vinculado ao Blueprint aprovado oferece busca e detalhes de dois pedidos sintéticos. Requisitos sem modelo interativo mostram somente o texto e o critério. Permanecem pendentes novos modelos de tela, feedback e aprovação próprios do protótipo, geração de código e avaliação semântica. Oito testes unitários passaram e o axe não detectou violações em 14 estados no Edge. Detector Impeccable sem apontamentos.

Atualização 0.7 de 19/12/2026. A conversa aceita pedidos livres e sugere uma categoria por palavras-chave, com ajuste manual. A prévia em edição usa exemplos sintéticos de pedidos, clientes e produtos antes da aprovação. O protótipo aprovado continua associado à versão salva. A interface chama o Blueprint de plano.

O responsável pode retirar um requisito mantendo a mensagem como anotação ou excluir a resposta ativa. Ambas as ações exigem confirmação na interface, registram evento de auditoria e avançam a revisão da conversa. O conteúdo copiado nas versões anteriores ou em outras mensagens é preservado. Oito testes unitários e fluxo no Edge passaram em ambiente isolado, incluindo cancelamento, exclusão, isolamento de organizações, conflito entre revisões e preservação do plano aprovado. Axe sem violações detectadas em 14 estados. Impeccable sem apontamentos.

Versão 0.8. O Studio implementa as transições acima para aplicativos locais de cadastro com busca, edição, exclusão e painel simples. O gerador interpreta padrões em português e compõe componentes React compartilhados. A aprovação grava uma versão do plano e provisiona uma configuração sobre FastAPI e PostgreSQL compartilhados. Os papéis de engenharia são rotinas determinísticas. A IA local é opcional para sugerir perguntas. A refatoração normaliza definições de telas e campos. Não há agentes autônomos alterando repositórios, geração irrestrita de código, publicação externa ou motor de previsão. Ainda falta validar o NEXUS 2 com fontes reais e regras confirmadas.

### Revisão 0.9 · Acompanhamento e avaliação da construção

Desde a migração 007, as ações confirmadas do Studio registram etapas ligadas à conversa, ao desenho de tela e à entrega aprovada. O histórico não reconstrói ações anteriores à migração. Uma revisão de interface mostra diferenças entre versões usando uma simulação descartável. A avaliação por etapa é opcional e pode ser registrada pelo responsável. A exclusão de uma mensagem remove a etapa associada e suas avaliações. Zerar o contexto limpa o histórico do ciclo e preserva os aplicativos salvos.

O piloto Horizonte usa pedidos, clientes e produtos fictícios. São oito etapas e quatro versões do frontend. O indicador agregado de corte divide a soma dos cortes pela soma das quantidades pedidas. Linhas incompletas, negativas ou com corte superior à quantidade ficam fora do cálculo com aviso. Sem volume, o indicador mostra um traço. A regra é específica dessa estrutura de campos, sujeita a validação para o NEXUS 2.

Em 19/12/2026, passaram 12 testes unitários e as verificações da API, do Studio, dos documentos e da demonstração no Edge. O axe apontou contraste insuficiente no campo em foco do tema claro. Após corrigir o estilo, o axe registrou zero violações no histórico, na revisão do protótipo, na aprovação móvel, nos indicadores e no detalhe do pedido. O detector Impeccable retornou lista vazia nos cinco arquivos de interface alterados. A verificação incluiu teclado, foco, redução de movimento, largura de 360 px, carregamento, falha, nova tentativa e persistência da avaliação. A validação com usuários permanece pendente.

### Piloto de desenvolvimento integrado · 19/12/2026

O laboratório executa uma cópia da interface real do Nexus e sua API com SQLite temporário, sem credenciais Gobi ou acesso ao banco de trabalho. O componente web lê a indicação da tela e o agente cruza a solicitação com os arquivos declarados no adaptador. As respostas de negócio incluem regras revisadas. As tabelas são identificadas pelos modelos SQLAlchemy do código. O Qwen local atende a perguntas abertas. A edição implementada nesta versão cobre o título do cabeçalho, com proposta, aplicação na cópia, download e reversão. O Studio anterior permanece disponível separadamente.

O mapa de dados não atesta a integridade da base original. Continuam pendentes o diagnóstico do volume original, decisões persistentes compartilhadas entre telas, mudanças gerais de código e banco, execução de testes por proposta, aprovação para integrar ao repositório e permissões multiusuário. Consulte [o guia de integração](agent/README.md) e [o levantamento do Nexus](docs/NEXUS2-inventario.md).

## 23.3. Informações técnicas pendentes

- Sistema operacional e configuração local.
- GPU e VRAM exatas.
- Repositório oficial.
- Ambiente de hospedagem.
- Domínio.
- Credenciais e provedores.
- Configuração definitiva de inferência.

---

# 24. REGRAS DE DESENVOLVIMENTO PARA O CODEX

Estas regras devem ser aplicadas permanentemente.

## 24.1. Arquitetura

- Respeitar os limites dos domínios.
- Evitar dependências circulares.
- Separar regras de negócio de infraestrutura.
- Utilizar contratos explícitos.
- Manter APIs versionáveis.
- Preparar módulos para extração futura.
- Não implementar toda a arquitetura de uma vez.

## 24.2. Código

- Código legível.
- Tipagem.
- Validação de entradas.
- Tratamento de exceções.
- Logs estruturados.
- Configuração por ambiente.
- Segredos fora do código.
- Migrações versionadas.
- Testes automatizados.

## 24.3. IA

- Não acoplar a plataforma a um único provedor.
- Não permitir ferramentas sem autorização.
- Separar planejamento de execução.
- Validar saídas estruturadas.
- Versionar prompts e skills.
- Registrar custos e latência.
- Tratar contexto externo como não confiável.

## 24.4. Banco de dados

- Integridade referencial.
- Constraints.
- Índices.
- Migrações.
- Transações.
- Isolamento multi-tenant.
- Controle de acesso.
- Auditoria.

Não utilizar criação automática de tabelas em produção como substituto de migrações.

## 24.5. Testes

Não remover testes para fazer uma implementação passar.

Não ignorar falhas.

Não mascarar erros.

Não aprovar uma funcionalidade sem evidência.

## 24.6. Dependências

Antes de introduzir uma nova tecnologia:

- Verificar se já existe solução no projeto.
- Avaliar manutenção.
- Avaliar licença.
- Avaliar segurança.
- Avaliar custo.
- Avaliar impacto arquitetural.
- Justificar sua necessidade.

---

# 25. PRIMEIRA MISSÃO DO CODEX

Ao receber este documento, não tente implementar a FORJA inteira de uma vez.

Sua primeira missão será:

1. Inspecionar o repositório local.
2. Identificar os arquivos existentes.
3. Identificar o que já está funcionando.
4. Comparar a implementação com este documento.
5. Identificar inconsistências.
6. Propor a organização técnica correta.
7. Verificar o ambiente Docker.
8. Validar a conexão entre frontend e backend.
9. Validar PostgreSQL e Redis.
10. Executar testes.
11. Corrigir problemas da Foundation.
12. Documentar o estado real.

Após a validação da Foundation, iniciar a implementação do Control Plane.

Não iniciar a Agent Factory antes de estabelecer identidade, autorização, organizações, projetos e isolamento de dados.

Não criar agentes autônomos sem políticas de execução, orçamento, auditoria e limites.

---

# 26. DIRETRIZ FINAL

A FORJA deverá ser capaz de transformar uma necessidade humana em um sistema de software real.

O usuário descreve o problema.

A FORJA compreende o negócio.

A FORJA estrutura os requisitos.

A FORJA apresenta uma solução.

O usuário valida.

A FORJA constrói.

A FORJA testa.

O usuário aprova.

A FORJA implanta.

A FORJA monitora.

A FORJA evolui.

O objetivo não é construir uma ferramenta que apenas escreve código.

O objetivo é construir uma fábrica de software adaptativa, capaz de planejar, produzir, validar, implantar e evoluir sistemas com autonomia governada.

**Arquitetura integral. Contratos claros. Agentes especializados. Autonomia controlada. Entregas reais. Validação contínua.**

# FORJA — ADAPTIVE SOFTWARE FOUNDRY

*From human needs to operational software.*
