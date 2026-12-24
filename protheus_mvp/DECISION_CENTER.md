# Central de decisões — primeira interface local

Servidor HTTP da biblioteca padrão Python, vinculado exclusivamente a 127.0.0.1. Não instalar pacotes, não expor na rede, não usar em produção. Gera as duas bases sintéticas de 90 dias em diretórios temporários e calcula os relatórios ao iniciar. Não altera arquivos SQLite existentes ou ERP. Reiniciar para carregar mudanças nos CSVs.

## CMD
```cmd
python -B -m unittest discover -v
python -B decision_center.py
```
Abrir http://127.0.0.1:8501 no navegador. Se a porta estiver ocupada, executar com --port 8765 e abrir http://127.0.0.1:8765. Ctrl+C encerra.

Visões: geral, compras, PCP, estoque com projeções e rastreabilidade, histórico, configuração somente leitura. Filtro de empresa, cenário e SKU na visão de estoque. As projeções MRP e triagens de datas fixas não representam planos reais; alternativas isoladas de carteira não devem ser somadas à negociação integrada. O motor de recuperação de datas continua disponível pelo reschedule.py; sua simulação não foi integrada à interface nesta fatia. Não há autenticação, edição de parâmetros, sincronização, aprovação persistida, integração ERP, LLM, otimização global ou implantação remota. Quatro testes novos de renderização, controles, escape e HTTP aguardam execução local; aparência não validada em navegador ainda.
