# Aplicativo independente

Extraia o ZIP em uma pasta nova, abra o terminal nessa pasta e execute `python start.py`. Requer Python 3.10 ou superior, Docker com Compose v2 e internet na primeira construção. No Windows também pode usar `py start.py`.

Acesse http://127.0.0.1:8020 com o usuário **admin** e o valor de **APP_PASSWORD** criado no arquivo local `.env`. Mantenha esse arquivo privado. Para usar outra porta, ajuste APP_PORT e execute o comando novamente. Para parar use `docker compose stop`. Para voltar use `docker compose up -d --wait`.

Cada instalação usa um projeto Docker e um volume PostgreSQL próprios. Preserve o arquivo .env e o volume. A primeira instalação começa vazia. O pacote não inclui cadastros, conversas ou credenciais da origem. Copiar os arquivos para outra máquina não transfere o banco. A instalação é local com um operador e autenticação HTTP Basic. Não exponha esta configuração à internet.

O frontend React está em frontend. A API FastAPI está em backend/main.py. As telas aprovadas estão em backend/application.json. A estrutura inicial do PostgreSQL está em schema.sql. O PostgreSQL executa esse script apenas no primeiro uso do volume. Para modificar um banco existente planeje uma migração e backup. A instalação não sincroniza mudanças com o Studio.
