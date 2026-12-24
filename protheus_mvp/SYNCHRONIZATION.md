# Sincronização contínua e versionamento — MVP

O registro local separa empresa, versões e tentativas. Cada atualização extrai ou copia um pacote completo, valida manifesto e conteúdo, importa para uma área candidata, confere data-base/instante e compara hashes por tabela, perfil, cadastros complementares e código. Se não houver diferença, reaproveita o cálculo anterior e registra a última extração verificada; se houver, executa pipeline e grava resumo dos resultados. A versão ativa é trocada em transação SQLite apenas depois de a cópia estar pronta. Falha mantém a última versão, marca o estado como desatualizado e registra motivo. Uma nova empresa exige normalização, materiais e capacidade, salvo opção explícita --somente-materiais. Módulos anteriormente calculados não podem degradar silenciosamente. Uma capacidade calculada pode conter OPs bloqueadas: isso é resultado operacional, não falha técnica. Histórico opcional na primeira publicação.

Origem e destino são separados, sem escrita ERP. Cada empresa tem seu registro e diretório. Hash de CSV depende também da ordem das linhas: mudança de ordenação pode provocar recálculo conservador. Não há CDC, processamento incremental por SKU, exclusão automática de versões, assinatura de pacote ou autenticação de usuários. Persistimos a cópia integral e o resumo de cálculo, não o estado completo dos motores. Hash do cadastro é auditado, mas os dados locais completos não são copiados para a versão nesta etapa. Não há publicação automática do cálculo financeiro; parâmetros de custo e benefícios serão integrados depois. A política de idade usa instante de extração, não data-base operacional; a atualização desta é responsabilidade da fonte/perfil. O diagnóstico status mostra idade, falha e integridade; não equivale a homologação de ERP. A execução periódica é um processo local em primeiro plano, não um serviço instalado; Ctrl+C encerra. Não usar a cadência mínima como recomendação para ERP real: dimensionar com TI. Candidatos órfãos após encerramento abrupto não se tornam ativos; limpeza administrativa futura. Banco de registro/diretórios devem ficar em disco local protegido, fora do GitHub. Sem garantia de durabilidade sob perda de energia ou sistema de arquivos remoto. Oito novos testes previstos.

## Teste sem ERP (CMD)
```cmd
python -B -m unittest discover -v
python -B synchronization.py demo empresa_a --raiz "%TEMP%\forja-sync"
python -B synchronization.py demo empresa_a --raiz "%TEMP%\forja-sync"
python -B synchronization.py status empresa_a --raiz "%TEMP%\forja-sync"
```
Primeira execução deve publicar, segunda deve indicar unchanged se código/perfil/dados não mudaram, mantendo uma versão (usar raiz nova se necessário).

## Operação após homologação
```cmd
python -B synchronization.py sync --raiz C:\FORJA\snapshots --perfil C:\FORJA\cliente\perfil.json --tipo oracle --conexao C:\FORJA\cliente\conexao.json --intervalo 1800
```
Tipos oracle, sqlserver, api, sqlite, bundle. SQLite/bundle exigem --origem; banco/API exigem --conexao e credenciais de ambiente conforme respectivos manuais. --cadastros aponta para banco FORJA existente; leitura consistente por empresa. --intervalo 0 (padrão) executa uma vez. Não usar contra ERP real sem aprovação. Atualizar perfil/data-base e credenciais externamente; falha antes do ciclo (arquivo de configuração ou cadastro ilegível) encerra o processo e requer intervenção. Não há integração automática da versão ativa com a interface web ainda.
