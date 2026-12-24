# Conectores Oracle e SQL Server (primeira integração)
A arquitetura usa db_connectors.py → pacote CSV com manifesto → cópia SQLite → motores FORJA. Drivers opcionais (requirements-connectors.txt). Oracle exige python-oracledb 3.4+ para fetch_decimals. SQL Server exige pyodbc e Microsoft ODBC Driver 18 instalado e DSN configurado pelo DBA. Não é conector nativo sem mapeamento: as tabelas/visões previamente homologadas devem fornecer os campos físicos do layout(profile), inclusive os campos lógicos derivados de status, confirmação, unidade base e calendário. Nenhuma criação de campo, visão ou usuário é feita pela FORJA.

Acesso: conta dedicada com SELECT apenas nas visões/tabelas aprovadas, sem DML, DDL, execução de procedimentos ou acesso administrativo. Oracle transação READ ONLY; SQL Server SNAPSHOT (ALLOW_SNAPSHOT_ISOLATION já habilitado pelo DBA), conexão readonly como defesa adicional, não substitui grants. Não altera configuração do banco, não usa NOLOCK, não permite SQL livre, vincula a filial, valida identificadores, usa fetchmany, rollback no fim e ao falhar. SQL Server exige TLS com certificado válido; Oracle DSN/TCPS, certificado e rede privada devem ser definidos pela TI. Uma falha não gera pacote parcial silencioso. Apenas aliases declarados indisponíveis são omitidos; indisponível difere de zero. NULL não vira zero; política explícita de branco só no indicador de exclusão (filial Oracle compartilhada nula/blank tratada segundo perfil). Decimal exato; floats, LOBs e horários não suportados exigem transformação homologada. Snapshot_date do perfil precisa corresponder ao corte operacional da extração; não há consulta temporal histórica automática. Consistência de visões com funções, bases externas ou múltiplos bancos deve ser validada. Extração integral por filial, sem incremental, sem otimização de índices ou paginação por chave; avaliar volume, duração e carga com DBA. Não persistir segredos no repositório, não passar senha no comando. Arquivos de cliente ficam fora do GitHub, em diretório protegido. Hash não é assinatura digital.

## Validação sem ERP
```cmd
python -B -m unittest discover -v
```
Sete novos testes usam DB-API simulado sobre fixture, verificando SQL, parâmetros, isolamento solicitado, rollback, importação, falhas, origem e precisão. Não requerem drivers ou conexão externa; não homologam driver, permissões ou banco real.

## POC autorizada
Após validar mapeamento, rede, permissões e instalação com TI:
```cmd
python -m pip install -r requirements-connectors.txt
python -B db_connectors.py --perfil C:\FORJA\cliente\perfil.json --conexao C:\FORJA\cliente\conexao.json --destino C:\FORJA\cliente\pacote001 --importar C:\FORJA\cliente\copia001
```
Arquivos example de conexão são modelos sem credenciais. Variáveis fornecidas por ambiente seguro: FORJA_ORACLE_USER, FORJA_ORACLE_PASSWORD, FORJA_ORACLE_DSN; ou FORJA_SQLSERVER_USER, FORJA_SQLSERVER_PASSWORD, FORJA_SQLSERVER_DSN (nome do DSN). Não executar contra ERP antes da autorização. REST Protheus/DBAccess, resolução nativa das regras e sincronização contínua ainda pendentes. Referências: https://docs.oracle.com/en/database/oracle/oracle-database/21/sqlrf/SET-TRANSACTION.html ; https://learn.microsoft.com/pt-br/sql/t-sql/statements/set-transaction-isolation-level-transact-sql ; https://python-oracledb.readthedocs.io/en/stable/api_manual/cursor.html .
