# FORJA · Agente de desenvolvimento integrado

Abra [o Nexus com a FORJA](http://127.0.0.1:8030/) e entre em **Planejamento anual**. Use o botão **FORJA** no cabeçalho. A cópia usa dados fictícios e permite testar mudanças sem tocar no projeto original. Para iniciar o laboratório, use `powershell.exe -NoProfile -File .\agent\start-nexus.ps1` na raiz. Veja [instalação, testes e integração em outros aplicativos](agent/README.md) e [o inventário do Nexus 2.0](docs/NEXUS2-inventario.md).

## Studio local anterior

Abra [FORJA](http://127.0.0.1:8010), entre e selecione um projeto ou crie um pelo nome. No chat, experimente “Quero um painel de pedidos, clientes e produtos”. Envie e clique em **Criar protótipo**. Experimente “Adicione a coluna Região em pedidos”, “Use tema escuro e botões verdes” ou “Adicione uma tela de fornecedores”. Confira a prévia a cada pedido. Exemplos são descartados ao mudar a versão.

**Concluir frontend** mostra o escopo. **Aprovar e construir** cria um aplicativo local de cadastros com dados persistentes. **Abrir aplicativo** permite usá-lo. **Editar frontend** cria outra versão, mantendo os registros por identificador de tela e campo. Remover um campo esconde os dados anteriores. Reintroduzir o mesmo identificador pode fazê-los reaparecer.

Os papéis são rotinas especializadas por regras. A IA local pode sugerir perguntas. O painel conta registros por tela. Em Pedidos, com Quantidade e Corte, também mostra os volumes e a taxa de corte. Integrações externas, cálculos personalizados, previsão e publicação independente continuam pendentes. Os documentos anteriores ficam em **Documentos e opções avançadas**.

**Gerenciar projeto** oferece duas ações irreversíveis. **Zerar contexto** mantém o nome e aplicativos de ciclos anteriores com seus dados. Apaga objetivo, mensagens, planos, preferências, protótipos, etapas e avaliações. **Excluir projeto** apaga também aplicativos e registros. As duas exigem digitar o nome e deixam eventos de auditoria.

## Como testar a construção

Entre com a conta de demonstração indicada em `.local/acesso-demo.txt` e abra **Horizonte · Pedidos**. O arquivo local contém a senha e deve ficar fora de compartilhamentos. Clique em **Acompanhar construção**. Avance a partir da descoberta com **Próxima**. A prévia usa dados temporários. O aplicativo atual salva as alterações.

- Compare as etapas 3 e 4. Abra **Pedidos** nas duas e veja quando surge a coluna Região.
- Veja como a cor e o espaçamento mudam nas etapas 5 e 6. A etapa 7 registra a revisão estrutural. A etapa 8 reúne a aprovação e as entregas da engenharia.
- Na etapa 8, clique em **Abrir aplicativo atual**. Com os dados iniciais, procure o percentual de corte. São 60 unidades cortadas em 600 pedidas, ou 10%. Em **Pedidos**, ative **Só com corte**. Dos seis pedidos, três ficam visíveis. Busque P-1003 e confira 40 unidades cortadas de 160.
- Use **Voltar à construção**. Escolha **Fácil**, **Confuso** ou **Não consegui**, descreva o que aconteceu e salve. A avaliação fica visível para quem tem acesso ao projeto. Evite incluir dados pessoais.
- Para acompanhar novas mudanças, abra o mesmo projeto em duas janelas. Mantenha o histórico visível em uma e use o Studio na outra. A cada dez segundos a lista se atualiza, preservando a etapa selecionada. A atualização pausa durante uma avaliação.

## Atualização

Aplique as migrações pendentes em ordem em cada banco. Da 0.8 para a 0.9 aplique apenas `007_journey.sql`. A partir da 0.7 comece pela 006. Em instalação nova use 001 a 007 em ordem. Para validar em ambiente isolado na porta 8011, rode também `node frontend/studio-check.mjs` e `node frontend/studio-api-check.mjs 8011`.

## Docker Desktop e PowerShell

No ambiente atual as migrações 001 a 007 já foram aplicadas. Para reiniciar os serviços existentes use `docker compose up -d --wait`. Para parar use `docker compose stop`. Preserve o arquivo .env e o volume PostgreSQL. Não exponha o serviço local à internet.

Para uma instalação nova com banco vazio, execute na raiz do projeto uma única vez.

```powershell
if (!(Test-Path .env)) { "FORJA_DB_PASSWORD=$([guid]::NewGuid().ToString('N'))" | Set-Content -Encoding ascii .env }
docker compose up -d --wait db cache
docker compose cp backend/001_control.sql db:/tmp/001_control.sql
docker compose exec -T db psql -U forja -v ON_ERROR_STOP=1 -f /tmp/001_control.sql
docker compose cp backend/002_experience.sql db:/tmp/002_experience.sql
docker compose exec -T db psql -U forja -v ON_ERROR_STOP=1 -f /tmp/002_experience.sql
docker compose cp backend/003_discovery.sql db:/tmp/003_discovery.sql
docker compose exec -T db psql -U forja -v ON_ERROR_STOP=1 -f /tmp/003_discovery.sql
docker compose cp backend/004_blueprint.sql db:/tmp/004_blueprint.sql
docker compose exec -T db psql -U forja -v ON_ERROR_STOP=1 -f /tmp/004_blueprint.sql
docker compose cp backend/005_conversation.sql db:/tmp/005_conversation.sql
docker compose exec -T db psql -U forja -v ON_ERROR_STOP=1 -f /tmp/005_conversation.sql
docker compose cp backend/006_studio.sql db:/tmp/006_studio.sql
docker compose exec -T db psql -U forja -v ON_ERROR_STOP=1 -f /tmp/006_studio.sql
docker compose cp backend/007_journey.sql db:/tmp/007_journey.sql
docker compose exec -T db psql -U forja -v ON_ERROR_STOP=1 -f /tmp/007_journey.sql
docker compose up -d --build --wait
docker compose exec -T app python -m unittest -v
curl.exe -i http://127.0.0.1:8010/api/v1/health
```

A API serve a interface e [documentação](http://127.0.0.1:8010/docs). A verificação dos serviços responde 200 quando SELECT 1 e PING funcionam e 503 quando falham. Os testes unitários simulam quatro combinações de disponibilidade.

## Blueprint

Ao atualizar da versão 0.4, aplique as migrações 004 a 007 em cada banco antes de reconstruir a aplicação. Em um banco de testes novo, aplique 001 a 007 na ordem.

No projeto, abra a conversa, registre um requisito proposto e clique em **Revisar plano**. Escreva um critério verificável por requisito e crie uma versão. Revise o conteúdo e marque a confirmação para aprovar. A aprovação cobre os requisitos e critérios dessa versão. Um novo registro na conversa ou uma alteração de UX exige criar outra versão para obter nova aprovação. Hipóteses e lacunas permanecem como contexto. A geração de código ainda não está conectada ao Blueprint.

Veja a [avaliação de modelos locais](MODELOS.md) para configurar as sugestões.

## Qualidade da interface

O contexto fica em PRODUCT.md e DESIGN.md. O Impeccable está em .agents/skills/impeccable. A verificação manual é `.agents/skills/impeccable/scripts/impeccable.cmd detect --json frontend/main.tsx frontend/style.css frontend/interaction.css`.

Para repetir os testes use Edge e Node, rode npm ci dentro de frontend e volte à raiz. Em uma instalação nova crie antes o banco de testes com `docker compose exec -T db createdb -U forja forja_ux_test` e aplique as migrações 001 a 007 em ordem com psql acrescentando `-d forja_ux_test`. O banco local de testes já está preparado. Os testes criam contas e projetos sintéticos apenas nesse ambiente. Para testar o Horizonte use `node frontend/demo.mjs` na raiz. A opção explícita `--demo` prepara os exemplos na porta 8010 para a apresentação local e cria o arquivo de acesso na primeira execução. Reserve essa opção para preparar uma demonstração nova. Repetir a carga pode repor exemplos excluídos.

```powershell
docker compose run -d --rm --no-deps --name forja-ux-check -e PGDATABASE=forja_ux_test -p 127.0.0.1:8011:8000 app
# Aguarde a resposta da API de teste antes de iniciar o Edge.
curl.exe --retry 10 --retry-connrefused http://127.0.0.1:8011/api/v1/health
node frontend/ux-check.mjs
docker stop forja-ux-check
```

O gerador futuro deverá copiar interaction.css e ux-base.mjs, instalar as dependências de teste do frontend, personalizar a identidade do produto e chamar checkSurface em cada fluxo crítico, com larguras móvel e desktop. A revisão humana complementa os testes automatizados.

## Próximos marcos

Completar permissões, gestão de membros, migrações versionadas e auditoria consultável. Depois, Discovery com evidências, Blueprint versionado, protótipo aprovado e geração isolada do módulo de pedidos. Confirmar unidades, chaves, granularidade e datas, reconciliar totais e testar alterações. O NEXUS 2 será gerado em espaço próprio pela FORJA.
## Descoberta de UX

Expanda o projeto e escolha **Definir experiência**. A conta responsável preenche as seis perguntas e escolhe a intensidade de movimento. Cada salvamento registra uma versão e um evento de auditoria. Leitores consultam a versão mais recente. O histórico ainda não tem tela de consulta. Em instalações existentes na versão 0.2, execute os comandos das migrações 002 a 007 antes do build.

## Descoberta conversacional

Para atualizar desde 0.3, execute as migrações 003 a 007 antes de reconstruir a aplicação. Abra um projeto e escolha **Abrir conversa**. Confira a classificação sugerida e confira o histórico. Apenas o responsável grava respostas. Se o perfil mudar em outra aba, atualize a conversa antes de prosseguir. O histórico registra a pergunta aceita, a resposta, a categoria, o autor e a revisão de UX.

As perguntas guiadas usam regras locais. Para sugestões opcionais, disponibilize qwen2.5:0.5b no Ollama em host.docker.internal:11434. Ao clicar na opção, o modelo recebe o objetivo, a tarefa e até 260 caracteres de cada uma das três últimas respostas. A sugestão é editável e pode ser descartada. O modelo pode errar ou repetir perguntas. Em caso de falha, siga com a pergunta guiada. O perfil de UX continua manual.
