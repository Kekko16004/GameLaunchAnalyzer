# Modalità Idea: cinque idee con le prove, poi un concept pronto

Si usa quando il gioco non esiste ancora: "dammi delle idee", "che gioco facciamo?", "ho un'idea, regge?", comando `/idea-gioco`. Se c'è già un GDD si usa **Revisione GDD** (`10-revisione-gdd.md`).

Strumento: `python3 <skill>/scripts/research/idea_lab.py`. Dati: l'archivio di `steam_base.py` (se manca: `steam_base.py daily`, una volta sola; a questo strumento basta l'elenco delle uscite). Si scrive solo in `launch/`.

## Cosa si può promettere

- **Il terreno conta ed è misurabile.** Con i soli tag e prezzo, scelti sui giochi più vecchi e provati su 21.415 giochi più recenti di piccoli studi, il quinto migliore è entrato nel 20% più recensito del suo mese nel 33% dei casi, il peggiore nel 3% [FATTO, archivio del 2026-12-21]. `market` rifà questa prova a ogni lancio e stampa i numeri di oggi: cita quelli.
- **Il terreno non fa il gioco.** Anche nelle combinazioni migliori la maggior parte non ce la fa. Non dire mai che un'idea "funzionerà".
- **Quanto dura.** Un gioco iniziato oggi esce tra mesi. Sul passato (2020-2026), le combinazioni sopra 1,5× sono scese in media da 1,8× a 1,46× dopo 6-12 mesi e il 75% era ancora sopra 1,2× [FATTO]. Quelle in crescita veloce non sono andate peggio delle altre, ma un'ondata nata negli ultimi mesi non ha precedenti nei dati: è una scommessa in più, dichiarala.
- È un legame, non una causa: aggiungere un tag a un gioco che non lo merita non cambia niente. I tag sono letti oggi: su circa 3.300 giochi registrati anche nelle settimane dopo l'uscita erano uguali al 97-99%, e il punteggio separava allo stesso modo (0,735 con i tag di allora, 0,740 con quelli di oggi, su 2.245 giochi) [FATTO].

## 1. Le domande (un turno, `AskUserQuestion` dove si può)

1. Quante persone, cosa sa fare ognuna, quante **ore a settimana vere**, per quante settimane? Senza ore, la tabella non può dire se un'idea ci sta: scrivilo, non inventarle.
2. Motore. Giochi già usciti (link).
3. Quali giochi avete giocato di più quest'anno e cosa vi ha dato fastidio?
4. Cosa conoscete meglio di quasi tutti: un lavoro, un posto, una passione, un mestiere di famiglia?
5. Cosa non volete fare? (generi, temi, multiplayer)
6. C'è già un'idea grezza, anche mezza?

Se il progetto o una conversazione hanno già le risposte, mostrale come dedotte e chiedi solo il resto. Vanno in `team` di `ideas.json`: `people`, `hours_week`, `weeks`, `engine`, `skills`, `knows`, `avoid`, `dev_games`, `dev_best`.

## 2. Il mercato

1. `idea_lab.py market [--avoid ...] [--price-max N]` → `launch/idea/mercato.md`. Se la prova in testa alla tabella fallisce, dillo e usa la tabella solo come spunto.
2. Per le 3-4 combinazioni più interessanti per questa squadra, apri 2 giochi riusciti **e 2 finiti male** e leggi le recensioni con gli script della skill: cosa lodano, cosa manca. Le lamentele ripetute sono la materia prima migliore.
3. Con un'idea grezza: `idea_lab.py position --tags ... --price N` dice in quale quinto sta e quale ingrediente la sposta (`better_with`). Un ingrediente si propone solo se cambia davvero il gioco. `no_history: true` = un anno fa quasi non esisteva: è un'ondata, dillo.
4. **Se il gioco è per telefono** il mercato è un altro: `mobile.py market`, `near` e `compare` (`14-mobile.md`). Il punteggio Steam non vale lì.

## 3. Le idee: molte, poi cinque

1. `idea_lab.py sparks --n 30 --seed <numero nuovo> [--love ...] [--avoid ...]`: carte pescate a caso da dati veri. Servono perché, chiedendo idee direttamente, escono sempre le stesse.
2. Scrivi **almeno 15 idee di una riga**. Almeno 5 dal mercato, 5 dalla squadra (domande 3 e 4), e l'idea grezza con 2 sue versioni più forti.
3. Scarta con un motivo scritto (`discarded`, almeno 10). Fuori subito chi:
   - si spiega solo con "è come X ma con Y" e senza X non resta niente;
   - non ha un momento che si capisce in 5 secondi senza audio;
   - richiede ciò che la squadra non sa fare o non vuole fare;
   - regge solo se il gioco è enorme.
4. Le 5 che restano devono essere **diverse tra loro** e venire da tutti e tre i punti di partenza (l'idea grezza solo se c'è).
5. Per ognuna: `idea_lab.py clones --pitch "<pitch in inglese>" --tags ... --name "<titolo>"`. Lo strumento trova i giochi vicini; **sei tu a leggerli** e a decidere:
   - `uguale`: stesso gesto, stessa promessa. L'idea si cambia o si scarta.
   - `vicino`: un giocatore potrebbe confonderli. Va bene solo se la differenza si vede in uno screenshot.
   - `diverso`: condivide parole, non il gioco.
   **La ricerca web è obbligatoria** (Steam e itch.io, con il gesto centrale in inglese): scrivi in `web_search` cosa hai cercato e cosa è uscito. L'archivio contiene le uscite Steam dal 2019 e, tra i giochi in arrivo, solo quelli più desiderati: nella prova del 2026-12-21 il web ha trovato due giochi vicini che l'archivio non mostrava. "Non trovato" non vuol dire "non esiste".

## 4. Il file e il confronto

`launch/_raw/ideas.json`:

```json
{"team": {"people": 2, "hours_week": 10, "weeks": 40, "engine": "nucleon", "dev_games": 0},
 "ideas": [{"id": "I1", "name": "", "pitch": "max 25 parole", "pitch_en": "", "start": "mercato | squadra | idea grezza",
   "tags": ["almeno 5, nomi Steam in inglese, i più importanti prima"], "price": 7.99, "languages": 5, "multiplayer": false,
   "verbs": ["pesare", "mentire"], "loop": "cosa si ripete", "hook": "perché ci si ferma a guardarlo", "clip": "il video da 5 secondi",
   "why_us": "", "risk": "", "stop_if": "un fatto osservabile, non una sensazione", "hours": [400, 700],
   "evidence": [{"text": "", "label": "FATTO", "source": "link o file"}],
   "clones": [{"name": "", "appid": 0, "verdict": "vicino", "difference": "cosa vede un giocatore"}], "web_search": "cosa hai cercato e cosa è uscito"}],
 "discarded": [{"idea": "", "why": ""}]}
```

- Ore: usa `scope_calc.py` con i conteggi dei contenuti. Sono sempre [STIMA].
- `idea_lab.py check` finché non è pulito, poi `idea_lab.py compare` → `launch/idea/idee.md`. Il piano di lancio è uguale per tutte, così la differenza viene dall'idea.
- In chat: la tabella, una frase per idea, **la tua scelta con il motivo**, e la domanda su quale portare avanti. Se le probabilità sono vicine, dillo: si decide per ore, rischio e voglia. Guarda anche "$ per ora": senza, vince sempre l'idea più costosa da fare.
- Se nessuna idea arriva al 2° quinto, o tutte sono "troppo grandi", non consegnare cinque idee deboli: torna al passo 3.

## 4b. Sempre un'idea migliore (obbligatorio)

La prima versione di un'idea non è mai quella che si consegna. `compare` mostra già per ognuna la versione più forte; per una sola: `idea_lab.py improve --id I2 [--target 0.45]`.

1. **Obiettivo: 45% prudente**, salvo diversa richiesta del proprietario (`target` in `ideas.json`). "Prudente" è la previsione abbassata di quanto ha sbagliato sui giochi mai visti.
2. Leggi i cambi proposti e **ridisegna il gioco**, non l'etichetta: cambia il gesto, cosa succede dopo la prima ora, con chi si gioca. Un tag entra solo se si vede nei primi minuti. Metti anche i tag che abbassano il numero, se i giocatori li darebbero.
3. Per i 3-4 giochi vicini più riusciti **e per quello andato peggio**, leggi le recensioni negative: ogni lamentela ripetuta diventa una scelta di progetto scritta nel concept.
4. Rifai `clones` e la ricerca web sulla versione nuova: cambiando il gesto cambiano i vicini.
5. Proponi al proprietario almeno una versione più forte della sua idea **anche quando non la chiede**, dicendo cosa costa. Ripeti finché un giro porta meno di 2 punti, al massimo 3 giri.
6. Se l'obiettivo non si raggiunge, dillo e proponi un'idea diversa. Vietato arrivarci alzando solo prezzo e lingue: valgono se il gioco ha il contenuto dei riusciti a quel prezzo.

`peers` (la riga "Giochi simili dell'ultimo anno") è la media vera del gruppo. **Non è una promessa:** nella prova di un anno dopo, i gruppi al 44% hanno fatto il 30% e quelli al 58% il 39% (in parte perché i giochi più vecchi hanno avuto più tempo). Ha senso dire "in quel gruppo riesce il 46%", mai "avete il 46%".

## 5. La prova rapida (circa 5 giorni)

`idea_lab.py test init --name "<idea>"` scrive tre prove con **le soglie già fissate**; `test record --key racconto --yes 9 --asked 15` aggiunge i risultati; `test verdict` decide.

| Prova | Domanda | Persone | Avanti | Stop |
|---|---|---|---|---|
| racconto | il giorno dopo sanno ridire che gioco è? | 15 | 60% | sotto 35% |
| gesto | con forme grezze, continuano da soli? | 8 | 60% | sotto 35% |
| scelta | accanto a due giochi simili appena usciti, scelgono il tuo? | 15 | 40% | sotto 20% |

Soglie e numero di persone sono una scelta di questa skill [OPINIONE]: non esiste un riferimento pubblico. Con 15 persone l'errore è ampio, e il file dell'esito mostra l'intervallo. Le soglie non si cambiano a prova iniziata. Persone vere: un gruppo simulato non conta e non va registrato.

La prova è consigliata, non obbligatoria. Se il proprietario la salta, scrivi in `00-intenzioni.md` che l'idea non è stata provata.

## 6. Il concept completo

Solo per l'idea scelta. `launch/_raw/concept.json` con i campi elencati da `idea_lab.py concept` (lanciato su un file `{}` li stampa tutti con la spiegazione). Forma delle voci composte:

- `references`: `{name, take, avoid}` · `verbs`: `{verb, key, feel}` · `milestones`: `{name, hours, proof}` · `risks`: `{risk, signal, answer}` · `content`: `{"livelli": "6", ...}`
- `steps` (facoltativo): i passi concreti di una tappa, mostrati nell'app: `{stage: idea|concept|prova|pezzo|pagina|demo|lancio|dopo, owner: me|claude|both|dev, text, why}`. Senza, l'app usa quelli standard.
- `first_hour`: minuto per minuto, almeno 6 momenti. `clips`: almeno 5 momenti da registrare, che la slice deve contenere.
- `style` tra quelli di `game-developer`: lowpoly, toon, stylized, voxel, realistic, 2d-pixel.
- `open_questions`: le scelte del proprietario. Non decidere al suo posto motore, titolo definitivo o tema.

`idea_lab.py concept` controlla (campi, ore delle tappe che tornano, ore minime dentro quelle della squadra, tag esistenti) e scrive:

- `launch/idea/concept.md`: da leggere.
- `launch/idea/GDD-bozza.md`: lo stesso contenuto nella forma di `gdd-template.md` di `game-developer`, `status: draft`.

## 7. Passaggio a game-developer

Questa skill **non scrive `GDD.md`** (`dev-link.md`). Di' all'utente di avviare `game-developer` nella cartella del progetto passandogli `launch/idea/GDD-bozza.md`: la sua intervista mostra il contenuto come dedotto, chiede conferma e aggiunge ciò che manca (motore, cartella, modalità, produzione). Dopo il blocco del GDD si può fare la **Revisione GDD**; con il gioco giocabile, il giro normale di previsione.
