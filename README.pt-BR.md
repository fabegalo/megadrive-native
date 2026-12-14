<div align="center">

<img src="docs/assets/megadrive-native-banner.png" alt="megadrive-native — código de 16 bits, futuro nativo" width="100%" />

# megadrive-native

**Código original de 16 bits. Execução nativa no PC. Um único runtime de console.**

[![Experimental](https://img.shields.io/badge/status-experimental-orange)](#estado-atual)
[![Windows x64](https://img.shields.io/badge/evid%C3%AAncia-Windows%20x64-2b74b8)](#execu%C3%A7%C3%A3o-verificada)
[![BSD-3-Clause](https://img.shields.io/badge/licen%C3%A7a-BSD--3--Clause-blue)](LICENSE)

[English](README.md) · [Português (Brasil)](README.pt-BR.md) · [Arquitetura](docs/architecture.md) · [Créditos e licenças](THIRD_PARTY_NOTICES.md)

</div>

> [!IMPORTANT]
> **Projeto experimental de pesquisa.** Golden Axe, a BIOS original Sega CD USA 1.10, a primeira fase do Sonic CD USA e a primeira luta do Mortal Kombat II 32X já rodaram pelo pipeline AOT nativo no Windows x64. Isso **não certifica compatibilidade geral, precisão integral nem campanhas completas**. Outros títulos e modelos dependem de validação. Nenhuma ROM, BIOS ou firmware é distribuído.

## O que é?

O **megadrive-native** executa código original de cartuchos **Sega Mega Drive / Genesis** em PCs, utilizando **recompilação estática antecipada (AOT)** dos processadores Motorola 68000, Z80 e, no 32X, dos dois SH-2 para código nativo.

Um runtime compartilhado mantém memória, barramentos, temporização, DMA, interrupções, VDP, áudio FM/PSG e controles. Não é um port individual para cada jogo. O Mega Drive tradicional **não tem dashboard**: inicia o cartucho. O Mega-CD executa sua **BIOS e interface originais**, sem telas inventadas.

O projeto segue as sete fronteiras lógicas de [x360-native](https://github.com/fabegalo/x360-native), [ps2-native](https://github.com/fabegalo/ps2-native), [ps3-native](https://github.com/fabegalo/ps3-native) e [xone-native](https://github.com/fabegalo/xone-native), com hardware e implementação específicos do Mega Drive.

## Download e instalação

Os pacotes são publicados no [GitHub Releases](https://github.com/fabegalo/megadrive-native/releases).
`v0.1.0-alpha.2` é uma **pré-versão alpha**: espere recursos ausentes e falhas.
Não é preciso clonar o repositório, abrir uma IDE nem saber programar para instalar e usar.

| Pacote | Situação na v0.1.0-alpha.2 |
| --- | --- |
| `megadrive-native-<versão>-windows-x64.zip` | Compilado e testado pelo CI. Launcher, preparação e sessões validados com software original a partir do pacote extraído no PC Windows x64 do mantenedor ([validado com este pacote](#validado-com-este-pacote)) |
| `megadrive-native-<versão>-windows-arm64.zip` | Compilado e testado pelo CI (cartucho sintético próprio, sem janela). Nunca executado em hardware ARM64: não validado |
| `…-linux-x64.tar.gz`, `…-linux-arm64.tar.gz`, `…-macos-x64.zip`, `…-macos-arm64.zip` | Compilados e testados pelo CI como candidatos, **não publicados**: o adaptador SDL 3 de janela/áudio/entrada que levam ainda não rodou uma sessão interativa, então não estão qualificados |

Uma versão só é publicada quando a compilação nativa, os testes, a verificação do conteúdo do
pacote e o teste de instalação limpa (preparar e executar duas vezes um cartucho SRAM sintético
próprio) passam no CI em todos os alvos. A página da versão lista só os dois arquivos do Windows;
o GitHub mostra o SHA-256 de cada um.

1. Baixe o zip do Windows e confira-o no PowerShell:
   `(Get-FileHash .\megadrive-native-0.1.0-alpha.2-windows-x64.zip -Algorithm SHA256).Hash`
   deve ser igual ao valor `sha256:` mostrado ao lado do arquivo na página da versão.
2. Extraia-o para um caminho curto seu, por exemplo `C:\Games\megadrive-native`. A pasta do
   pacote é apenas lida; uma versão mais nova pode substituí-la a qualquer momento.
3. Execute `megadrive-native.exe`. Os binários não são assinados: o Windows SmartScreen pode
   pedir confirmação (*Mais informações → Executar assim mesmo*).

### Requisitos

- Windows 10 ou 11, x64 (ARM64 não validado). Um dispositivo de saída de áudio para sessões interativas.
- Para **preparar** jogos (uma vez por jogo, perfil de BIOS e versão): o gratuito
  [Microsoft C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/)
  2022 ou mais novo com *Desenvolvimento para desktop com C++* e o componente *Ferramentas
  do C++ Clang para Windows*. Os cabeçalhos e bibliotecas da Microsoft não podem ser
  redistribuídos, por isso não estão no pacote. Um LLVM em `C:\Program Files\LLVM` também é
  detectado, ainda com o Build Tools. Python 3.15, CMake 3.31 e Ninja vêm com o pacote.
  **Configurações → Ferramentas de preparação** mostra o que foi encontrado e o que falta; o
  launcher carrega sozinho o ambiente do Build Tools.
- Disco: download de 47 MB, cerca de 120 MB extraído, mais a pasta de dados: cerca de 150 MB para
  a pasta de build compartilhada e 30–80 MB por preparação (jogo, perfil de BIOS e versão).
  A primeira preparação compila o hardware compartilhado uma vez e leva vários minutos.

### Primeiros passos

1. **BIOS** (só para Mega-CD e 32X; cartuchos de Mega Drive não precisam): adicione as imagens
   originais do seu próprio hardware na página **BIOS**, ou coloque-as nas pastas sugeridas
   (`content/bios/mega-cd/…`, `content/bios/32x/`) dentro da pasta de dados. Mega-CD: uma BIOS
   Model 1 de 128 KiB sem modificações (USA 1.10, Japan 1.00p ou Europe 1.00 são as revisões
   qualificadas); a região dela escolhe o perfil do console. 32X: a ROM de vetores 68000 de
   256 bytes e as ROMs de boot SH-2 master (2 KiB) e slave (1 KiB), juntas em uma pasta. Nada é incluído.
2. **Biblioteca**: *Adicionar arquivos*, *Adicionar pasta* ou arraste cartuchos `.md` / `.gen` /
   `.bin` / `.32x` brutos ou discos `.cue` (com as faixas `BINARY`) que você possui. Os arquivos
   são referenciados onde estão e apenas lidos; cada um é identificado pelo mesmo importador do CLI.
3. **Preparar** traduz o jogo (ou BIOS + disco) offline e compila sua máquina nativa. A
   preparação usa análise estática a frio mais os programas de RAM registrados por paradas anteriores.
4. **Jogar** abre a janela da sessão. Teclas e o controle de três ou seis botões ficam em
   **Configurações → Controles**; fechar a janela (X ou Alt+F4) encerra a sessão e grava o save.
5. **Dados salvos** no painel do jogo mostra, exporta ou importa SRAM/EEPROM do cartucho ou a
   backup RAM do Mega-CD. Uma importação precisa ter o mesmo tamanho; o save anterior fica como `.bak`.

Seus dados nunca ficam na pasta do pacote. Eles ficam em `%LOCALAPPDATA%\megadrive-native`
(Linux `~/.local/share/megadrive-native`, macOS `~/Library/Application Support/megadrive-native`;
`MDN_DATA_DIR` substitui): `launcher/` (biblioteca, configurações, controles), `content/` (pastas
sugeridas de ROMs, discos e BIOS), `state/` (saves e backup RAM), `aot/` (traduções preparadas e os
diagnósticos de último quadro/áudio), `build/` (a máquina nativa compilada), `discovery/`
(programas de RAM registrados em paradas de AOT) e `catalog/`.

### Atualizações

**Sobre → Verificar atualizações** consulta o GitHub Releases por uma versão mais nova no canal
escolhido (*Estável*, *Beta* ou *Alpha*; *Automático* segue a versão instalada). Nada é baixado
ou instalado automaticamente. Para atualizar, extraia o novo pacote em outra pasta (ou substitua
a antiga) e inicie-o: biblioteca, configurações, controles, referências de BIOS, saves, backup RAM
e programas de RAM registrados continuam na pasta de dados. As máquinas preparadas são
recompiladas uma vez, porque a versão faz parte da chave de preparação.

### Compatibilidade por sistema

Só é afirmado o que foi medido. "Validado" significa executado com software original; o resto é
experimental ou recusado com um motivo.

| Sistema / perfil | Situação |
| --- | --- |
| Mega Drive / Genesis NTSC-U, NTSC-J, PAL (`md-*-no-tmss`) | Golden Axe (World) Rev A validado (NTSC-U). A primeira região do cabeçalho do cartucho escolhe o perfil; NTSC-J e PAL usam o mesmo hardware com seus clocks, sem jogo comercial validado |
| Boot TMSS (`md-*-tmss`, a ROM TMSS de 2 KiB do seu console, só pelo CLI) | Exercitado apenas com uma ROM de boot sintética; a tela TMSS original não é qualificada |
| Placas de cartucho | Placa padrão Sega com SRAM do cabeçalho, SRAM catalogada pelo provedor, EEPROM serial (X24C01, X24C02, M24C01–M24C65) e o mapeador Realtec: implementados e testados só com programas sintéticos próprios; não havia cartucho comercial com save/mapeador disponível |
| Mega-CD / Sega CD Model 1 (`mega-cd-ntsc-u`, `-ntsc-j`, `-pal`) | USA 1.10: telas da BIOS, CD Player, backup RAM, CD-DA e a primeira fase de Sonic CD USA validados. Japan 1.00p e Europe 1.00: menus da BIOS e backup RAM apenas sem janela |
| Mega-CD Model 2 (`mega-cd2-*`) | **Experimental**: imagens originais `CD2 BOOT ROM` iniciam até a tela de título; só os menus da USA 2.00w foram alcançados, sem janela. Não é apresentado como funcional |
| Cartuchos 32X (`32x-ntsc-u`) | Primeira luta de Mortal Kombat II (Japan, USA) validada, **abaixo da velocidade original** a partir do pacote (veja abaixo). Outros cartuchos 32X não qualificados; sem perfil 32X japonês/PAL |
| Controles | Controles de três e seis botões nas **portas 1 e 2**, teclado (configurável por porta) e controles XInput 1 e 2 (layout fixo). Controles físicos não são certificados |

Recusados com explicação (não implementados): SVP / Virtua Racing, **Mega-CD + 32X** juntos,
CDX/Multi-Mega, Wondermega/X'Eye, LaserActive e imagens de BIOS modificadas ou com bytes
invertidos, J-Cart, Game Genie, hardware de proteção contra cópia, dumps que exigem fiação de ROM
específica da placa, formatos SMD e compactados, modo Master System, Pico, Mega-Tech/Mega Play.
Não conectados: multitaps Team Player/4 Way Play, mouse, pistolas de luz
(Menacer, Justifier), o cartucho de backup RAM do Mega-CD e CD+G.

### Validado com este pacote

Medido em 2026-12-10 com um zip `windows-x64` deste código compilado localmente, extraído fora da árvore do código, pasta de dados
vazia, Python/CMake/Ninja incluídos e os originais do próprio mantenedor, num PC Ryzen 7 5700X3D
(Windows 11, Clang 22 do Build Tools). "Sem janela" é a regressão automatizada; "em janela" abriu a
janela da sessão por 1.800 quadros. Som audível e controles físicos **não** foram verificados aqui.

| Original | Perfil | Resultado da instalação limpa |
| --- | --- | --- |
| Cartucho sintético próprio com SRAM (fixture do CI) | `md-ntsc-u-no-tmss` | Preparado; duas sessões gravaram e recarregaram a SRAM com seu registro de integridade; *Preparar* sem mudanças reutilizou a máquina sem recompilar; ROM em branco, cabeçalho 32X em perfil Mega Drive e perfil Mega-CD sem BIOS recusados; automação do launcher (importação, backup de save, controles) aprovada |
| Golden Axe (World) Rev A | `md-ntsc-u-no-tmss` | Preparação a frio 240 s (inclui a primeira compilação do hardware compartilhado); preparação sem mudanças reutilizada (28 s, sem recompilar); regressão de 600 quadros com quadro e áudio esperados, ROM alterada recusada, original intacto; em janela 1.800 quadros em 30,04 s (**59,94 fps**), saída limpa |
| Sega CD (U) Model 1 1.10 | `mega-cd-ntsc-u` | Preparação a frio 43 s; regressão da BIOS (boot, menus, CD Player com o disco Sonic CD, formatação e recarga da backup RAM em outro processo) aprovada sem janela a 66–90 fps |
| Mega CD (J) Model 1 1.00p | `mega-cd-ntsc-j` | Preparação a frio 46 s; regressão da BIOS aprovada sem janela a 74–91 fps |
| Mega CD (E) Model 1 1.00 | `mega-cd-pal` | Preparação a frio 38 s; regressão da BIOS aprovada sem janela a 66–67 fps (PAL roda a 50) |
| Sonic CD (USA) na USA 1.10 | `mega-cd-ntsc-u` | **Só a preparação a frio para** com AOT_MISS no quadro 585 (programa carregado do disco em 0xFF0000). Depois de formatar a backup RAM pelo menu da BIOS, 7 rodadas de jogar e preparar pelas rotas de título, ocioso e primeira fase registraram 13 programas de RAM; a regressão então passou: CD-DA no título, quadros da primeira fase idênticos à referência, entrada alterou vídeo e áudio. Com a backup RAM não formatada o jogo segue outra rota (mais 9 rodadas observadas) |
| Mortal Kombat II (Japan, USA) | `32x-ntsc-u` | Preparação a frio 108 s; regressão de 3.000 quadros parada e com movimento/ataque aprovada com os hashes de referência, sem parada AOT; **35–55 fps sem janela e 35 fps em janela: abaixo dos 60 fps originais** com a preparação portátil do pacote |

### Limitações conhecidas

- Sessões interativas só estão qualificadas no Windows. Pacotes Linux e macOS levam um adaptador SDL 3 que o CI
  compila e executa só sem janela; não são publicados até uma sessão ser validada nesses sistemas.
- Preparar um jogo exige o Microsoft C++ Build Tools com Clang (não redistribuível).
- A preparação estática a frio não é completa para todo programa. Código carregado do disco ou
  calculado por dispositivos (overlays da jogabilidade de Sonic CD, por exemplo) ainda para com
  **AOT_MISS** (código 3) em vez de ser interpretado; a parada registra esse programa de RAM em
  `discovery/` e *Preparar* de novo o inclui. Cada rodada recompila a máquina nativa. Nada é
  compilado enquanto um jogo roda.
- O 32X roda abaixo da velocidade original com a preparação portátil do pacote (Mortal Kombat II:
  35–55 fps num Ryzen 7 5700X3D). O resultado de quase 60 fps descrito em *Compilação a partir do
  código* usou x86-64-v3, ajuste znver3 e um perfil PGO treinado localmente, que o pacote não usa.
- Sonic CD: formate a backup RAM do Mega-CD uma vez no menu da BIOS (inicie a BIOS sem disco) antes
  de jogar; espere várias rodadas *AOT_MISS → Preparar* numa instalação nova.
- Duas portas de controle, sem multitap. Os controles XInput têm layout fixo e o launcher associa teclas só à porta 1
  (teclas da porta 2 pelo `--keymap P2.…` da CLI); controles físicos não são certificados.
- Nenhum jogo é certificado completo, e não se afirma fidelidade de pixel/áudio/tempo ao console físico.
- Binários não assinados; sem instalador e sem autoatualização.

### Solução de problemas

| Sintoma | O que fazer |
| --- | --- |
| *Faltam ferramentas de compilação C++* / *Missing preparation tools: clang-cl* | Instale o Build Tools com os componentes acima e use *Configurações → Ferramentas de preparação → Verificar de novo* |
| O primeiro *Preparar* leva muitos minutos | Esperado: o hardware compartilhado e o jogo traduzido são compilados; preparações inalteradas são reaproveitadas |
| *Adicione uma BIOS do Mega-CD na página BIOS primeiro* / *requires a Model 1 BIOS with header region* | Adicione uma BIOS Model 1 original da região do disco (EUA, Japão ou Europa) e selecione-a na página BIOS |
| *32X needs exactly one … boot ROM* | Mantenha exatamente as três ROMs de boot originais do 32X juntas em uma pasta |
| *Este perfil de hardware ainda não é implementado pela máquina nativa* ou recusa de placa | O cartucho exige hardware listado acima como não implementado; ele ainda não pode rodar |
| *AOT_MISS* ou código de saída 3 | A sessão chegou a código não preparado. *Prepare* de novo e jogue. Informe o jogo e o log |
| Um save é recusado (*integrity*, *belongs to other content*) | O save não confere com seu registro. Restaure uma cópia `.bak` com *Dados salvos → Importar*, ou informe o problema |
| *No working waveOut audio device* | Conecte ou ative uma saída de áudio e inicie de novo |
| Erros de compilação com caminhos longos | Extraia o pacote para um caminho curto como `C:\Games\megadrive-native` |
| O antivírus remove `mdn-machine.exe` | É a máquina compilada no seu computador em `build\`; libere a pasta de dados |

O log de tarefas do launcher mostra a saída do CLI; o último quadro (`last-frame.ppm`), os
primeiros dez segundos de áudio (`last-audio.wav`) e os contadores (`session-result.json`) ficam na
pasta do jogo preparado em `aot\`. Eles derivam dos seus jogos: não os publique.

### Licenças e atribuições

Código próprio e o launcher: BSD-3-Clause ([LICENSE](LICENSE)). O pacote também contém ares (ISC,
com seus avisos), Qt 6.8 (LGPL-3.0, com ligação dinâmica e substituível; as fontes exatas estão em
`licenses/Qt/SOURCES.txt`), Python (PSF), CMake (BSD-3-Clause e suas bibliotecas), Ninja
(Apache-2.0) e o runtime C++ da Microsoft (termos de redistribuição do Visual Studio). Veja
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) e a pasta `licenses/` do pacote. Nenhuma ROM, BIOS,
firmware, save, RAM capturada ou tradução de software proprietário é distribuída. Sega, Mega Drive,
Genesis, Mega-CD, Sega CD e 32X são marcas da Sega; este projeto não é afiliado à Sega.

## Estado atual

| Área | Implementação e evidência | Ainda não validado |
| --- | --- | --- |
| **Perfil** | Mega Drive base NTSC-U/NTSC-J/PAL (TMSS opcional com a ROM do usuário), 32X NTSC-U, Mega-CD NTSC-U/NTSC-J/PAL Model 1 e Model 2; BIOS USA 1.10 validada, Japão 1.00p, Europa 1.00 e USA 2.00w headless | Tela TMSS original, CDX e outras revisões |
| **CPU** | 68000 principal, segundo 68000, Z80 e dois SH-2 preparados offline, inclusive a frio por análise estática; Word RAM linear com propriedade/bancos e variantes verificadas | Todos os cartuchos/CDs, código cell/dot e bancos dinâmicos genéricos |
| **Vídeo/áudio** | VDP original e adicional do 32X em software, FM/PSG, PCM, CD-DA e PWM usando hardware [ares](https://github.com/ares-emulator/ares) fixado (ISC) | Paridade integral com console físico |
| **Entrada** | Teclado remapeável, controle de 3 ou 6 botões e adaptador Windows XInput | Controle físico e outras plataformas |
| **Conteúdo** | ROM/BIOS somente leitura, CUE/BINARY, SHA-256, cache AOT, RAM de backup Mega-CD e SRAM/EEPROM de cartucho persistentes com registro de integridade | Saves de cartuchos comerciais (validados só com programas sintéticos) |
| **Expansões** | BIOS/CD Player/memória originais; Sonic CD USA até Palmtree Panic; perfil AOT de cartuchos 32X | Campanha completa, outros CDs/cartuchos, CD+32X, SVP e arcade |

### Execução verificada

**Golden Axe (World) (Rev A)** foi observado no Windows x64 com menu original e gráficos da primeira fase. O mantenedor confirmou controles pelo teclado e áudio audível.

| Teste | Resultado observado |
| --- | --- |
| **600 frames headless** | **6.844.428** instruções nativas 68000 e **3.297.455** instruções nativas Z80, sem erro AOT |
| **Áudio** | **479.730** frames PCM estéreo gerados |
| **Sessão interativa** | **7.200** frames em aproximadamente 120 segundos; encerramento normal (0) |
| **Código em RAM** | Três imagens Z80 e uma 68000 identificadas e posteriormente compiladas offline |

SHA-256 da ROM usada: `e9f5340ecf8151253eb6fcda136c4d4d8940e373340ce2eeb2bf24f9f6c1004d`.

As medições correspondem **somente** à ROM, revisão e ambiente descritos. Não comprovam campanha completa, jogabilidade certificada, controles físicos ou fidelidade perfeita.

**BIOS original Sega CD USA 1.10:** 900 frames de inicialização sem falta de tradução,
com 9.275.901 instruções nativas do 68000 principal, 9.423.962 do segundo 68000 e
4.942.337 do Z80. A animação original, a música PCM, o CD Player e o gerenciador de
memória foram observados. A própria BIOS formatou 8 KiB de memória; outro processo
recarregou os mesmos bytes e mostrou 125 blocos livres. O CD Player reconheceu as
35 faixas do Sonic CD USA e produziu áudio CD-DA. Isso não certifica a execução do jogo.

SHA-256 da BIOS: `807384678ef259494d943eddb6954dfc7069693d0dde0c424e2028488d88e81a`.

**BIOS originais Model 1 do Japão 1.00p e da Europa 1.00 (somente headless):** cada uma
roda pelo seu perfil de região. A japonesa (`mega-cd-ntsc-j`, SHA-256
`923eb9da740f98ab1572085e3d351e2c0982df0906b0b99efb68a9997c94cf8f`) completou 900 frames
com 7.357.795 instruções nativas do 68000 principal, 12.722.558 do segundo 68000 e
4.896.918 do Z80. A europeia (`mega-cd-pal`, 50 Hz, SHA-256
`16735df92fcc1d0fc6a1eced244867e95281c5006340926082b74e363e073dc4`) completou 750 frames
(15 s de áudio) com 9.423.319, 10.065.722 e 5.085.615 instruções nativas. Título, CD Player
e tela de memória originais foram observados; cada BIOS formatou a memória pelos próprios
menus, e outro processo mostrou 125 blocos livres. Janela interativa, som audível, controles
físicos e discos não foram qualificados para essas regiões.

**BIOS Model 2** têm perfis próprios (`mega-cd2-ntsc-u`, `mega-cd2-ntsc-j`, `mega-cd2-pal`) e
aceitam somente a `CD2 BOOT ROM` original com cabeçalho `U 2`/`J 2`/`E 2`. A USA 2.00w (SHA-256
`b1c2036b79467514eaaa69c76e5ba83801621e821059caa53cb921a0b21e3af4`), preparada a frio, exibiu
título, CD Player, formatação pelo menu DATA STORAGE e recarga em outro processo com SEGA_CD_ROM
e 125 blocos livres (hashes de quadro fixados). Pelo CD Player ela iniciou o Sonic CD USA até o
vídeo de abertura com áudio CD-DA (3.600 quadros; programas do disco capturados e preparados
offline). Com a bandeja vazia o CD Player mostrou NO DISC e ignorou o controle, então as telas de
memória são acessadas com o disco montado. USA 2.11x, Europa 2.00 e 2.00w (50 Hz) e Japão 2.00
iniciam a frio até a tela de título original, sem parada AOT; os menus delas não foram
qualificados. CDX/Multi-Mega, Wondermega/X'Eye, LaserActive e imagens modificadas são recusadas.
O provedor modela uma única unidade Mega-CD: os perfis Model 2 diferem só pela BIOS e pela RAM de
backup.

**Preparação a frio** (`prepare --cold`/`run --cold`) prepara os programas em RAM por análise
estática offline da ROM/BIOS, ignorando todas as variantes capturadas; nenhuma sessão anterior é
necessária (ver [arquitetura](docs/architecture.md#cold-preparation-static-ram-program-analysis)).
Execuções headless completaram sem falta de tradução e com os mesmos resultados dos módulos
preparados por captura: Golden Axe em 600 quadros com hashes de imagem/áudio e contagens
idênticos (cerca de 17 s de análise); BIOS USA 1.10, Japão 1.00p e Europa 1.00 em 900/900/750
quadros com os mesmos hashes de inicialização e contagens acima, incluindo programas em RAM de
programa, Word RAM e Z80; Mortal Kombat II 32X em 3.000 quadros (32.336.835 instruções nativas
do 68000, 22.797.474 do Z80, 1.076.954.112 do SH-2 mestre e 935.502.112 do escravo), com o
programa SH-2 na SDRAM derivado do cabeçalho 32X do cartucho. A análise é limitada e registra
`complete: false`. Os programas de boot de um disco Mega-CD (IP e SP, lidos do cabeçalho) são
derivados; arquivos carregados pelo CDC e código calculado por dispositivos ainda param com
AOT_MISS (o Sonic CD agora roda a frio até a tela de licença, mas sua jogabilidade ainda exige
variantes capturadas).

**Sonic CD USA** iniciou pela mesma BIOS e pelo carregador CDD/CDC original,
exibiu título, abertura em vídeo e Palmtree Panic. A regressão da primeira fase
completou 3.600 quadros, com 35.436.101 instruções nativas do 68000 principal,
59.115.582 do segundo 68000 e 18.302.389 do Z80, sem falta de tradução. Movimento
e salto reproduzíveis mudaram vídeo e áudio; o mantenedor confirmou música audível
e controles na janela. Não há desvios por título, patches de entrada ou menus substitutos.

Identidade do disco, derivada do CUE e das faixas:
`cdf90242605bf60b3e25f530295980e4e7bb97d33f9c35b54e98704b6a57094e`.
A campanha não está certificada. Novos programas em Word RAM e RAM principal
apareceram ao avançar e foram preparados offline; outras fases/épocas podem exigir
mais preparação, sempre sem fallback interpretado. A sessão seguinte completou
7.399 quadros em 124,7 segundos sem nova falta AOT: 80.354.953 instruções nativas
do 68000 principal, 130.565.086 do segundo 68000 e 39.012.818 do Z80. Encerrou
normalmente pelo fechamento da janela, e o mantenedor confirmou que rodou sem
novos problemas.

## Como funciona

```text
Sua ROM original
       ↓
Importação / identidade SHA-256
       ↓
Preparação AOT 68000 e Z80
       ↓
Compilação de código nativo verificado
       ↓
Uma sessão de máquina
 ├─ CPU, RAM e barramentos
 ├─ VDP e saída de vídeo
 ├─ YM2612 / PSG e áudio
 ├─ DMA, IRQs e temporização
 └─ Controles e encerramento
       ↓
Jogo original executado no PC
```

Para os 68000, o Z80 e os dois SH-2, **não há fallback interpretado ou JIT**: endereços ou variantes não preparados causam uma parada explícita. Quando o runtime identifica código novo em RAM, ele pode registrar uma imagem local para **preparação offline posterior**; isso não garante que qualquer jogo será compatível.

## Compilação a partir do código

**Ambiente inicial:** Windows x64. Requisitos: Git, CMake 3.24+, Ninja, Clang/clang-cl C++20, Python 3.10+, Windows SDK e bibliotecas MSVC. O Visual Studio 2022 Build Tools com "Desenvolvimento para desktop com C++" e "Ferramentas do C++ Clang para Windows" fornece tudo, exceto Python e Git. Inicie um terminal C++ x64 com essas ferramentas configuradas.

```powershell
git clone --recurse-submodules https://github.com/fabegalo/megadrive-native.git
cd megadrive-native
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=clang-cl -DCMAKE_CXX_COMPILER=clang-cl
cmake --build build --target mdn-codegen mdn-code-memory-tests mdn-sh2-aot-tests --parallel 4
ctest --test-dir build --output-on-failure

python scripts/megadrive.py import "content/roms/mega-drive/your-game.md"
python scripts/megadrive.py play "content/roms/mega-drive/your-game.md"
```

### Launcher desktop

**megadrive-native** é um front end desktop opcional em Qt 6 sobre `scripts/megadrive.py`:
barra lateral com Início, Biblioteca, BIOS, Configurações e Sobre, em inglês ou português
do Brasil. Não liga código de hardware nem AOT e não imita menu de console.

- **Biblioteca** referencia cartuchos (`.md`, `.gen`, `.bin`, `.32x`) e discos CUE onde
  estão; os originais são apenas lidos. Cada arquivo é identificado pelos importadores da
  própria CLI, e as faixas de um CUE ficam agrupadas no disco. Um PNG/JPEG/WebP com o mesmo
  nome, ao lado do arquivo ou numa pasta `covers/`, substitui a capa gerada.
- **BIOS** lista as imagens de BIOS do Mega-CD e as três ROMs de boot do 32X. Imagens que a
  CLI não aceita aparecem como sem suporte; a BIOS americana Sega CD Model 1 é a preferida,
  a menos que você escolha outra. A BIOS Model 1 escolhida (USA, Japão ou Europa) define o
  perfil regional do Mega-CD (Model 2 `CD2 BOOT ROM` usa o perfil `mega-cd2-*`); um disco de
outra região é recusado antes de iniciar.
- **Preparar / Jogar** executam `megadrive.py prepare|play` com a BIOS ou a pasta do 32X
  selecionada e o diretório de build configurado (Configurações), mostrando as etapas e a
  saída da CLI. A primeira região do cabeçalho do cartucho (USA, Japão, Europa) escolhe o
  perfil do console. Uma parada em código não preparado ou uma placa sem suporte é informada
  como tal. Jogar exige Windows x64.
- **Dados salvos**, nos detalhes do jogo, mostra a SRAM/EEPROM do cartucho ou a RAM de backup
  do Mega-CD gravada pela máquina, e exporta ou importa esses dados. A importação exige o
  mesmo tamanho, regrava o registro de integridade, guarda o save anterior num `.bak` com data
  e hora e é recusada durante uma sessão.
- **Configurações → Controles** escolhe controle de três ou seis botões (ou automático) e a
  tecla de cada botão original, repassados à sessão como `--pad`/`--keymap`.
- A biblioteca e as configurações ficam em `.local/launcher/` num checkout, ou em `launcher/` da
  pasta de dados quando executado de um pacote. Remover uma entrada nunca apaga arquivos.

Com Qt 6.4+ em `CMAKE_PREFIX_PATH`, o build do projeto o inclui (`MDN_LAUNCHER=AUTO`, o padrão,
o ignora sem Qt; `ON` exige Qt e `OFF` o omite). Também é possível compilá-lo sozinho; no Windows,
o windeployqt copia o runtime do Qt para junto do executável:

```sh
cmake -S launcher -B build/launcher -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH=<Qt>/msvc2022_64
cmake --build build/launcher
ctest --test-dir build/launcher --output-on-failure
```

Os testes importam apenas arquivos sintéticos e controlam a janela real em modo offscreen.

Use **suas próprias ROMs originais obtidas legalmente**, em formato bruto `.md`, `.gen` ou `.bin`. O importador de cartuchos aceita imagens pares de **512 bytes a 8 MiB** (32X: até 4 MiB), com cabeçalho SEGA; SMD e compactados ainda não têm suporte de execução nessa interface. Mega-CD e 32X usam perfis próprios.

### Organização dos arquivos locais

| Pasta | Conteúdo | Suporte |
| --- | --- | --- |
| `content/roms/mega-drive/` | Cartuchos Mega Drive / Genesis | Inicial |
| `content/roms/32x/` | Cartuchos 32X | Perfil experimental `32x-ntsc-u` |
| `content/discs/mega-cd/<nome do disco>/` | CUE e faixas BINARY correspondentes | CD Player/CD-DA experimental; jogos pendentes |
| `content/bios/mega-cd/` | BIOS original própria, por região/modelo | USA 1.10 validada; Japão 1.00p e Europa 1.00 headless |
| `content/bios/32x/` | BIOS originais 68000, SH-2 master e SH-2 slave | Perfil experimental 32X |

As pastas podem ser criadas após o clone; os originais não são modificados. Resultados compilados e diagnósticos ficam em `.local/` e outras pastas locais ignoradas.

Para uma execução delimitada, use as opções `--headless --frames 600`. No modo interativo, feche a janela pelo **X** ou **Alt+F4**; Escape não encerra mais a sessão. **Setas** movem; **Z/X/C** correspondem a A/B/C; **Enter** é Start; com seis botões, **A/S/D** são X/Y/Z e **Shift** é Mode. `--keymap Up=87,A=74` remapeia teclas (códigos virtuais do Windows) e `--pad 3|6` força o controle, que de outro modo é de seis botões no 32X e em cartuchos cujo campo de dispositivos do cabeçalho lista `6`. A porta 2 recebe o mesmo tipo de controle, salvo `--pad2 3|6|none`; suas teclas são I/J/K/L = cima/esquerda/baixo/direita, B/N/M = A/B/C, P = Start, T/Y/U = X/Y/Z e O = Mode, remapeáveis com `--keymap P2.Start=80,...`. Gravações de entrada acionam a porta 2 com `P2.<botão>`. `--profile md-ntsc-j-no-tmss` ou `md-pal-no-tmss` seleciona console japonês ou europeu de 50 Hz. `--profile md-ntsc-u-tmss` (ou `md-ntsc-j-tmss`, `md-pal-tmss`) com `--tmss caminho/tmss.bin` inicia pela ROM TMSS de 2 KiB do seu console, cujo hash entra na chave de preparação e é conferido de novo ao iniciar; o código dela usa a tabela 68000 preparada e a rotina copiada para a RAM é um programa capturado como qualquer outro. `tests/tmss_smoke.py` exercita esse caminho com uma ROM de boot sintética escrita para o teste; sem uma ROM TMSS original disponível, a tela de boot original não foi qualificada. Os controles XInput 1 e 2 alimentam as portas 1 e 2 no adaptador Windows (SDL: os dois primeiros gamepads), mas seu comportamento com controle físico ainda exige validação.

### Placas de cartucho e saves

O importador identifica a placa de cada cartucho pelo mesmo contrato do provedor fixado:
a declaração `RA` do cabeçalho SEGA (SRAM em bytes ímpares, pares ou 16 bits, e seu intervalo)
e o catálogo do próprio provedor para placas que a ROM não declara: chips EEPROM seriais
(X24C01, X24C02, M24C02…M24C65) com linhas SDA/SCL, correções de tamanho de SRAM e o mapeador
Realtec. O catálogo é lido de `external/ares/mia/medium/mega-drive.cpp`/`mega-32x.cpp` fixados;
patches e religações de ROM nunca são aplicados. A X24C02 (NBA Jam) usa o protocolo 24C02 padrão e
roda no modelo M24C02 do provedor; nenhum dos dois modela o buffer de escrita por página. Cartuchos
Realtec usam o mapeador do provedor (registradores de banco, tamanho e habilitação em
$400000/$402000/$404000; a janela de boot repete a ROM $7E000-$7FFFF até a habilitação). Placas
que a máquina não modela são recusadas na importação com o motivo: J-Cart, SVP (Virtua Racing),
Game Genie, hardware de proteção e dumps que exigem fiação específica de endereços. O contrato da placa entra na chave AOT e no módulo nativo.

A placa padrão Sega decodifica `$A130F1` (habilitação e proteção contra escrita) e os
registradores de banco de 512 KiB em `$A130F3–$A130FF`. O despacho nativo do 68000 pergunta à
placa qual byte imutável da ROM o endereço mostra naquele momento: código numa janela de banco
remapeada executa sua entrada preparada, e um endereço que mostra SRAM, EEPROM ou barramento
aberto para explicitamente.

Os saves são bytes brutos, no layout `.ram`/`.eeprom` do provedor, em
**.local/state/cartridge/<SHA-256 da ROM>/save.ram** ou **save.eeprom** (`--state-dir` escolhe
outra pasta). Memória nova começa em `$FF`, como no provedor. Um arquivo `.meta` registra o dono
(hash da ROM, ou o perfil Mega-CD para a RAM de backup) e os SHA-256 atual e anterior; ele é
substituído antes dos dados, ambos com substituição atômica e descarga em disco, de modo que uma
gravação interrompida ainda é verificável. Tamanho errado, outro dono ou conteúdo que não bate
com nenhum dos hashes param a sessão antes da execução, preservando o arquivo. Para trocar um
save manualmente, use a importação do launcher ou apague também o `.meta`; um save sem registro
(inclusive os gravados antes deste formato) é aceito. A máquina grava a
memória alterada cerca de uma vez por segundo, no encerramento e em paradas AOT.

`tests/cartridge_save_smoke.py` monta cartuchos sintéticos com código 68000 original: um
declara SRAM de 8 KiB em bytes ímpares, incrementa um contador, executa uma rotina por uma janela
de banco remapeada e confere que uma escrita protegida é ignorada; dois controlam EEPROMs
X24C01 e X24C02 bit a bit (endereço de 7 bits versus seleção de dispositivo, endereço de palavra e
start repetido). Cada um é preparado, executado headless e executado de novo: o programa lê e
atualiza o que a sessão anterior gravou. Um cartucho Realtec inicia pela janela espelhada,
habilita um banco de 512 KiB e precisa executar a rotina pelo deslocamento real da ROM. Saves corrompidos, curtos e de outro conteúdo são
recusados intactos; um registro de gravação interrompida é aceito.

```powershell
python tests/cartridge_save_smoke.py --build build
```

Um `AOT_MISS` retorna código **3**. A imagem de RAM pode ser encontrada em `.local/discovery/<SHA-256 da ROM ou BIOS>/` para preparação offline e nova execução. `last-frame.ppm`, `last-audio.wav` (até 10 s de PCM estéreo a 48 kHz) e `session-result.json` são diagnósticos **locais**, não distribuídos.

### Cartuchos 32X e BIOS originais

Coloque em `content/bios/32x/` uma BIOS original de 256 bytes do 68000,
uma de 2.048 bytes do SH-2 master e uma de 1.024 bytes do SH-2 slave.
Os nomes originais podem ser mantidos. O importador recusa arquivos ambíguos,
apagados ou com vetores inválidos; hashes das três BIOS identificam o módulo AOT
e são conferidos novamente pela máquina nativa. Nenhuma BIOS substituta é usada.

```powershell
python scripts/megadrive.py import "content/roms/32x/seu-jogo.32x" --profile 32x-ntsc-u
python scripts/megadrive.py play "content/roms/32x/seu-jogo.32x" --profile 32x-ntsc-u
```

O perfil inicial aceita cartuchos brutos SEGA 32X de tamanho potência de dois,
até 4 MiB. `--firmware-dir` seleciona outra pasta de BIOS. O controle original
de seis botões usa **setas**, **Z/X/C = A/B/C**, **A/S/D = X/Y/Z**,
**Shift = Mode** e **Enter = Start**. VDP adicional, PWM, CPUs, barramentos e
temporização compartilham a mesma sessão. Mega-CD + 32X continua pendente.

Mortal Kombat II Japan/USA iniciou pelas três BIOS originais e chegou à primeira
luta. O teste de 3.000 quadros terminou sem fallback, com 975.357.848 instruções
nativas do SH-2 master e 935.817.532 do slave no caso parado. Movimento e ataques
gravados mudaram imagem e áudio originais; BIOS alterada foi recusada e os
originais foram preservados. No Ryzen 7 5700X3D de desenvolvimento, os dois testes
de 3.000 quadros terminaram em 39,3–39,6 segundos, com 68–70 fps recentes no combate
sem janela. O teste de 3.600 quadros manteve 63,5 fps no intervalo final da luta,
com os mesmos hashes de CPU/dispositivos, imagem e áudio. A janela do Windows
mostrou 60,2 fps; o mantenedor confirmou combate perto de 60 fps, áudio e controles
funcionando. A sessão não tem limite automático de tempo.

A medição usa Clang 22 Release, x86-64-v3, ajuste znver3, contração de ponto
flutuante desativada e PGO por IR treinado localmente. `-fprofile-generate`
instrumenta código já traduzido; `llvm-profdata` reúne os dados para uma nova
compilação offline com `-fprofile-use=...`. Nenhum perfil é distribuído. A
identidade do compilador e dos dados entra no cache e força recompilação quando
muda. Campanha completa, gamepad físico e fidelidade integral continuam sem certificação.

```powershell
python tests/mortal_kombat_ii_smoke.py build/mdn-machine.exe "content/roms/32x/Mortal Kombat II (Japan, USA) (En).32x"
```

### BIOS original do Mega-CD

```powershell
python scripts/megadrive.py play "content/bios/mega-cd/usa/sua-bios.bin" --profile mega-cd-ntsc-u
python scripts/megadrive.py play "content/bios/mega-cd/usa/sua-bios.bin" --profile mega-cd-ntsc-u --disc "content/discs/mega-cd/seu-disco/seu-disco.cue"
```

O perfil aceita BIOS bruta big-endian de 128 KiB Model 1 cuja região do cabeçalho
corresponda ao perfil (U = `mega-cd-ntsc-u`, J = `mega-cd-ntsc-j`, E = `mega-cd-pal`);
rejeita bytes invertidos, CDX, Wondermega/X'Eye e LaserActive; BIOS Model 2 usam os perfis
`mega-cd2-*`. A qualificação
completa é da versão USA 1.10; Japão 1.00p e Europa 1.00 estão qualificadas só headless. **Z/X/C** abre o
CD Player; **Enter** também funciona sem disco. Selecione **OPTION** para memória.
**F1** aciona Reset. A memória interna fica em `.local/state/<perfil>/backup.ram`,
separada do cache AOT. Começa apagada; a própria BIOS faz a formatação. Saves com
tamanho, dono ou integridade incorretos são preservados e recusados; a gravação usa
substituição atômica com o registro `.meta` descrito em [Placas de cartucho e saves](#placas-de-cartucho-e-saves).
Use uma sessão por diretório de estado; `--state-dir` permite armazenamento isolado.

```powershell
python tests/megacd_smoke.py build/mdn-machine.exe "content/bios/mega-cd/usa/sua-bios.bin"
python tests/megacd_smoke.py build/mdn-machine.exe "content/bios/mega-cd/usa/sua-bios.bin" --disc "content/discs/mega-cd/Sonic CD (USA)/Sonic CD (USA).cue"
```

O teste usa armazenamento temporário, compara os frames originais observados e
verifica reinicialização, formatação, persistência e entradas inválidas. Eventos de
controle reproduzíveis passam pelos mesmos dispositivos originais. Não há um menu
substituto. Jogos de CD, todas as funções do transporte, CD+G e fidelidade física
continuam sem certificação; o modelo CDD do provedor tem aproximações documentadas.

### Sonic CD original

Use o comando Mega-CD acima apontando para o CUE do Sonic CD USA. No título,
**Enter** abre o menu; escolha New Game ou Continue e confirme com **Enter**.
**Setas** movem e **Z/X/C** pulam, conforme os controles descritos no
[manual original da Sega](https://www.sega.jp/genesismini2/assets/manual/pdf/US_Sonic-The-Hedgehog-CD.pdf).

```powershell
python tests/sonic_cd_smoke.py build/mdn-machine.exe "content/bios/mega-cd/usa/sua-bios.bin" "content/discs/mega-cd/Sonic CD (USA)/Sonic CD (USA).cue"
```

O teste formata memória temporária pela própria BIOS e compara título, fase parada
e movimento/salto, incluindo vídeo e áudio após o boot. `--audio-start-frame N`
escolhe o início do WAV de diagnóstico; não corta o áudio real da sessão. A identidade
do disco faz parte do catálogo e da chave AOT, independentemente da pasta.

Uma falta de tradução congela a execução e mantém a última imagem com o motivo
no título da janela, até você fechá-la. O trecho precisa ser preparado offline;
não há retomada usando o módulo antigo. No modo headless, a parada continua retornando 3.

### Teste de integração

```powershell
python tests/native_smoke.py build/mdn-machine.exe "content/roms/mega-drive/your-game.md"
```

Valida execução nativa real, frames, PCM, recusa de ROM modificada e preservação da original. **Não certifica fidelidade ao hardware real**.

## Próximos objetivos

- Ampliar a compatibilidade com jogos diferentes e novas revisões de hardware.
- Melhorar compilação de blocos AOT, código em RAM, bancos de memória e cache.
- Validar saves SRAM/EEPROM com cartuchos comerciais e controles físicos.
- **Mega-CD:** ampliar a cobertura do Sonic CD e outros jogos, código cell/dot, bancos e revisões, e precisão de CDD/CDC, PCM/CDDA e temporização.
- **32X:** qualificar outros cartuchos e revisões; o perfil combinado Mega-CD + 32X continua pendente.
- SVP, revisões regionais, Nomad, CDX, Wondermega, Mega-Tech, Mega Play e outras variantes verificadas.
- Adaptadores Windows adicionais; validar a sessão interativa SDL 3 em Linux x64 e macOS Apple Silicon.
- Caminho gráfico Native/Enhanced preservando efeitos e o estado único.

Todas são **metas, não funcionalidades implementadas**. Consulte [arquitetura](docs/architecture.md), [AGENTS.md](AGENTS.md) e [avisos de terceiros](THIRD_PARTY_NOTICES.md).

## Licença e conteúdo original

Código próprio: **BSD-3-Clause**. A integração de hardware usa [ares](https://github.com/ares-emulator/ares) sob licença ISC e avisos adicionais documentados. PicoDrive, Genesis Plus GX, segagenesisrecomp e genrecomp servem somente como referências técnicas; não são código incorporado do projeto.

**Não distribuímos ROMs, BIOS, firmware, saves, traduções de jogos proprietários ou RAM capturada.** Use apenas conteúdo obtido de maneira autorizada. Projeto independente, sem afiliação ou endosso da Sega.
