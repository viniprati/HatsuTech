# Changelog

Todas as mudancas relevantes do HatsuTech passam a ser registradas neste
arquivo. O projeto segue [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.7.0] - 2026-12-16

### Added

- `/sync_2026` concede o Legado do Café às contas com atividade comprovada em
  2026, mesmo sem perfil anterior. O comando é exclusivo das contas de auditoria
  no Animes Café e retorna totais privados. A opção `simular:True` permite
  conferir o alcance antes da concessão.
- O processamento em lotes preserva datas e preferências. Repetir o comando
  só concede as insígnias pendentes. O fluxo individual do `/perfil` continua ativo.

### Changed

- Em **Ver conquistas**, Criador da Hatsu aparece em **Exclusiva** para os
  demais membros. Barista Mestre continua exigindo só as dez insígnias de participação.

## [1.6.0] - 2026-12-16

### Added

- **Guardião do Legado** entra nas conquistas triunfantes. Duas edições distintas
  liberam o nível 1. A terceira concede o nível 2 e mantém o destaque escolhido.
- O **Legado do Café de 2027** reconhece atividade no Animes Café a partir da
  meia-noite de 1º de janeiro em São Paulo. A edição tem uma xícara violeta.

### Changed

- **Tríplice Coroa**, **Coroa do Café** e **Casa Sempre Aberta** passam para as
  triunfantes. O cartão conta 12 regulares. **Barista Mestre** exige as dez
  regulares de participação. Os desbloqueios e os destaques salvos permanecem.
- A referência em `/ideia_implementada` é opcional. Sem ela, o bot verifica
  se o autor já recebeu crédito pela ideia com o mesmo título normalizado.

## [1.5.0] - 2026-12-16

### Added

- `/campeao_evento` permite às contas de `ADMIN_AUDIT_DM_USER_IDS` e à Equipe
  de Eventos registrar em particular os vencedores de edições encerradas
  fora do placar automático do Animes Café.
- Cada vitória manual concede **Campeão de Eventos** e conta para **Tríplice
  Coroa** na modalidade escolhida. Em caso de empate, cada vencedor recebe
  uma vitória por edição, mesmo se o comando for reenviado.

## [1.4.0] - 2026-12-16

### Added

- **Idealizador da Hatsu** evolui com 1, 3, 5 e 10 ideias aprovadas e implementadas.
  O comando privado `/ideia_implementada` permite às contas autorizadas registrar
  o autor e a ideia. Cada referência vale um ponto, mesmo em envios simultâneos.
- **Beta Tester** evolui após 7, 30, 90 e 180 dias completos desde a última
  entrada no servidor de testes. Uma saída confirmada remove a insígnia e o
  destaque. Se o Discord falhar, o perfil mantém a última confirmação.

### Changed

- **Ver conquistas** mostra o nível e o progresso dos dois reconhecimentos
  especiais. Ambos podem ocupar uma das três vagas de destaque e mantêm a
  seleção ao evoluir. As 15 conquistas regulares e a meta de Barista Mestre
  permanecem iguais.

## [1.3.1] - 2026-12-15

### Added

- cinco insígnias no `/perfil` com arte e progresso próprios. Tríplice Coroa,
  Coroa do Café, Casa Sempre Aberta, Tesouro da Guilda e Barista Mestre
  podem ocupar qualquer um dos três espaços de destaque.

### Changed

- **Ver conquistas** exibe 15 insígnias regulares em duas mensagens privadas.
  As edições Legado continuam fora do total.
- o bot preserva os resultados finais de eventos, os pódios mensais de chat,
  os dias de presença e as contribuições pessoais por guilda.

## [1.3.0] - 2026-12-15

### Added

- insígnias Legado do Café de 2025 e 2026, com seção privada em **Ver conquistas**
  e opção de destaque sem alterar o total de dez conquistas regulares.
- relatório de cobertura dos registros de atividade de 2026, sem exibir IDs.
- avisos administrativos por DM quando um cargo VIP pessoal passa do limite
  de membros, incluindo vagas extras, com lembretes ao dono a cada minuto
  enquanto o excesso continuar e verificação de excessos existentes.
- doações de Essências para a reserva de vagas da guilda. O líder confirma a
  compra usando primeiro a reserva e complementa com seu saldo pessoal.

### Changed

- o cartão do `/perfil` dá mais espaço ao avatar, ao nome e à bio nos temas
  Café, Sakura e Meia-noite. As insígnias em destaque recebem moldura dourada.
- **Ver conquistas** organiza metas, progresso e insígnias obtidas.
  **Destacar insígnias** abre com a seleção atual e permite remover todos os destaques.

### Fixed

- bots deixam de acumular tempo de voz e de ocupar posições no ranking,
  inclusive quando têm registros antigos.

## [1.2.1] - 2026-11-21

### Added

- remoção automática de integrantes que saem do servidor principal, com
  revisão dos registros antigos e sucessão de liderança quando possível;
- compra de vagas extras com Essências em `/guilda vagas` e `/vip_vagas`, com
  preço progressivo, confirmação privada e perda das vagas sem reembolso em caso de exclusão;
- cofre persistente de guilda, distribuição igualitária pelo líder para membros
  presentes com pelo menos sete dias de guilda e `/historico_guilda` privado,
  com contribuições diárias e comprovantes de distribuição;
- comando `/perfil` com cartão próprio do servidor, dez insígnias vetoriais
  originais, conquistas verificáveis e progresso, temas Café/Sakura/Meia-noite,
  descrição e até três destaques; privado por padrão, com compartilhamento opcional;
- persistência de conquistas e de até sete dias distintos de participação, sem
  armazenar conteúdo de mensagens; vencedores são registrados ao encerrar eventos;
- prévia local offline do perfil e reconstrução dos SVGs/PNGs por geometria
  compartilhada, usando fontes empacotadas com licença;
- relatório administrativo por DM para PRATI e Renk em cada exclusão de cargo
  VIP pessoal ou destaque realizada pelo bot, incluindo saída/banimento,
  inatividade, perda de elegibilidade e exclusão pelo painel do dono;
- script local `scripts/audit_vip_message_history.py` para analisar mensagens já
  existentes dos últimos dez dias no lobby por padrão, com opções para threads
  ou servidor inteiro, exportando JSON local com evidências e cobertura parcial
  quando houver falhas;
- script local `scripts/audit_vip_activity.py` para consultar a última atividade
  registrada dos donos de cargos, classificar históricos insuficientes e exportar
  JSON automaticamente em pasta ignorada pelo Git e CSV opcional, com leitura do
  MongoDB ou de backup JSON sem iniciar o bot.

### Changed

- saldo do cofre e contribuições financeiras removidos do painel público de
  guildas; `/guilda_cofre` permite consultar saldo e contribuição própria em
  resposta ephemeral, restrita aos integrantes da própria guilda;
- criação de guildas custa 4.000 Essências; o bônus mensal de guilda acumula Éter
  no cofre, mantendo ganhos base e VIP pessoais; operações financeiras usam
  transações MongoDB e exclusões são bloqueadas enquanto houver saldo no cofre;
- encerramento dos eventos arquiva os pontos atuais de forma atômica para
  conceder a conquista ao vencedor correto, incluindo empates;
- exclusão de cargos VIP pessoais e destaques Monarch após dez dias sem atividade
  observada do dono, incluindo cargos personalizados vinculados manualmente;
- mensagens em qualquer canal, reações, comandos, botões, formulários e atividade
  em voz fora do AFK renovam a janela de inatividade;
- exclusão dos cargos pessoais quando o dono sai ou é banido, com novas tentativas
  para falhas e processamento de registros antigos marcados para revisão.

## [1.1.0] - 2026-10-08

### Added

- exclusão do cargo VIP comum criado por `/vip` após 21 dias sem mensagens ou
  presença em voz fora do canal AFK pelo dono;
- exclusão do destaque pessoal Monarch após 28 dias sem atividade do dono,
  preservando o cargo base Monarch;
- início seguro da contagem para cargos existentes e nova janela de 21 dias após
  interrupções longas do monitoramento;
- tentativas posteriores e registro para revisão quando o Discord recusa a
  exclusão, inclusive na desativação do destaque por perda de elegibilidade.
- limpeza após o prazo mesmo quando o dono saiu do servidor, depois de confirmar
  sua ausência pela API do Discord.

### Changed

- correções da remoção de cargos temporários e da exclusão manual de VIP;
- comandos de cargos temporários agrupados em `/cargo_temporario`;
- consultas administrativas de VIP, guildas, compras e estatísticas com painéis
  mais claros;
- confirmações administrativas para exclusão de guilda e alterações sensíveis.

## [1.0.4] - 2026-10-01

### Added

- auditoria administrativa por DM para os dois responsáveis configurados;
- notificações de alterações de saldo, resets, vínculos e temproles VIP;
- detecção de concessões e remoções manuais de VIP pelo Audit Log do Discord;
- persistência do resultado individual de cada entrega em `admin_audit_logs`;
- uma nova tentativa automática para falhas temporárias no envio das DMs.

### Changed

- alterações de saldo agora são notificadas independentemente de terem sido
  executadas pela equipe de eventos, por administradores ou pelo owner;
- destinatários podem ser definidos em `ADMIN_AUDIT_DM_USER_IDS`, mantendo
  PRATI e Renk como padrão;
- compras normais da loja continuam fora da auditoria administrativa por DM.

## [1.0.3] - 2026-10-01

Primeira versao de codigo formalmente identificada e publicada na branch
`main`.

### Added

- estoque global de cinco unidades para cada tipo de VIP da loja;
- comando `/eco loja_global`, separado da loja de lootboxes;
- indicadores visuais de disponibilidade e indisponibilidade;
- registros correlacionados de compras, falhas e estornos.

### Changed

- reposicoes de VIP, definidas pela Administracao, liberam os limites de
  compra para todos os usuarios da loja;
- a loja antiga nao oferece mais compra de VIPs.

[1.0.3]: https://github.com/viniprati/HatsuTech/compare/a8fa647...v1.0.3
[1.0.4]: https://github.com/viniprati/HatsuTech/compare/v1.0.3...v1.0.4
[1.1.0]: https://github.com/viniprati/HatsuTech/compare/v1.0.4...v1.1.0
[1.2.1]: https://github.com/viniprati/HatsuTech/compare/99210aa...b433ba7
[1.3.0]: https://github.com/viniprati/HatsuTech/compare/fa64347...2e0c8fd
[1.3.1]: https://github.com/viniprati/HatsuTech/compare/e777e25...62e81c4
[1.4.0]: https://github.com/viniprati/HatsuTech/compare/1b970ca...e850d18
[1.5.0]: https://github.com/viniprati/HatsuTech/compare/0caa80c...8d8832e
[1.6.0]: https://github.com/viniprati/HatsuTech/compare/23f1c1a...b6ccca7
[1.7.0]: https://github.com/viniprati/HatsuTech/compare/553e01e...v1.7.0
