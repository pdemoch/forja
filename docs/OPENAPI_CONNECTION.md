# Primeira conexão REST/OpenAPI
Oficina de tipo sistema real não utiliza a fixture de estoque interna. Cada oficina pode cadastrar documentos OpenAPI distintos. A conexão testa GET somente no documento autorizado, extrai operações documentadas, agrupa por tags e permite aprovar uma seleção de candidatas GET/HEAD. Métodos de escrita ficam bloqueados. GET não garante ausência de efeitos colaterais; aprovação atual é de catálogo, não autorização de execução. Não há invocação de endpoints de negócio, agentes externos, interpretação semântica por LLM, resolução de refs, autenticação OAuth ou armazenamento de credenciais.

## Teste no Windows
Dentro de backend, em um terminal:
```powershell
.\.venv\Scripts\python.exe -m uvicorn examples.inventory_api:app --host 127.0.0.1 --port 8001
```
Em outro terminal, antes de iniciar/reiniciar FORJA:
```powershell
$env:FORJA_OPENAPI_ALLOWLIST = "http://127.0.0.1:8001/openapi.json"
if (-not $env:FORJA_ADMIN_TOKEN) { $env:FORJA_ADMIN_TOKEN = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))" }
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000
```
Abra FORJA, crie oficina Sistema real, informe URL autorizada e teste. São esperadas quatro operações documentadas: três GET e um POST bloqueado. Selecione GET /products e autorize. Reconecte para recuperar catálogo. Nenhum produto é lido ou alterado. Para Nexus local, confirme porta e URL reais, adicione URL exata à variável (separada por vírgula) e reinicie FORJA. Não adicione serviços desconhecidos. Não expor FORJA fora de localhost.

## Segurança e limites
Administrador local define lista de URLs exatas em 127.0.0.1 com porta explícita. Sem DNS, proxy, redirecionamento, query ou credenciais na URL; limite de tamanho e timeouts. Token Bearer opcional transitório, não persistido. O catálogo é metadado fornecido pelo sistema, não verificação de comportamento. Sem atualização/remoção de conectores nesta fatia; aprovação pode ser substituída. SQLite adiciona tabelas sem remover as existentes; oficinas anteriores permanecem demonstrativas. Testes novos escritos; execução local e Playwright pendentes. Teste de catálogo usa OpenAPI real de um app FastAPI de exemplo com transporte de descoberta substituído em teste; o roteiro manual testa HTTP real.
