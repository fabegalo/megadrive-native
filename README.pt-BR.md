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
> **Projeto experimental de pesquisa.** Golden Axe já foi executado pelo pipeline AOT nativo no Windows x64, com gráficos, áudio e teclado observados. Isso **não certifica compatibilidade geral, precisão integral nem todos os jogos**. Mega-CD e 32X são objetivos futuros. Nenhuma ROM, BIOS ou firmware é distribuído.

## O que é?

O **megadrive-native** executa código original de cartuchos **Sega Mega Drive / Genesis** em PCs, utilizando **recompilação estática antecipada (AOT)** dos processadores Motorola 68000 e Z80 para código nativo.

Um runtime compartilhado mantém memória, barramentos, temporização, DMA, interrupções, VDP, áudio FM/PSG e controles. Não é um port individual para cada jogo. O Mega Drive tradicional **não tem dashboard**: inicia o cartucho. No futuro, o Mega-CD deverá executar sua **BIOS e interface originais**, sem telas inventadas.

O projeto segue as sete fronteiras lógicas de [x360-native](https://github.com/fabegalo/x360-native), [ps2-native](https://github.com/fabegalo/ps2-native), [ps3-native](https://github.com/fabegalo/ps3-native) e [xone-native](https://github.com/fabegalo/xone-native), com hardware e implementação específicos do Mega Drive.

## Estado atual

| Área | Implementação e evidência | Ainda não validado |
| --- | --- | --- |
| **Perfil** | Mega Drive base NTSC-U, sem TMSS | PAL, TMSS, modelos e revisões diferentes |
| **CPU** | Código 68000 e Z80 preparado offline, operações nativas e variantes de RAM verificadas | Todos os cartuchos, código automodificável e bancos dinâmicos genéricos |
| **Vídeo/áudio** | VDP em software, FM/PSG e saída no host usando hardware [ares](https://github.com/ares-emulator/ares) fixado (ISC) | Paridade integral com console físico |
| **Entrada** | Teclado e adaptador Windows XInput | Controle físico e outras plataformas |
| **Conteúdo** | Importação de ROM somente leitura, SHA-256 e cache AOT | Saves SRAM/EEPROM |
| **Expansões** | Arquitetura prevista | Mega-CD, 32X, CD+32X, SVP e arcade |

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

Para essas duas CPUs, **não há fallback interpretado ou JIT**: endereços ou variantes não preparados causam uma parada explícita. Quando o runtime identifica código novo em RAM, ele pode registrar uma imagem local para **preparação offline posterior**; isso não garante que qualquer jogo será compatível.

## Compilação e uso

**Ambiente inicial:** Windows x64. Requisitos: Git, CMake 3.24+, Ninja, Clang/clang-cl C++20, Python 3.10+, Windows SDK e bibliotecas MSVC. Inicie um terminal C++ x64 com essas ferramentas configuradas.

```powershell
git clone --recurse-submodules https://github.com/fabegalo/megadrive-native.git
cd megadrive-native
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=clang-cl -DCMAKE_CXX_COMPILER=clang-cl
cmake --build build --target mdn-codegen --parallel 4
ctest --test-dir build --output-on-failure

python scripts/megadrive.py import "content/roms/mega-drive/your-game.md"
python scripts/megadrive.py play "content/roms/mega-drive/your-game.md"
```

Use **suas próprias ROMs originais obtidas legalmente**, em formato bruto `.md`, `.gen` ou `.bin`. O importador inicial aceita imagens pares de **512 bytes a 4 MiB**, com cabeçalho SEGA; arquivos SMD, compactados e sistemas de expansão ainda não têm suporte de execução nessa interface.

### Organização dos arquivos locais

| Pasta | Conteúdo | Suporte |
| --- | --- | --- |
| `content/roms/mega-drive/` | Cartuchos Mega Drive / Genesis | Inicial |
| `content/roms/32x/` | Cartuchos 32X | Futuro |
| `content/discs/mega-cd/<nome do disco>/` | CUE e faixas de CD correspondentes | Futuro |
| `content/bios/mega-cd/` | BIOS original própria, por região/modelo | Futuro |

As pastas podem ser criadas após o clone; os originais não são modificados. Resultados compilados e diagnósticos ficam em `.local/` e outras pastas locais ignoradas.

Para uma execução delimitada, use as opções `--headless --frames 600`. No modo interativo, feche a janela ou pressione **Escape**. **Setas** movem; **Z/X/C** correspondem a A/B/C; **Enter** é Start. O adaptador inclui XInput para controle 1, mas seu comportamento com controle físico ainda exige validação.

Um `AOT_MISS` retorna código **3**. A imagem de RAM pode ser encontrada em `.local/discovery/<SHA-256 da ROM>/` para preparação offline e nova execução. `last-frame.ppm`, `last-audio.wav` (até 10 s de PCM estéreo a 48 kHz) e `session-result.json` são diagnósticos **locais**, não distribuídos.

### Teste de integração

```powershell
python tests/native_smoke.py build/mdn-machine.exe "content/roms/mega-drive/your-game.md"
```

Valida execução nativa real, frames, PCM, recusa de ROM modificada e preservação da original. **Não certifica fidelidade ao hardware real**.

## Próximos objetivos

- Ampliar a compatibilidade com jogos diferentes e novas revisões de hardware.
- Melhorar compilação de blocos AOT, código em RAM, bancos de memória e cache.
- Implementar saves SRAM/EEPROM e validar controles físicos.
- **Mega-CD:** segundo 68000, BIOS original, CD Player, memória de backup, CDD/CDC e PCM/CDDA.
- **32X:** dois SH-2, VDP adicional, PWM e sincronização, além do perfil combinado Mega-CD + 32X.
- SVP, revisões regionais, Nomad, CDX, Wondermega, Mega-Tech, Mega Play e outras variantes verificadas.
- Adaptadores Windows adicionais, Linux x64 e macOS Apple Silicon.
- Caminho gráfico Native/Enhanced preservando efeitos e o estado único.

Todas são **metas, não funcionalidades implementadas**. Consulte [arquitetura](docs/architecture.md), [AGENTS.md](AGENTS.md) e [avisos de terceiros](THIRD_PARTY_NOTICES.md).

## Licença e conteúdo original

Código próprio: **BSD-3-Clause**. A integração de hardware usa [ares](https://github.com/ares-emulator/ares) sob licença ISC e avisos adicionais documentados. PicoDrive, Genesis Plus GX, segagenesisrecomp e genrecomp servem somente como referências técnicas; não são código incorporado do projeto.

**Não distribuímos ROMs, BIOS, firmware, saves, traduções de jogos proprietários ou RAM capturada.** Use apenas conteúdo obtido de maneira autorizada. Projeto independente, sem afiliação ou endosso da Sega.
