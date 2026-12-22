<div align="center">

# FORJA
### The Art of Forging Intelligence

**Uma fábrica de agentes especializados. Inteligência construída com controle, propósito e rastreabilidade.**

[Portfólio e demonstração](https://pdemoch.github.io/#forja) · [Master plan](FORJA_MASTER_PLAN.md)

</div>

## O problema que resolvemos

Integrar IA a sistemas reais exige mais que um chatbot: é necessário descobrir capacidades, limitar permissões, validar resultados, acompanhar custos e controlar mudanças. A Forja propõe uma infraestrutura independente para transformar essas necessidades em agentes especializados e governados.

## A oficina de inteligência

| Etapa | Propósito |
|---|---|
| Fundição | Descobrir capacidades e selecionar contexto autorizado |
| Molde | Definir ferramentas, escopo, objetivos e contratos |
| Bigorna | Configurar agentes e modelos locais ou externos |
| Têmpera | Avaliar qualidade, segurança e comportamento |
| Armadura | Isolar oficinas, aplicar permissões e aprovação humana |
| Oficina | Executar, observar, versionar e melhorar agentes |

```mermaid
flowchart LR
 N[Nexus] -.-> C[Conectores]
 X[Outros sistemas] -.-> C
 C --> W[Oficinas isoladas]
 W --> A[Fábrica de agentes]
 L[Ollama e outros LLMs] --> A
 A --> V[Avaliação e aprovação]
 V --> R[Execução supervisionada]
 R --> O[Observabilidade]
 O --> A
```

## Arquitetura proposta

Local-first com Ollama para inferência e experimentação; adaptação ou fine-tuning de modelos quando tecnicamente suportados por ferramentas apropriadas, sem confundir configuração de agentes com treinamento de pesos. Provedores de LLM substituíveis, conectores MCP, REST/OpenAPI, Git, arquivos locais e SQL autorizado. Nexus é a primeira integração definida no projeto, não uma dependência. A integração executável ainda não foi demonstrada no repositório atual.

A identidade medieval representa operações reais: metal, moldes, marteladas e armaduras comunicam etapas de construção, validação e proteção — não apenas decoração.

**Maturidade:** arquitetura e documentação inicial; aplicação executável, integração operacional, treinamento e governança ainda em implementação. Demonstrações públicas são simulações.

## Documentação técnica existente

# FORJA

**The Art of Forging Intelligence**

Não apenas executar inteligência artificial. Fabricá-la.

FORJA é uma proposta de plataforma universal, local-first, para descobrir capacidades de sistemas, fabricar agentes especializados, validar, executar e monitorar sua evolução. Nexus será a primeira integração, não uma dependência.

## Pilares

- Oficinas independentes, com isolamento de dados e permissões.
- Conectores MCP, REST/OpenAPI, Git, diretórios locais e SQL autorizado.
- Inferência local com Ollama e provedores substituíveis.
- Observabilidade de tokens, chamadas, latência, qualidade e recursos.
- Segurança, aprovação humana e rastreabilidade.
- Identidade medieval funcional, com animações ligadas a eventos reais.

## Estado do projeto

Reinício de arquitetura. Este repositório contém apenas a documentação inicial; ainda não existe uma aplicação executável nesta versão.

## Desenvolvimento

Leia [FORJA_MASTER_PLAN.md](FORJA_MASTER_PLAN.md) e [AGENTS.md](AGENTS.md). Comece pela auditoria segura do ambiente e benchmark do Ollama. Depois implemente o núcleo, oficinas, observabilidade, conectores e fábrica de agentes. Use Impeccable para design e Playwright para testes de interface.

Preserve os dados do Nexus. Não publique credenciais ou dados privados.
