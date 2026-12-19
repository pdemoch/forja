# FORJA

## Agente integrado

O painel herda as decisões de cada produto. No Nexus, adotar Segoe UI, verde Linea para ações e azul-marinho para títulos. No desktop, abrir o painel à direita e manter a tela de origem visível. Em telas estreitas, ocupar a janela. Nomear a aplicação e a tela no cabeçalho. Usar movimento curto ao abrir, foco no campo, Escape para fechar e retorno do foco ao botão. Respeitar redução de movimento. Mostrar propostas e reversão junto da mensagem correspondente.

## Studio anterior

Área de trabalho em grafite com cobre para ações e foco. Uma composição de chapas de cobre se encaixa ao entrar. A ação principal fica junto ao formulário. Erros mantêm as entradas e indicam a correção. Somente dados persistidos aparecem como projetos.

Para cada aplicação, definir identidade própria no Blueprint. Reutilizar frontend/interaction.css como base, sobrescrevendo cores e curvas com contraste verificado. Duração de 150 ms para botões e até 400 ms para entradas. Conservar navegação por teclado, alvos de 44 px e redução de movimento.
## Movimento e tipografia

Unbounded para títulos e Manrope para leitura, ambas locais. A entrada das chapas leva 640 ms com sequência de 30 ms. A lista abre em 380 ms e a onda de clique dura 560 ms, sem bloquear a ação. Usar feedback imediato, foco visível e alternativa sem deslocamento. Validar fontes e eventos de transição no navegador. As aplicações geradas devem definir suas próprias fontes no Blueprint.

Referências para revisão de interação incluem [IBM Carbon](https://carbondesignsystem.com/elements/motion/overview/) e [W3C](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html).
