# Experiência do planejador e manual
Interface em português, com gráficos de comparação, painel de origem por tela, catálogo de campos necessários ao MVP, manual interno e Oráculo por regras. Os códigos técnicos continuam visíveis para correção e auditoria. O catálogo distingue campos sintéticos, exemplos documentados e candidatos que exigem validação SX3. Não equivale ao dicionário oficial completo.

Atenção: a TOTVS documenta empenhos previstos (B2_QEMPPRE) em OPs previstas. A hipótese PL sem explosão do fixture não é regra universal. Antes de POC, mapear C2_TPOP/C2_DATRF, movimentos, empenhos previstos e firmes, SD4 e parâmetros aplicáveis; impedir dupla contagem. Validar também unidade de prazo B1_TIPE, confirmação de fornecedor, bloqueios e resíduos de compra. Não criar campos customizados sem necessidade. O motor ainda não lê os novos campos nativos citados: são pendências, não integração implementada.

O Oráculo inicial usa funções determinísticas e o mesmo conteúdo de manual.py. Não é LLM, não inventa números e responde apenas temas conhecidos. Futuro: Ollama com recuperação do manual versionado, fontes oficiais e ferramentas de consulta; respostas com referências e nenhuma escrita no ERP.

Executar python -B -m unittest discover -v e python -B decision_center.py. Seis testes adicionais aguardam execução local. Sem verificação visual em navegador nesta etapa.
