# Instalação, operação e recuperação do piloto local

Escopo: ambiente isolado, loopback, somente leitura ERP. Não expor à internet/LAN ou proxy; sem TLS/MFA, revisão externa ou homologação de produção. Não copiar dados de cliente para GitHub, usar conta do SO dedicada e ACL de mínimo privilégio, disco criptografado e backup fora do repositório. Não guardar senha de ERP no JSON; usar o mecanismo de ambiente documentado no conector correspondente.

## Preparação
- Python 3.10+; validar com a versão de Python efetivamente instalada. Biblioteca padrão para motores; drivers opcionais em requirements-connectors.txt somente para o adaptador autorizado.
- Clone/pull em diretório de código separado. Usar um diretório privado dedicado de estado (ex. C:/ForjaState), com registry/, access.sqlite, configuração local e cadastros próprios. Nunca apontar backup para Documents inteiro.
- Homologar mapeamento, escopo, filial, unidade, status, chaves, qualidade, calendário e fontes no cliente. Ler CONNECTORS.md, SYNCHRONIZATION.md, ACTIVE_WORKSPACE.md e SX3_CATALOG.md. Não usar fixture como fallback.
- Criar usuário via CLI interativa, sem senha na linha de comando: python -B local_access.py --banco C:/ForjaState/access.sqlite init ; depois ... user operador ; depois ... grant operador EMPRESA admin. Separar papéis e contas de aprovação.
- Configurar empresa e versão ativa conforme SERVICE_API.md e PREMISES_REGISTRY.md. Iniciar python -B service_api.py --raiz C:/ForjaState/registry --acessos C:/ForjaState/access.sqlite --config C:/ForjaState/service.json. Navegador somente http://127.0.0.1:8765/. Ollama opcional local; nunca enviar dados do cliente ao modelo remoto sem autorização.

## Backup offline
Encerrar API, sincronização, CLI, jobs e todo processo que escreve no estado. Confirmar ausência de arquivos SQLite -wal/-shm/-journal; não apagá-los manualmente. Cópia precisa incluir todos os cadastros usados e configuração, acesso e registry; fontes externas, vault, credenciais de ambiente e código são administrados separadamente. Usar volume protegido com diretório pai já existente. Exemplo no CMD:
    python -B offline_backup.py backup C:/ForjaState D:/ForjaBackups/corte01 --offline
    python -B offline_backup.py verify D:/ForjaBackups/corte01
    python -B offline_backup.py restore D:/ForjaBackups/corte01 C:/ForjaRestored
O destino não pode existir ou estar dentro da origem. Verifica hashes e integridade SQLite, rejeita links/arquivos auxiliares e restaura em novo diretório; não troca caminho de produção. Não é backup a quente, criptografia, assinatura digital, proteção contra administrador malicioso, replicação nem garantia de consistência com escritores ativos. --offline é declaração operacional, não prova de exclusividade. No Windows aplicar ACL explicitamente (chmod não substitui ACL). Não compartilhar cópias que contêm dados comerciais ou verificadores de senha. Registrar o SHA do código e versão do motor junto ao backup fora do estado; após restaurar, apontar configuração para caminhos novos, verificar versão/atualidade e acesso, revalidar e sincronizar se motor mudou. Não reusar sessão antiga.

## Gate de entrega
Executar validate_all.py, guardar log privado, verificar falhas e commit. Fazer ensaio de restauração com dados sintéticos, depois em ambiente homologado, medir RPO/RTO, revisar política de retenção e LGPD, confirmar acessos, segurança de rede, auditoria e responsável. POC real exige homologação de campos e amostra conciliada. UX/UI final será conduzida separadamente.
