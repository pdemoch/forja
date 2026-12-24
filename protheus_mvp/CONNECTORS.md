# Conectores — contrato inicial de extração
Nesta primeira fatia, os motores recebem uma cópia SQLite mapeada construída de um pacote CSV auditável. Extrator de referência SQLite, somente leitura (mode=ro, query_only, transação única, SELECT com identificadores protegidos e filial vinculada por parâmetro). Nenhuma conexão direta Oracle, SQL Server, DBAccess ou REST foi implementada. O futuro adaptador deve produzir o mesmo contrato, com credenciais fora do perfil/repositório, acesso mínimo, consistência do corte, paginação, timeout e auditoria. O pacote externo exige um manifesto versionado por empresa, data-base, hash do perfil, instante da extração com fuso, origem, e estado/contagem/hash de cada alias. Arquivos ALIAS.csv com cabeçalho físico exato conforme layout(profile); uma filial física por alias, inclusive compartilhamento explícito em branco. Campos ausentes são indisponíveis, não zero; dados disponíveis com zero registros têm cabeçalho e contagem zero. A camada de normalização continua validando as regras existentes.

Os CSVs são importados como texto para preservar precisão decimal e zeros à esquerda; NULL/binários não suportados pelo extrator de referência. Os campos lógicos MVP_* precisam ser derivados por um adaptador homologado, nunca exigidos como customização nativa. Os hashes detectam alterações acidentais, não autenticam a origem nem garantem consistência semântica. A extração SQLite lê a filial selecionada e inclui exclusões lógicas para auditoria; não altera fonte. A cópia tem perfil/manifesto/hash próprios; não sobrescreve diretórios, não cria arquivo da fonte quando ausente. O destino deve ser restrito à empresa; sem autenticação, criptografia, isolamento multiusuário, sincronização, retenção ou integração web nesta etapa. Não enviar dados reais ao GitHub. A demonstração cria arquivos locais fora do repositório.

## Teste local (CMD)
```cmd
python -B -m unittest discover -v
python -B connectors.py demo empresa_a --destino "%TEMP%\forja-conector-alfa"
python -B connectors.py demo empresa_b --destino "%TEMP%\forja-conector-beta"
python -B connectors.py diagnosticar --origem "%TEMP%\forja-conector-alfa\copia"
```
Escolher outro destino se já existir. Para um pacote externo: connectors.py importar --perfil PERFIL.json --origem PASTA_PACOTE --destino PASTA_COPIA. Sete testes novos previstos. O próximo passo é o adaptador de banco/API real e a publicação de snapshots versionados, mantendo a fonte anterior se a atualização falhar.

## Evolução: adaptadores de banco
Consulte DB_CONNECTORS.md. A camada de extração Oracle/SQL Server sobre visões mapeadas foi adicionada; homologação real, API e sincronização continuam pendentes. O extrator SQLite permanece disponível.

## Evolução: API mapeada
Veja API_CONNECTOR.md. Adaptador HTTPS GET de um contrato FORJA de snapshot imutável, com autenticação e paginação; não equivale a compatibilidade direta com todas as APIs padrão. Sincronização e homologação pendentes.
