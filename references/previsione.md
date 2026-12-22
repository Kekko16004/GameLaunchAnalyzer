# Previsione: quante copie, quanto incasso, vado avanti o mi fermo

Strumento: `scripts/research/forecast.py`. Vale per i **giochi a pagamento su Steam non ancora usciti**. Per itch.io e giochi gratuiti su PC non dà numeri: lì si danno consigli, dicendolo. I giochi per telefono hanno uno strumento a parte (`14-mobile.md`).

## Come si usa

1. Compila `launch/prelaunch.json` con ciò che è vero **oggi**. Un campo che non sai si lascia fuori: il modello usa il gioco medio e lo dichiara. Non mettere zero al posto di "non so".

```json
{"name": "Il gioco", "price": 9.99, "tags": ["Exploration", "Medieval", "Story Rich"], "languages": 2,
 "demo_days": 0, "demo_reviews": 0, "demo_positive": 0, "news_n": 1, "news_60": 1, "news_days": 40,
 "next_fest": false, "playtest": false, "publisher": "", "dev_games": 0, "dev_best": 0,
 "early_access": false, "multiplayer": false, "wishlists": 350, "costs": 2000}
```

   `price` è in dollari. `tags` sono i nomi inglesi di Steam, i più importanti prima. `news_*` sono gli annunci pubblicati su Steam. `publisher: ""` significa "da solo". `dev_best` sono le recensioni a 90 giorni del miglior gioco precedente. `wishlists` e `costs` sono facoltativi.
2. Lancia:

```bash
python3 <skill>/scripts/research/forecast.py predict --game launch/prelaunch.json -o launch/_raw/forecast.json --md launch/_raw/forecast.md
python3 <skill>/scripts/research/forecast.py predict --game launch/prelaunch.json --set price=14.99 languages=8     # e se...
python3 <skill>/scripts/research/forecast.py appid 1234560      # qualsiasi gioco con la pagina "in arrivo"
python3 <skill>/scripts/research/forecast.py report             # quanto ci ha preso il modello
```

3. `predictions.py sync` blocca la previsione nel registro; dopo l'uscita `predictions.py eval` dice se era giusta.

Se il gioco è dichiarato privato o non in vendita, **dillo per primo**: la previsione è solo un "se lo pubblicassi".

## Come si legge e come si racconta

- Prima il verdetto e l'intervallo, poi il resto. **Mai il solo numero centrale.** L'intervallo lascia fuori un caso su dieci per parte.
- **Fatto**: il numero di recensioni dei giochi già usciti. **Stima**: le copie, ricavate dalle recensioni con un rapporto misurato su soli 16 giochi che hanno pubblicato le vendite (circa 20 copie per recensione nei piccoli, 45 nei grandi, con un'ampia variabilità). Vendite e wishlist degli altri non sono pubbliche: nessuno strumento le conosce davvero.
- **Le mosse** sono differenze viste tra giochi già usciti, non effetti garantiti. Il verdetto si fida solo di metà del loro guadagno [OPINIONE].
- **Le recensioni della demo sono un risultato, non una mossa.** Sono la prova rapida: la previsione dice la soglia, quanto vale raggiungerla e quanto vale restare a zero.
- Le wishlist vere del proprietario, quando sono tante, contano più del modello: il confronto è nella stessa pagina.
- Se `mode` è `base_rate` il modello non ha superato la prova: si mostra solo quanto spesso ce la fanno i giochi simili.

**La pagella e i voti simulati non decidono il verdetto commerciale.** Nella prova di novembre 2026 su 47 pitch la griglia di punteggi indovinava il 53%, l'intuizione a caldo il 66%. Pagella, rubrica e focus group servono a trovare problemi da correggere; il verdetto sulle vendite viene da qui.

## Come è provato

Domanda: il gioco supera 30 recensioni nei primi 30 giorni (circa 600-1.000 copie)? Ogni mese di prova è giudicato da un modello che ha visto solo giochi i cui 30 giorni erano già finiti. Deve battere **in tutti i mesi** la frequenza media, la fascia di prezzo e la vecchia regola "demo o fest annunciati"; altrimenti `usable` è falso. I risultati aggiornati li stampa `forecast.py report`.

Limiti da non nascondere:
- Prezzo, lingue e tag dei giochi passati sono letti dalla pagina di oggi, e i tag possono cambiare dopo l'uscita. Per questo `report` mostra anche il risultato senza quei dati: il valore vero sta tra i due.
- Una demo tolta dallo store prima della raccolta non si vede.
- Il modello non vede grafica, trailer e divertimento.
- La posizione tra i più desiderati si raccoglie da subito, ma entrerà nel modello solo quando ci saranno abbastanza uscite con la posizione registrata prima.

## Da dove vengono i dati

`scripts/research/steam_base.py` tiene in `~/.game-launch-strategist/base/steam.db` tutte le uscite Steam, contando le recensioni scritte nei primi 30, 90 e 365 giorni, le recensioni della demo prima dell'uscita, gli annunci datati, i giochi precedenti dello studio e la posizione giornaliera tra i più desiderati. Solo indirizzi di Steam; SteamDB mai.

```bash
python3 <skill>/scripts/research/steam_base.py daily      # la raccolta del giorno (la fa già il radar)
python3 <skill>/scripts/research/steam_base.py status     # cosa c'è e cosa manca
python3 <skill>/scripts/research/forecast.py train        # riaddestra sull'archivio locale
```

La skill porta con sé un modello pronto (`data/forecast_model.json`), quindi la previsione funziona dal primo minuto. Il modello locale lo sostituisce solo se supera la prova e poggia su almeno altrettanti giochi. Il [radar](radar.md) fa la raccolta ogni giorno e il riaddestramento ogni settimana. Un giorno saltato si recupera, tranne la posizione tra i più desiderati.
