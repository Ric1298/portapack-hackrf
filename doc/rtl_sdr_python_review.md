# Revisione tecnica del codice RTL-SDR (Python/PyQt5)

Questa nota riassume i punti principali emersi dall’analisi del codice fornito (viewer spettrale HI/OH con `rtlsdr`, `PyQt5`, `pyqtgraph`).

## Dove trovare/scaricare questo file

- Nel repository: `doc/rtl_sdr_python_review.md`
- Da terminale locale puoi copiarlo dove vuoi, ad esempio:
  - `cp doc/rtl_sdr_python_review.md ~/Downloads/`
- Se sei alle prime armi, ecco i passi semplici:
  1. Apri la cartella del progetto `portapack-hackrf`.
  2. Entra nella cartella `doc`.
  3. Cerca il file `rtl_sdr_python_review.md`.
  4. Aprilo con un editor di testo (ad esempio VS Code o Blocco Note).
- Percorsi tipici:
  - Linux/macOS: `/workspace/portapack-hackrf/doc/rtl_sdr_python_review.md`
  - Windows (se usi una copia locale): `C:\\...\\portapack-hackrf\\doc\\rtl_sdr_python_review.md`

## Valutazione generale

Il codice è complessivamente ben strutturato per un’app desktop real-time:
- buona separazione tra acquisizione (`SDRWorker`) e GUI;
- protezioni base con lock/thread;
- pipeline DSP chiara (`raw` -> `long` -> baseline -> `corrected`);
- UX ricca (preset, pin, autosave, zoom, metriche).

## Problemi prioritari (da correggere)

### 1) Uso di annotazioni `str | float` incompatibile con Python < 3.10

Nel codice sono presenti varie annotazioni in stile PEP 604 (`str | float`). Se l’ambiente usa Python 3.9 (molto comune su distro stabili), l’app non parte.

**Suggerimento:** usare `Union[str, float]` o imporre esplicitamente Python >= 3.10.

### 2) Potenziale uso non thread-safe di `enable_dc_excision`

`enable_dc_excision` viene letto in `compute_frame()` (thread worker) e scritto dai callback GUI (`on_view_settings_changed`). In CPython assegnare bool è atomico, ma resta una race logica tra frame consecutivi.

**Suggerimento:** proteggere i flag runtime con lock dedicato o copiarli in snapshot locale nel worker prima dell’elaborazione.

### 3) Riconfigurazione SDR: ricreazione completa del device senza backoff

`reconfigure_sdr_safely()` chiude e ricrea sempre `RtlSdr()`. In presenza di USB instabile si rischiano errori intermittenti consecutivi senza ritardo/ritentativi.

**Suggerimento:** aggiungere 1–2 retry con piccolo sleep e messaggio più esplicito.

### 4) Autosave: coda corta (`maxsize=2`) con possibile perdita dati frequente

La scelta è comprensibile per non bloccare UI, ma con storage lento il drop (`autosave_drops`) può crescere rapidamente.

**Suggerimento:**
- aumentare coda (es. 8);
- priorità a CSV spettro rispetto pin;
- loggare il motivo del drop almeno ogni N eventi.

### 5) Soppressione silenziosa delle eccezioni in salvataggi asincroni

In `CSVAutosaveWorker.run()` gli errori di I/O vengono ignorati (`except Exception: pass`).

**Suggerimento:** tracciare almeno su stderr/file log per diagnosi.

## Problemi medi

### 6) `compute_hi_metrics()` su baseline corretta ma senza guardrail di validità fisica

La metrica è robusta numericamente (MAD), ma può diventare poco significativa con RFI stretta o banda non centrata sul target.

**Suggerimento:** esporre indicatori di qualità (es. numero bin validi, saturazione, outlier ratio).

### 7) `setData()` completo ad ogni tick su 3 grafici

Per FFT 2048 è accettabile, ma a rate alti e hardware debole può impattare.

**Suggerimento:** valutare throttling dinamico o refresh glow meno frequente (già parzialmente fatto).

### 8) Minor bug UX: reset vista forza opzioni senza conferma

`reset_view()` reimposta checkbox e zoom, utile ma “distruttivo” per sessioni lunghe.

**Suggerimento:** aggiungere toast/undo o un reset parziale.

## Migliorie consigliate (ordine pratico)

1. Rendere esplicito il requisito Python (>=3.10) nel README o compatibilità 3.9.
2. Aggiungere logging minimo per errori autosave e SDR.
3. Inserire retry controllato nella riapertura `RtlSdr`.
4. Introdurre snapshot atomico dei flag di processing nel worker.
5. Migliorare telemetria qualità segnale (validità metrica HI/OH).

## Esempi patch mirate

### A) Logging errori autosave

```python
except Exception as e:
    print(f"[autosave] errore {job_type}: {e}", file=sys.stderr)
```

### B) Snapshot flag in worker

```python
with self.app.data_lock:
    dc_excision_enabled = self.app.enable_dc_excision
payload = self.app.compute_frame(samples, dc_excision_enabled)
```

### C) Retry riapertura SDR

```python
for attempt in range(3):
    try:
        self.sdr = RtlSdr()
        break
    except Exception:
        if attempt == 2:
            raise
        time.sleep(0.2)
```

## Conclusione

L’architettura è solida e già sopra la media per uno strumento SDR desktop “single-file”. I rischi principali sono nella robustezza operativa (error handling/logging/reconfigure) più che negli algoritmi DSP di base.

## Modifiche consigliate subito (checklist pratica)

Se vuoi intervenire in modo efficace senza riscrivere tutto, ti consiglio questo ordine:

1. **Aggiungi logging minimo** (non lasciare `except: pass` nei worker).
2. **Metti retry su init SDR** (`RtlSdr()`) durante la riconfigurazione.
3. **Evita race leggere sui flag UI/worker** con snapshot protetto.
4. **Rendi autosave meno fragile** (coda più ampia + policy drop chiara).
5. **Dichiara versione Python supportata** (3.10+ oppure compatibilità 3.9).

### Patch 1 — logging errori autosave (impatto alto, rischio basso)

Obiettivo: capire perché salvataggi falliscono in campo.

```python
import traceback

...
            except Exception as e:
                print(f"[autosave] errore job={job_type}: {e}", file=sys.stderr)
                traceback.print_exc()
```

### Patch 2 — retry in reconfigure SDR (impatto alto)

Obiettivo: ridurre errori sporadici USB/tuner.

```python
def _open_sdr_with_retry(self, retries: int = 3, delay_s: float = 0.25) -> RtlSdr:
    last_exc = None
    for attempt in range(retries):
        try:
            return RtlSdr()
        except Exception as e:
            last_exc = e
            if attempt < retries - 1:
                time.sleep(delay_s)
    raise RuntimeError(f"Impossibile inizializzare RTL-SDR dopo {retries} tentativi: {last_exc}")
```

Poi usa questa funzione in `reconfigure_sdr_safely()` al posto di `self.sdr = RtlSdr()`.

### Patch 3 — snapshot thread-safe dei flag elaborazione

Obiettivo: evitare inconsistenze frame-to-frame quando l’utente cambia opzioni.

```python
# nel worker, prima di compute_frame
with self.app.data_lock:
    dc_excision_enabled = bool(self.app.enable_dc_excision)

payload = self.app.compute_frame(samples, dc_excision_enabled)
```

E cambia la firma:

```python
def compute_frame(self, samples: np.ndarray, dc_excision_enabled: bool) -> Dict[str, np.ndarray]:
    ...
    if dc_excision_enabled:
        ...
```

### Patch 4 — autosave queue e strategia drop

Obiettivo: meno perdita dati durante I/O lento.

```python
self.jobs: "queue.Queue[Tuple[str, Any]]" = queue.Queue(maxsize=8)
```

E, opzionale: se la coda è piena, scarta prima job `pins` vecchi e preserva `csv`.

### Patch 5 — compatibilità Python esplicita

Se vuoi restare su Python 3.9, sostituisci `str | float` con:

```python
from typing import Union
gain: Union[str, float] = "auto"
```

Se resti su 3.10+, dichiaralo chiaramente in README/requirements.

## Mini roadmap (2 ore, 1 giorno, 1 settimana)

- **~2 ore:** patch 1 + patch 2 + dichiarazione versione Python.
- **~1 giorno:** patch 3 + patch 4 + test con stress I/O.
- **~1 settimana:** metriche qualità segnale più robuste (validità SNR/area in presenza di RFI).
