# Giochi per telefono (`mobile.py`)

Due domande diverse, due fonti diverse. Prima si sceglie quale delle due è.

| Domanda | `kind` | Da dove vengono i numeri |
|---|---|---|
| «Porto il mio gioco Steam su telefono?» | `port` | giochi Steam veri dello stesso studio usciti anche su Android, vicini per numero di recensioni |
| «Faccio un gioco nuovo per telefono?» | `new` | giochi presi a caso da Google Play, con un modello provato su studi mai visti e sulle uscite più recenti |

```bash
python3 <skill>/scripts/research/mobile.py --launch-dir launch set kind=port account=old     # si toglie un valore con campo=
python3 <skill>/scripts/research/mobile.py --launch-dir launch show --md launch/telefono.md
python3 <skill>/scripts/research/mobile.py market                       # generi: quanto spesso un piccolo studio viene trovato
python3 <skill>/scripts/research/mobile.py compare --ideas idee.json    # idee per telefono a confronto
python3 <skill>/scripts/research/mobile.py near "idle bell" --downloads # giochi già usciti con queste parole
```

Nell'app è la pagina **Telefono**: stessi file, stessi numeri.

## Cosa chiedere

Poche cose, tutte insieme: è un gioco Steam da portare o un gioco nuovo · l'account Google Play è personale e nato dopo il 13 novembre 2023? · solo Android o anche iPhone (serve un Mac, o un Mac in affitto) · quanti giochi già pubblicati su telefono · quando vorrebbe uscire. Il budget pubblicitario si dà per zero: la guida è scritta per chi non paga pubblicità.

## Come si decide

1. **Il gesto prima dei numeri.** Le cinque domande («si gioca con un dito?», «si può chiudere dopo tre minuti?», «si legge?», «gira su un telefono da 200 €?», «funziona senza internet?») si rispondono con il gioco in mano. Un no sulle prime tre ferma tutto, anche se i numeri sono belli.
2. **Un gioco non ancora uscito su Steam aspetta Steam.** Quanto va su Steam è il segnale più forte che c'è. Intanto si preparano comandi e testi adatti al dito.
3. **Come guadagnare lo dicono i numeri del caso**, non una regola: `show` mette a confronto prezzo pieno, pubblicità e sblocco unico. Se nessuna via arriva a 1.000 $ di solito, consiglia quella che fa trovare il gioco da più persone, e lo dice.
4. **Su Google da gratis a pagamento non si torna**: la scelta si fa prima di pubblicare.
5. Se il conto non torna, dillo: «come prova sì, per guadagnare no» è una risposta giusta. Per un gioco nuovo, senza pubblicità e senza giochi già pubblicati, è la più comune.

## Come si leggono i numeri

- **Download = fatto.** Li conta Google, sulla pagina pubblica del gioco. Non sono vendite: dentro ci sono saldi, Play Pass e giorni gratuiti.
- **Soldi = stima**, con ogni fattore scritto in `data/mobile_rules.json`. Non togliere mai la parola «stima».
- **Per le vie gratis «di solito» è quello superato da tre giochi su quattro**, non da metà: molti di quei giochi avevano pubblicità o un editore.
- **I giochi tolti dallo store mancano.** La media vera è più bassa di quella mostrata: ripetilo quando un numero sembra bello.
- I giochi Steam a confronto sono solo quelli usciti **anche su iPhone** con lo stesso nome e lo stesso studio. Chi è uscito solo su Android non c'è.
- Uscire vicino a Steam è andato meglio che uscire molto dopo, ma è una somiglianza: può dipendere dai giochi.
- iPhone: niente download pubblici. Si vedono i voti, e bastano solo per confronti.
- Se `tested.usable` è falso il modello non batte la media: l'app mostra le frequenze e tu non dai probabilità.

## Scadenze che bloccano

Le regole con data e fonte sono in `data/mobile_rules.json`. **Rileggi online la pagina ufficiale prima di dire una data all'utente**: cambiano più volte l'anno. Lette il 22 dicembre 2026:

- dichiarazione «trader» in Play Console entro il **1° febbraio 2027**, anche per chi non ha uscite in vista; per i trader con account personale indirizzo e telefono diventano pubblici dal 1° marzo 2027;
- aggiornamenti senza supporto alla memoria a 16 KB non più accettati dal **1° febbraio 2027**;
- account personali nati dopo il 13 novembre 2023: 12 persone in prova per 14 giorni di fila prima di uscire.

Tasse e partita IVA: spiega cosa chiedere al commercialista, non dare la risposta.

## Dove mostrarlo senza pagare

`data/mobile_places.json`: vetrine degli store, stampa, creator, community, editori, eventi, ognuno con probabilità, cosa chiede e fonte. L'app prepara il messaggio; **a mandare è sempre l'utente**. I posti con `checked: false` non si sono potuti leggere (Reddit blocca la lettura automatica): vanno aperti a mano prima. «Da lasciar perdere» elenca quelli chiusi o a pagamento.

Le vetrine non sono una garanzia: nei casi veri della pagina c'è un gioco rimasto otto settimane in vetrina con un solo acquisto. Racconta sempre anche i casi andati male.

## Idee per telefono

Nella modalità Idea, se il gioco è per telefono: `market` per i generi, `near` per vedere chi c'è già (compresi quelli con pochi voti), `compare` per metterne cinque a confronto. Le percentuali dicono quanto spesso un gioco **di quel genere** viene trovato, non quanto è buona l'idea: quello lo dice la prova con cinque persone.

## Aggiornare i dati

```bash
python3 <skill>/scripts/research/mobile_base.py android --minutes 30    # pagine di giochi a caso, dagli elenchi pubblici di Google
python3 <skill>/scripts/research/mobile_base.py iphone --minutes 30     # servizio ufficiale di Apple, al massimo 20 richieste al minuto
python3 <skill>/scripts/research/mobile_base.py ports --minutes 30      # serve la base Steam di steam_base.py
python3 <skill>/scripts/research/mobile_base.py train
```

Si leggono solo pagine permesse dagli store. **Mai** la ricerca di Google Play né le recensioni: il loro `robots.txt` le vieta. Senza raccolta si usa il modello consegnato con la skill.
