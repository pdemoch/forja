# API somente leitura — contrato inicial FORJA

Não é um endpoint standard do Protheus. O serviço autorizado do cliente ou um adaptador intermediário deverá expor o contrato abaixo sobre APIs/visões homologadas. A TOTVS mantém o catálogo https://api.totvs.com.br/ ; rotas e permissões dependem do release e dos módulos instalados. Não criar campos fictícios nem exigir alterações de objetos do ERP pela FORJA. Se API padrão não cobrir o contrato, usar integração aprovada ou os conectores de banco/CSV já disponíveis.

## Contrato
- HTTPS com certificado válido; token Bearer fornecido fora do repositório em FORJA_API_TOKEN, concedido pelo administrador apenas para leitura da empresa autorizada. Sem redirecionamentos ou proxy implícito, SQL livre, POST, PUT, PATCH ou DELETE. Renovação de token é responsabilidade externa nesta etapa.
- GET /snapshot?company_id=...&snapshot_date=...&profile_sha256=... : devolve contract_version=1, snapshot_id (identificador estável), company_id, snapshot_date, profile_sha256, extracted_at ISO com fuso, tables {ALIAS:{status:"available",rows:N} ou {status:"unavailable",reason:"..."}}. Deve representar um corte imutável comum a todas as tabelas, não consultas independentes a dados em mudança. O cliente homologa essa garantia; o conector apenas verifica os identificadores, contagens e contrato.
- GET /tables/ALIAS?snapshot_id=...&company_id=...&branch=...&page_size=...&cursor=... : devolve snapshot_id, company_id, alias, branch, rows (lista de objetos com os campos físicos exatos de layout(profile)), next_cursor (null no fim). A primeira página não envia cursor. Ordenação estável e ausência de duplicatas devem ser garantidas na fonte. Chaves do ERP e regras de negócio continuam validadas pela normalização.
- Números JSON são lidos como Decimal; zeros à esquerda devem ser enviados como texto. Sem NULL presumido, sem campos extras, sem filial divergente. Registros excluídos logicamente devem ser incluídos conforme contrato para auditoria. Uma tabela indisponível é declarada no metadado, não substituída por tabela vazia.
- O pacote é descartado se houver erro, contagem divergente, paginação repetida, snapshot diferente ou limite atingido. Nenhum destino existente é sobrescrito. Depois, importação e diagnóstico usam a mesma cópia mapeada dos demais conectores.
- Limites por resposta, páginas, timeout e tamanho de página; não há retry, renovação automática de token, sincronização contínua ou conector direto para rotas nativas arbitrárias. Dados reais fora do GitHub, acesso a diretórios restrito, homologação de rede/identidade/LGPD com TI.

## Teste local sem ERP
```cmd
python -B -m unittest discover -v
```
Sete testes simulados; não requerem dependências extras nem chamadas de rede.

## POC após homologação
```cmd
python -B api_connector.py --perfil C:\FORJA\cliente\perfil.json --conexao C:\FORJA\cliente\api.json --destino C:\FORJA\cliente\pacote001 --importar C:\FORJA\cliente\copia001
```
Modelo connection_api.example.json; endereço é fictício. Não colocar token no JSON. API nativa, adaptador servidor e consistência real ainda exigem homologação.

Referências TOTVS: https://centraldeatendimento.totvs.com/hc/pt-br/articles/56863878086675-Cross-Segmento-TOTVS-Backoffice-Linha-Protheus-ADVPL-Fluxo-b%C3%A1sico-de-autentica%C3%A7%C3%A3o-Rest-no-protheus ; https://centraldeatendimento.totvs.com/hc/pt-br/articles/56865025744659-Cross-Segmentos-TOTVS-Backoffice-Linha-Protheus-ADVPL-Restringir-acesso-a-API-REST-Protheus ; https://api.totvs.com.br/ .
