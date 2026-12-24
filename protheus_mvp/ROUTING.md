# Roteiro canônico e capacidade finita — primeira fatia

Contrato independente de ERP: por SKU, lista ordenada de operações (id único), cada uma com lista ordenada de recursos autorizados, minutos por unidade e setup em minutos. O adaptador deve resolver linha obrigatória/preferencial/dependente, unidade, lote padrão, roteiro e vigência antes de entregar a lista; não são interpretados nativamente nesta fatia. O motor antigo permanece compatível. O verificador screen aceita o novo contrato e só reserva minutos/consome materiais quando a sequência inteira cabe e os materiais existem. Preferência: primeiro dia possível, depois ordem dos recursos. Uma operação por dia por OP, primeiro dia fixo, fim exclusivo; sem fracionar operações, sem horário de turno, sem busca global. Reservas são atômicas por OP. O saldo do produto entra na data alvo original, não antes. Consumo total no início; não há componentes por operação. Carga alvo ilustrativa no recurso preferencial em dias sucessivos; não representa uma alocação alternativa real. Reprogramação antiga, leitor SG2, telas e cadastros locais ainda usam roteiro simples; integração destes é próxima etapa. Não garante plano global ótimo, nem compatibilidade com qualquer release. Cinco testes adicionais aguardam execução local.

```cmd
python -B -m unittest discover -v
```
