# Avaliação local do Discovery · 19/12/2026

## Roteamento na versão 0.6

O roteamento experimental escolhe Qwen 1,5B quando a última resposta é hipótese, lacuna ou tem mais de 260 caracteres. Nos demais casos usa FORJA_MODEL. Essa heurística ainda precisa de avaliação por tarefa. O modelo recebe até 260 caracteres de cada uma das três últimas respostas. Uma falha mantém a pergunta guiada disponível.

Um adaptador opcional aceita serviços HTTPS compatíveis com Chat Completions e saída JSON. Para habilitar, configure no .env local FORJA_CHAT_URL com o endpoint completo, FORJA_CHAT_MODEL e FORJA_CHAT_KEY e recrie o serviço app. Somente o responsável pode solicitar uma consulta. O botão mostra o domínio, pede confirmação por consulta e envia objetivo, tarefa e trechos de respostas. Não há troca automática para um serviço externo. O teste do adaptador usa uma resposta simulada.

## Resultados da versão 0.5

Foram feitas 30 chamadas sequenciais ao Ollama, com entradas sintéticas, uma execução por caso e modelo em cada rodada. Contexto de 1024 tokens, limite de 75 tokens de saída, temperatura 0,2 e descarregamento solicitado após cada resposta. Os tempos incluem a chamada completa. Outras tarefas locais, incluindo o build, podem afetar a latência.

| Modelo | Mediana das 10 chamadas | Formato válido | Lacuna identificada nos dois casos inéditos |
|---|---:|---:|---|
| Qwen 2.5 0,5B | 5,66 s | 10/10 | Conversão de unidades |
| Qwen 2.5 1,5B | 10,26 s | 9/10 | Política de atrasos |
| Gemma 3 1B | 9,04 s | 10/10 | Nenhuma |

Formato válido mede apenas a validação do campo de pergunta. A leitura qualitativa dos casos inéditos considera acerto quando o modelo pergunta pela decisão explicitamente ausente. A amostra é pequena e não permite classificar os modelos de forma geral.

Na [primeira rodada](benchmark.jsonl) só o Qwen 1,5B tratou explicitamente o denominador zero. Os dois Qwen pediram uma data já declarada indisponível. O Gemma repetiu a pergunta sobre a ferramenta de importação. A [segunda rodada](benchmark-guided.jsonl) incluiu dicas sobre os quatro temas. Mesmo assim, houve perguntas repetidas e uma saída rejeitada. Os [dois casos inéditos](benchmark-holdout.jsonl) usaram essas instruções adicionais. As regras guiadas foram ajustadas depois das medições, sem alterar os resultados brutos.

O padrão permanece Qwen 0,5B com o texto original pela menor latência sem ganho consistente das alternativas. Para experimentar outro modelo instalado no Ollama, defina FORJA_MODEL no .env como qwen2.5:1.5b ou gemma3:1b e execute `docker compose up -d app`. A seleção é por instalação. Não há roteamento automático por tarefa.

Para repetir as rodadas com os três modelos disponíveis no Ollama local, execute na raiz do projeto.

```powershell
docker compose exec -T app python benchmark.py
docker compose exec -T app python benchmark.py --guided
docker compose exec -T app python benchmark.py --guided --holdout
```
