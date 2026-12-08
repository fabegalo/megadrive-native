<div align="center">

<img src="docs/assets/megadrive-native-banner.webp" alt="megadrive-native — código de 16 bits, futuro nativo" width="100%" />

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

## Estado atual

| Área | Implementação e evidência | Ainda não validado |
| --- | --- | --- |
| **Perfil** | Mega Drive base e 32X NTSC-U, Mega-CD NTSC-U/NTSC-J/PAL, sem TMSS; BIOS USA 1.10 validada, Japão 1.00p e Europa 1.00 headless | PAL, TMSS, modelos e revisões diferentes |
| **CPU** | 68000 principal, segundo 68000, Z80 e dois SH-2 preparados offline; Word RAM linear com propriedade/bancos e variantes verificadas | Todos os cartuchos/CDs, código cell/dot e bancos dinâmicos genéricos |
| **Vídeo/áudio** | VDP original e adicional do 32X em software, FM/PSG, PCM, CD-DA e PWM usando hardware [ares](https://github.com/ares-emulator/ares) fixado (ISC) | Paridade integral com console físico |
| **Entrada** | Teclado e adaptador Windows XInput | Controle físico e outras plataformas |
| **Conteúdo** | ROM/BIOS somente leitura, CUE/BINARY, SHA-256, cache AOT e RAM de backup Mega-CD persistente | Saves SRAM/EEPROM dos cartuchos |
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
físicos, discos e revisões Model 2/CDX dessas regiões não foram qualificados.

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

## Compilação e uso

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
  a menos que você escolha outra.
- **Preparar / Jogar** executam `megadrive.py prepare|play` com a BIOS ou a pasta do 32X
  selecionada e o diretório de build configurado (Configurações), mostrando as etapas e a
  saída da CLI. Uma parada em código não preparado é informada como tal. Jogar exige Windows x64.
- A biblioteca e as configurações ficam em `.local/launcher/`. Remover uma entrada nunca apaga arquivos.

Com Qt 6.4+ em `CMAKE_PREFIX_PATH`, o build do projeto o inclui (`MDN_LAUNCHER=AUTO`, o padrão,
o ignora sem Qt; `ON` exige Qt e `OFF` o omite). Também é possível compilá-lo sozinho; no Windows,
o windeployqt copia o runtime do Qt para junto do executável:

```sh
cmake -S launcher -B build/launcher -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH=<Qt>/msvc2022_64
cmake --build build/launcher
ctest --test-dir build/launcher --output-on-failure
```

Os testes importam apenas arquivos sintéticos e controlam a janela real em modo offscreen.

Use **suas próprias ROMs originais obtidas legalmente**, em formato bruto `.md`, `.gen` ou `.bin`. O importador de cartuchos aceita imagens pares de **512 bytes a 4 MiB**, com cabeçalho SEGA; SMD e compactados ainda não têm suporte de execução nessa interface. Mega-CD e 32X usam perfis próprios.

### Organização dos arquivos locais

| Pasta | Conteúdo | Suporte |
| --- | --- | --- |
| `content/roms/mega-drive/` | Cartuchos Mega Drive / Genesis | Inicial |
| `content/roms/32x/` | Cartuchos 32X | Perfil experimental `32x-ntsc-u` |
| `content/discs/mega-cd/<nome do disco>/` | CUE e faixas BINARY correspondentes | CD Player/CD-DA experimental; jogos pendentes |
| `content/bios/mega-cd/` | BIOS original própria, por região/modelo | USA 1.10 validada; Japão 1.00p e Europa 1.00 headless |
| `content/bios/32x/` | BIOS originais 68000, SH-2 master e SH-2 slave | Perfil experimental 32X |

As pastas podem ser criadas após o clone; os originais não são modificados. Resultados compilados e diagnósticos ficam em `.local/` e outras pastas locais ignoradas.

Para uma execução delimitada, use as opções `--headless --frames 600`. No modo interativo, feche a janela pelo **X** ou **Alt+F4**; Escape não encerra mais a sessão. **Setas** movem; **Z/X/C** correspondem a A/B/C; **Enter** é Start. O adaptador inclui XInput para controle 1, mas seu comportamento com controle físico ainda exige validação.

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
rejeita bytes invertidos, Model 2/CDX, Wondermega/X'Eye e LaserActive. A qualificação
completa é da versão USA 1.10; Japão 1.00p e Europa 1.00 estão qualificadas só headless. **Z/X/C** abre o
CD Player; **Enter** também funciona sem disco. Selecione **OPTION** para memória.
**F1** aciona Reset. A memória interna fica em `.local/state/<perfil>/backup.ram`,
separada do cache AOT. Começa apagada; a própria BIOS faz a formatação. Saves com
tamanho incorreto são preservados e recusados; a gravação usa substituição atômica.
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
- Implementar saves SRAM/EEPROM e validar controles físicos.
- **Mega-CD:** ampliar a cobertura do Sonic CD e outros jogos, código cell/dot, bancos e revisões, e precisão de CDD/CDC, PCM/CDDA e temporização.
- **32X:** qualificar outros cartuchos e revisões; o perfil combinado Mega-CD + 32X continua pendente.
- SVP, revisões regionais, Nomad, CDX, Wondermega, Mega-Tech, Mega Play e outras variantes verificadas.
- Adaptadores Windows adicionais, Linux x64 e macOS Apple Silicon.
- Caminho gráfico Native/Enhanced preservando efeitos e o estado único.

Todas são **metas, não funcionalidades implementadas**. Consulte [arquitetura](docs/architecture.md), [AGENTS.md](AGENTS.md) e [avisos de terceiros](THIRD_PARTY_NOTICES.md).

## Licença e conteúdo original

Código próprio: **BSD-3-Clause**. A integração de hardware usa [ares](https://github.com/ares-emulator/ares) sob licença ISC e avisos adicionais documentados. PicoDrive, Genesis Plus GX, segagenesisrecomp e genrecomp servem somente como referências técnicas; não são código incorporado do projeto.

**Não distribuímos ROMs, BIOS, firmware, saves, traduções de jogos proprietários ou RAM capturada.** Use apenas conteúdo obtido de maneira autorizada. Projeto independente, sem afiliação ou endosso da Sega.
