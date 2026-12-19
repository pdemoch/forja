# FORJA · Especificação de produto e engenharia 2.0

Revisão de 19/12/2026. Esta é a especificação vigente. O [Studio anterior](docs/Studio-historico.md) permanece como referência histórica.

## Missão e limites

A FORJA é um orquestrador local de agentes de desenvolvimento. Uma pessoa descreve uma necessidade no contexto da aplicação. A FORJA identifica o trabalho necessário, compõe uma equipe temporária, coordena a execução e apresenta mudanças verificáveis. O usuário decide o que integrar. O produto atendido deve compilar, iniciar e operar de forma independente.

Nexus 2.0 é o primeiro consumidor. Tem repositório, banco, credenciais e ciclo de publicação próprios. Seu escopo atual é planejamento anual desktop. A FORJA pode analisar a cópia do código durante a reconstrução. A instalação do painel no Nexus fica para depois da estabilização dos contratos. Um adaptador nunca deve ser requisito de produção.

## Experiência

1. Identificar aplicação, revisão, tela, público e tarefa. Registrar identidade, fontes, dispositivos, interações, acessibilidade e restrições. Confirmar lacunas importantes antes de assumir regras de negócio.
2. Receber o pedido em português pelo painel incorporado ou por uma ferramenta local de desenvolvimento. Mostrar quais fontes serão usadas. Permitir continuar, corrigir ou limpar conversas por contexto.
3. Apresentar especialistas acionados, responsabilidades, dependências, progresso e limites. Diferenciar fatos do repositório, sugestões do modelo e resultados medidos.
4. Mostrar a proposta em linguagem acessível, diferenças de código e testes. Experimentar no ambiente isolado. Aceitar, solicitar ajuste, baixar ou desfazer.
5. Após aprovação, integrar a mudança com histórico, revisão e mecanismo de recuperação. Publicações externas e alterações de dados reais têm autorização própria.

## Orquestração e criação de agentes

O coordenador interpreta a intenção, seleciona capacidades e instancia especialistas por demanda. Cada agente recebe missão, fontes delimitadas, ferramentas permitidas, critério de conclusão, dependências, orçamento e prazo. Os papéis podem ser combinados por tarefa. O sistema deve evitar agentes ociosos, duplicação de trabalho e duas gravações simultâneas sobre o mesmo arquivo.

| Demanda | Especialistas possíveis | Evidência exigida |
|---|---|---|
| Descoberta e produto | Analista de negócio, especialista de domínio, UX | Critérios de aceite e perguntas abertas |
| Estrutura e refatoração | Arquitetura, backend, frontend | Dependências, diferenças e equivalência de comportamento |
| Banco e integração | Dados, DBA, conectores | Contratos, cardinalidade, origem, integridade, testes de migração |
| Interface | Design, interação, acessibilidade | Prévia, teclado, movimento reduzido, Impeccable e axe |
| Entrega | QA, infraestrutura, documentação, PMO | Execuções, limitações, versão e reversão |

Um especialista novo começa com um conjunto limitado de capacidades disponíveis. Deve justificar qualquer recurso adicional. O ciclo termina quando os critérios forem satisfeitos ou uma lacuna exigir decisão. Uma análise de código não comprova a operação do banco nem substitui testes.

## Inteligência e memória

O padrão é inferência local via Ollama. Modelos são substituíveis e avaliados por tarefa, custo de memória, latência e acerto. Ferramentas determinísticas verificam declarações do modelo quando possível. Uma falha local deve ser informada. Envio externo requer configuração e consentimento explícitos. Não enviar segredos, dados comerciais ou históricos inteiros.

A memória separa projeto, tela, tarefa e revisão. Preservar decisões confirmadas, contratos, dependências, regras, documentação e dívida técnica. Detectar divergências com o código atual antes de agir. Distinguir contexto temporário de decisões aprovadas. A exclusão de conversa não reverte mudanças aprovadas.

## Integração e isolamento

O núcleo expõe uma API local. O componente web é opcional. Outros ambientes usam adaptadores próprios para contexto, arquivos, testes e prévia. Uma instalação conecta um projeto por ambiente isolado. Montar apenas as fontes necessárias para leitura e uma cópia gravável. Comparar a revisão antes de aplicar ou reverter. Reservar memória e dados fictícios por projeto. Desligar a FORJA não interrompe o consumidor.

## Estado verificável desta revisão

O núcleo atual reconhece intenções por regras, lê arquivos selecionados, identifica modelos SQLAlchemy, mantém conversas em SQLite, consulta Qwen local e propõe mudanças de título reversíveis. A revisão por demanda instancia analisadores de código, dados e testes. O piloto do Nexus anterior e o Studio são históricos. A assistência ao novo Nexus ocorre fora do runtime do produto.

Ainda faltam criação autônoma de novos especialistas por IA, edição geral de múltiplos arquivos, integração Git automática, validação automática de migrações, execução de testes por tarefa, fluxo multiusuário e outros adaptadores validados. A especificação descreve o objetivo e deve acompanhar a evolução do código.

## Critérios de entrega

O piloto externo em `agent/pilots/anual.py` foi usado na reconstrução de 19/12. A FORJA selecionou quatro analisadores, inspecionou sete arquivos e seis tabelas, propôs o título do cabeçalho e gerou uma alteração reversível. O Qwen local sugeriu verificar a exclusão do volume do site da previsão. A implementação das regras de negócio e a execução dos testes ficaram a cargo do desenvolvedor. O painel do laboratório anterior foi desligado.

Cada alteração funcional deve atualizar a especificação do produto afetado, registrar testes e limitações, preservar integração opcional e demonstrar que a aplicação opera sem o agente. Uma tarefa só pode ser declarada concluída com evidência correspondente.
