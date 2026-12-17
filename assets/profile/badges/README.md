# Insígnias do perfil

Cada insígnia tem um contorno marfim próprio, traços escuros e áreas de cor
inspiradas em pins esmaltados. O desenho base representa a insígnia desbloqueada.
O renderer troca as cores por tons de cinza e acrescenta um cadeado para as
bloqueadas. Uma moldura dourada envolve cada destaque no cartão e na coleção.
O tamanho do símbolo dentro do aro varia conforme a silhueta para manter
uma margem visível, inclusive no computador e na xícara.
O texto da coleção distingue a ausência de dados do progresso zero.

| Insígnia | Símbolo | Referência |
| --- | --- | --- |
| Lenda do Café | Bolo de aniversário | Um ano no servidor |
| Cafeinado | Balão de conversa com raio | Pontos no ranking de chat |
| Voz do Café | Microfone | Horas de voz |
| Criador da Hatsu | Computador com código | Conta do criador |
| Maratonista | Fone com onda sonora | Mil horas no ranking de voz |
| Primeiro Gole | Xícara de café | Primeira participação |
| Presença Marcante | Calendário com o número 7 | Sete dias de atividade |
| Alma da Guilda | Brasão | XP pessoal na guilda |
| Campeão de Eventos | Troféu | Vitória em evento |
| Apoiador do Café | Coração | Apoio ativo ao servidor |
| Tríplice Coroa | Coroa de três chamas e esmeralda | Três vitórias em duas modalidades |
| Coroa do Café | Grão coroado entre louros | Três pódios mensais de chat |
| Casa Sempre Aberta | Fachada com porta aberta e vitrine acesa | Doze meses de presença |
| Guardião do Legado | Ampulheta dourada com areia rosa e verde. Asas e joia violeta no segundo nível | Duas e três edições distintas do Legado do Café |
| Tesouro da Guilda | Baú de grãos com brasão | XP pessoal e financiamento de expansões |
| Barista Mestre | Porcelana preta e vapor em forma de coroa | Coleção de participação completa |
| Idealizador da Hatsu | Lâmpada com filamento de grão de café | Bronze, Prata, Ouro e Diamante com 1, 3, 5 e 10 ideias implementadas |
| Beta Tester | Frasco com sinal de conferência | Bronze, Prata, Ouro e Diamante com 7, 30, 90 e 180 dias no beta |
| Legado do Café · 2025 | Xícara rosa e placa de 2025 | Uso da HatsuTech em 2025 |
| Legado do Café · 2026 | Xícara verde e placa de 2026 | Atividade no Café em 2026 |
| Legado do Café · 2027 | Xícara violeta e placa de 2027 | Atividade no Café em 2027 |
| Trololo | Rosto sorridente em círculo preto e branco | Insígnia Exclusiva por contribuição extensa à HatsuTech |

`trololo.png` é a arte original enviada em PNG transparente de 1024 px.
O gerador de SVGs preserva esse arquivo. Cada nova insígnia exclusiva usa
um PNG próprio e uma chave distinta no [catálogo do perfil](../../../docs/MEMBER_PROFILE.md#insígnia-exclusiva).

A lâmpada e o frasco têm quatro acabamentos cada. Os IDs de preferência são
`idealizador_da_hatsu` e `beta_tester`. Os sufixos indicam a variante visual.
As três edições Legado compartilham a mesma geometria. Os dígitos são traçados como
vetores, sem depender de fontes instaladas. A coleção só exibe edições obtidas.

Edite as geometrias de 64 unidades em `scripts/build_profile_assets.py`.
Execute `python scripts/build_profile_assets.py` para reconstruir os 28 SVGs e
seus PNGs transparentes de 256 px. Os dois formatos usam os mesmos caminhos.
O bot usa os PNGs empacotados, sem motor SVG na hospedagem.

As fontes Montserrat Regular e SemiBold em `../fonts/` mantêm a licença SIL
Open Font License original (`OFL.txt`). Os desenhos originais seguem a licença
do projeto.
