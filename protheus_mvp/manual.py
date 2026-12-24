"""Manual versionado, compartilhado com o Oráculo."""
from normalizer import REQUIRED

REFERENCES={
"op":("TOTVS — OP prevista e empenho previsto","https://centraldeatendimento.totvs.com/hc/pt-br/articles/360039706994-Manufatura-Linha-Protheus-SIGAPCP-Abertura-de-OP-prevista-sem-realizar-o-empenho"),
"status":("TOTVS — Situações das OPs","https://centraldeatendimento.totvs.com/hc/pt-br/articles/56856512546707-Manufatura-Linha-Protheus-SIGAPCP-Defini%C3%A7%C3%A3o-das-legendas-das-OPs"),
"estrutura":("TOTVS — Validade da estrutura","https://centraldeatendimento.totvs.com/hc/pt-br/articles/20833747372695-Manufatura-Linha-Protheus-SIGAPCP-Validade-do-componente-na-estrutura"),
"compra":("TOTVS — Saldo de pedidos","https://centraldeatendimento.totvs.com/hc/pt-br/articles/22761126701975--Documenta%C3%A7%C3%B5es-Not%C3%ADcias-Cross-Segmentos-Totvs-Backoffice-Protheus-SIGACOM-MATA121-Como-o-sistema-controla-o-saldo-que-falta-para-receber-do-pedido-de-compra"),
"pcstatus":("TOTVS — Legendas dos pedidos","https://centraldeatendimento.totvs.com/hc/pt-br/articles/360029175971-Cross-Segmentos-Totvs-Backoffice-Protheus-SIGACOM-Legendas-Rotina-Pedido-de-Compras"),
"prazo":("TOTVS — Prazo de entrega e fabricação","https://centraldeatendimento.totvs.com/hc/pt-br/articles/360029130031-Manufatura-Linha-Protheus-SIGAPCP-C%C3%A1lculo-da-previs%C3%A3o-de-entrega-ou-previs%C3%A3o-inicial-de-um-produto-na-gera%C3%A7%C3%A3o-da-OP"),
"unidade":("TOTVS — Unidade do prazo","https://centraldeatendimento.totvs.com/hc/pt-br/articles/4418248689815-Cross-Segmentos-Totvs-Backoffice-Protheus-SIGACOM-Com-qual-informa%C3%A7%C3%A3o-%C3%A9-preenchida-a-Data-de-Limite-de-Compra-relat%C3%B3rio-MATR100"),
"setup":("TOTVS — Tempo de preparação","https://centraldeatendimento.totvs.com/hc/pt-br/articles/360041123514-Manufatura-Linha-Protheus-SIGAPCP-Campo-G2-SETUP"),
}
CHAPTERS={
"inicio":("Como usar a FORJA","1. Escolha sua empresa. 2. Veja o que está em risco. 3. Abra Compras para saber o que negociar e comprar. 4. Abra Produção para saber quais ordens podem começar. 5. Abra Estoque para ver quando falta material. 6. Se um número estiver errado, consulte a origem e peça a correção na rotina autorizada do Protheus. A FORJA não altera o ERP.",()),
"mts":("Alfa — produção para estoque","O PCP deixa suas ordens abertas para os próximos 90 dias. A FORJA lê a quantidade e a data, calcula os componentes da receita de fabricação e desconta os estoques. Não cria outra ordem de acabado para substituir o plano mestre. Atenção: no Protheus padrão uma OP prevista pode gerar empenho previsto (B2_QEMPPRE). Precisamos distinguir empenho previsto, firme e ausência real de explosão. C2_TPOP, C2_DATRF e movimentos ajudam a identificar a situação, mas não provam sozinhos ausência de explosão. O código PL da demonstração é fictício. A classificação real e os empenhos previstos ainda precisam de homologação.",("op","status","estrutura")),
"mto":("Beta — produção sob encomenda","Os pedidos de venda em aberto dizem o que produzir e para quando. A previsão sozinha não gera ordem. A FORJA desconta estoque e ordens existentes e calcula o que falta.",()),
"compras":("O que comprar ou negociar?","Primeiro veja o que falta e quando. Negocie pedidos existentes antes de emitir outro. Saldo a receber = quantidade pedida menos quantidade entregue, se a ordem estiver ativa. Pedido pendente não é entrega garantida. Pedido bloqueado, encerrado, com resíduo eliminado ou confirmado pelo fornecedor exige classificação correta. Confira a rotina MATA121. Não altere campos diretamente no banco.",("compra","pcstatus")),
"producao":("Por que uma ordem não pode começar?","Uma ordem precisa de material e tempo de máquina. Se faltar um componente, veja quanto falta. Se faltar tempo, procure outra data com o PCP. Ordem bloqueada não gera entrada de estoque na simulação. Passar na verificação não garante execução real.",("estrutura","setup")),
"estoque":("Como ler o gráfico de estoque","A primeira linha mostra o saldo com a carteira atual. A linha de risco inclui o consumo do plano, mas não as novas entradas sugeridas. A linha ideal também inclui essas entradas, mesmo se a data for impossível. Abaixo de zero significa falta de quantidade. Abaixo da segurança é um alerta. Entradas de produção são datas alvo, não estoque realizado. Confira a tabela diária.",()),
"parametros":("De onde vêm datas e quantidades?","Prazo, segurança e lote vêm do cadastro de produto ou complemento por filial. B1_PE é prazo de entrega/fabricação; B1_TIPE indica a unidade do prazo no padrão documentado. O MVP interpreta o prazo em dias. Não use horas ou meses sem conversão. O significado de lote e segurança deve ser validado no SX3. Calendário e armazéns dependem das regras do cliente. O roteiro real pode ter unidades e lotes de referência diferentes dos minutos sintéticos.",("prazo","unidade","setup")),
"historico":("Como conferir o passado?","Compare o que está acumulado na ordem com as entradas ou apontamentos registrados. Se não bater, investigue. O prazo observado usa a data registrada da entrega completa, não a hora de chegada. Datas previstas podem ter sido alteradas. Não é OTIF contratual. Amostra pequena não autoriza alterar parâmetros.",()),
"fontes":("O que é padrão e o que precisa de outra fonte?","A maior parte das entidades vem do Protheus. MVP_STATUS, outros campos MVP_ e a tabela MVP_CALENDAR foram criados para a demonstração, não são campos nativos. O cliente não precisa criar esses campos se pudermos derivá-los de dados confiáveis. Confirmação de entrega, forecast, calendário real, histórico de mudanças de prazo e regras de planejamento podem exigir fonte complementar se não estiverem no ERP. Nenhuma instalação real foi homologada. Consulte Origem dos dados para os campos necessários ao MVP e as pendências.",("op","status","pcstatus","unidade","setup")),
}
# Nome, responsável, uso, rotina de conferência (quando conhecida).
TABLES={
"SB1":("Produtos","Cadastro / PCP","Unidade, prazo e lote","Cadastro de produtos (MATA010), aba MRP."),
"SBZ":("Produtos por filial","Cadastro / PCP","Parâmetros por filial","Complemento de produtos por filial."),
"NNR":("Armazéns","Estoque","Locais que entram no cálculo","Cadastro de locais."),
"SB2":("Estoque","Estoque","Saldo físico e empenhos","Consulta de saldos e movimentos."),
"SG1":("Receita de fabricação","Engenharia / PCP","Componentes e consumo","Cadastro de estruturas."),
"SC2":("Ordens de produção","PCP","Quantidade, início, fim e situação","Ordens de produção (MATA650)."),
"SD4":("Materiais reservados","PCP / estoque","Consumo de OP liberada","Empenhos (MATA380/MATA381)."),
"SC7":("Pedidos de compra","Compras","Saldo e entrega","Pedidos de compras (MATA121)."),
"SC1":("Solicitações de compra","Compras","Necessidade interna, não entrada","Solicitações de compra."),
"SC5":("Pedidos de venda","Comercial","Situação da venda","Pedido de venda."),
"SC6":("Itens de venda","Comercial","Saldo e entrega ao cliente","Itens do pedido de venda."),
"SC4":("Previsão de vendas","Planejamento comercial","Demanda prevista da Alfa","Fonte sintética SC4; validar fonte real."),
"SG2":("Roteiro de fabricação","Engenharia / PCP","Recurso, tempo e preparação","Roteiro e unidade de tempo."),
"MVP_CALENDAR":("Calendário de máquinas","PCP","Minutos disponíveis por dia","Calendário real a mapear."),
"SA2":("Fornecedores","Compras / cadastro","Identificação do fornecedor","Cadastro de fornecedores."),
"SA5":("Produto e fornecedor","Compras / cadastro","Prazo para comparar histórico","Relação produto-fornecedor e prazo."),
"SD1":("Entradas registradas","Recebimento / fiscal","Quantidade e data registradas","Documento de entrada e vínculo ao pedido."),
"SD3":("Movimentos de produção","Produção / estoque","Quantidade e data apontadas","Apontamentos, tipo de movimento e estornos."),
}
MORE={"SC7":("C7_EMISSAO",),"SG2":("G2_PRODUTO","G2_OPERAC","G2_RECURSO","MVP_MIN_PER_UNIT","MVP_SETUP_MIN"),"MVP_CALENDAR":("DAY","RESOURCE","AVAILABLE_MIN"),"SA2":("A2_COD","A2_LOJA","A2_NOME"),"SA5":("A5_PRODUTO","A5_FORNECE","A5_LOJA","MVP_LEAD_DAYS"),"SD1":("D1_DOC","D1_ITEM","D1_COD","D1_LOCAL","D1_QUANT","D1_DTDIGIT","D1_PEDIDO","D1_ITEMPC"),"SD3":("D3_DOC","D3_COD","D3_LOCAL","D3_QUANT","D3_EMISSAO","D3_TM","D3_OP")}
LABELS={}
# Logical field names are technical identifiers. Keep a friendly label alongside.
for fields,meaning in (
("B1_COD BZ_COD B2_COD C2_PRODUTO C7_PRODUTO C1_PRODUTO C6_PRODUTO C4_PRODUTO G2_PRODUTO A5_PRODUTO D1_COD D3_COD D4_COD","Produto / material"),
("C2_NUM C7_NUM C1_NUM C5_NUM C6_NUM D1_PEDIDO","Número da ordem ou pedido"),
("C2_ITEM C7_ITEM C1_ITEM C6_ITEM D1_ITEM D1_ITEMPC","Item"),
("C2_SEQUEN","Sequência"),
("B2_LOCAL C2_LOCAL C7_LOCAL C1_LOCAL C6_LOCAL D1_LOCAL D3_LOCAL D4_LOCAL NNR_CODIGO","Armazém"),
("B1_DESC A2_NOME","Descrição / nome"),("B1_TIPO","Tipo de produto"),("B1_UM","Unidade de medida"),
("B1_PE BZ_PE MVP_LEAD_DAYS","Prazo"),("B1_EMIN BZ_EMIN","Estoque de segurança (MVP)"),("B1_LOTE BZ_LOTE","Múltiplo de lote (MVP)"),("B1_MRP","Participação no planejamento"),
("B2_QATU","Saldo físico"),("B2_QEMP","Empenho informado"),("B2_RESERVA","Reserva adicional (validar regra)"),
("G1_COD","Produto fabricado"),("G1_COMP","Componente"),("G1_QUANT","Consumo por unidade"),("G1_INI","Início da vigência"),("G1_FIM","Fim da vigência"),
("C2_QUANT C7_QUANT C1_QUANT C6_QTDVEN MVP_FORECAST_QTY","Quantidade prevista ou pedida"),
("C2_QUJE C7_QUJE C1_QUJE C6_QTDENT","Quantidade atendida"),
("C2_DATPRI","Início previsto"),("C2_DATPRF C7_DATPRF C1_DATPRF C6_ENTREG MVP_FORECAST_DATE","Data prevista"),
("D4_OP D3_OP","OP vinculada"),("D4_QUANT","Quantidade empenhada"),("D4_DATA","Data do empenho"),
("C7_FORNECE A2_COD A5_FORNECE","Fornecedor"),("C7_LOJA A2_LOJA A5_LOJA","Loja do fornecedor"),
("C7_EMISSAO","Emissão"),("MVP_STATUS","Situação lógica"),("G2_OPERAC","Operação"),("G2_RECURSO RESOURCE","Recurso"),
("MVP_MIN_PER_UNIT","Minutos por unidade"),("MVP_SETUP_MIN","Minutos de preparação"),("DAY","Dia"),("AVAILABLE_MIN","Minutos disponíveis"),
("D1_DOC D3_DOC","Documento"),("D1_QUANT D3_QUANT","Quantidade registrada"),("D1_DTDIGIT","Data de digitação"),("D3_EMISSAO","Data do movimento"),("D3_TM","Tipo de movimento")):
    LABELS.update({f:meaning for f in fields.split()})
VERIFIED=set("C2_NUM C2_ITEM C2_SEQUEN C2_QUANT C2_QUJE C2_DATPRI C2_DATPRF G1_INI G1_FIM D4_DATA D4_QUANT C7_QUANT C7_QUJE C7_DATPRF C7_FORNECE C7_PRODUTO C7_LOCAL B1_PE C1_DATPRF D1_QUANT".split())

def catalog(profile):
    required={k:set(v) for k,v in REQUIRED.items()}
    for k,v in MORE.items():
        required.setdefault(k,set()).update(v)
    roles=profile["roles"]
    source=roles["product_parameters_source"]
    required["SB1"].add(roles["planning_eligibility"]["field"])
    required[source].update(roles["parameters"].values())
    if source!="SBZ":
        required.pop("SBZ",None)
    rows=[]
    for alias,fields in required.items():
        cfg=profile["tables"][alias]
        title,owner,_,where=TABLES[alias]
        feature="Histórico" if alias in ("SD1","SD3","SA2","SA5") else "Capacidade" if alias in ("SG2","MVP_CALENDAR") else "Planejamento"
        for f in sorted(fields):
            physical=cfg["fields"].get(f)
            origin="Fictício / derivado" if f.startswith("MVP_") or alias=="MVP_CALENDAR" else "Nativo documentado; validar SX3" if f in VERIFIED else "Candidato ERP; validar SX3 e regra"
            rows.append((feature,title,LABELS.get(f,f),alias+"."+f,cfg["source"]+"."+physical if physical else "Sem mapeamento",origin,owner,where))
        for label,f in (("Filial",cfg["branch_field"]),("Exclusão lógica",cfg["deleted_field"])):
            rows.append((feature,title,label,alias,cfg["source"]+"."+f,"Filtro técnico a validar","TI","Dicionário e compartilhamento."))
    return rows

CHAPTERS["cadastros"]=("Como preencher o que falta na FORJA?","O Protheus tem calendário nativo (MATA780) e exceções. Se a empresa não mantiver a informação no ERP, abra Cadastros FORJA. Informe minutos líquidos por máquina/dia ou previsão total por produto/dia e motivo. Salvar substitui somente a chave no cenário local; Voltar à origem remove a substituição. Os dados ficam em banco próprio e o cenário é recalculado. No MVP a fonte base é fictícia. Calendário local altera a capacidade na verificação, não os dias do prazo do MRP. Previsão da Alfa altera a demanda comercial, sem criar OPs acabadas; na Beta não gera OP isoladamente.",("calendario",))
REFERENCES["calendario"]=("TOTVS — Calendários e carga máquina","https://centraldeatendimento.totvs.com/hc/pt-br/articles/360024704233-Manufatura-Linha-Protheus-SIGAPCP-O-que-%C3%A9-necess%C3%A1rio-para-a-execu%C3%A7%C3%A3o-da-rotina-de-Carga-M%C3%A1quina")

REFERENCES.update({"linhas":("TOTVS — Linha de produção G2_LINHAPR","https://centraldeatendimento.totvs.com/hc/pt-br/articles/56893578066323-Manufatura-Linha-Protheus-SIGAPCP-Funcionalidade-do-campo-G2-LINHAPR"),"carga":("TOTVS — Pré-requisitos da carga máquina","https://centraldeatendimento.totvs.com/hc/pt-br/articles/56867529886611-Manufatura-Linha-Protheus-SIGAPCP-O-que-%C3%A9-necess%C3%A1rio-para-a-execu%C3%A7%C3%A3o-da-rotina-de-Carga-M%C3%A1quina"),"alternativo":("TOTVS — Roteiro alternativo G2_ROTALT","https://centraldeatendimento.totvs.com/hc/pt-br/articles/360056016574-Manufatura-Linha-Protheus-SIGAPCP-Campo-G2-ROTALT"),"base_estrutura":("TOTVS — Quantidade base de estrutura","https://centraldeatendimento.totvs.com/hc/pt-br/articles/360012986312-Manufatura-Linha-Protheus-SIGAPCP-C%C3%A1lculo-da-quantidade-necess%C3%A1ria-dos-componentes-da-estrutura")})
CHAPTERS["fluxo"]=("Qual é o fluxo completo da FORJA?","Abra Fluxo do processo. Primeiro configure a empresa, produtos, estruturas, máquinas, calendário, demanda, ordens, estoques e compras. Depois calcule os materiais, verifique capacidade, decida as ações e confira os movimentos realizados. A Alfa começa pelo plano mestre SC2; a Beta começa pelos pedidos de venda. Abra uma OP na tela para ver seus componentes diretos e origem. A demonstração não está homologada no ERP real. A estrutura padrão pode usar quantidade base diferente de uma unidade, portanto essa conversão deve ser validada.",("op","estrutura","base_estrutura","carga"))
CHAPTERS["linhas"]=("Como vincular um produto a uma linha?","O Protheus permite cadastrar recursos na MATA610, operações por produto na MATA632 e calendários na MATA780. G2_LINHAPR é a linha, G2_TPLINHA define o tipo de vínculo e G2_ROTALT permite roteiro alternativo para carga máquina MATA690. A FORJA lê roteiro simples ou operações ordenadas com recursos autorizados, conforme política explícita. Os campos de sequência e preferência da demonstração são sintéticos; a resolução do roteiro real ainda está pendente; o cadastro local já aceita um roteiro completo por produto. Na tela Fluxo do processo, confira qual recurso está associado a cada produto da demonstração.",("linhas","alternativo","carga"))

CHAPTERS["diagnostico"]=("Quando falta uma informação","Abra Diagnóstico para saber qual etapa calculou e qual ficou bloqueada. Se faltar roteiro, calendário ou histórico, o cálculo teórico de materiais pode continuar quando os dados obrigatórios estiverem válidos. Se faltar estoque, estrutura ou outra informação essencial, não confunda ausência de dados com zero. A origem apresenta o campo ou tabela que falhou; corrija a fonte autorizada e recarregue. Cadastros locais permitidos ficam separados do ERP.",())

CHAPTERS["roteiro_fonte"]=("Como a FORJA lê os roteiros?","O perfil escolhe roteiro simples ou operações ordenadas. No modo ordenado cada linha precisa de sequência da operação e prioridade do recurso, além de tempo por unidade e preparação. A fonte deve entregar apenas um roteiro vigente e autorizado por produto; não misturar versões. Campos MVP_SEQUENCE e MVP_PRIORITY são lógicos sintéticos, não exigências de customização do Protheus. A leitura real de vigência, recursos alternativos e unidade de tempo ainda depende de homologação. O motor não inventa prioridade quando falta informação.",())

CHAPTERS["roteiro_local"]=("Como cadastrar uma máquina ou roteiro na FORJA?","Em Cadastros FORJA, registre o código e nome da máquina, depois sua disponibilidade diária. Para cada produto fabricado, informe o roteiro inteiro com sequência, operação, preferência, recurso, minutos por unidade e preparação. Um recurso sem calendário não tem disponibilidade comprovada. Salvar usa o roteiro local completo, sem juntar operações da base. Voltar ao roteiro de origem remove a substituição. O cadastro é persistente por empresa e auditado; a interface ainda é provisória e não altera o ERP.",())

CHAPTERS["horarios"]=("Como planejar por horários?","O cálculo diário continua disponível. A simulação opcional por horários exige intervalos explícitos por máquina e data, inclusive paradas. Um dia sem cadastro não ganha disponibilidade por hipótese. O motor reserva preparação e fabricação juntas, sem interromper a operação nas pausas, e respeita a sequência das operações. A primeira etapa começa no dia previsto e todas devem terminar antes da data alvo de entrada. Ainda não há previsão intradiária de chegada de materiais, nem alteração das datas de entrada por horário. Use hourly_demo.py com um arquivo de turnos; cadastro no navegador e reprogramação por horário estão pendentes.",())

CHAPTERS["otimizacao"]=("Como comparar alternativas?","A FORJA simula a carteira sem negociação, com confirmação nas datas atuais ou com antecipação, com e sem compras novas e com ou sem reprogramação de OPs propostas. Não soma quilos com unidades nem escolhe a melhor opção sem critérios do cliente. Uma alternativa não dominada é aquela que nenhuma outra alternativa testada melhora em todos os critérios relevantes, considerando atendimento, carteira bloqueada e esforço de compra/negociação. O resultado é hipótese, não ordem liberada. Use optimization.py; interface e custos ainda pendentes.",())

CHAPTERS["financeiro"]=("Quanto dinheiro está em risco?","Abra Impacto financeiro para comparar novas compras, demanda não atendida, margem e estoque. Preços da demonstração são fictícios. Compras evitáveis não são economia comprovada, estoque não é prejuízo e receita em risco não é venda perdida. Perdas registradas precisam de documentos e conciliação. Consulte FINANCIAL.md para os parâmetros e fontes exigidos; valores reais não são presumidos.",())

CHAPTERS["financeiro_avancado"]=("Quanto custa manter estoque?","A FORJA calcula custo de oportunidade do capital, custo de armazenagem e valor de estoque acima do limite informado, por SKU e dia. A taxa e os limites exigem homologação do CFO/Controladoria. Estoque acima da política não é prejuízo; custo de capital não é despesa realizada. Ordens de compra e produção para revisão mostram valor bruto individual, não economia comprovada. Consulte FINANCIAL_ADVANCED.md.",())

CHAPTERS["caixa"]=("Como a FORJA calcula caixa e CCC?","Compras e atendimento de demanda geram eventos hipotéticos de caixa conforme custos e prazos informados; previsão fica separada de pedidos firmes. Custos desembolsáveis de conversão não incluem materiais comprados. CCC histórico = PME + PMR - PMP, calculado com médias e fluxos contábeis do mesmo período. Não é saldo bancário nem benefício realizado. Consulte CASHFLOW.md.",())

CHAPTERS["excedentes"]=("O que fazer com estoque excedente?","A FORJA identifica saldo acima da política e testa uma retirada conjunta em cópia, sem agravar atendimento, segurança ou necessidades propostas. O valor do saldo não é caixa liberado. Venda, devolução e descarte precisam de cotação, autorização e validação física; alternativas não são somáveis. Lotes, qualidade, transferência e demanda além do horizonte exigem homologação. Consulte SURPLUS.md.",())

CHAPTERS["beneficios"]=("Como medir o valor gerado pela FORJA?","O registro local de benefícios acompanha identificação, aprovação, execução e verificação. Compras evitáveis, estoques e riscos não são somados ao ROI. Apenas redução de custo e margem incremental conciliadas, líquidas de custos da ação, entram no retorno; custos do programa devem ser completos e separados. Consulte BENEFITS.md.",())

CHAPTERS["lotes_prazos"]=("Como calcular lotes mínimos e prazos de compra?","A política explícita separa mínimo e múltiplo; a quantidade é arredondada acima de ambos. O prazo da compra nova separa abertura da SC, emissão PC, aprovação, envio e entrega do fornecedor escolhido. O histórico compara emissões SC e PC pelo vínculo de número/item, não comprova aprovação ou conversão integral. Sem política, prazo agregado legado; não presumir mínimo. Consulte PROCUREMENT.md.",())

CHAPTERS["tradeoff_lotes"]=("Quando o lote mínimo pode gerar prejuízo?","O laboratório compara demanda firme e previsão, lotes válidos, custos de consumo, vencimento e descarte, multas e alternativas. A melhor opção financeira deve respeitar compromissos obrigatórios; nenhuma opção viável exige escalonamento. É estudo isolado, não liberação de compra ou produção. Consulte LOT_TRADEOFF.md.",())
