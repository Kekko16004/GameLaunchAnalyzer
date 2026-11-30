# Fasi 7 e 7B: focus group a ondate, critiche (simulate e reali), pre-mortem

Il focus group qui è un **processo ripetibile**, non un'analisi unica:

- **Ondata 1 si esegue presto**, subito dopo l'audit (Fase 3), prima di piattaforme, prezzo, store e creator: i problemi del prodotto vanno visti quando costa poco correggerli.
- A fine ondata c'è la **segnalazione problemi** all'utente (7.4).
- Un'**ondata successiva parte solo quando l'utente dà l'ok** (7.5), con gli stessi tester, per vedere come cambiano opinioni e problemi nel tempo (delta e timeline).

Due insiemi di critiche restano **separati e poi incrociati**: **Sezione A** (simulate, dal panel) e **Sezione B** (reali, da recensioni e discussioni vere dei comparabili).

**Dichiarazione metodologica obbligatoria** (in testa a `05-focusgroup.md` e a ogni report d'ondata): i tester della Sezione A non hanno giocato; hanno giudicato da documenti, codice, capsule, screenshot, video e dall'audit della build. Sono opinioni simulate con rigore euristico, non dati di mercato né statistica. La Sezione B è fatta di fonti reali.

## File

```
launch/05-focusgroup.md            sintesi viva: ultima ondata, convergenza, dealbreaker, link alla timeline
launch/05a-critiche-simulate.md    top critiche dell'ultima ondata (lo storico sta in fg/waves/)
launch/05b-critiche-reali.md       Sezione B
launch/fg/roster.json, roster.md   tester con ID stabili (mai modificati)
launch/fg/waves/wNN-brief.md       cosa si valuta, domande ai tester, uscite (Passo 0)
launch/fg/waves/wNN-mappa-gioco.md, wNN-schermate.md, wNN-runs.md, wNN-mercato.md,
                 wNN-proposte-gameplay.md, wNN-limite-beta.md   preparazione dell'ondata (Passo 0)
launch/fg/waves/wNN-evidence.md    cosa ha visto il panel in quell'ondata
launch/fg/waves/wNN-group-a.md, wNN-group-b.md   giudizi dei due gruppi
launch/fg/waves/wNN-AAAA-MM-GG.json   dati dell'ondata (input di fg_waves.py)
launch/fg/waves/wNN-debate.md      dibattito della giuria
launch/fg/waves/wNN-report.md      report strutturato dell'ondata
launch/fg/waves/wNN-sintesi.md     sintesi per il proprietario, in italiano semplice (risposte alle domande, proposte, limite della demo)
launch/fg/waves/wNN-delta.md       confronto con l'ondata precedente (da N = 2)
launch/fg/timeline.md, timeline.csv   andamento di tutte le ondate
```

---

## 7.0 Casting: roster, regole di diversità, osservabilità

### Composizione
- **Default 54 tester** = 2 gruppi indipendenti (A e B) da 27, ciascuno con 3 coorti da 9. **Rapida: 24** (2×12). Se l'utente chiede un altro numero scala mantenendo le coorti e dichiara che oltre una certa soglia si guadagna diversità di opinioni, non precisione statistica.
- **Le coorti vengono dal playbook** (3 per gruppo). Gruppo A = pubblico core ed esperti; Gruppo B = scoperta, casual e attrito di mercato.

### Genera il roster (`roster.py`)
```bash
python3 <skill>/scripts/research/roster.py \
  --cohorts-a "veterani con centinaia di ore;min-maxer di sinergie;critici di bilanciamento" \
  --cohorts-b "casual del 'ancora una run';scroller di clip;cacciatori di valore" \
  --seed <slug-del-gioco> -o launch/fg/roster.json --md launch/fg/roster.md
```
Per ogni ID lo script fissa: coorte, nome fittizio, età, ore nel genere, **livello** (principiante / intermedio / esperto), **personalità** (scettico, entusiasta, meticoloso, impaziente, schietto, analitico, pacato, ironico), **stile di parola** (concisa, prolissa, tecnica, colloquiale, diretta), dispositivo, **esigenza di accessibilità** (circa 1 su 9: daltonismo, bassa visione, schermo piccolo, una mano, vincolo motorio, luci/motion sickness, udito ridotto), sensibilità al prezzo, pazienza, canale di scoperta, lingua, pregiudizio di partenza, **bastian contrario**. In `roster.json` c'è anche la **giuria** di 10 (`jury`), scelta dagli stessi ID per coprire i ruoli obbligatori.

Tu aggiungi a mano nella colonna *Scheda* di `roster.md` gusti, giochi di riferimento e cosa fa uscire quel tester dal gioco. **ID e colonne tecniche non cambiano mai** tra ondate. Per più campione riesegui con `--per-group` più alto: gli ID esistenti restano identici, i nuovi sono in coda.

### Regole di diversità (obbligatorie)
- Almeno **un principiante assoluto**, **uno scettico** che cerca difetti, **un esperto/veterano**, **un impaziente** che esce al primo attrito, **un profilo di accessibilità**, **un bastian contrario**: la giuria li copre sempre; nei gruppi sono distribuiti dallo script.
- Mai un panel accomodante: i tester hanno punti di vista in conflitto. Se due tester condividono lo stesso giudizio con parole diverse, riscrivi il secondo con il suo angolo (stesso scopo della regola "rebalance the cast").
- **Dissenso**: almeno il 15% di ogni coorte contraddice, con motivazione, la maggioranza della propria coorte (i bastian contrari).

### Cosa possono osservare i tester
| Materiale | Cosa permette di giudicare |
|---|---|
| Screenshot, capsule, immagini | estetica, layout, leggibilità, gerarchia visiva |
| Codice, architettura, GDD | struttura e scelte tecniche, cablaggio UI; **non** il feel a runtime |
| Testo, pitch, concept | reazione concettuale, non esperienza vissuta |
| Video, clip, trailer | flusso visivo e ritmo, solo se davvero visibili |

**I tester non inventano mai feature o comportamenti non visti.** Se un dettaglio manca lo dicono ("non è chiaro cosa succede dopo questo bottone"): è un feedback valido. Il feel di gioco senza build giocabile non si valuta.

### Calibrazione anti-gentilezza
1. Il panel vede il gioco come traffico **freddo** su Steam (capsule, titolo, tag, 2 secondi): il click al primo sguardo parte da una base bassa realistica. Sopra il 50% su 54 va giustificato.
2. **Controlli = ancore vere** (7.0b): almeno 2 successi veri del genere e 1 gioco debole, giudicati alla cieca con la stessa rubrica, con la fascia attesa dalle recensioni vere. (Prima: la capsule del **comparabile di successo più vicino** e di uno **debole**.) Il loro punteggio è il righello: se il panel è generoso con ciò che non lo merita, riduci. Registra i punteggi in `controls` del file d'ondata.
   **Se esiste la calibrazione** (`~/.game-launch-strategist/calibration.json`, sezione `controls`), i controlli si prendono da lì: un **B vincente** e un **B perdente reali e recenti** (usciti negli ultimi mesi, con le loro recensioni a 90 giorni), non comparabili vecchi e famosi. Scrivi nel file d'ondata appid, nome e data della calibrazione.
3. Confronta con il comparabile reale più vicino; se il panel è più ottimista del mercato, riduci e spiega.
4. Risultati come intervalli (con N = 54 una percentuale ha circa ±13 punti di incertezza **[STIMA]**, e il campione è simulato: l'intervallo misura la diversità del panel, non il mercato).
5. Scrivi sempre: "questi numeri ordinano i problemi, non prevedono le vendite".

### 7.0b Ancore di calibrazione: giochi VERI giudicati alla cieca a ogni ondata (obbligatorio)
Un panel simulato può diventare più severo o più generoso da un'ondata all'altra senza che il gioco cambi (è successo: un'ondata ha dato 41 a CloverPit e −5,6 a The Way of the Tray, mentre CloverPit è un successo vero). Per questo il righello sono **giochi veri del genere**, sempre gli stessi:
- **Almeno 3 ancore**, fissate alla prima ondata con il metodo nuovo e poi mai cambiate: **2+ successi veri del genere** (es. per un roguelite di fisica: Balatro, CloverPit, How to Fish) e **1 gioco debole** (pochi giocatori, es. The Way of the Tray). Si scelgono tra i comparabili di `comps.csv` o con `steam_discover.py`.
- **Fascia attesa dal mercato vero**: `fg_waves.py anchor-band --positive <% positive> --reviews <numero di recensioni>` (dati dall'endpoint pubblico delle recensioni Steam, con data). Regola **[OPINIONE]**: base per diffusione (≥ 100.000 recensioni 80 · ≥ 20.000 70 · ≥ 5.000 60 · ≥ 1.000 48 · ≥ 200 32 · meno 15) + 0,6 × (% positive − 85) tra −20 e +8; fascia = centro ± 7. Esempi (2026-10-19): Balatro 97,8 % su 200.163 → 80,7-94,7; How to Fish 95,1 % su 84.187 → 69,1-83,1; CloverPit 90,1 % su 26.497 → 66,1-80,1; The Way of the Tray 80,2 % su 86 → 5,1-19,1.
- **Come si giudicano**: alla cieca, mescolate con il gioco, con lo **stesso materiale da traffico freddo** (capsule, titolo, tag, prezzo, descrizione breve, non il voto delle recensioni) e la **stessa rubrica** (7.0c). Nel JSON dell'ondata: `"anchors": [{"name", "appid", "kind": "hit|weak", "band": [lo, hi], "verdicts": {...} o "score", "rubric", "prev", "source"}]`.
- **Deriva**: se un'ancora esce dalla sua fascia **o si sposta dall'ondata prima di più di 8 punti**, l'ondata **non si pubblica**: si rigiudicano ancore e gioco con la rubrica e la guardia contro la severità (7.0e), poi `"calibration_rejudged": true`. Se resta fuori fascia, si pubblica con il punteggio normalizzato e la deriva scritta in grande. `fg_waves.py metrics --strict` esce con 3 finché la deriva non è stata rigiudicata; `wave_kit.py check` la segna ❌.
- **Normalizzazione**: `fg_waves.py` riporta **sempre due numeri**: il punteggio grezzo e quello **normalizzato sulle ancore** (mappa lineare a tratti che porta il punteggio di ogni ancora al centro della sua fascia vera; pendenza 1 oltre le ancore estreme, così gli estremi non si gonfiano; ancore giudicate fuori dal loro ordine vero si uniscono prima in un punto medio, così la mappa non si rovescia mai; con un solo punto utile resta lo spostamento medio). Il delta tra ondate si legge sul normalizzato quando la severità del panel cambia.

### 7.0c Rubrica pesata per genere (obbligatoria)
Ogni tester dà un voto da **1 a 10** a 6 dimensioni (nel JSON `"dims"`): **gameplay e feel** (`gameplay`) · **grafica, stile e audio** (`art`) · **contenuto e rigiocabilità** (`content`) · **chiarezza e UX** (`clarity`) · **prezzo e valore** (`value`) · **clip, social e co-op** (`social`). Il voto complessivo 0-100 usa i **pesi del genere**, che non sono uguali per tutti: in un horror la grafica pesa molto, in un roguelite il gameplay e la rigiocabilità.
- **Da dove vengono i pesi**: `fg_waves.py weights --genre <genere> --corpus launch/_raw/<corpus>.json` = 50 % **prior del playbook** (`scripts/research/data/rubric_weights.json`, dai pilastri di `playbooks.md` **[OPINIONE]**) + 50 % **quota dei temi nelle recensioni vere del genere** (`review_corpus.py`: temi premiati e puniti mappati sulle 6 dimensioni, per esempio `fun_addictive` e `difficulty_balance` → gameplay, `art_style` → grafica, `repetitive_shallow` → contenuto, `ui_ux_controls` → chiarezza, `price_value_length` → valore, `coop_friends` → social) **[FATTO sul campione]**. Peso minimo 0,05, somma 1.
- **Si dichiarano a ogni ondata**: nel brief (sezione "Valutazione completa") e nel JSON (`"rubric": {"genre", "weights", "source"}`).
- Esempio (physics comedy roguelite, corpus di 1.430 recensioni di 17 giochi, 2026-10-18): gameplay 0,38 · grafica 0,13 · contenuto 0,18 · chiarezza 0,08 · valore 0,10 · social 0,13.

### 7.0d Ogni ondata = valutazione COMPLETA + tema facoltativo
Ogni ondata giudica **tutto il gioco** sulla build di oggi: mappa del gioco rifatta (titolo "Ondata N"), tutte le schermate, le run a tempi, **tutto ciò che è cambiato dall'ultima ondata** (`changes-since`, citato nel brief) e le 6 dimensioni della rubrica per ogni tester. Un **tema** (difficoltà, negozio, trailer…) si aggiunge con domande e materiale in più e si scrive nel JSON (`"focus": {"theme": "..."}`), ma **non sostituisce mai** la valutazione completa: `wave_kit.py check` fallisce se mancano la sezione "Valutazione completa", i pesi, le ancore, la mappa di questa ondata, il `changes-since` nel brief o le dimensioni nei tester. Un'ondata con tema è segnata come tale in metriche, delta e timeline, e il confronto con un'ondata generale porta l'avviso "il materiale e le domande sono diversi". **Il materiale del tema non deve dire ai tester cosa pensare**: si mostrano i numeri e le alternative, non la diagnosi.

### 7.0e Guardia contro la severità: giocatori veri del genere, non critici
I tester giudicano come **giocatori veri del genere** che hanno scelto di provare il gioco, non come recensori a caccia di difetti: un difetto conta per quanto pesa davvero su chi gioca a quel genere (un roguelite può essere difficile; un gioco di fisica può essere caotico). Regole:
- prima la rubrica (6 voti), poi il verdetto; **un verdetto di 2 o più gradini più duro della propria rubrica** (rubrica ≥ 70 → atteso Wishlist, ≥ 50 → Saldi, sotto → Scorre oltre) va motivato o corretto: `fg_waves.py` elenca questi tester ("Guardia contro la severità");
- un problema già risolto, una decisione del proprietario o un contenuto pianificato non abbassano il verdetto;
- la severità si verifica sulle ancore: se i successi veri finiscono sotto la loro fascia, il panel è **troppo severo** e l'ondata si rigiudica (7.0b).

---

## 7.1 Una ondata, passo per passo

### Passo 0: preparazione dell'ondata (obbligatoria, ogni ondata)
Prima dei giudizi si costruisce il gioco **intero** su carta, dai dati veri. Vale per ogni motore: leggi script, file di dati e scene (Unity: script, `.asset`, `.prefab`, `.uxml`; Unreal: C++, DataTable, `.ini`, Blueprint via MCP dell'editor se c'è; Godot: `.gd`, `.tscn`, `.tres`; motore proprio: sorgenti e configurazioni). Solo lettura: non si apre né si modifica il progetto.

```bash
python3 <skill>/scripts/research/wave_kit.py init  --launch-dir launch --wave N [--date AAAA-MM-GG]   # modelli, non sovrascrive mai
python3 <skill>/scripts/research/wave_kit.py check --launch-dir launch --wave N [--json]              # ✅/❌; esce con errore se manca qualcosa
```

| File | Cosa contiene | Il controllo chiede |
|---|---|---|
| `wNN-brief.md` | cosa si valuta, domande ai tester (sotto), limite della demo se serve, uscite; con l'ok del proprietario | domande extra presenti |
| `wNN-mappa-gioco.md` | **mappa totale dal codice**: giro del gioco, livelli e durate, sistemi e regole, economia con i numeri, sblocchi, oggetti/perk, ostacoli/disturbi, eventi, HUD, comandi, accessibilità, audio, telemetria e lingue, cosa NON c'è. Ogni voce con il file (`percorso` o `percorso:riga`) | sezioni piene, almeno 5 riferimenti ai file |
| `wNN-schermate.md` | ogni schermata e menu: come ci arrivi (tasti e clic), quando diventa raggiungibile, se il gioco te lo dice, voto **evidente / trovabile / nascosta**; poi cosa resta nascosto o doppio; in fondo il blocco ` ```screens ` (`root:`, `screen: Nome | file | hidden-ok: motivo`, `A -> B : come`), lo stesso formato di `design_review.py` di game-developer | almeno 3 righe con il voto; blocco `screens` e orfani (avviso) |
| `wNN-runs.md` | **almeno 3 run simulate a tempi**: giocatore nuovo, giocatore che ha capito, prima vittoria (o quasi). Un titolo `## ` per run; ogni riga di tabella **comincia con il tempo dall'inizio della run** (`m:ss` o `m:ss-m:ss`, mai azzerato per livello). Numeri veri dal codice e dalla telemetria se c'è, il resto **[STIMA]**. Segni comuni nella riga: `[MORTO]` `[TOP]` `[FRUSTRA]` `[ABBANDONO]` `[CONFUSO]` `[TROPPA-UI:n]` `[SPIRALE]` (gli stessi di `design_review.py runs`) | 3 run con almeno 5 tempi ciascuna, i segni |
| `wNN-mercato.md` | recensioni vere dei simili con `review_corpus.py` (cosa premiano e cosa puniscono, cosa dicono delle tue caratteristiche), durata delle demo che vendono, demo che regalano troppo, con fonti | recensioni, demo, URL o file |
| `wNN-proposte-gameplay.md` | proposte con **ID `P-wNN-n`** e **chiave** delle criticità che chiudono, cosa cambia, perché, prova di mercato, ore **[STIMA]**, rischio; dopo il panel si aggiungono quelle di tester e giuria (stessa numerazione); a parte le riaperture, una riga ciascuna: `Riapre la decisione: <D-NNN o testo> — prove: <dati veri, con fonte> — proposta: <cosa> — costo: <ore>` | ore, rischio, prove, sezione "Riapre la decisione"; ID, chiavi e formato della riapertura (avviso) |
| `wNN-limite-beta.md` | *(se c'è una demo o beta gratuita)* dove finisce, quanti minuti, quanti contenuti, cosa resta da desiderare, schermata finale | facoltativo: solo un avviso |

**Con `game-developer` (`references/dev-link.md` §6.2, §8, §9).** Se nel progetto c'è `docs/design-review/` lo stato attuale lo descrive il dev: prima dell'ondata deve esserci `docs/design-review/changes-since-wMM.md` (MM = l'ultima ondata; se manca, chiedilo: `gate_link.py --project . since --out docs/design-review/changes-since-wMM.md`). `wave_kit.py init` allora:
- scrive nel brief la sezione **"Da ricontrollare"** con i rischi introdotti dai gate e le scelte di design cambiate (`- [gate 57] …`): i tester li guardano apposta, come punti da guardare e non come elenco di fix (anti-ancoraggio);
- fa partire `wNN-mappa-gioco.md`, `wNN-schermate.md`, `wNN-runs.md` da `game-map.md`, `screen-map.md`, `runs.md` del dev, copiati così come sono con la riga "Partita da … (aggiornata al gate NN)": **si verificano sul codice**, non si rifanno da zero; se la mappa delle schermate del dev non ha il blocco `screens`, lo aggiunge vuoto.
`wave_kit.py check` avvisa (non blocca) se il `changes-since` c'è ma il brief non lo cita, se mancano i `fixes` nel JSON, se il blocco `screens` manca o ha orfani, se le run non hanno righe a tempo con i segni comuni, se proposte e sintesi non hanno `P-wNN-n` e chiave, se una riapertura non è nel formato del contratto. Senza game-developer tutto resta com'è: i file si compilano dal codice.

I tester leggono questi file **prima** di giudicare (fanno parte del pacchetto di evidenze) e commentano le run. **Riapre la decisione**: il proprietario può riaprire le sue decisioni se il gioco migliora; una proposta che lo fa va nella sezione a parte, con prove di mercato forti, **non abbassa il punteggio e non conta come problema**. Conta come problema solo ciò che è davvero rotto o mancante. Il panel non parte finché `wave_kit.py check` non è tutto ✅ (gli avvisi ⚠️ si possono lasciare con un motivo).

### Passo 1: pacchetto di evidenze (`wNN-evidence.md`)
Raccogli in un unico blocco **tutto e solo** ciò che i tester vedono nello **stato attuale** del gioco: i file del Passo 0, capsule e screenshot esistenti (o concept se non c'è nulla), pitch, tag, descrizione, clip, estratti di codice e GDD pertinenti, versione/commit della build. Elenca anche ciò che **manca** ("nessuna build giocabile", "nessun trailer"). Nessun tester usa informazioni fuori da questo blocco.

**Tipo di prodotto (domanda zero)**: la prima riga del pacchetto dice cosa si sta giudicando: *beta / demo / vertical slice* oppure *gioco completo*. Per una beta aggiungi un riquadro "cosa c'è e cosa è previsto ma non c'è ancora" e istruisci i tester a **giudicare ciò che c'è come beta** (il contenuto non ancora fatto è un'assenza dichiarata, non un difetto) e a dire quanto la beta li convince a seguire il gioco finito. **Se la beta è gratuita** ogni tester risponde anche: *"pagheresti il prezzo previsto all'uscita? Cosa ti manca per dire sì?"* (campo `would_buy`, vero/falso, con il motivo nella critica principale). La percentuale di sì è il numero che conta per una beta gratuita; `fg_waves.py metrics` la riporta. Il tipo di prodotto resta lo stesso tra le ondate, finché la build non cambia natura (beta → completo): in quel caso è un'ondata nuova con un metro nuovo, dichiaralo nel delta.

**Anti-ancoraggio (ondate > 1)**: il pacchetto descrive solo lo stato attuale. Non contiene le critiche delle ondate precedenti né l'elenco dei fix fatti: i tester non devono sapere cosa "dovrebbe" essere migliorato.

### Passo 2: impressioni indipendenti (Giro 1)
Ogni tester giudica **da solo**, leggendo prima la sua scheda, senza vedere gli altri. Due formati:

- **Giuria (10 ID da `roster.json`)**: 3-5 righe nella propria voce (personalità e stile della scheda) su **estetica, punti forti, confusione, attrito e la singola modifica prioritaria**. Concrete e ancorate ("il bottone principale ha poco contrasto sullo sfondo"), mai vaghe ("sembra pulito").
- **Altri tester**: record compatto con verdetto, click al primo sguardo, pitch riformulato correttamente sì/no, una critica principale più una secondaria, ciascuna con evidenza, conseguenza ("esce al minuto X", "chiede rimborso", "non mette in wishlist") e correzione possibile.
- **Domande extra (tutti, ogni ondata)**, con la chiave nel JSON dell'ondata:

  | # | Domanda | Chiave |
  |---|---|---|
  | 1 | Spiega il gioco a un amico in **una frase**: arriva il gancio? | `hook_lands` |
  | 2 | Dopo **quante run** (o partite) smetti, e perché? | `q_stop_after_runs` |
  | 3 | **Quanto pagheresti** il gioco completo? Una cifra. | `q_price_full` |
  | 4 | Quale **momento** ricordi di più? | `q_memorable` |
  | 5 | La **co-op / il multiplayer** ti serve per comprarlo? | `q_coop_needed` |
  | 6 | **In quale minuto** ti annoi la prima volta, e cosa stavi facendo? | `q_bored_minute` |
  | 7 | Finita la demo/beta, cosa fai (wishlist, la consigli, la disinstalli)? Cosa ti farebbe tornare? | `q_after_demo` |
  | 8 | Lo **guarderesti** da un creator o lo giocheresti tu? Quale momento condivideresti come clip? | `q_watch_or_play` |
  | 9 | Dove **non sapevi cosa fare**, o c'erano **troppe cose a schermo**? Quale UI toglieresti, uniresti o rimpiccioliresti? | `q_lost_moment` |

  Le risposte vanno in sintesi (mediane e conteggi) in `wNN-sintesi.md`; dove serve, i tester giudicano anche l'**architettura dei menu** da `wNN-schermate.md` (cosa unire, spostare, mostrare al momento giusto).

Una critica è accettata se è: specifica a questo gioco; ancorata a un'evidenza; con conseguenza; con una correzione abbozzata; non duplicata senza un angolo nuovo. Niente adulazione: un difetto riceve critica diretta.

**Indipendenza dei gruppi**: A e B non si vedono. Con subagenti, valuta ogni gruppo in un contesto separato che riceve solo il pacchetto di evidenze e le schede del proprio gruppo (mai le risposte dell'altro). Senza subagenti: scrivi `group-a` e `group-b` in sequenza senza rileggere A mentre scrivi B. Dichiara il metodo.

Scrivi `wNN-group-a.md` e `wNN-group-b.md` (impressioni della giuria incluse nel gruppo di appartenenza).

### Passo 3: dati dell'ondata e metriche (`fg_waves.py`)
Trascrivi i giudizi nel file `fg/waves/wNN-AAAA-MM-GG.json` (schema in testa a `fg_waves.py`; la chiave facoltativa `"stage": "beta"|"full"` dichiara il metro e compare nel file metriche: per tester `verdict`, `click`, `pitch_ok`, `issues` e le 6 dimensioni `dims` (7.0c); `rubric` (genere, pesi, fonte), `anchors` (7.0b) e, se c'è un tema, `focus` (7.0d); elenco `issues` con **chiavi stabili**, gravità e raccomandazione; `controls`; da N = 2 anche `fixes`; con game-developer i `fixes` sono il blocco del `changes-since` **così com'è**, con `gate_dev` (numero del gate di sviluppo) e, se viene da `gate_link.py since --json`, `status` `risolto` / `da_verificare`: `wave_kit.py fixes --launch-dir launch --wave N --write launch/fg/waves/wNN-....json` li aggiunge senza togliere né cambiare quelli che ci sono; un problema nato da un gate ha `"from_gate_dev": NN`). **Riusa le stesse chiavi dei problemi di ondata in ondata**, altrimenti il delta non li collega. Accanto a ogni problema scrivi anche `"gate"` (0, A, B o C: quale cancello blocca) e `"area"` (pilastro o zona del gioco): servono a `STATUS.html` per mostrare le **criticità ondata per ondata, per cancello e nella loro evoluzione** (nuova, persistente, in calo, risolta, ricomparsa). Le correzioni fatte prima dell'ondata vanno in `fixes`: compaiono accanto alla criticità risolta. Poi:

```bash
python3 <skill>/scripts/research/fg_waves.py metrics launch/fg/waves/wNN-AAAA-MM-GG.json --roster launch/fg/roster.json --strict -o launch/fg/waves/wNN-metrics.md   # --strict: exit 3 se le ancore derivano
```
Lo script valida (ID, verdetti, duplicati), calcola e **non si ricalcola a mano**:

- **Verdetto di cassa**: `WISHLIST`, `SALDI` (aspetto saldi/recensioni), `IGNORO`, `REFUND` (compro e rimborso < 2 ore).
- **Punteggio wishlist**: `((W × 1,0) + (S × 0,4) − (I × 0,2) − (R × 0,8)) / N × 100`. Va da −80 a +100, **non è una percentuale**. Esempio N = 54: 12 W, 14 S, 24 I, 4 R → (12 + 5,6 − 4,8 − 3,2) / 54 × 100 = **17,8**. Serve a confrontare ondate e come filtro (Gate A), non come valore assoluto.
- **Soglia Gate A**: `--gate N`; altrimenti 80% del punteggio del controllo di successo (minimo 30); altrimenti **35 [OPINIONE]**. Motiva sempre la soglia adottata.
- Click al primo sguardo, comprensione del pitch, punteggio di A e di B con **gap** (oltre 15 punti va spiegato: spesso il core ama ciò che il pubblico largo non capisce, o viceversa).
- **Matrice dei problemi** ordinata per frequenza × gravità, con quanti A e quanti B li sollevano.
- **Calibrazione** (7.0b): ancore contro la loro fascia vera, scarto, spostamento dall'ondata prima, direzione (troppo severo / generoso), **punteggio grezzo e normalizzato sulle ancore**, avviso **DERIVA** in grande.
- **Rubrica pesata per genere** (7.0c): media di ogni dimensione, pesi e fonte, voto 0-100 (grezzo e normalizzato), tester con il verdetto troppo duro rispetto alla propria rubrica (7.0e).
- **Tema** (7.0d): se l'ondata ha un tema è scritto in testa; il delta con un'ondata generale porta l'avviso.

Aggiungi nel report: **problema N.1 di game feel** (la cosa più pesante per il divertimento, con evidenza), **leva strategica del genere** (la feature o il fattore che decide più wishlist, con quante wishlist nascerebbero o morirebbero), **rischio rimborso** (percentuale e motivo).

### Passo 3b: le due domande del tetto (`ceiling.version` e `ceiling.full`)

Dopo il verdetto sullo stato attuale, ogni **tester simulato**, non il proprietario, risponde a due domande. Il «tetto» qui riguarda soltanto il punteggio di gradimento nel panel a parità di contenuti: non è un limite a pubblico, copie o ricavi, né una previsione di mercato.

1. **Tetto di questa versione**: "se si sistemasse **solo** ciò che si può sistemare in questa versione (bug, chiarezza, rifinitura, bilanciamento), **senza contenuti né modalità nuove**, cosa faresti?". Nel pacchetto di evidenze ripeti cosa NON entra (es. altre mappe, co-op, nuovi atti).
2. **Tetto del gioco completo**: "e con i contenuti pianificati del gioco completo (elencati), cosa faresti?".

Perché due: con una sola domanda i tester immaginano anche i contenuti futuri, e il tetto diventa quello della 1.0. Così il margine sembra grande ma **non è raggiungibile adesso** (è successo: il proprietario ha visto un tetto della beta di 84,4 che in realtà era quello del gioco completo).

Nel JSON dell'ondata:
```json
"ceiling": {
  "version": {"testers": [{"id": "A-01", "verdict": "SALDI", "reason": "risolvibile: leggibilità"}]},
  "full":    {"testers": [{"id": "A-01", "verdict": "WISHLIST", "reason": "risolvibile: co-op e mappe"}]}
}
```
Se la domanda sulla versione non è stata fatta, scrivi una stima dichiarata: `"version": {"estimate": "55-58", "note": "non misurato: …"}` (compare come **[STIMA]**). Un vecchio blocco unico `"ceiling": {"testers": [...]}` viene letto come **tetto del gioco completo**. `fg_waves.py` calcola:

- **tetto di questa versione** e **margine** = tetto di questa versione − punteggio attuale (solo questo margine guida il lavoro di adesso);
- **vicino al tetto** se quel margine è sotto 5 punti o il punteggio è già al 90 % del tetto di questa versione;
- **tetto del gioco completo**: dove può arrivare il gioco finito con il piano; serve a decidere il piano, non a dire quanto si guadagna oggi;
- **bloccati**: chi non metterebbe in wishlist neanche così, con il motivo (di solito il gusto: genere, tema, stile). Sono il pubblico che il gioco non avrà mai: non si inseguono.

Come si usa: vicino al tetto di questa versione si **smette di aggiungere idee** e si passa ai test con persone vere; con margine si lavora solo sui problemi risolvibili adesso. Realismo: i tetti dichiarati sono ottimisti (i tester immaginano la versione migliore); un tetto realistico è circa **punteggio attuale + metà del margine**. Per un indie piccolo del settore, 65-70 è già un risultato alto **[OPINIONE]**.

### Passo 4: dibattito della giuria (`wNN-debate.md`)
I 10 della giuria (`jury` in `roster.json`, **gli stessi ID a ogni ondata**: ruoli principiante, esperto, scettico, impaziente, accessibilità, bastian contrario, cacciatore di valore/rimborsi, creator di clip/streamer, più voci di coorte; se nel roster manca un curatore indie o un creator di short video, aggiungi quel ruolo a un ID senza cambiarne le colonne tecniche) discutono con i dati dei Passi 2-3 e della Sezione B sul tavolo.

**Tono**: rilassato e vivace, come una sessione di playtest tra pari. Formato `**Nome (ID):** battuta`, una per riga, concisa e naturale.

- **Round 1, interrogatorio incrociato**: reagiscono alle impressioni altrui, confermano o contestano, chiedono chiarimenti ("come hai capito che era interattivo?"), citano riferimenti concorrenti.
- **Round 2, approfondimento**: 2-3 punti più controversi o critici; cercano un terreno comune o spiegano perché le prospettive divergono davvero.
- **Round 3, i 3 problemi da risolvere entro [data a 14-20 giorni]**, scelti dalla matrice di convergenza (7.3). Per ognuno: sintomo, causa probabile, intervento, ore, impatto atteso, rischio. Toccano il divertimento: **richiedono l'ok del dev**.

Regole: ognuno mantiene voce, competenza e pregiudizi; **nessuno cede per cortesia senza motivazione**; partecipazione dinamica (alcuni parlano più di altri, niente giro obbligato); **nessun narratore** né riassunti dentro la chat (la sintesi sta nel report). Lunghezza: Rapida 10-16 battute; Completa 25-35 su tre round.

### Passo 5: report d'ondata (`wNN-report.md`)
Senza dialoghi, per sviluppatori e designer:

1. **Verdetto esecutivo** (2-3 frasi): accoglienza generale e linee di frattura.
2. **Punti forti validati** con il consenso (es. "5/6 della giuria, critici compresi" o n su N).
3. **Problemi di usabilità e chiarezza**, ordinati per frequenza e gravità.
4. **Feedback visivo ed estetico**, con la divergenza di gusto.
5. **Matrice dei problemi**: `Problema | Individuato da | Gravità (alta/media/bassa) | Raccomandazione` (prodotta da `fg_waves.py`).
6. **Temi divisivi** e cosa li guida (esperienza, target, aspettative).
7. **Quick win** (3-5, alto impatto e poco sforzo).
8. **Domande aperte**: ipotesi che richiedono il test con persone vere.
9. *(opzionale)* **Voti individuali** 1-10 con una frase ciascuno.
10. Metriche (Passo 3), matrice di convergenza (7.3) e i **3 dealbreaker**.

Chiudi il report con la dichiarazione: valutazione **simulata** con persone fittizie, non ricerca empirica; accelera la scoperta euristica ma le decisioni critiche si validano con utenti reali.

### Passo 5b: accanto al punteggio, il controllo con la realtà
Dopo ogni ondata: `predictions.py sync` registra la previsione dell'ondata (quota wishlist e quota che pagherebbe, SIMULATO), che si chiuderà con i dati dei tester veri (`metrics_track.py add --metric real_wishlist_pct ...`). Accanto al punteggio si riporta anche il **metro oggettivo** (dati veri) con la sua etichetta: i due numeri non si mescolano e non si fanno la media.

Le ondate **restano esattamente come sono** (stessi 54 tester, stessi passi, stesse metriche): la calibrazione dal mercato reale le **affianca**, non le sostituisce. Se esiste `calibration.json`, sotto il punteggio wishlist dell'ondata scrivi una riga con il base rate della fascia del gioco (B salvo prove), al suo prezzo e genere, presa con `cohort_bench.base_rate`: per esempio "un gioco di fascia B a 5-15 $ vende almeno 1.000 copie nel X-Y % dei casi a 90 giorni (n = N, dati dal ... al ...) **[STIMA]**". Il punteggio simulato dice **cosa correggere**; il base rate dice **cosa aspettarsi** se il gioco resta nella sua fascia. Se il panel dà al gioco un punteggio da fascia A ma le capsule di controllo reali dicono B, vale la fascia B.

### Regola di regressione (un fix può creare un problema nuovo, `dev-link.md` §8)
- **Problema nuovo creato da un gate** (i tester lo collegano a un cambio del gate, o è uno dei rischi di "Da ricontrollare" che si è avverato): **chiave nuova** nel JSON dell'ondata con `"from_gate_dev": NN`, `aperto` in `issue_status.json` con nota "Nato col gate NN."; nella sintesi "nato col gate NN" (`fg_waves.py` e `STATUS.html` lo scrivono accanto alla criticità). Non si riusa la chiave del problema che il gate voleva risolvere.
- **Chiave già `risolto` che torna**: stessa chiave, di nuovo `aperto` con nota in testa "Ricomparso dopo il gate NN (ondata wNN)." (NN = il gate scritto nel campo `gate`); `gate` e `resolved` restano. Nella sintesi "ricomparso dopo il gate NN".
- Nella sintesi e nelle proposte le regressioni stanno **in cima**: nel piano dei gate del dev vengono prima del resto.

### Passo 6: aggiornamenti
Aggiorna `05-focusgroup.md`, `05a-critiche-simulate.md`, la timeline (7.5) e `STATUS.md` (numero ondata, build, punteggio). Aggiorna **`issue_status.json`** (chiavi nuove come `aperto`, sistemate come `risolto` con il gate; formato in `06-synthesis-output.md`) e **`TODO.md`** con `todo_track.py` (spunta ciò che l'ondata conferma fatto, aggiungi i problemi nuovi da fare), poi rigenera `STATUS.html`. Poi la segnalazione all'utente (7.4); quando il proprietario decide su un problema ("va bene così", "nel gioco completo"), scrivilo subito in `issue_status.json`.

---

## 7.2 SEZIONE B: critiche reali del genere (`05b-critiche-reali.md`)

Qui **non si inventa nulla**. Ogni voce ha una fonte. Si raccoglie **una volta** in Fase 2 (comparabili) e si rifà solo se cambiano i comparabili.

### Metodo
1. **Prima di tutto** usa il corpus di recensioni della Fase 2.8 (`review_corpus.py`): comparabili e giochi dello stesso genere, con temi puniti e premiati e le recensioni che citano le caratteristiche del tuo gioco. È il materiale principale della Sezione B. Poi, per ciascuno dei 5-8 comparabili più vicini (3 in Rapida) approfondisci:

   ```bash
   python3 <skill>/scripts/research/steam_reviews.py <appid...> --type negative --within-days 365 --limit 150 \
     --language english -o launch/_raw/reviews_negative.json
   python3 <skill>/scripts/research/steam_reviews.py <appid> --type negative --sort recent --max-playtime-h 2 -o launch/_raw/reviews_refund_like.json
   python3 <skill>/scripts/research/steam_reviews.py <appid...> --type positive --limit 100 -o launch/_raw/reviews_positive.json
   ```
   Lo script restituisce data, ore di gioco, voti utili, URL e temi per parola chiave, più il riepilogo delle frequenze. **Il riepilogo è un punto di partenza, non un'analisi**: leggi un campione e correggi i temi a mano.
2. Integra con critica professionale, post-mortem, thread Reddit e Discord e **motivi di rimborso** dichiarati (ricerca web).
3. Se Steam non è raggiungibile usa fonti alternative, dichiara il limite del campione e scrivi in `ricerche-manuali.md` come completare. **Mai riempire con critiche plausibili**: la sezione resta vuota con le istruzioni.
4. **Tassonomia dei temi** (onboarding, ripetitività, bilanciamento, bug, prezzo/durata, UI, performance, netcode, contenuto, scrittura…) con **frequenza** nel campione (conteggio o fascia: raro, ricorrente, dominante), **[FATTO]** e URL di esempio. Parafrasa; citazioni sotto le 15 parole, una per fonte. Dichiara dimensione e bias del campione (ordine per utilità vs recenti).
5. **Tabella del genere**:

   | Tema ricorrente | Frequenza nel campione | Fonti (URL) | Perché il pubblico lo punisce | Il nostro gioco ne soffre? |
   |---|---|---|---|---|

   Ultima colonna: **[A RISCHIO]** o **[NON VALUTABILE]** finché non c'è prova pertinente sulla nostra build; per **[SÌ]** o **[NO nel campione osservato]** cita prova propria, build, data e limiti.
6. **Motivi di rimborso e abbandono**: i 5 più citati e come il gioco li affronta.
7. **Contro-lista**: i 5 temi più premiati (campione `--type positive`) e se il gioco li ha, per non tagliare per sbaglio ciò che il pubblico ama.

**Privacy**: nei deliverable cita "recensione Steam di <gioco>, <data>, <ore di gioco>" con l'URL; non riportare nomi o profili dei recensori.

---

## 7.3 Matrice di convergenza (in `05-focusgroup.md`, rifatta a ogni ondata)

Incrocia A (ultima ondata simulata) e B (recensioni vere **di altri giochi**). Distingui entrambe dalla prova sul nostro gioco: si possono ordinare i test prima di aver confermato un problema.

| Tema | Panel simulato (freq. su N) | Recensioni dei comparabili (freq. su N) | Prova propria (build, fonte, data, n) | Stato e prossimo test |
|---|---|---|---|---|

- **RISCHIO SUPPORTATO**: in A e B → verifica prima sulla nostra build. Non dichiararlo un difetto del gioco e non impegnare un rifacimento solo per questa coincidenza.
- **PUNTO CIECO**: solo in B e il nostro gioco ha una caratteristica analoga. Aggiungi una prova mirata.
- **IPOTESI**: solo in A → da verificare con il test reale (Fase 9) prima di spendere ore.
- **SEGNALI DISCORDANTI**: il panel critica ciò che altri giocatori premiano altrove. Non basta per smentire l'ipotesi; verifica con il pubblico di questo gioco.
- **CONFERMATA / NON RISCONTRATA NEL TEST**: richiede riscontro pertinente sulla nostra versione (es. osservazione degli abbandoni, bug riprodotto, recensioni della nostra build). Indica cosa è stato osservato e su quanti, senza trasformare la frequenza nel campione in frequenza di tutta la popolazione. Se pochi o fuori bersaglio: **INCONCLUSIVA**.

I **3 dealbreaker** nascono da questa matrice, non da una lista precostituita.

---

## 7.4 Segnalazione problemi (checkpoint dopo ogni ondata)

Appena l'ondata è scritta, **scrivi in chat** (anche nel mezzo di una Completa), breve e numerico:

```text
ONDATA [N] - segnalazione problemi (panel simulato, non dato di mercato)
Stato valutato: [build/commit, materiali visti]. Metodo gruppi: [subagenti separati / sequenziale].
Punteggio wishlist [X] (soglia [S], motivata) | A [..] vs B [..] | click [..]% | pitch capito [..]%
Gradimento simulato con le sole correzioni di questa versione: [T]/100 | margine [T-X] punti | [test con persone vere / problemi risolvibili]
[Ondate > 1: punteggio [prima] -> [dopo] ([+/-]); risolti: [..]; peggiorati o nuovi: [..]]

Problemi, dal più pesante:
1. [problema] | visto da [n/N] ([gruppi]) | gravità [..] | fix proposto | ore
2. ...
3. ...
Divisivi: [temi]. Quick win: [3-5 voci]. Punto cieco rispetto alle critiche reali: [temi].

Serve il tuo ok sui 3 problemi che toccano il divertimento: [1], [2], [3].
Quando li hai sistemati (o decidi di non farlo) dimmelo e lancio l'Ondata [N+1] con gli stessi tester.
Nel frattempo continuo con le fasi che non dipendono dai fix: [elenco].
```

Regole:
- Se la domanda riguarda anche le prospettive commerciali, il curatore affianca al giudizio del panel gli scenari della Fase 5 (oppure «non stimabile»). Non trasforma voti o ipotetici acquirenti simulati in copie/euro; non chiede al proprietario un numero per colmare la lacuna. I dati di mercato restano fuori dai dossier ciechi.
- Non fermare tutto in attesa: prosegui con le fasi indipendenti dai fix (piattaforme, calendario, ricerca creator, legale) e rimanda a dopo l'ok ciò che dipende dal prodotto (testi dello store, capsule, trailer).
- Se l'utente non risponde subito, nel debriefing finale segnala che **l'Ondata N+1 è in attesa del suo ok**.
- Tu **non modifichi il progetto** (regola 8): proponi gli interventi, li fa l'utente.

---

## 7.5 Ondate successive: variazioni nel tempo

**Mai in automatico.** Una nuova ondata parte solo quando l'utente la chiede o dà l'ok dopo una segnalazione. Proponila a questi momenti e mettila in `calendar.md` come riga di tipo `ondata`:

1. **Dopo i 3 problemi risolti** (di norma 14-20 giorni dopo l'Ondata 1).
2. **Dopo capsule, testi dello store o trailer nuovi** (Fase 6/6B): il pre-test simulato aiuta a preparare il Gate C, ma non sostituisce le prove con esterni.
3. **Dopo l'aggiornamento della demo o prima di Next Fest.**
4. **Prima di pagare Steam Direct**: l'ondata può rivedere A e suggerire cosa ricontrollare in C; la decisione richiede tutti i Gate 0/A/B/C, con le prove esterne previste in B e C.
5. **Pre-lancio** e dopo ogni grande aggiornamento di contenuto.

Procedura (modalità **Ondata**, o parte di **Aggiornamento**):
1. Chiedi all'utente cosa è cambiato, oppure rilevalo (diff del codice, nuova build, nuovi asset) e scrivilo in `fixes` collegandolo alle chiavi dei problemi. Con game-developer lo dice `.gds/design-review/changes-since-wMM.md` (vecchi progetti: `docs/design-review/`) (gate nuovi, chiavi toccate, rischi da ricontrollare, cosa provare): leggilo per primo, `fixes` da lì (`wave_kit.py fixes`), le righe `owner_try` dei gate diventano righe 👤 "prova…" nella TODO.
2. **Stesso roster, stesse schede, stessa giuria.** Rigenera con `roster.py` solo se serve più campione: i nuovi ID (`A-28`…) restano segnati come "nuovi" e il delta li esclude dal confronto a parità di tester.
3. **Passo 0 rifatto sullo stato attuale** (`wave_kit.py init`, poi `check` tutto ✅) e pacchetto di evidenze **solo con lo stato attuale** (anti-ancoraggio: niente critiche vecchie, niente elenco di fix). Le ondate precedenti si leggono **dopo** aver scritto i giudizi, solo per il delta.
4. Esegui i Passi 2-6 (nel dibattito aggiungi un round sul cosa è cambiato, solo dopo i giudizi indipendenti).
5. Delta e timeline:

   ```bash
   python3 <skill>/scripts/research/fg_waves.py delta launch/fg/waves/w01-....json launch/fg/waves/w02-....json \
     --roster launch/fg/roster.json -o launch/fg/waves/w02-delta.md
   python3 <skill>/scripts/research/fg_waves.py timeline launch/fg/waves --roster launch/fg/roster.json \
     -o launch/fg/timeline.md --csv launch/fg/timeline.csv
   ```
   Il delta mostra punteggio a parità di tester, spostamenti di verdetto, effetto di ogni fix (RISOLTO, MIGLIORATO, PEGGIORATO, NUOVO, INVARIATO con banda di rumore di 10 punti) e per tester cosa è cambiato; compila tu la colonna *Causa attribuita*. La timeline mostra l'andamento di punteggio, verdetti, click, pitch, gap A/B e problemi gravi.
6. Segnala i **peggioramenti** (un fix che ha creato un problema nuovo) con la stessa evidenza dei miglioramenti.
7. **Occhi freschi** (opzionale, ogni 2-3 ondate): aggiungi un gruppo di ID nuovi solo per quell'ondata per verificare che il panel stabile non si sia "adattato" al gioco.
8. Aggiorna la matrice di convergenza, i dealbreaker, `STATUS.md` e la segnalazione problemi (7.4).

Limite da dichiarare sempre: i tester sono simulati con gli stessi bias, quindi il delta è **direzionale, non una prova**; differenze di pochi punti sono rumore. Ogni miglioramento importante va confermato nel test reale (Gate B).

---

## FASE 7B: pre-mortem

Si esegue **dopo** Fasi 4-5 (servono break-even, scenari e calendario). Output: **`launch/05c-premortem.md`**. Bilancia la gentilezza del panel simulato.

**Scenario**: sono passati 12 mesi dal lancio e il gioco è un flop. Definisci "flop" in modo misurabile (sotto il break-even, o sotto lo scenario pessimistico della Fase 5). Racconta in 5 righe come è andata, poi elenca le **5 cause più probabili** (3 in Rapida).

Per ogni causa:
1. **Causa e storia**: cosa è successo concretamente.
2. **Perché è probabile**: evidenza dal progetto, dai comparabili, dalla Sezione B o dal focus group.
3. **Probabilità** **[STIMA]** (intervallo) e **impatto** (basso, medio, alto, fatale).
4. **Segnale d'allarme misurabile** (tripwire): metrica, soglia, data di misura, strumento. Esempi: "wishlist sotto N a 8 settimane dalla pagina", "durata media demo sotto 12 minuti", "meno del 30% fa una seconda sessione", "click sulla capsule sotto X%", "sondaggio post-test sotto 7/10", "punteggio dell'ondata sotto soglia dopo i fix".
5. **Azione preventiva** adesso, con ore e responsabile.
6. **Azione di emergenza** se il segnale scatta.

**Vincoli di qualità**:
- Almeno una causa di **prodotto**, una di **marketing/visibilità**, una di **mercato o tempismo**, una di **team** (scope, burnout, ore insufficienti) e una di **piattaforma/legale/tecnica**.
- Almeno una causa deve **contraddire il verdetto positivo** del panel o della Fase 2B, se ce n'è uno.
- Niente cause generiche ("marketing debole"): sempre con meccanismo e segnale.

Chiudi con la **tabella dei tripwire**:

| Causa | Segnale | Soglia | Data di misura | Azione di emergenza |
|---|---|---|---|---|

Le date vanno in `calendar.md`, le azioni preventive in `TODO.md`.
