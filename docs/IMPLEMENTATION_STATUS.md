# Primeira entrega experimental
Este branch implementa uma fatia vertical do núcleo determinístico, não conclui F0, F1 ou F2. Nenhum dado real do Nexus é usado.

## Executar em PowerShell
Na raiz do repositório:
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:FORJA_ADMIN_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(32))"
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000
```
Abra http://127.0.0.1:8000/docs. Use o token administrativo via Authorization Bearer para criar duas oficinas; guarde os tokens retornados somente no ambiente local. Depois use o token de cada oficina para descoberta, aprovação, proposta, validação, aprovação, publicação e execução. IDs retornados são necessários para cada etapa. Entradas de execução: low, ok e invalid. O catálogo é uma fixture interna, não uma integração REST externa.

## Testes
No diretório backend:
```powershell
.\.venv\Scripts\python.exe -m pytest -q
```
Os testes foram escritos para a jornada, transições, isolamento e persistência. A execução ainda deve ser confirmada no ambiente de desenvolvimento; não declarar aprovação sem evidência.

## Decisão provisória (ADR-001)
SQLite local para a fatia descartável, com caminho configurável, sem dependências externas; PostgreSQL continua alvo do Master Plan. Não é arquitetura de produção. Sem migrações, autenticação multiusuário, rotação/revogação, fila durável, telemetria completa ou proteção contra manipulação local do banco. Tokens de oficina aleatórios armazenados como hashes. A aprovação é manual pela API, não separação de papéis. Não expor o servidor fora de localhost.

## Pendências
F0: inventário não destrutivo e benchmark real Ollama. F1: ADRs, PostgreSQL/migrations, design system e frontend. F2: papéis, fila, gateway e inferência. F3: descoberta REST/OpenAPI e MCP reais. F4: fábrica generalizável e validação extensível. Preservar Master Plan, AGENTS e Nexus. 
