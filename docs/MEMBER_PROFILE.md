# Perfil do Café

`/perfil` mostra o cartão do próprio autor. Não aceita outro usuário como alvo.
A resposta é privada por padrão. `publico:True` compartilha o cartão no canal.
O cartão público contém nome, avatar, ingresso, VIP, guilda, pontos, saldos,
descrição, total de conquistas regulares e até três insígnias em destaque. A descrição
acessível do anexo repete os dados do cartão. A coleção e a edição dos destaques
continuam privadas mesmo quando o membro compartilha o cartão.

## Personalização

- Em `tema`, escolha Café, Sakura ou Meia-noite. Nos três temas, a guilda e o VIP
  aparecem abaixo do nome, ao lado do avatar. A bio ocupa a largura do cartão
  e a data de ingresso aparece no rodapé.
- Em `sobre`, escreva até 100 caracteres. Um espaço limpa a descrição salva.
- **Ver conquistas** abre a coleção em um clique, sempre em mensagens privadas. A primeira
  traz o total regular e as dez insígnias originais. A segunda reúne Tesouro
  da Guilda, Barista Mestre, as triunfantes, os reconhecimentos especiais e as edições Legado
  obtidas. Com três edições, a seção Legado passa inteira para uma terceira
  mensagem por causa do limite de dez anexos. Em cada grupo regular, as metas pendentes aparecem primeiro.
  Depois vêm as desbloqueadas, começando
  pelos destaques, e as que estão sem dados. Para os demais membros, Criador
  da Hatsu aparece em **Exclusiva**, fora das metas para desbloquear.
  A lista mostra os requisitos e o
  estado em texto, inclusive quando não é possível anexar as miniaturas.
  Metas numéricas pendentes mostram o progresso em negrito. As horas são
  arredondadas para baixo em décimos para não antecipar um desbloqueio.
  "Dados indisponíveis" indica que não há contagem confiável para a meta.
  A mesma moldura dourada identifica os destaques na lista e no cartão.
  O denominador segue o catálogo regular, hoje com 12 itens incluindo Criador
  da Hatsu e Barista Mestre. Um membro pode ter **11 de 12** no cartão e
  **10 de 10** no Barista Mestre. As triunfantes têm um contador próprio na coleção.
- **Destacar insígnias** abre um formulário com a seleção atual. Escolha até
  três insígnias desbloqueadas e envie para salvar. Desmarque todas e envie para
  remover os destaques. Fechar sem enviar mantém a seleção. A confirmação é
  privada e a mudança aparece no próximo `/perfil`. Cartões anteriores permanecem
  intactos. Sem preferência salva, o cartão usa até três conquistas regulares.
  Triunfantes, Legado e reconhecimentos especiais aparecem no cartão só por escolha
  do membro e dividem esses três espaços. Uma seleção vazia salva continua vazia.

Há um intervalo de vinte segundos por membro/servidor e no máximo dois cartões
em geração simultânea. Os botões expiram em até três minutos e só aceitam o
autor. O formulário expira em dois minutos e também valida o autor e o servidor.
Não há concessão de cargos, prêmios econômicos ou notificações por DM.

## Critérios das insígnias regulares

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
| Tesouro da Guilda | 10.000 XP pessoais e participação financeira em 2 expansões de vagas concluídas na mesma guilda. |
| Barista Mestre | As 10 conquistas regulares de participação, avaliadas na mesma consulta. Criador da Hatsu é exclusivo e fica de fora. |

Pontos de chat e horas de voz incluem os bônus existentes do ranking; não são
contagens literais de mensagens nem tempo de call sem bônus. A maior categoria
VIP possuída é mostrada no cartão.

Presença Marcante registra mensagens novas no lobby configurado e presença em
voz/stage fora do AFK. Bots são ignorados. A voz é observada na mudança de estado
e a cada cinco minutos, inclusive para quem atravessa a meia-noite conectado.
O processo mantém um cache dos dias já gravados. As gravações usam conjuntos
de datas em `America/Sao_Paulo` para que voz e chat no mesmo dia contem uma vez.

### Como conceder Campeão de Eventos

O bot já registra os vencedores ao encerrar os eventos do lobby e do segundo
canal. Use `/campeao_evento` no Animes Café para **resultados finais confirmados
que ficaram fora do placar automático**. Podem registrar vencedores as contas
de `ADMIN_AUDIT_DM_USER_IDS` ou quem tiver o cargo **Equipe de Eventos**
(`1275958325665599571`) no Animes Café. A permissão de administrador e o cargo
de acesso total, por si sós, não autorizam essa concessão. O comando aceita
membros humanos do servidor e responde em particular. O cargo de eventos
não concede acesso a `/ideia_implementada`.

Para um vencedor da modalidade Lobby, use o nome da edição com o ano ou a data.

```text
/campeao_evento membro:@Membro evento:Torneio de Natal 2026
```

Para a outra modalidade, selecione **Evento 2** no campo opcional `modalidade`.

```text
/campeao_evento membro:@Membro evento:Copa de Inverno 2026 modalidade:Evento 2
```

- Use o mesmo nome de edição se precisar repetir o registro. Maiúsculas,
  acentos e espaços extras são equivalentes. A primeira confirmação fixa
  a modalidade. Em caso de empate, repita a mesma edição e modalidade para
  cada vencedor. Cada pessoa recebe uma vitória naquela edição.
- Uma edição seguinte precisa de um nome distinto. Evite lançar um evento
  automático pelo nome, pois o placar automático identifica edições pelo ID
  da interação, sem um nome que o bot possa comparar com o registro manual.
- A vitória concede **Campeão de Eventos** e conta para **Tríplice Coroa** no
  próximo `/perfil`. O comando preserva a primeira data de concessão, os destaques
  e o placar em andamento. Se a edição for salva e a atualização da ficha falhar,
  o perfil recupera a vitória a partir do resultado final.
- O registro fica em `profile_finals` com a edição, modalidade, vencedores e
  confirmação de cada vencedor. O perfil não divulga o responsável pelo registro.

## Conquistas triunfantes

**Ver conquistas** mostra um total separado de **X de 4** no Animes Café.
Essas conquistas são permanentes e ficam fora da meta de Barista Mestre.
A mudança de categoria preserva os IDs, as datas de conquista e os destaques
salvos. Nenhuma migração é necessária.

| Insígnia | Evidência necessária |
| --- | --- |
| Tríplice Coroa | 3 edições vencidas, com vitórias em ao menos 2 modalidades. Empates na maior pontuação positiva contam. |
| Coroa do Café | Top 3 no fechamento de 3 meses distintos do chat. Os meses podem ser alternados. |
| Casa Sempre Aberta | Ao menos 2 dias de lobby ou voz em cada um de 12 meses consecutivos. |
| Guardião do Legado | Nível 1 com 2 edições distintas do Legado do Café. Nível 2 com 3. |

**Guardião do Legado** (`guardiao_do_legado`) evolui pelo número de edições
confirmadas no Animes Café. Quaisquer dois anos liberam a ampulheta dourada,
inclusive 2026 e 2027. No terceiro ano, ela ganha asas e uma joia violeta.
Os anos podem ser alternados. Várias provas de um ano contam uma vez.
Ao abrir `/perfil`, a pessoa já recebe o nível correspondente às edições
salvas e às recém-obtidas. O nível é calculado a partir dessas edições, sem
alterar a data da primeira concessão. O ID de destaque permanece igual.
As xícaras continuam disponíveis individualmente, e a ampulheta ocupa só uma vaga.

## Fontes e cobertura dos desafios

**Tríplice Coroa** usa as modalidades de evento do lobby (`config`) e do
segundo canal (`config2`). A consulta aproveita o último resultado final
ainda presente por modalidade. Cada arquivo sem ID recebe a chave `legacy`
dentro da modalidade. A partir desta versão o ID da interação que iniciou o
evento identifica a edição. Uma edição em andamento durante a atualização
recebe um ID no encerramento atômico. O fechamento manual e a expiração
guardam os vencedores em `profile_finals` e preservam o resultado anterior
antes de substituí-lo. A chave automática inclui servidor, modalidade e edição.
Para `/campeao_evento`, a chave reúne o servidor e o nome normalizado da edição.
Placar em andamento, vitórias já sobrescritas e a data de Campeão de Eventos
sozinhos não comprovam edições adicionais.

**Coroa do Café** usa a mesma consulta do `/rank` mensal. Entre os 50 primeiros
registros, entram membros humanos presentes com pontuação positiva, em ordem
decrescente de pontos. O ranking anterior não fixava a ordem dos empates.
O desempate agora é pelo `_id` textual crescente em ambos os caminhos.
A cada virada de mês em Brasília, o bot verifica o fechamento a cada minuto
e antes da primeira pontuação do novo mês. O resultado fica em `profile_finals`
com tipo `chat_month` e chave `AAAA-MM`. O reset só pode prosseguir depois
da confirmação. Se a gravação falhar, a mensagem que encontrou a falha não
pontua. O bot tenta fechar novamente na próxima mensagem ou no próximo minuto.
Depois de uma interrupção só é recuperável o mês mais recente intacto de
`contador.stats_monthly`, se encerrado. Ao encontrar pontos do mês aberto,
o bot descarta os saldos residuais de meses anteriores como prova de pódio.

**Casa Sempre Aberta** reutiliza as sete datas de `active_days` e a data
`activity_2026`. A primeira consulta com evidência adicional salva em
`presence_import` o último dia positivo de chat e os dias dos recibos ainda
retidos de chat do lobby ou voz elegível do servidor principal (até sete dias).
O ranking global de voz pode incluir AFK ou outros servidores. Não serve para
provar presença. A partir da atualização, `presence_days` incorpora as datas
antigas e registra até dois dias distintos de cada novo mês. Um mês encerrado
com zero ou um dia quebra a sequência. O mês aberto mantém a sequência até
o fechamento e passa a contar no segundo dia. Uma sequência de 12 concluída
entre consultas continua valendo mesmo depois de uma interrupção.

**Tesouro da Guilda** soma `members.xp` do vínculo atual ao XP de vínculos
encerrados da mesma guilda em `guild_contributions`. Saída, expulsão, remoção
por ausência e exclusão da guilda arquivam o saldo na mesma transação que
remove o vínculo. XP já apagado antes da atualização não é recuperável.
O cálculo usa os recibos `slot_donation` e `slot_purchase` de `guild_history`.
A reserva é coletiva. Para atribuir o gasto, as doações mais antigas são
consumidas primeiro, por data e ID nos registros antigos e por sequência
transacional nos novos. Só conta a parcela usada em uma compra concluída.
Sobras podem financiar outra expansão. O complemento pessoal do líder conta.
Cada recibo de compra vale no máximo uma participação por membro. A tela
mostra os dois indicadores da mesma guilda, priorizando o maior progresso
no requisito menos avançado.

**Barista Mestre** considera o conjunto explícito `BARISTA_IDS` em
`cogs/engagement/profile_progress.py`. Entram `lenda_do_cafe`, `cafeinado`,
`voz_do_cafe`, `maratonista`, `primeiro_gole`, `presenca_marcante`,
`alma_da_guilda`, `campeao_de_eventos`, `apoiador_do_cafe` e `tesouro_da_guilda`.
O Apoiador precisa estar ativo no momento da concessão. Depois de concedido, Barista Mestre
permanece. Quem já reúne as dez recebe Barista na próxima consulta ao perfil.

## Reconhecimentos especiais

**Idealizador da Hatsu** e **Beta Tester** aparecem em **Ver conquistas**.
Ambas podem ser destacadas junto às demais insígnias, com um limite
conjunto de três. Elas ficam fora do total de 12 e das 10 metas do Barista
Mestre. Um cartão público só identifica um reconhecimento se o autor o destacar.

### Como registrar uma ideia implementada

Use **`/ideia_implementada`** no Animes Café depois que a equipe aprovar
a ideia e a mudança entrar no bot. O comando verifica o ID do responsável
em `ADMIN_AUDIT_DM_USER_IDS` de `config.py`. A lista padrão contém
`983870132063453235` e `459064218088374293`. Alterar essa variável de
ambiente também altera quem pode registrar ideias. Cargo de staff, propriedade
do bot e permissão de administrador não concedem acesso por si mesmos.

Preencha apenas `membro` e `ideia` (até 120 caracteres). O campo
`referencia` é opcional.

```text
/ideia_implementada membro:@Membro ideia:Filtro de temas
```

Sem referência, o bot compara o membro e o título com as ideias já confirmadas
para essa pessoa. A comparação ignora maiúsculas, acentos e espaços extras.
Se você incluir ou omitir a referência ao reenviar a mesma ideia, o bot
mantém o registro original. Use títulos distintos para propostas diferentes
do mesmo membro.

Se quiser informar uma issue ou PR de `viniprati/HatsuTech`, use o número, como `#83`,
ou a URL do item. `PR #83`, `issue #83` e a URL do PR 83 representam a mesma
referência. IDs internos usam `id:` seguido de até 64 letras sem acentos,
dígitos, pontos, hífens ou sublinhados, começando por letra ou dígito.
O prefixo é opcional para códigos iniciados por letra que contêm um número,
como `CAFE-42`. Maiúsculas e minúsculas são equivalentes. Se uma ideia tiver issue e PR
com **números diferentes**, a equipe deve usar sempre a mesma referência.
O comando registra a confirmação humana e não consulta o GitHub.

Cada nova ideia soma **1 ponto**. A resposta privada mostra a ideia, o autor,
o total, o nível e a referência, quando houver. Em caso de duplicata, o bot
mostra o registro original e mantém a pontuação. Se ocorrer um erro, repita
o comando com os mesmos dados. Recusas também são privadas.

Em `profile_ideas`, a chave por servidor usa a referência explícita ou, na
ausência dela, o autor e o hash do título normalizado. O MongoDB grava os dados
somente na primeira inserção. A consulta usa o índice por servidor, autor e
estado e conta apenas `approved_implemented`.
O perfil nunca mostra títulos, referências nem dados de quem registrou.

### Níveis e progresso

| Nível | Idealizador da Hatsu · pontos | Beta Tester · dias completos |
| --- | ---: | ---: |
| Bronze | 1 a 2 | 7 a 29 |
| Prata | 3 a 4 | 30 a 89 |
| Ouro | 5 a 9 | 90 a 179 |
| Diamante | 10 ou mais | 180 ou mais |

Em **Ver conquistas**, o membro vê o nível e quantas ideias ou dias faltam
para o próximo. Os IDs salvos são sempre `idealizador_da_hatsu` e `beta_tester`.
A arte acompanha o nível sem mudar a seleção. Somente a primeira concessão
de Idealizador fica em `earned`. Beta Tester depende da permanência atual.

### Como o bot verifica Beta Tester

A fonte é o servidor `1442105700246491189`. Mantenha esse valor em
`TEST_GUILD_ID` e entre os `ALLOWED_GUILD_IDS`. A mesma instância precisa
participar dos dois servidores. O intent de membros já está ligado no código
e precisa estar disponível no portal do Discord. Ao ficar pronto, o bot tenta
consultar a própria conta nesse servidor. O log `profile_beta_access status=available`
confirma a consulta. Em caso de `status=unconfirmed`, confira a configuração,
a presença do bot e a disponibilidade do Discord.

- No Café, `/perfil` consulta individualmente o autor no servidor de testes.
  Dentro do próprio servidor de testes, o bot pode usar a data de entrada
  fornecida na interação. A verificação se repete ao salvar Beta Tester.
- Cada dia corresponde a 24 horas completas desde o último `joined_at` no
  servidor de testes. A primeira consulta já considera todo o período atual,
  inclusive antes da implantação, e aplica o maior nível atingido.
- Somente uma remoção confirmada ou a resposta **Unknown Member** (10007)
  confirma ausência. O bot revoga a insígnia e remove apenas esse destaque
  nos dois servidores. Uma nova data de entrada também identifica retornos
  ocorridos com o bot offline. A contagem recomeça pela nova entrada e o
  membro pode selecionar Beta Tester novamente a partir do sétimo dia.
  Cartões já enviados continuam como estavam.
- Se a consulta falhar, a coleção informa **Verificação indisponível**.
  Mesmo num perfil público, o aviso é enviado em particular ao autor.
  Dias e nível permanecem na última confirmação, inclusive após reiniciar
  o bot. Uma presença antiga sem data de entrada exige uma consulta válida
  para comprovar a duração. A falha por si só não apaga a preferência.
- `profile_beta` guarda a chave do servidor e da conta consultada, presença,
  data de entrada em UTC e dias confirmados. Eventos de entrada e saída só
  atualizam registros existentes. O perfil não solicita nem divulga uma
  lista de membros.

## Legado do Café

As edições são independentes e exclusivas do servidor principal. Uma conta pode
obter as três. O total **X de 12** considera só as conquistas regulares, inclusive
no texto alternativo. As edições usam os IDs `legado_do_cafe_2025`,
`legado_do_cafe_2026` e `legado_do_cafe_2027`.

### Como conceder 2026 em lote

Depois de instalar a versão 1.7.0, sincronize os comandos do Discord com
`!sync` no Animes Café. Só as contas listadas em `ADMIN_AUDIT_DM_USER_IDS`
podem executar a sincronização de Legado no servidor principal. O cargo de
eventos e a permissão de administrador, por si sós, não concedem acesso.

| Comando | Resultado privado |
| --- | --- |
| `/sync_2026 simular:True` | Conta as evidências e mostra quantas contas já têm a edição e quantas a receberiam. Não altera perfis. |
| `/sync_2026` | Grava as concessões que faltam e mostra quantas foram confirmadas. |

A simulação é opcional. Cada execução recalcula os totais com as mesmas
fontes de 2026 usadas pelo `/perfil`, incluindo a lista privada da instalação.
As fontes podem mudar entre execuções. O comando deduplica por conta,
ignora bots conhecidos pelo servidor e inclui quem não tem perfil ou já
saiu do Café. Não consulta a permanência individual no Discord, não envia DMs
e não mostra nomes ou IDs.

O comando cria os perfis necessários e grava apenas a insígnia de 2026.
Mantém a primeira data confirmada, os destaques, a bio, o tema e as demais
conquistas. O `/perfil` continua concedendo edições individuais e avaliando o
Guardião do Legado na próxima consulta. Uma conta já premiada que perdeu
sua evidência histórica mantém a insígnia, mas fica fora dos totais desta busca.

O bot lê as fontes antes de gravar e usa transações MongoDB em lotes de até
250 contas. Uma interrupção pode deixar lotes anteriores confirmados. Repita
o comando para concluir sem duplicar concessões. Perfis com identidade
incompatível ou dados inválidos de concessão são preservados e contabilizados
como inconsistentes. A mesma instância não inicia duas sincronizações simultâneas.

### Onde colar os IDs

Na raiz que contém `main.py`, crie a pasta `private` e os arquivos abaixo se
estiverem ausentes. Os arquivos começam vazios e são ignorados pelo Git. Use o arquivo
da instalação em que o bot roda. Salve em UTF-8, com **um ID numérico de usuário
do Discord por linha**, sem aspas, vírgulas, menções ou nomes.

| Arquivo privado | Quem incluir |
| --- | --- |
| `private/legado-2025.txt` | Todas as contas que usaram a HatsuTech em 2025. Esta é a única fonte para novas concessões dessa edição. |
| `private/legado-2026.txt` | Contas com atividade confirmada em 2026 que o histórico disponível não alcança. |
| `private/legado-2027.txt` | Complemento opcional para atividade confirmada em 2027. Mesmo na lista, a conta só pode receber a edição a partir de 01/01/2027. |

O bot relê os arquivos no próximo `/perfil` de cada membro. Não precisa reiniciar
nem sincronizar comandos. Arquivo ausente equivale a lista vazia. Linhas inválidas
não correspondem a IDs e duplicatas não acumulam insígnias. Remover uma linha
não revoga uma edição já salva. Não publique essas listas nem as envie ao Discord.
Como o Git as ignora, mantenha uma cópia privada se substituir os arquivos da instalação.

### Evidências de 2026 e 2027 e lacunas de cobertura

O bot avalia cada ano separadamente em `America/Sao_Paulo`. A meia-noite de
01/01/2027 (03h UTC) encerra 2026 e inicia 2027, que termina imediatamente
antes da meia-noite local de 01/01/2028. Datas futuras ficam de fora.
A virada do ano e a consulta ao `/perfil` por si só não comprovam atividade.

| Fonte | Períodos que ainda podem ser comprovados |
| --- | --- |
| `member_profiles` | Até sete dias locais de lobby e voz em `active_days`. Os campos `activity_2026` e `activity_2027` preservam uma data por ano mesmo com as sete vagas preenchidas. |
| `contador` | Último dia, semana e mês de chat com valor positivo ainda retidos por conta, no canal exclusivo do Café. |
| `voice_data` | Mesmas janelas, se o registro identifica o servidor principal. A voz global sem servidor pode misturar chamadas do servidor de testes. |
| `guild_reward_receipts` | Recibos de mensagem do lobby e de voz com servidor real confirmado, por cerca de sete dias, conforme o índice de expiração. |
| `vip_roles` | Última atividade pessoal ou de destaque registrada no Café depois da inicialização do monitor. Uma data criada só para começar a observação não vale. |

Os rankings substituem os períodos anteriores na próxima atualização. As semanas
seguem `%Y-%W`, com início na segunda e semana 00 antes da primeira segunda.
Data de ingresso, saldo, total acumulado, alterações administrativas e data de
desbloqueio de outra insígnia não comprovam participação no ano.

Para verificar os períodos efetivamente presentes na base, execute
`python scripts/audit_profile_legacy.py --year 2027` com `MONGO_URI` de leitura.
Sem `--year`, o relatório continua consultando 2026. O relatório
mostra apenas dias, semanas e meses com evidência, separados por fonte. A
consulta administrativa usa um cliente isolado de leitura para evitar a
inicialização de índices do bot. Não lê as listas, não imprime IDs e não concede
insígnias. Uma semana ou mês com registros não garante cobertura de todos os
dias ou membros. Sem a base não é possível afirmar quais meses estão completos.
Consulte registros externos para complementar os períodos perdidos.

## Persistência e limites do histórico

Os dados ficam em `member_profiles`, com `_id` `guild_id:user_id`, IDs string,
preferências, as datas de presença descritas acima e um mapa de primeiras
concessões para as regulares, as triunfantes, as edições Legado e Idealizador da Hatsu.
O índice composto por `guild_id`/`user_id` é criado pela inicialização existente.
Conteúdo de mensagens e avatares não são armazenados por esta feature.

As conquistas verificadas são gravadas com `$min`, preservando a primeira data
observada sob concorrência. Permanecem após resets dos contadores. Apoiador é
avaliado pelo estado atual e não permanece visível depois da perda da condição.
Outras conquistas são avaliadas quando o membro consulta o perfil; se um contador
antigo já foi apagado antes da primeira consulta, não é possível reconstruí-lo.

O encerramento por expiração continua dependendo da próxima mensagem válida
no canal do evento. O bot captura o placar final atomicamente no banco e
concede Campeão de Eventos aos vencedores. Se a gravação do arquivo permanente
falhar, o resultado final permanece disponível na consulta ao perfil e o bot
tenta arquivá-lo de novo antes de encerrar a edição seguinte.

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

Os 28 pares de SVGs e PNGs transparentes estão em `assets/profile/badges/`.
`python scripts/build_profile_assets.py` reconstrói ambos a partir das mesmas
geometrias com Pillow. Montserrat e sua licença OFL estão em `assets/profile/fonts/`.
As cenas em `assets/profile/themes/` e o avatar padrão `assets/profile/guest.jpg`
foram ilustrados com ImageGen. Não há chamada a uma IA ou serviço de imagem
na execução do bot. O cache armazena somente arte do projeto e fontes.

O painel usa `LayoutView`, `Section` e `Thumbnail` do discord.py 2.7.1. Cada
mensagem usa até 39 componentes e dez anexos. O formulário de edição inclui
um seletor opcional para rever a escolha antes de enviar.

`python scripts/preview_profile.py --theme sakura` gera uma prévia fictícia em
`scripts/output/profile_preview.png`. Escolha `--theme cafe|sakura|midnight`,
`--case empty|partial|progress|full|offline` e `--featured 0|1|2|3`. Adicione `--legacy`
ao caso padrão para destacar as edições de 2025 e 2026 e o Guardião sem ler listas privadas.
Para simular as três edições e comparar os níveis nos três temas, execute

```bash
python scripts/preview_profile.py --legacy-2027 --case progress --legacy-art scripts/output/legado.png --triumphs scripts/output/triunfantes-2027.png
```

Use `--triumphs scripts/output/triunfantes.png` para exibir só a seção das triunfantes.
Para gerar também
uma simulação da coleção em largura de celular, execute

```bash
python scripts/preview_profile.py --theme midnight --case progress --featured 2 --output scripts/output/midnight.png --collection scripts/output/conquistas.png --challenges scripts/output/insignias.png
```

Para simular quatro ideias, 81 dias no beta e as edições de 2025 e 2026,
gerar a seção de progresso e comparar os quatro níveis nos três temas, execute

```bash
python scripts/preview_profile.py --case progress --ideas 4 --beta-days 81 --legacy --special scripts/output/especiais/niveis.png --output scripts/output/especiais/cartao-novo.png --collection scripts/output/especiais/colecao-nova.png --recognitions scripts/output/especiais/progresso.png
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
