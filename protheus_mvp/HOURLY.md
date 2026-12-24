# Sequenciamento intradiário — primeira fatia
Modo opcional do verificador integrado, independente do cálculo diário padrão. Fonte explícita: lista JSON de registros resource, date ISO, intervals [{start,end}] em horário local da fábrica; [] significa parada conhecida. 24:00 apenas como fim. Intervalos não podem sobrepor nem exceder a capacidade diária cadastrada quando existe; sem dado diário, os intervalos explicitamente informados fornecem a capacidade. Ausência de registro não é zero confirmado nem turno presumido: nenhuma alocação nessa chave. Turnos da noite devem ser separados à meia-noite. Nenhum horário é derivado automaticamente de minutos diários.

Sequenciamento guloso, prioriza OPs existentes e depois planejadas/propostas por dia conforme verificador atual. Primeira operação no início previsto (dia), seguintes no mesmo dia ou dias posteriores antes da data alvo de recebimento (fim exclusivo). Menor horário de início, preferência desempata. Setup e processamento indivisíveis, duração arredondada para cima ao minuto. Operações não atravessam pausas/meia-noite; máquina não tem sobreposição. Só reserva a OP completa se materiais disponíveis no início do dia e roteiro inteiro couber. Estoque de saída entra na data alvo, nunca antecipado pelo horário. Sem atendimento comercial intradiário, sem mudança de datas, sem setup dependente de sequência, fracionamento, eficiência, calendário recorrente, fuso/DST, otimização global ou garantia de encontrar todas as soluções viáveis. Carga alvo no dia inicial é ilustração; carga alocada é reserva simulada.

## Executar
```cmd
python -B -m unittest discover -v
python -B hourly_demo.py empresa_a --turnos turnos_demo.json
python -B hourly_demo.py empresa_b --turnos turnos_demo.json
```
O JSON é fixture explicitamente fictício de 90 dias: 08:00–12:00 e 13:00–17:00 em dias úteis, fim de semana fechado. Não usar como calendário real. Para usar cadastros locais existentes, acrescentar --cadastros forja_cadastros.sqlite e fornecer turnos coerentes com os recursos e limites diários. A execução lê dados e não escreve no ERP. O modo diário e a interface permanecem inalterados. Cadastro de intervalos no navegador, adaptação Protheus e reprogramação/otimização por horários ainda pendentes. Oito testes adicionais previstos; precisam ser executados localmente.
