# FORJA dentro de uma aplicação

## Aplicação atual

O novo Nexus é independente e desktop. Durante a reconstrução use o piloto externo `pilots/anual.py` com os diretórios de fontes do projeto montados para leitura em /project/backend e /project/frontend e uma pasta de saída para patches em /output. A execução requer Python com FastAPI e o diretório agent no PYTHONPATH. A revisão consulta as fontes, usa uma cópia temporária para experimentar o título e pede um teste ao modelo local. O painel integrado permanece opcional.

## Experiência histórica no Nexus anterior

Os passos de laboratório e o script start-nexus.ps1 abaixo dependem do checkout anterior do Nexus, commit a5ab081. Não devem ser executados contra o novo projeto.

Acesse [o laboratório local](http://127.0.0.1:8030/), abra **Planejamento anual** e clique em **FORJA** no cabeçalho. No celular, procure o botão verde com o símbolo F. A indicação **Dados fictícios** identifica a cópia.

1. Pergunte “Como o forecast usa os relatórios 150 e 629?” e abra **Arquivos consultados**. A primeira referência aponta para a função que identifica produtos elegíveis.
2. Pergunte “Quais tabelas esta tela usa?”. Compare os modelos encontrados com os da área de extração.
3. Digite “Mude o título para Plano de demanda”. Revise a substituição. Use **Aplicar na cópia** e feche o painel para ver o título. O menu conserva o nome original.
4. Reabra o painel. **Baixar alteração** cria um arquivo de diferenças para revisão. **Desfazer na cópia** restaura o código anterior, desde que o arquivo ainda corresponda à versão aplicada. Para outro título na mesma tela, desfaça primeiro. Se editou mais de uma tela no mesmo arquivo, desfaça da última para a primeira.
5. Para um pedido mais amplo, experimente “Quero melhorar a leitura do orçamento. Sugira uma mudança e como testá-la”. O Qwen local sugere um caminho. Somente as mensagens com uma proposta explícita e botão de aplicação conseguem mudar o código.

A conversa é armazenada por tela em `.local/nexus-lab/state/memory.sqlite`. O painel mostra as 50 mensagens mais recentes e propostas ainda aplicadas. A limpeza exige desfazer alterações aplicadas naquela conversa. A memória local é compartilhada pelos navegadores desse computador. Não há autorização para uso em rede ou em produção.

## Iniciar a cópia

O comando a seguir usa o Docker Desktop, a imagem local `nexus2-api`, Node e as dependências já instaladas em `nexus2/frontend/node_modules`. O script aceita `-Nexus` com o caminho absoluto da pasta do projeto. A primeira inicialização cria a prévia em `.local/nexus-lab/frontend`. As seguintes preservam essa cópia. Ao atualizar o frontend original, confira e incorpore as diferenças de forma controlada. O script não sincroniza arquivos de volta.

```powershell
powershell.exe -NoProfile -File .\agent\start-nexus.ps1
```

O Vite atende apenas em 127.0.0.1 na porta 8030. A API na porta 8031 recebe o tráfego pelo proxy local. O script reaproveita o contêiner `forja-nexus-lab` da primeira instalação. A interface usa uma cópia do código e uma junção para as dependências. O backend do Nexus é montado para leitura. Os únicos arquivos de aplicação graváveis pelo agente ficam na cópia do frontend.

A API usa SQLite com dados sintéticos no armazenamento temporário do contêiner. Reiniciar o contêiner reinicializa os dados de negócio do laboratório. Nenhum volume do PostgreSQL, arquivo Bronze, credencial ou .env do Nexus é montado. O agendador e os workers permanecem fora da prévia. Importações e extrações reais estão desativadas. O ambiente original requer diagnóstico próprio, descrito no [inventário](../docs/NEXUS2-inventario.md).

## Como funciona

- `widget.js` registra um Web Component com Shadow DOM. O painel usa um diálogo nativo e identifica a tela pelo marcador de navegação configurado. O componente não recolhe o conteúdo de tabelas, formulários ou cadastros.
- `core.py` consulta a lista de arquivos de cada tela. Calcula referências por palavras e lê a estrutura dos modelos Python sem importar o código analisado. O mapa encontra referências diretas por importação de modelos SQLAlchemy e nomes literais de tabelas. Consultas indiretas e SQL avulso podem ficar de fora.
- `pilots/nexus.json` contém identidade, vínculo entre telas e arquivos, âncoras de edição e regras de negócio revisadas. Para essas perguntas há respostas previamente escritas. A existência da âncora não garante que toda a regra continua válida após uma alteração no produto.
- Perguntas abertas usam `qwen2.5:1.5b` no Ollama local via `host.docker.internal:11434`. São enviados o texto, até dois turnos anteriores, regras, nomes de arquivos e até três trechos curtos de código selecionados. Nenhum provedor externo é usado. O modelo não recebe controle do terminal. Se o modelo estiver indisponível, as demais ações continuam disponíveis.
- A edição inicial suporta troca de título por uma âncora literal única. O agente compara a versão antes e depois de cada mudança e bloqueia a gravação quando detecta divergência. O usuário pode baixar um patch. Não há aplicação automática ao repositório, migrações, publicação ou geração arbitrária de código.

## Incorporar em outra aplicação web

O núcleo pode operar sem importar o Nexus. O ponto de entrada é `host:app` e a imagem tem um Dockerfile próprio. O adaptador do Nexus é um exemplo para montar o manifesto de outro projeto. A integração pressupõe que o servidor de desenvolvimento consiga encaminhar rotas locais e carregar um script na página.

1. Registre o perfil de uso no projeto. Confirme público, tarefa, dispositivos, dados permitidos, identidade, tipografia, acessibilidade e movimento. Defina em quais telas o agente pode aparecer.
2. Crie uma cópia de desenvolvimento separada. Selecione os diretórios de código que podem ser lidos e os da cópia que podem ser modificados. Não monte .env, dados, backups ou chaves. Reserve um diretório de memória por projeto.
3. Configure um manifesto JSON como o exemplo abaixo. O botão será inserido no elemento `mount`. O atributo `labelAttribute` do elemento selecionado por `current` identifica a tela. A âncora de título deve conter o rótulo e aparecer uma única vez no arquivo. A análise de tabelas é específica de SQLAlchemy. Um projeto com outro ORM precisa do seu próprio leitor.

```json
{
  "name": "Agenda",
  "mount": "#ferramentas",
  "current": "nav [aria-current=page]",
  "labelAttribute": "title",
  "theme": {"ink":"#172d45","accent":"#195e89","font":"Arial, sans-serif"},
  "patchRoot": "frontend",
  "screens": {
    "clientes": {
      "label":"Clientes",
      "question":"Mapear os arquivos desta tela",
      "title":{"file":"src/Clientes.tsx","anchor":"<h1>Clientes</h1>"},
      "files":["frontend/src/Clientes.tsx"]
    }
  }
}
```

4. Execute `docker build -t forja-agent ./agent` na raiz. Ao iniciar essa imagem, exponha a porta 8000 apenas em 127.0.0.1. Monte o manifesto em `/config/project.json` para leitura, as fontes autorizadas em `/project` para leitura, a cópia do frontend em `/draft` e a memória em `/state`. Ajuste `FORJA_ORIGIN` para a origem exata do servidor de desenvolvimento.
5. Encaminhe `/__forja/` para a API preservando o cabeçalho Host. Carregue `<script type="module" src="/__forja/widget.js"></script>` somente em desenvolvimento. Veja `pilots/vite.config.ts`. Verifique a ausência do script na compilação final.
6. Teste em uma cópia de trabalho antes de habilitar edições. Valide o perfil visual, foco, teclado, redução de movimento, erros e dados ausentes para cada produto.

## Verificações de 19/12/2026

Cinco testes unitários passaram. Cobrem proposta, cópia, download, reversão, recusa de edição concorrente, isolamento por tela, persistência, restrições de título e leitura de tabelas. Ruff, ESLint e compilação TypeScript/Vite passaram. A compilação final da cópia não referencia o widget.

No Edge, a integração carregou o planejamento com três produtos fictícios. A edição e a reversão atualizaram a tela. Ao final, o arquivo restaurado era idêntico ao original. O Qwen local respondeu ao pedido livre. Foram verificados foco, teclado, Escape, retorno ao botão, falha de envio, recuperação do texto, carregamento, tela vazia, sucesso, largura de 360 px e movimento reduzido. O axe ficou sem violações detectadas dentro do componente em cinco estados. O detector Impeccable retornou uma lista vazia para o widget e o adaptador de desenvolvimento. Esses testes não certificam a interface inteira do Nexus nem um segundo produto em produção.

```powershell
docker exec -w /agent forja-nexus-lab python -m unittest -v test_core
node frontend/agent-check.mjs --model
```

O teste de navegador requer uma conversa de planejamento vazia e desfaz as próprias alterações. O parâmetro `--model` verifica a disponibilidade do Qwen.
