# Prezzo di una feature, sequenza di prova e vendite riportate (da Lummox)

Non è una modalità: è un riferimento che si apre quando serve **una di queste tre cose** (Mirata, o dentro le Fasi 4, 5, 6B, 9):

1. «Quanto costa questa feature, vale la pena?» (co-op, DLC, un secondo livello, localizzazione…) → §1 e `calc_econ.py --feature`.
2. «In che ordine faccio playtest, demo e Next Fest, e cosa provo prima di ognuno?» → §2.
3. Servono casi di vendite reali da citare accanto ai comparabili → §5 (e `case_studies.py query --event launch`).

**Fonte.** Lummox (@Lummox_eth), «From Claude Code to Steam: How I'd Build a Small Indie Game», articolo su X del **2026-12-06** (https://x.com/Lummox_eth/status/2129540587586007484), letto il **2026-12-09** con `api.fxtwitter.com`. Il testo dell'articolo è **[FATTO] sulla fonte**; i numeri delle vendite sono **riferiti da un terzo** (Lummox riassume rapporti di sviluppatori che non linka) e auto-dichiarati: **[DA VERIFICARE]**, mai presi come dati verificati. I prompt e il codice dell'articolo sono blocchi che l'API non restituisce: qui sta solo ciò che il testo spiega attorno ad essi.

---

## 1. Il prezzo di una feature, in copie

Prima di dire sì a una feature, si traduce il suo costo in **copie in più che deve far vendere**:

```
copie = arrotonda_per_eccesso( (ore × tariffa + spese) / netto_per_copia )
```

Esempi dell'articolo (tariffa 20 $/ora, netto 4,20 $ per copia, entrambi **ipotesi di pianificazione**):

| Cosa | Costo | Copie a 4,20 $ | Copie a 3 $ |
|---|---|---|---|
| Spese di cassa del progetto (3.000 $) | 3.000 $ | 715 | 1.000 |
| Cassa + 300 ore di lavoro (9.000 $) | 9.000 $ | 2.143 | 3.000 |
| **Co-op: 100 ore in più** (2 client da provare, disconnessioni, un giocatore che non deve poter spedire due volte lo stesso pacco) | 2.000 $ | **477** | 667 |

Si lancia con lo strumento, così il calcolo si rifà in un secondo quando cambia un'ora o un prezzo:

```bash
python3 <skill>/scripts/research/calc_econ.py --price 9.99 --hourly 20 --feature co-op=100 --feature "DLC=40:500" \
  --net-per-copy 4.20 --md launch/03-pricing-calc.md -o launch/_raw/econ.json
```

`--feature NOME=ORE[:SPESE]` si ripete; senza `--net-per-copy` il netto viene dal prezzo e dalle aliquote del piano. L'output ha la sezione **«Quanto costa una feature, in copie»** (anche ±30% sul netto) e il campo `features` in `econ.json`.

**Come si legge**
- È il **prezzo di una scelta, non un obiettivo di vendita** (regola 15 di `SKILL.md`): non si chiede al proprietario quante copie vuole, si mostra quante servirebbero.
- Dopo il numero, tre domande da fare al proprietario: i giocatori hanno **rigiocato** la versione attuale? Qualcuno **ha chiesto da solo** la feature? **Cosa comprerebbero** le stesse ore? Se le risposte sono no, non lo si dice con la parola «inutile»: si mette la feature in `launch/05d-contingenze.md` come «da riaprire se…» con la soglia osservabile.
- **Il netto per copia è un'ipotesi finché non c'è un incasso.** Dopo l'uscita lo si sostituisce con gli incassi veri divisi per le copie tenute **nello stesso periodo** (`post-launch.md`). Controllo di realismo: Only Way is Down tiene circa 4,74 $ su 9,99 $ (47% del listino, §5); il piano con le aliquote di default (`calc_econ.py`) arriva a circa 5,03 $ (50%). Un netto molto sopra il 50% del listino va giustificato.
- **Conta tutto il lavoro, anche quello dell'assistente**: 20 minuti per generare, due ore per correggere, un'ora per collegare nell'editor sono **tre ore** di quella feature. Una correzione che lascia un test da rilanciare prima di ogni build si ripaga più volte: è un'altra voce, da scrivere, non da dimenticare.
- Le **unità non sono incassi**: i traguardi di unità (Stardew Valley, oltre 41 milioni di copie su tutte le piattaforme a dicembre 2024, di cui oltre 26 milioni su PC su più negozi; Valheim, oltre un milione in una settimana su Steam Early Access, febbraio 2021; **riportati dall'articolo, non riverificati**) non dicono quanto è rimasto agli autori. Su Roblox una visita non è un acquisto: con un pass si contano separati acquisti e Robux guadagnati, e il budget è un altro.

---

## 2. La sequenza di prova: persona → macchina pulita → Playtest → demo → Next Fest

L'idea dell'articolo: **un solo gioco, una sola domanda alla volta**, e ogni gradino prova una cosa diversa. Qui è messa accanto ai cancelli e al calendario che la skill ha già (Fase 4, punti 3c e 3d; Gate B; Fase 9).

| Gradino | Cosa si prova | Cosa si fa |
|---|---|---|
| 1. Un ciclo giocabile | che qualcuno possa avere i comandi **senza aprire l'editor** | build che un amico installa; una sola meccanica da provare nel fine settimana |
| 2. Guardare una persona | dove esita, sbaglia, ricomincia da sola | 5 persone, una alla volta, stessa consegna («gioca finché ti va di smettere»); si annota il primo momento di decisione, dove esitano, se ripartono da sole. **Cinque sessioni bastano per vedere un intoppo che si ripete, non per prevedere le vendite**: non sostituiscono il Gate B (20 sconosciuti, `02-audit-platform-pricing.md`) |
| 3. Cambiare una cosa | se la correzione funziona | prima la correzione più economica (per esempio spostare un oggetto di scena perché l'occhio vada dove serve), poi la prova con **una persona nuova**; solo dopo un sistema in più (una guida, un indicatore) |
| 4. Macchina pulita | che la build regga fuori dal progetto | installa da Steam, avvia dalla libreria, gioca fino alla fine, esci, riavvia. Controlla: risoluzione sensata, controller dopo la chiusura dell'overlay, «Continua» che riporta allo stato salvato **anche nella build esportata** (un salvataggio che funziona solo nell'editor lo scopre il primo tester) |
| 5. Steam Playtest (privato) | il gioco davanti a un gruppo scelto | accesso a lotti tramite un'app separata associata al gioco principale |
| 6. Demo pubblica | che uno sconosciuto arrivi in fondo | App ID della demo associato al gioco base, build caricata, **controllo di cosa vede il cliente** sulla pagina |
| 7. Next Fest | il picco di visibilità | una sola edizione per gioco: scegli quella in cui gli sconosciuti possono già **finire** la demo; serve la pagina pubblica e la demo giocabile all'inizio dell'evento. Lasciare la demo online dopo il festival dà ai creator qualcosa da continuare a giocare |
| 8. Uscita | la build live | tassa Steam Direct per prodotto, tempo per le revisioni di pagina e build, poi l'azione di rilascio che resta a te; tieni la build esatta in linea con un salvataggio pulito e uno di fine gioco per riprodurre le segnalazioni |

**Playtest e demo sono due traguardi separati**: non si pubblica la demo per «fare il test». Regole di Valve (Playtest, demo, Next Fest, tassa Steam Direct e suo rimborso — l'articolo parla di 100 $ per prodotto, rimborsati a 1.000 $ di ricavo lordo rettificato) sono **[DA VERIFICARE]** con `steam_events.py fetch` e Steamworks alla data odierna, mai a memoria; per date e scadenze valgono i punti 3c e 3d della Fase 4.

**Ogni segnalazione porta l'ID della build**, altrimenti si passa il sabato a correggere ciò che si era già corretto il venerdì. Un ticket utile da passare a chi sviluppa (`game-developer` o una persona): *build ID · macchina e sistema · passi per riprodurre · cosa si aspettava · cosa è successo · salvataggio/log allegato*.

**Dopo ogni sessione** i dati sono osservazioni con il minuto («al 00:47 il prompt sparisce mentre il mirino è ancora sulla presa»), non giudizi («l'interazione non va»). Chi analizza deve **separare ciò che la registrazione mostra da ciò che si può provare leggendo il codice**: da una mancata pressione non si conclude che «i giocatori odiano il sistema».

**Dopo la fine dei risultati**: i dieci secondi dopo la schermata finale (chi preme «Rigioca»? chi guarda altrove?) dicono quasi sempre più di una domanda. Se due su quattro ricominciano subito, la domanda è perché: voto perfetto, o il piacere di chiudere prima del suono precedente? Precisione e velocità suggeriscono secondi livelli molto diversi.

---

## 3. Il test degli 8 secondi (clip e pagina)

Complemento a `08-trailer.md` §G e a `03-store-clips.md`:
- Una **clip di 8 secondi che mostra una decisione e il suo esito** (la mano che porta l'oggetto, la camera ferma mentre le luci si accendono, l'ultima inquadratura tenuta abbastanza a lungo perché si noti il passaggio nuovo). Tagliare sul lampo butta via la parte migliore: vedere un posto dove un attimo prima non si poteva andare.
- La si manda **senza didascalia** a una persona che non conosce il progetto e si chiede *«cosa ha appena fatto il giocatore?»*. Risposta «una specie di horror industriale» = abbiamo comunicato un'ambientazione; risposta «ha ridato la corrente e aperto la strada di sotto» = il filmato spiega un gioco.
- La **descrizione breve** si scrive con le parole con cui lo si racconterebbe a un amico, e va riletta contro il prototipo: una parola come «ogni» promette più di una ripetizione; se il prototipo è tutto il gioco, la frase va corretta.
- Screenshot e GIF si scelgono perché **l'azione si legge su un telefono**.

---

## 4. Il ciclo di lavoro con l'assistente di codice (i «prompt» dell'articolo)

L'articolo ha 11 prompt; ne danno il filo i passi seguenti. È il lato **sviluppo** (lo applica `game-developer` o chi fa il gioco): qui serve a preparare i ticket e a capire cosa chiedere dopo un test.

| Passo | Cosa si chiede | Perché |
|---|---|---|
| 1. Apertura «noiosa» | solo di **guardare il progetto**: cosa c'è, come si lancia, cosa gira e cosa no. Prima: progetto che funziona e primo commit | evita due guai tipici: un componente che compila ma ha il campo dell'Inspector vuoto, o un secondo sistema di input accanto a uno che già funziona |
| 2. Tre righe di memoria | versione del motore, comando di avvio, azioni di input, il ciclo in una frase («ispeziona il pacco, scegli lo scivolo, scopri perché»); posizione di asset e pacchetti personalizzati | tre righe vere valgono più di una pagina di regole che non si aggiorna |
| 3. Una modifica che finisce in un gesto | «premi 3 e manda il pacco a ispezione» | un primo commit che si può giocare; un framework di inventario da dieci file è un modo costoso di scoprire che il gioco non piace |
| 4. Le regole in un test, prima della grafica | i casi della regola centrale (quattro combinazioni) come test eseguibile; l'etichetta o la grafica dopo | la regola si prova in un secondo |
| 5. Una sequenza fissa per la prima sessione | un mazzo di pacchi sempre uguale, mischiato solo più avanti | due tester sbagliano **lo stesso** pacco e le registrazioni si confrontano; con un mazzo casuale uno dei due potrebbe non incontrare mai il caso difficile |
| 6. Se si rompe: input e risultato atteso | una **sequenza di input** e ciò che ci si aspettava (clic su uno scivolo e subito il tasto: due suoni, il punteggio sale due volte?) | così l'assistente può seguire le due chiamate, proporre **un solo punto** in cui consumare la decisione e controllare la propria correzione |
| 7. Osservazioni con il minuto | le note dei tester con minuti e la scena | vedi §2: mostra la registrazione ≠ prova il codice |
| 8. Il ticket per il test su Steam | quello del §2 | build ID in ogni segnalazione |
| 9. Contare il lavoro | tutto il lavoro con l'assistente va nel conto del §1 | il costo vero di una feature |

I **tre test di accettazione** che l'articolo propone per un gioco con stato salvato valgono come modello: prendi l'oggetto → esci → ricarica (il tavolo è vuoto, l'oggetto è in tasca); installalo → esci → ricarica (mani vuote, luci accese, passaggio aperto); nuovo salvataggio (l'oggetto è di nuovo sul banco); tutto anche **nella build esportata**. Un suono di successo vive nell'azione riuscita, non nel caricamento: altrimenti si ripete a ogni ritorno dalla cena.

---

## 5. Quattro uscite, quattro ricevute (riportate)

Tutte **[DA VERIFICARE]**: riferite da Lummox il **2026-12-06** (X), letto il 2026-12-09; i rapporti originali non sono linkati nell'articolo. Ogni riga è anche un record `lummox-*` di `data/case_studies.json` (`case_studies.py query --event launch`; mai nelle mediane del Next Fest). L'articolo stesso avverte che **non sono un campione per prevedere un gioco nuovo** né che gli sviluppatori usino Claude Code: serve **come contano**.

| Gioco | Cosa riporta lo sviluppatore | Cosa si può imparare, e il limite |
|---|---|---|
| **Only Way is Down** (piattaforma, gatto, 9,99 $) | 8.656 copie dopo i rimborsi, circa 41.000 $ **dopo la quota Steam** in circa dieci mesi = circa 4,74 $ a copia, prima dei costi. Next Fest: circa 4.100 wishlist; la demo è rimasta online | il netto è il 47% del listino. 8.656 × 9,99 $ fa circa 86.473 $: la stima «copie × prezzo» sbaglia di oltre il doppio. Un solo gioco, un solo periodo |
| **The Biggleboss Incident** (punta e clicca 2D, in solitaria) | 793 copie su Steam nel primo mese, 11.035 $ lordi; la prima settimana 8.638 $ (circa 78%). I 16.075 $ che si citano includono 5.040 $ dall'App Store. Devlog da anni, circa 9.600 iscritti YouTube, 3.500 wishlist al lancio | il 78% in una settimana dice che il lancio si decide presto; quella settimana aveva anni di rincorsa. Lordo, non netto; piattaforme diverse nello stesso titolo |
| **Crypt Robbery** (piccolo horror 3D) | 101 copie a pagamento e 443 $ lordi in quattro mesi (165 unità con regali e chiavi gratuite); rimborsi 18%; durata mediana 25 minuti. Per lo sviluppatore il trailer dava atmosfera e pochi appigli | unità a pagamento ≠ unità totali; i numeri non dicono **perché** si rimborsa: prima di commissionare altri ambienti conviene **guardare una prima sessione** (§2, gradino 2) |
| **Little Ghosties** (in solitaria, Early Access) | 9.555 GBP lordi nel primo mese di Early Access e circa 3.780 GBP di profitto stimato dopo quota Steam, tasse e altri costi (circa 40%) | la contabilità è dello sviluppatore, non quella di Steam; sterline, non dollari. Utile perché risponde alla domanda «dopo aver pagato il mese, cosa resta per il successivo?» |

**Prima di usare un numero di vendite di un post-mortem**, cerca nel paragrafo sotto il titolo: periodo, piattaforma, rimborsi, e se il numero descrive quello che i clienti hanno speso o quello che è rimasto allo sviluppatore. Un lordo e un netto non si confrontano; due periodi diversi nemmeno.

Per studiare **prima di aprire l'editor** (dall'articolo): una sagoma scura che si stacca dal terreno e righe ordinate che si leggono come colture anche in miniatura (Stardew Valley); una sola luce calda che dice dove sei e cosa è abbastanza vicino da toccare (Valheim). Sono ganci di leggibilità per le clip della Fase 6, non misure di successo.

---

## 6. Gli esempi svolti dell'articolo (integrati, con la fonte)

Tutto da Lummox, articolo X del 2026-12-06 (link in cima). Servono come modelli di **prima prova giocabile**, uno per motore.

**Le due idee di partenza.** *Postale (Godot):* turno di notte in un ufficio smistamento; arriva un pacco express, stai per premere la scorciatoia, noti uno strappo nel cartone; i danneggiati vanno a ispezione e il dito si sta già muovendo. *Sala manutenzione (Unity + prop in Blender):* da solo, inserisci un fusibile in una presa; le luci si accendono una riga alla volta e finalmente vedi dove portano le scale. Entrambe partono da **una sola meccanica da provare nel fine settimana**.

**Godot, il turno da cinque minuti** (capitolo 02). Scena `Control` per la scrivania; il pacco può essere un'etichetta; tre pulsanti legati ai tasti 1, 2, 3 sulle stesse scelte; timer di cinque minuti all'inizio del turno. Due fatti per pacco (urgente? danneggiato?) = quattro combinazioni e un solo conflitto interessante: il timbro EXPRESS dice una cosa, lo strappo un'altra, **vince il danno**. Regole in `Shift.gd`: standard → standard, express intatto → express, i due danneggiati → ispezione; i quattro casi stanno in un test **prima** di scegliere un font. La funzione di invio chiude subito la finestra di input e la scrivania la riapre dopo il pacco successivo (un ritorno riuscito = «decisione consumata»). Mazzo fisso per il primo test. Si prova a rompere la build: clic su uno scivolo e subito il suo tasto (due suoni? il primo pacco conta due volte? il pacco successivo parte prima che compaia lo sprite?). Al primo playtest si siede accanto a qualcuno e si fa **una** domanda subito dopo un errore («cosa pensavi fosse quel segno sulla scatola?»): se risponde «texture del cartone» il lavoro è d'arte (allarga lo strappo, solleva un angolo all'atterraggio) e il tester successivo riceve la stessa sequenza.

**Blender → Unity, la stanza che ricorda** (capitolo 03). Fusibile in sette cilindri: corpo in ceramica, due sigilli, due cappucci in rame, due contatti più piccoli; il bordo chiaro dove il rame incontra la ceramica è ciò che deve vedersi dall'altra parte del banco, e la sagoma si controlla nel viewport prima delle texture. Per il gioco: selezionare i sette oggetti, esportarli insieme in FBX (senza camera e luci di presentazione), importare in Unity e **dare la scala nella vista del giocatore** (un fusibile bello da vicino sparisce a due metri). Stanza di cubi: banco a vita, presa a muro, botola chiusa in fondo, una lampada d'emergenza; raggio di due metri dalla camera per l'interazione, con i muri nella maschera di collisione (niente presa attraverso la parete). **Chi possiede la verità sul fusibile?** Un solo valore, `FuseState`: sul tavolo, in mano, installato; il resto della scena lo legge (non tre interruttori — «ha il fusibile», «presa piena», «pickup visibile» — che si contraddicono). Il controller (camera, tasto di salvataggio, riferimenti) sta in un oggetto separato dalle mesh che nasconde; per una camera ferma si collega un pulsante UI a `PowerBay.Use()`. L'acceptance test sta nel §4. Il suono del relè sta nell'azione di installazione riuscita, non al caricamento. **Il payoff si lavora un'ora**: tre riprese dalla stessa camera (tutte le luci insieme; la più vicina che sfarfalla e le altre dietro; click del relè, mezzo secondo di buio, poi tutta la riga si sveglia), guardate con e senza audio: vince quella che fa guardare verso la botola aperta, e ottiene un altro pomeriggio.

**Roblox, una stanza per due** (capitolo 04). Un giocatore usa un interruttore, l'altro, dall'altra parte della stanza, vede aprirsi il cancello: l'esperimento multiplayer più piccolo che risponde a «fa piacere riparare per qualcun altro?». In Studio: Baseplate, due `Part` ancorate `PowerSwitch` e `ExitGate`, un `ProximityPrompt` dentro `PowerSwitch`, uno `Script` normale in `ServerScriptService` (il cancello resta aperto per la sessione del server). Prova con *Server & Clients* a due client: il primo usa il prompt, il secondo guarda e prova ad attraversare; se sbatte contro un muro invisibile si ispeziona `ExitGate` **sul server** e `CanCollide`. All'assistente si passano una copia locale dello script e la gerarchia esatta di Explorer. Budget a parte: le unità Steam sono acquisti, una visita Roblox può non essere un acquisto (§1).

**La build da tenere** (chiusura). Un fine settimana si chiude con una build che un amico installa, una clip che si metterebbe sulla pagina Steam e **una domanda per il prossimo test**: per la sala, dove guarda il giocatore quando tornano le luci; per il postale, una mano ferma sopra «express» quando arriva il pacco crepato. Se nota il danno, cambia idea e preme ispezione all'ultimo, si continua a guardare; spesso il dato migliore viene prima della domanda (spinge indietro la tastiera, o cerca «Gioca ancora»).
