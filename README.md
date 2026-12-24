# FORJA | Inteligência industrial para TOTVS Protheus

A FORJA é uma plataforma de planejamento industrial especializada exclusivamente no Protheus. Seu objetivo é converter dados operacionais em decisões rastreáveis: **o que produzir, quanto, quando, quais matérias-primas adquirir e quando haverá insuficiência de materiais.**

## Estado atual
Base sintética de duas empresas, 20 tabelas por empresa, 238 registros e configurações independentes. Os perfis representam a mesma operação com códigos e regras diferentes. Ainda não existe motor MRP executável, interface industrial ou integração real com ERP/LLM. A base e os testes são o ponto de partida do MVP; POC ocorrerá após validação.

## Começar
No PowerShell, a partir de qualquer diretório dentro do repositório:
```powershell
Set-Location (git rev-parse --show-toplevel)
Set-Location protheus_mvp
python build_db.py empresa_a
python build_db.py empresa_b
python -m unittest -v test_fixture
```

Os scripts não acessam ERP e não sobrescrevem bancos existentes.

## Documentação
- [Master Plan](FORJA_MASTER_PLAN.md): escopo, arquitetura, regras e fases.
- [Base sintética](protheus_mvp/README.md): tabelas, perfis, casos de controle.
- [Instruções de engenharia](AGENTS.md): requisitos obrigatórios para implementação.

## Princípios
Parametrização por empresa; integração somente leitura; cálculo determinístico antes de LLM; rastreabilidade de dados e decisões; aprovação humana; isolamento de empresas. Nunca enviar dados reais do cliente ao repositório público.
