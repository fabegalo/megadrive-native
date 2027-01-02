# megadrive-native

[English](README.md) · [Tutorial](https://fabegalo.github.io/native-projects/pt-br/tutorials/#megadrive-native) · [Downloads](https://github.com/fabegalo/megadrive-native/releases)

Prepare cartuchos de Mega Drive (Genesis) e 32X ou discos de Mega-CD offline e execute o código nativamente no computador.

<p align="center">
  <img src="docs/assets/golden-axe.png" width="320" height="240" alt="Guerreiro com espada na trilha da floresta em Golden Axe" />
  <img src="docs/launcher-library.png" width="380" alt="Biblioteca do launcher com as capas de Golden Axe, Mortal Kombat II e Sonic CD" /><br />
  <sub>Golden Axe · Cena do jogo e biblioteca do launcher no Windows antes da preparação.</sub>
</p>

## Download e instalação

1. Baixe o [pacote para Windows](https://github.com/fabegalo/megadrive-native/releases), compare o SHA-256 com o valor publicado e extraia o arquivo para uma pasta sua. Os binários não têm assinatura digital.
2. Abra o megadrive-native.exe. O pacote inclui Python, CMake e Ninja. A primeira preparação baixa e verifica o LLVM 23.1.7 no Windows. Ao preparar o primeiro jogo, confirme a configuração dos componentes Microsoft que faltarem. A sessão requer uma saída de áudio.
3. Em **Biblioteca**, adicione seu cartucho descompactado `.md`, `.gen`, `.bin` ou `.32x`, ou um arquivo `.cue` com as faixas `BINARY`. Para Mega-CD e 32X, adicione os arquivos de inicialização do seu aparelho em **BIOS**. Jogos e firmware não acompanham o pacote.
4. Clique em **Preparar** e depois em **Jogar**. A primeira compilação pode levar alguns minutos. Escolha o controle de três ou seis botões em **Configurações → Controles**. Feche a janela da sessão para gravar os dados salvos.

O launcher busca as capas que faltam no Libretro e as guarda para uso offline. Imagens locais têm prioridade. Você pode desativar os downloads em **Configurações**. No Mega-CD, use o nome regional do catálogo no arquivo CUE.

**RetroAchievements** é opcional no launcher para Windows, Linux e macOS. Entre em **Configurações → RetroAchievements → Conta** para usar o modo casual em cartuchos compatíveis. A preparação já inclui a biblioteca.

## Compatibilidade por sistema

| Sistema | O que você precisa | Resultados no Windows x64 |
| --- | --- | --- |
| Mega Drive / Genesis | Cartuchos comuns dispensam BIOS | *Golden Axe* (World, Rev A) rodou no perfil NTSC-U. |
| Mega-CD / Sega CD | BIOS original de 128 KiB do Model 1, da mesma região do disco | As versões EUA 1.10, Japão 1.00p e Europa 1.00 iniciaram. *Sonic CD* ainda para na primeira execução. |
| 32X | ROM de vetores do 68000 (256 bytes) e as duas ROMs de inicialização dos SH-2 (2 KiB master, 1 KiB slave) na mesma pasta | *Mortal Kombat II* chegou à luta e respondeu aos comandos. O pacote portátil rodou abaixo de 60 fps. |

Campanhas completas e controles físicos ainda precisam de validação. Windows ARM64, Linux e macOS não têm validação interativa equivalente. Veja os [perfis](docs/architecture.md#profiles-and-expansion-plan) e os [resultados dos testes](docs/architecture.md#validation-and-provenance).

<details>
<summary>Interrupções, dados salvos e atualizações</summary>

- **AOT_MISS** indica que a sessão encontrou código ainda não preparado. Clique em **Preparar** novamente e tente outra vez. Alguns jogos exigem mais de uma passagem. Não há compilação durante o jogo.
- Para *Sonic CD*, inicie a BIOS sem disco e inicialize a memória de backup **nova** no menu. Formatar uma memória já usada apaga os dados salvos.
- Em **Dados salvos**, exporte ou importe SRAM, EEPROM ou memória de backup. A importação exige o mesmo tamanho e mantém uma cópia `.bak`. No Windows, o pacote usa `%LOCALAPPDATA%\megadrive-native`, a menos que você defina `MDN_DATA_DIR`. Consulte **Sobre** para verificar atualizações e extraia cada versão em uma pasta separada.

</details>

## Compilação a partir do código

<details>
<summary>Windows x64 · ferramentas e comandos</summary>

Use o terminal de desenvolvedor x64 com Git, Python 3.10+, Ninja, Windows SDK e bibliotecas do MSVC. O script de preparação verifica o CMake 4.5.2 e o CTest. O CMake baixa e verifica o LLVM 23.1.7 automaticamente. O launcher desktop é opcional.

```powershell
git clone --recurse-submodules https://github.com/fabegalo/megadrive-native.git
cd megadrive-native
$tools = python scripts/bootstrap_cmake.py
if ($LASTEXITCODE) { throw "CMake bootstrap failed" }
& "$tools/cmake" -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
& "$tools/cmake" --build build --parallel 3
& "$tools/ctest" --test-dir build --output-on-failure
python scripts/megadrive.py import "game.md"
python scripts/megadrive.py play "game.md"
```

Use o caminho do seu arquivo. Consulte `python scripts/megadrive.py --help` para ver os demais perfis e opções.

Para compilar com RetroAchievements, instale o [SDK opcional](https://github.com/fabegalo/native-achievements/tree/42862c413ccb1176c8495c46a29fd45ae7f65c5a), configure o CMake com `-DNativeAchievements_DIR=<pasta do SDK>` e entre na conta em Configurações. O modo casual funciona com cartuchos compatíveis. Ficam de fora Mega-CD, 32X e SRAM.

</details>

## Créditos e licença

[Arquitetura](docs/architecture.md) · Hardware baseado no [ares](https://github.com/ares-emulator/ares) · [BSD-3-Clause](LICENSE) · [Avisos de terceiros](THIRD_PARTY_NOTICES.md)

Projeto independente, sem vínculo com a SEGA.
