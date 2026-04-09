# portapack-hackrf

**NOTE: This original firmware for the PortaPack H1 was forked into the [Mayhem project](https://github.com/eried/portapack-mayhem), which is now far more interesting and active. I recommend you use that firmware for all your PortaPacking needs. This repository is hereby archived.**

The PortaPack H1 makes the [HackRF One software-defined radio](http://greatscottgadgets.com/hackrf/) portable. It adds an LCD touchscreen, user interface navigation controls, audio output and input, micro SD card slot, 2.5 PPM crystal oscillator, and real-time clock battery backup. The PortaPack firmware provides a user interface and necessary signal processing to do many useful things without a computer.

Visit the [wiki](https://github.com/sharebrained/portapack-hackrf/wiki) for more details.

Hardware was once available from [ShareBrained Technology](http://sharebrained.com/). But now there are many manufacturers, vendors, and variations of this open-source hardware. I have not used any of them myself, so can't offer any specific recommendations.

![PortaPack H1 in operation](https://raw.github.com/sharebrained/portapack-hackrf/master/doc/images/hardware/portapack_h1_operating.jpg)
![PortaPack H1 kit components](https://raw.github.com/sharebrained/portapack-hackrf/master/doc/images/hardware/portapack_h1_parts.jpg)

# License

Except where specified in subdirectories of this project, all work is offered under the following license:

Copyright (C) 2013-2019 Jared Boone, ShareBrained Technology, Inc.

This program is free software; you can redistribute it and/or
modify it under the terms of the GNU General Public License
as published by the Free Software Foundation; either version 2
of the License, or (at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program; if not, write to the Free Software
Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA
02110-1301, USA.

# Contact

Jared Boone <jared@sharebrained.com>

ShareBrained Technology, Inc.

<http://www.sharebrained.com/>

The latest version of this repository can be found at
https://github.com/sharebrained/portapack-hackrf/

# Python HackRF spectrum analyzer (host)

If you want a quick spectrum view on macOS with a HackRF connected to your computer, you can use `tools/hackrf_spectrum_analyzer.py`.

Example setup on macOS:

```bash
brew install soapysdr soapyhackrf
python3 -m pip install numpy matplotlib
python3 tools/hackrf_spectrum_analyzer.py --freq 915000000 --sample-rate 10000000
```

You can tune center frequency (`--freq`), sample rate (`--sample-rate`), FFT size (`--fft`), and HackRF gains (`--lna`, `--vga`).

## Guida semplice (neofita) - macOS + HackRF

Se sei alle prime armi, segui questi passi nell'ordine:

1. **Installa Homebrew** (se non lo hai):
   ```bash
   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
   ```
2. **Installa i driver/librerie HackRF via SoapySDR**:
   ```bash
   brew install soapysdr soapyhackrf
   ```
3. **Installa Python 3** (se manca) e le librerie Python:
   ```bash
   brew install python
   python3 -m pip install --upgrade pip
   python3 -m pip install numpy matplotlib
   ```
4. **Collega HackRF via USB** e verifica che sia visto dal sistema:
   ```bash
   SoapySDRUtil --find
   ```
   Se tutto è ok, dovresti vedere un dispositivo con driver `hackrf`.
5. **Avvia l'analizzatore di spettro**:
   ```bash
   python3 tools/hackrf_spectrum_analyzer.py --freq 433920000 --sample-rate 10000000
   ```
6. **Cosa vedrai**: una finestra con il grafico dello spettro RF in tempo reale.
   - Asse X = frequenza (MHz)
   - Asse Y = potenza (dBFS)
7. **Come cambiare frequenza**:
   - 868 MHz: `--freq 868000000`
   - 915 MHz: `--freq 915000000`
   - FM broadcast (~100 MHz): `--freq 100000000`

Comando di esempio completo:

```bash
python3 tools/hackrf_spectrum_analyzer.py --freq 915000000 --sample-rate 10000000 --fft 4096 --lna 24 --vga 20
```

### Anteprima senza HackRF (modalità demo)

Se vuoi vedere una preview del programma anche senza collegare la radio:

```bash
cd /percorso/della/cartella/portapack-hackrf
python3 tools/hackrf_spectrum_analyzer.py --demo
```

Se vuoi salvare un'immagine dell'anteprima:

```bash
cd /percorso/della/cartella/portapack-hackrf
python3 tools/hackrf_spectrum_analyzer.py --demo --save-preview preview.png
```

### Controlli live nella finestra (modalità reale HackRF)

Quando avvii senza `--demo`, la finestra include:

- **Spettro live** (linea azzurra)
- **Waterfall** (storico nel tempo, come video)
- **Freq (MHz)**: casella testo per cambiare frequenza in tempo reale
- **Pause / Resume**
- **Reset Max**
- **Max Hold** on/off

Se vedi l'errore `No such file or directory`, significa che non sei nella cartella del repository.
Controlla dove hai clonato/scaricato il progetto, entra in quella cartella e rilancia il comando.

### Se hai solo il file `.py` sulla Scrivania (senza repository completo)

Se hai scaricato/salvato soltanto `hackrf_spectrum_analyzer.py`, fai così:

1. Apri **Terminale**.
2. Vai in Scrivania:
   ```bash
   cd ~/Desktop
   ```
3. Crea la cartella `tools`:
   ```bash
   mkdir -p tools
   ```
4. Sposta (o rinomina) il file dentro `tools`:
   ```bash
   mv hackrf_spectrum_analyzer.py tools/
   ```
5. Verifica che il file esista davvero:
   ```bash
   ls -l tools/hackrf_spectrum_analyzer.py
   ```
6. Avvia la demo:
   ```bash
   python3 tools/hackrf_spectrum_analyzer.py --demo
   ```

Per distinguerlo da altre versioni, puoi salvarlo con un nome diverso, ad esempio:

```bash
mv ~/Desktop/tools/hackrf_spectrum_analyzer.py ~/Desktop/tools/hackrf_spectrum_analyzer_live.py
python3 ~/Desktop/tools/hackrf_spectrum_analyzer_live.py --help
python3 ~/Desktop/tools/hackrf_spectrum_analyzer_live.py --demo
```

Se vedi ancora la stessa schermata di prima, controlla:

```bash
python3 ~/Desktop/tools/hackrf_spectrum_analyzer_live.py --version
python3 ~/Desktop/tools/hackrf_spectrum_analyzer_live.py --help
```

All'avvio il programma stampa anche il percorso del file `.py` in uso e se è in modalità `DEMO` o `REALE`.

Se compare `error: unrecognized arguments: --demo`, il file è una versione vecchia.
**Attenzione:** se scarichi con `curl` e poi vedi `404: Not Found` dentro il file, significa
che hai salvato una pagina di errore al posto dello script Python.

In quel caso:

```bash
cd ~/Desktop
rm -f tools/hackrf_spectrum_analyzer.py
mkdir -p tools
# copia il file corretto dentro ~/Desktop/tools/
# (oppure riclona il repository che contiene questo script)
python3 tools/hackrf_spectrum_analyzer.py --help
python3 tools/hackrf_spectrum_analyzer.py --demo
```
