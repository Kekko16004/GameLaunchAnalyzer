# L'app del progetto (`app.py`)

È la schermata principale della skill: gira sul computer dell'utente, si apre nel browser e **salva davvero** quello che si clicca. `STATUS.html` resta l'archivio completo (ondate, criticità, grafici, versione per un publisher).

```bash
python3 <skill>/scripts/research/app.py --launch-dir launch                     # apre l'app (su Windows: python)
python3 <skill>/scripts/research/app.py --launch-dir launch show                # le stesse cose in JSON, per Claude
python3 <skill>/scripts/research/app.py --launch-dir launch step add --stage pagina --text "..." --owner me
python3 <skill>/scripts/research/app.py --launch-dir launch step done --id "<id>"
python3 <skill>/scripts/research/app.py --launch-dir launch export -o app.html --audience private   # private | partner | publisher
```

**Per aprirla da una sessione di Claude** lancia il comando **in background**: resta acceso finché l'utente preme «Chiudi l'app» o dopo alcune ore senza uso. Poi di' all'utente l'indirizzo che il comando stampa. Se era già aperta, la riusa. In un ambiente remoto (cloud) l'utente non può aprirla: usa `export` e manda il file. Su Windows si apre anche con doppio clic su `scripts/app/apri.bat` (ultimo gioco usato).

## Le otto tappe

Idea · Concept · Prova del gesto · Primo pezzo giocabile · Pagina Steam · Demo pubblica · Lancio · Dopo l'uscita.

- **Finita** solo con una prova nei file, o se l'ha detto l'utente. **Saltata** = il progetto è andato oltre ma nei file la prova non c'è: chiedi, non darla per fatta. Le parole dell'utente vincono sui file.
- I passi vengono da `calendar.md` e `TODO.md` se ci sono, altrimenti da `steps` di `_raw/concept.json`, altrimenti da quelli standard.
- Alla fine di ogni lavoro spunta il passo (`step done`) e rileggi `show`: la prossima cosa da fare la dice l'app, non la memoria della chat.
- Non aggiungere passi di riempimento: pochi, datati se serve, con una persona responsabile (`me` utente, `claude`, `both`, `dev` = game-developer).

## Dove scrive

| Gesto nell'app | File |
|---|---|
| spunta di un passo | la sua riga in `calendar.md` o `TODO.md`; altrimenti `percorso.json` |
| tappa finita, passo aggiunto, data di uscita | `percorso.json` |
| risultato della prova rapida | `_raw/idea_test.json` (quella di un'altra idea viene rinominata, mai cancellata) |
| prezzo, tag, lingue, demo | `prelaunch.json` se esiste (dati veri), altrimenti il piano in `percorso.json` |
| numeri dopo l'uscita | `metrics.csv` |
| date, ore a settimana, contenuti e clip pronti, dati per i messaggi, stato degli invii, posti aggiunti | `percorso.json` |
| calendario dei post | `_raw/social_plan.json` (un piano scritto a mano viene messo da parte con la data) |
| post pubblicati e i loro numeri | `social_posts.csv` |
| pagina Telefono: scelte, risposte, passi fatti | `mobile.json` (i posti già contattati stanno in `percorso.json`) |
| «Cerca giochi vicini» | `_raw/app_vicini.json` |

I progetti vecchi si aprono senza conversione: nessun file viene spostato o riscritto finché non si clicca. Un file che non si legge viene segnalato e **mai sovrascritto**.

## Contenuti

Cosa preparare prima di pagina, demo e uscita (15 voci, con misure e scadenza), le clip da registrare, il calendario dei post, cosa funziona.

- Tutte le scadenze partono da tre date: pagina Steam, demo, uscita. Se mancano chiedile; l'app propone date vicine a quelle dei giochi riusciti.
- I testi delle clip devono parlare di **questo** gioco: scrivili in `clips.json` (formato in `social_kit.py`: `id`, `title`, `hooks` almeno due, `caption`, `reddit_title`, `record`, `shots`). Con un gancio che andrebbe bene per qualunque gioco l'app scrive «da scrivere».
- Il ritmo lo decidono le ore: circa un'ora e mezza a clip [STIMA], mai più di 3 clip a settimana, la stessa su TikTok, Shorts e Reels, più un post su Reddit ogni due settimane. I post partono con la pagina Steam.
- I numeri scritti sotto i post finiscono in `social_posts.csv`: i testi che rendono tornano, sotto 5 post non si traggono conclusioni.

## Dove mandarlo

Eventi, stampa, creator, community e publisher adatti al gioco, divisi fra «si può fare adesso» e «più avanti» (vedi `05-outreach-community-legal.md`). L'app prepara il messaggio e tiene lo stato; **a mandare è sempre l'utente**. «Non adatti» dice il perché di ogni esclusione; gli eventi riservati (primo gioco, budget basso, team guidati da donne…) entrano solo se l'utente preme «Vale per noi».

## Telefono

La stessa domanda per ogni gioco: conviene farlo uscire anche su telefono? Verdetto, tre vie per guadagnare a confronto, cinque domande da provare con il gioco in mano, passi con scadenza, posti gratuiti, giochi Steam simili su Android, casi veri. Come si legge: `14-mobile.md`. Prima della scelta fra «portare questo gioco» e «gioco nuovo» non mostra numeri. In `export` per partner e publisher non compare.

## Previsione

- Il numero grande è la probabilità **prudente** di superare 30 recensioni nel primo mese (vedi `previsione.md`). Azzurro = stima, bianco = fatto.
- «Giochi come il tuo» è la quota vera dell'ultimo anno, calcolata con una regola fissa: piccoli studi, stessi tag principali, prezzo e lingue simili. Può differire da un gruppo scelto a mano: di' sempre su quanti giochi.
- «E se…» non salva le recensioni della demo: sono un risultato. Si scrivono nella tappa Demo quando esistono.
- Con solo un concept il numero presuppone un buon piano di lancio, ancora da fare: dillo.

## Sicurezza

Ascolta solo su `127.0.0.1`, con una chiave nuova a ogni avvio; mostra solo i documenti `.md` in elenco, mai `.env`, sessioni o altri file. Non manda nulla fuori: l'unica rete è «Cerca giochi vicini», che legge Steam. `export` crea un file locale in sola lettura; `partner` e `publisher` tolgono dati privati, ma fallo rileggere all'utente prima che lo mandi. Contatti e invii non escono mai nelle versioni `partner` e `publisher`; i contenuti non escono in quella per i publisher.
