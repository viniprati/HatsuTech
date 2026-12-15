# Perfil do Café

`/perfil` mostra o cartão do próprio autor. Não aceita outro usuário como alvo.
A resposta é privada por padrão. `publico:True` compartilha o cartão no canal.
O cartão público contém nome, avatar, ingresso, VIP, guilda, pontos, saldos,
descrição, total de conquistas e até três insígnias em destaque. A descrição
acessível do anexo repete os dados do cartão. A coleção e a edição dos destaques
continuam privadas mesmo quando o membro compartilha o cartão.

## Personalização

- Em `tema`, escolha Café, Sakura ou Meia-noite. Nos três temas, a guilda e o VIP
  aparecem abaixo do nome, ao lado do avatar. A bio ocupa a largura do cartão
  e a data de ingresso aparece no rodapé.
- Em `sobre`, escreva até 100 caracteres. Um espaço limpa a descrição salva.
- **Ver conquistas** abre as dez insígnias regulares em uma mensagem com rolagem.
  As metas pendentes aparecem primeiro. Depois vêm as desbloqueadas, começando
  pelos destaques, e as que estão sem dados. A lista mostra os requisitos e o
  estado em texto, inclusive quando não é possível anexar as miniaturas.
  Metas numéricas pendentes mostram o progresso em negrito. As horas são
  arredondadas para baixo em décimos para não antecipar um desbloqueio.
  "Dados indisponíveis" indica que não há contagem confiável para a meta.
  A mesma moldura dourada identifica os destaques na lista e no cartão.
  Quem tem edições especiais recebe a seção **Legado** logo abaixo, em uma
  segunda mensagem privada enviada pelo mesmo botão. Só aparecem as edições obtidas.
- **Destacar insígnias** abre um formulário com a seleção atual. Escolha até
  três insígnias desbloqueadas e envie para salvar. Desmarque todas e envie para
  remover os destaques. Fechar sem enviar mantém a seleção. A confirmação é
  privada e a mudança aparece no próximo `/perfil`. Cartões anteriores permanecem
  intactos. Sem preferência salva, o cartão usa até três conquistas regulares.
  As edições de legado aparecem no cartão só por escolha do membro e dividem
  esses três espaços. Uma seleção vazia salva continua vazia.

Há um intervalo de vinte segundos por membro/servidor e no máximo dois cartões
em geração simultânea. Os botões expiram em até três minutos e só aceitam o
autor. O formulário expira em dois minutos e também valida o autor e o servidor.
Não há concessão de cargos, prêmios econômicos ou notificações por DM.

## Critérios das dez insígnias

| Insígnia | Evidência necessária |
| --- | --- |
| Lenda do Café | 365 dias desde o ingresso atual no servidor. |
| Cafeinado | 10.000 pontos do ranking de chat. |
| Voz do Café | 100 horas do ranking de voz. |
| Criador da Hatsu | Conta do desenvolvedor configurada em `BOT_OWNER_ID`. |
| Maratonista | 1.000 horas do ranking de voz. |
| Primeiro Gole | Pelo menos um ponto de chat ou tempo registrado no ranking de voz. |
| Presença Marcante | Participar em sete dias distintos, acumulados desde a implantação. Não precisa ser uma sequência. |
| Alma da Guilda | Contribuição pessoal de 1.000 XP na guilda atual. O XP total da guilda não concede a insígnia sozinho. |
| Campeão de Eventos | Maior pontuação positiva em um evento encerrado; empates concedem a ambos. |
| Apoiador do Café | Tag visível do servidor, boost atual ou cargo Apoiador. É uma condição atual. |

Pontos de chat e horas de voz incluem os bônus existentes do ranking; não são
contagens literais de mensagens nem tempo de call sem bônus. A maior categoria
VIP possuída é mostrada no cartão.

Presença Marcante registra mensagens novas no lobby configurado e presença em
voz/stage fora do AFK. Bots são ignorados. A voz é observada na mudança de estado
e a cada cinco minutos, inclusive para quem atravessa a meia-noite conectado.
Cada membro gera no máximo uma gravação confirmada por dia BRT no processo; o
registro mantém apenas sete datas distintas. Não se tenta deduzir dias antigos
a partir de contadores agregados.

## Legado do Café

As edições são independentes e exclusivas do servidor principal. Uma conta pode
obter ambas. O total **X de 10** considera só as conquistas regulares, inclusive
no texto alternativo. As edições usam os IDs `legado_do_cafe_2025` e
`legado_do_cafe_2026`.

### Onde colar os IDs

Na raiz que contém `main.py`, crie a pasta `private` e os arquivos abaixo se
estiverem ausentes. Ambos começam vazios e são ignorados pelo Git. Use o arquivo
da instalação em que o bot roda. Salve em UTF-8, com **um ID numérico de usuário
do Discord por linha**, sem aspas, vírgulas, menções ou nomes.

| Arquivo privado | Quem incluir |
| --- | --- |
| `private/legado-2025.txt` | Todas as contas que usaram a HatsuTech em 2025. Esta é a única fonte para novas concessões dessa edição. |
| `private/legado-2026.txt` | Contas com atividade confirmada em 2026 que o histórico disponível não alcança. |

O bot relê os arquivos no próximo `/perfil` de cada membro. Não precisa reiniciar
nem sincronizar comandos. Arquivo ausente equivale a lista vazia. Linhas inválidas
não correspondem a IDs e duplicatas não acumulam insígnias. Remover uma linha
não revoga uma edição já salva. Não publique essas listas nem as envie ao Discord.
Como o Git as ignora, mantenha uma cópia privada se substituir os arquivos da instalação.

### Evidências de 2026 e lacunas

O calendário é o de `America/Sao_Paulo`. O intervalo inclui 01/01/2026 às
00h locais e termina antes de 01/01/2027 às 00h locais. Em UTC, os dois
limites são às 03h. Datas futuras ficam de fora. O simples uso de `/perfil`
não é uma fonte de presença.

| Fonte | Períodos que ainda podem ser comprovados |
| --- | --- |
| `member_profiles` | Até sete dias locais de lobby e voz em `active_days`, desde a implantação da presença. A partir desta versão, `activity_2026` guarda uma data de atividade de 2026 mesmo com sete vagas preenchidas. |
| `contador` | Último dia, semana e mês de chat com valor positivo ainda retidos por conta, no canal exclusivo do Café. |
| `voice_data` | Mesmas janelas, se o registro identifica o servidor principal. A voz global sem servidor pode misturar chamadas do servidor de testes. |
| `guild_reward_receipts` | Recibos de mensagem do lobby e de voz com servidor real confirmado, por cerca de sete dias, conforme o índice de expiração. |
| `vip_roles` | Última atividade pessoal ou de destaque registrada no Café depois da inicialização do monitor. Uma data criada só para começar a observação não vale. |

Os rankings substituem os períodos anteriores na próxima atualização. As semanas
seguem `%Y-%W`, com início na segunda e semana 00 antes da primeira segunda.
Data de ingresso, saldo, total acumulado, alterações administrativas e data de
desbloqueio de outra insígnia não comprovam participação no ano.

Para verificar os períodos efetivamente presentes na base, execute
`python scripts/audit_profile_legacy.py` com `MONGO_URI` de leitura. O relatório
mostra apenas dias, semanas e meses com evidência, separados por fonte. A
consulta administrativa usa um cliente isolado de leitura para evitar a
inicialização de índices do bot. Não lê as listas, não imprime IDs e não concede
insígnias. Uma semana ou mês com registros não garante cobertura de todos os
dias ou membros. Sem a base não é possível afirmar quais meses estão completos.
Consulte registros externos para complementar os períodos perdidos.

## Persistência e limites do histórico

Os dados ficam em `member_profiles`, com `_id` `guild_id:user_id`, IDs string,
preferências, até sete dias de presença, uma data de atividade em 2026 e um
mapa limitado a dez datas de conquistas regulares e duas de legado.
O índice composto por `guild_id`/`user_id` é criado pela inicialização existente.
Conteúdo de mensagens e avatares não são armazenados por esta feature.

As conquistas verificadas são gravadas com `$min`, preservando a primeira data
observada sob concorrência. Permanecem após resets dos contadores. Apoiador é
avaliado pelo estado atual e não permanece visível depois da perda da condição.
Outras conquistas são avaliadas quando o membro consulta o perfil; se um contador
antigo já foi apagado antes da primeira consulta, não é possível reconstruí-lo.

Vitórias novas são registradas ao encerrar eventos manualmente ou por expiração
no fluxo existente. O encerramento por expiração continua dependendo da próxima
mensagem válida no canal do evento. O arquivo de pontos é capturado atomicamente
do banco, sem usar os pontos desatualizados do cache de roteamento. Também são
reconhecidos os vencedores da última edição disponível de cada um dos dois
eventos ao consultar o perfil. Eventos mais antigos, já sobrescritos antes desta
atualização, não têm histórico reconstruível. Uma vitória pode criar o registro
de um participante que saiu depois do evento: a conquista é histórica, não uma
concessão de cargo. Falhas ao salvar são registradas; o último ranking disponível
permite uma nova confirmação na consulta do vencedor.

O servidor de testes compartilha as fontes canônicas de economia/rankings/guildas
da main, conforme `get_data_guild_id`. Ingresso, preferências, presença, avatar e
conquistas persistidas continuam separados pelo servidor real da interação.
Registros com IDs explícitos de outro usuário/servidor são descartados.

Se qualquer leitura falhar, os números do banco aparecem como indisponíveis e
novas conquistas baseadas nesses dados não são concedidas. Uma leitura confirmada
sem registro de contador/saldo representa um usuário ainda sem pontuação/saldo
inicializado e aparece como zero, sem criar documentos de economia. Durante uma
falha de leitura, o total inclui apenas conquistas confirmadas e o formulário
fica indisponível para evitar sobrescrever preferências desconhecidas. Falhas
de gravação nunca são apresentadas como personalização salva.

## Arte e operação

Os doze pares de SVGs e PNGs transparentes estão em `assets/profile/badges/`.
`python scripts/build_profile_assets.py` reconstrói ambos a partir das mesmas
geometrias com Pillow. Montserrat e sua licença OFL estão em `assets/profile/fonts/`.
As cenas em `assets/profile/themes/` e o avatar padrão `assets/profile/guest.jpg`
foram ilustrados com ImageGen. Não há chamada a uma IA ou serviço de imagem
na execução do bot. O cache armazena somente arte do projeto e fontes.

O painel usa `LayoutView`, `Section` e `Thumbnail` do discord.py 2.7.1. Com dez
itens regulares, usa até 37 componentes e dez anexos. A seção Legado usa até
sete componentes e dois anexos próprios. A edição usa um seletor opcional
dentro de um formulário para permitir rever a escolha antes de enviar.

`python scripts/preview_profile.py --theme sakura` gera uma prévia fictícia em
`scripts/output/profile_preview.png`. Escolha `--theme cafe|sakura|midnight`,
`--case empty|partial|full|offline` e `--featured 0|1|2|3`. Adicione `--legacy`
ao caso padrão para simular as duas edições sem ler listas privadas. Para gerar também
uma simulação da coleção em largura de celular, execute

```bash
python scripts/preview_profile.py --theme midnight --case partial --featured 2 --output scripts/output/midnight.png --collection scripts/output/conquistas.png
```

A simulação usa o texto e os anexos do painel real. A tipografia e as quebras de
linha dependem do cliente do Discord. A pasta de saída é ignorada pelo Git.
O renderer recebe somente bytes de avatar obtidos do Asset do Discord, limita
tamanho e dimensões e usa uma imagem padrão quando o avatar não puder ser lido.
Não aceita URL de imagem, upload de fundo ou caminho arbitrário pelo comando.

Implante o código e toda a pasta `assets/profile/`, mantenha acesso ao MongoDB e
os intents já usados pelo bot e execute `!sync` com uma conta autorizada em cada
servidor. Instale as dependências de `requirements.txt`, incluindo `tzdata`
para os ambientes sem a base de fusos do sistema. A edição das listas privadas
não altera a definição de comandos.

Logs principais: `profile_rendered` (latência e disponibilidade),
`profile_failed`/`profile_delivery_failed` (tipo de erro sem texto privado),
`profile_achievements_observed` (quantidade e confirmação de gravação) e
`profile_event_awards_saved`/`profile_event_awards_incomplete` (vitórias).
As requisições de cartão usam `request_id` para correlação. Datas de desbloqueio
significam primeira observação confirmada, não a data histórica reconstruída.
