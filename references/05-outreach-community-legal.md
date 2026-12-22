# Fasi 8, 9, 10: creator, community, test reale, legale e fiscale

---

## FASE 8: outreach mirato

Output: **`launch/creators.csv`** e **`launch/06-creators.md`**. Non usare l'etichetta generica "influencer": TikTok, YouTube e Twitch/Kick hanno logiche diverse di scoperta e conversione.

### Pipeline con gli script

Esegui da qualsiasi cartella con il percorso assoluto della skill. Salva i grezzi in `launch/_raw/`.

```bash
S=<skill>/scripts/research ; RAW=launch/_raw
# 1. scrivi $RAW/topics.json: {"PlateUp!": ["PlateUp", "PlateUp gameplay ita"], ...}  (comparabili + query)
python3 $S/yt_research.py search --topics-json $RAW/topics.json --within month --within year --dedupe -o $RAW/yt_raw.json
python3 $S/yt_research.py channels $RAW/yt_raw.json --max-days 90 --exclude-title "trailer|soundtrack|ost" -o $RAW/yt_channels.json
python3 $S/yt_research.py subs $RAW/yt_channels.json --min-subs 1000 --max-subs 1000000 -o $RAW/yt_shortlist.json
# 2. URL TikTok / Shorts / Twitch / Instagram trovati con ricerca web, uno per riga in $RAW/social_urls.txt
python3 $S/social_verify.py --urls-file $RAW/social_urls.txt --since <OGGI-90-GIORNI> -o $RAW/social_verified.json
# 3. esclusioni, lingue e note vanno in $RAW/curation.json (mai nel codice)
python3 $S/build_creators.py --youtube $RAW/yt_shortlist.json --social $RAW/social_verified.json \
  --config $RAW/curation.json --priority-langs IT,EN -o launch/creators.csv
```

`<OGGI-90-GIORNI>` si calcola dalla data del sistema (es. `date -d '-90 days' +%F`), mai copiata da un esempio.

### Regole
1. **Mix di piattaforme dal playbook.** Non esiste un mix universale: cozy e roguelite visivi pesano su TikTok e Shorts, strategia e simulatori su YouTube long-form e streamer, horror su streamer e reaction. Parti dalle proporzioni del playbook e correggile con i comparabili. **Nessuna monocultura**: obiettivo nessuna piattaforma sotto il 10% del database, ma solo con voci verificate.
2. **Copertura linguistica** (obiettivi, adattali se il pubblico è regionale): creator nella lingua del team per feedback iniziale e passaparola (almeno 25%), internazionali in inglese per il mercato Steam (almeno 60%).
3. **Ricerca reale**: per ogni comparabile cerca chi ha pubblicato su quel gioco negli ultimi 60-90 giorni. Escludi profili inattivi da oltre 30 giorni, con feed interamente sponsorizzato o con pubblico non coerente col genere.
4. **Segmentazione per dimensione**: nano e micro (più reattivi), medi (da contattare con demo stabile, clip e trailer a Next Fest o al lancio), macro (da monitorare se l'hook innesca un trend). Le soglie numeriche per piattaforma vanno verificate; quelle di `build_creators.py` (nano < 10k, micro < 100k, medio < 1M) sono convenzioni modificabili.
5. **Database** (`creators.csv`, 80-120 voci verificate in Completa; **meno ma vere**, mai riempire con voci non verificate). Colonne prodotte da `build_creators.py`: `piattaforma, nome, url, lingua, iscritti_follower, segmento, priorita, gioco_coperto, titolo_video, url_video, data_pubblicazione_circa, views, perche, contatto, data_verifica`. L'**angolo di hook consigliato** va in `perche` (via `curation.json` → `notes`). Se non puoi verificare un contatto o un URL, lascia il campo vuoto e scrivi come trovarlo. Follower di TikTok/Instagram/X: veri e [FATTO] con fonte e data se `reach.py doctor` dà pronto il canale (`social_verify.py`, login fatto dal proprietario in Agent Reach); altrimenti **"da verificare a mano"**.
6. **Modelli di pitch senza spam**:
   - **TikToker**: DM o email di 2-3 frasi, hook in una riga, clip verticale unlisted, link alla demo in un click.
   - **YouTuber e streamer**: email personalizzata di 3-4 frasi con riferimento a un loro video recente affine, sinossi in una riga, link alla demo pubblica o chiave, press kit breve. Meglio dopo la demo: due studi che hanno scritto a circa 30 creator prima di averla hanno avuto poche risposte o nessuna.
   - Usa pitch e blurb di Fase 2B e 6B. Se c'è compenso o chiave, il creator deve poter dichiarare la collaborazione secondo le regole della piattaforma e le norme pubblicitarie del suo paese.
7. **Sequenza temporale**: chi contattare quando (settimane prima del festival, giorno del lancio, post-lancio), con un solo follow-up non insistente.
8. **Dati personali**: nel database solo contatti professionali **pubblici** (email di business, pagina contatti del canale). Niente dati privati; a campagna finita cancella o anonimizza ciò che non serve più (GDPR, se il creator è nello Spazio Economico Europeo).

### Dove mandarlo: la lista unica (`outreach.py`, pagina «Dove mandarlo» dell'app)

Unisce eventi di Steam, showcase e fest (`data/promo_events_fallback.json`), stampa, canali di trailer, piattaforme di chiavi e creator (`data/outlets.json`), publisher (`publisher_shortlist.py`), i creator di priorità A e B di `creators.csv` e i posti aggiunti dall'utente. Per ognuno: cosa manca oggi, scadenza (vera, o «verso il» se viene dagli anni scorsi), costo, quanto è realistico e perché, link, contatto pubblico, messaggio pronto.

- Serve la data della pagina Steam e dell'uscita. Senza paese non compaiono i posti italiani.
- Il messaggio usa solo dati del progetto; quello che manca resta fra parentesi quadre. **Non completare le parentesi con invenzioni e non mandare mai niente al posto dell'utente.**
- Stampa e creator: un solo sollecito dopo 14 giorni; publisher dopo 28.
- Le date scadono. Prima di dire a qualcuno di candidarsi rileggi la pagina dell'evento, e aggiorna i file di dati con `read_on` e fonte quando una data cambia. L'elenco che copre più eventi è https://howtomarketagame.com/festivals/.

### Showcase e festival online (`promo_events.py`)

Oltre agli eventi di Steam (`steam_events.py`) esistono decine di vetrine **online e gratuite** che portano wishlist: showcase in diretta (Wholesome Direct, Future Games Show, Day of the Devs, Galaxies…), fest di terzi su Steam (organizzati da curatori o editori, con una pagina di saldo sul negozio), Creator Day e saldi di itch.io, thread fissi di Reddit, newsletter e stream che accettano segnalazioni, scena italiana.

- **Pianifica 8-12 candidature l'anno** a showcase e festival online, **prima quelle in tema col genere e quelle fattibili** (molti giochi presentati, poca selezione, nessuna tassa, line-up passate con giochi piccoli come il tuo). Gli showcase famosi sono tentativi (al massimo 2-3 l'anno): si provano, non sono il piano.
- `promo_events.py match --launch-dir launch --page <data> --demo <data> --launch <data>` dice quali eventi accettano il gioco nella fase in cui sarà (Coming Soon, demo, Early Access) e perché gli altri no; `deadlines` scrive i passi 👤 "candidati a X entro Y" in `calendar.md` e `TODO.md`, una volta sola, e il report per mese con il **valore** (pubblico × probabilità × tema) e il prossimo passo con la data.
- Date non pubblicate = **[DA VERIFICARE]** con i mesi abituali; il promemoria cade all'apertura abituale. Le candidature le invia sempre il proprietario.
- Prepara una volta il materiale che chiedono quasi tutti: trailer di 60-90 s senza musica coperta da copyright, 30 s di gameplay, 4-6 screenshot, descrizione di una riga, link alla pagina Steam e, se c'è, alla demo. Alcuni showcase chiedono l'anteprima esclusiva del trailer: non pubblicarlo altrove prima.
- **Gli eventi fisici (PAX, gamescom, EGX…) sono facoltativi.** Per un team di 1-3 persone fuori dagli USA costano migliaia di euro tra stand, viaggio e build da fiera e portano soprattutto contatti; prima le vetrine online. Un evento fisico vicino e gratuito (es. un'area indie selezionata in Italia) può valere come test con giocatori veri.

---

## FASE 9: community, playtest e kit del test reale

Output: **`launch/07-community.md`**.

- **Community del genere**: subreddit, server Discord, forum e gruppi dove vive il pubblico del playbook, con le regole di autopromozione **verificate** di ciascuno:

  ```bash
  export REDDIT_CLIENT_ID=... REDDIT_CLIENT_SECRET=... REDDIT_USER_AGENT="launch-research/1.0 by u/<nome>"
  python3 <skill>/scripts/research/reddit_rules.py IndieDev indiegaming playmygame DestroyMyGame -o launch/_raw/reddit_rules.md
  ```
  Se risponde `403 Blocked` (senza OAuth succede quasi sempre), leggi la sidebar a mano e scrivilo in `ricerche-manuali.md`. Formati narrativi (problema risolto, clip curiosa, lezione appresa), non "comprate il mio gioco". Dichiara l'uso di AI generativa dove community o piattaforma lo richiedono.
- **Discord e newsletter**: confronta il beneficio osservabile del canale con il lavoro di moderazione. Proponi una prova sostenibile, senza presumere un volume di vendite da raggiungere.
- **Cadenza di devlog**: frequenza e formato realistici per il team (meglio poco e costante).
- **Kit del test reale (Gate B)**, pronto da usare:
  1. **Testo di reclutamento** (versioni per Reddit, Discord, social) senza hype e con chiarezza su cosa si chiede.
  2. **Criteri di selezione** di sconosciuti (non amici compiacenti), mix di esperienza nel genere.
  3. **Questionario di 5 domande**: cosa hai capito del gioco, dove ti sei annoiato o confuso, cosa ti è piaciuto di più, quanto pagheresti, lo consiglieresti (0-10 e perché).
  4. **Scheda di osservazione** per sessioni dal vivo (minuto del primo dubbio, minuto del primo sorriso, cosa non ha capito, se ha ricominciato).
  5. **Eventi di telemetria**: inizio e fine sessione, durata, morte o fallimento, punto di abbandono, seconda sessione.
   6. **Prima del test** fissa soglie, popolazione, criteri di esclusione e finestra di ritorno spontaneo. Non scartare chi abbandona presto: è proprio il segnale da misurare. Riporta eventuali sessioni tecnicamente non misurabili separatamente. Una data prenotata non è un esito; applica il contratto Gate B in `02-audit-platform-pricing.md`.
   7. **Come confrontare** i risultati con la matrice 7.3: cosa si è osservato sulla build, con quanti giocatori e per quanto tempo? Solo questa prova propria può confermare o ridimensionare il rischio del panel; se il campione è insufficiente l'esito resta aperto.
  8. **Prima del Gate B**: 5 persone una alla volta (stessa consegna, annota il primo momento di decisione, dove esitano, se ripartono da sole) e una **prova su macchina pulita** (installa da Steam, avvia, finisci, esci, riavvia; ID della build in ogni segnalazione). Sono 5 sessioni per trovare un intoppo che si ripete, **non** il Gate B: `references/11-prezzo-feature-e-percorso.md` §2.
  9. **Consenso e privacy**: dichiara cosa raccogli e perché, chiedi consenso per telemetria e registrazioni, conserva il minimo.

---

## FASE 10: branding, legale e fiscale

Output: **`launch/08-brand-legal.md`**. Non sei né avvocato né commercialista: segnala dove serve un professionista e non presentare mai cifre di imposte o contributi come fatti.

### Parte comune a tutti i paesi
- **Titolo e ricercabilità**: collisioni, caratteri speciali, memorabilità e pronuncia in inglese; marchi (EUIPO, TMview, USPTO, ufficio del paese del team).
- **Asset Steamworks**: dimensioni **attuali** di capsule e asset (verifica sulla documentazione Steamworks, cambiano), palette ad alto contrasto, localizzazione della capsule.
- **Questionari e classificazioni**: contenuti maturi, violenza, gambling o meccaniche assimilabili, rating (IARC/PEGI/ESRB) e dichiarazioni obbligatorie, incluso l'uso di AI. Verifica le policy di Valve.
- **Licenze**: asset, font, musica, plugin, middleware, modelli AI usati. Elenco con licenza e rischio (tabella `elemento | licenza | uso commerciale | attribuzione | rischio`). Per i giochi musicali la licenza della musica è un rischio primario.
- **Privacy**: policy e conformità (GDPR, CCPA) se ci sono telemetria, account o online.
- **Soci e proventi**: se ci sono più persone serve un accordo scritto sulla ripartizione prima di incassare (Steam paga un solo soggetto).

### Fiscale: parametrizzato per paese
Leggi il paese del team dal brief (Fase 0). Domande a cui rispondere per **qualunque** paese, con fonte ufficiale e data:
1. Steam richiede **interviste fiscali** (identità fiscale, modulo per i non residenti USA, ad es. W-8BEN/W-8BEN-E e trattati contro le doppie imposizioni): quali valgono per te?
2. Chi applica **IVA/sales tax** sulle vendite e chi la dichiara? (Di norma la piattaforma riscuote e versa; tu hai comunque obblighi di dichiarazione dei ricavi.)
3. Quale **forma giuridica o regime** (ditta individuale, società, regime agevolato) è sensato per la soglia di ricavi attesa?
4. Quali **contributi previdenziali** e **scadenze** si applicano?
5. Serve **partita IVA o equivalente** prima del primo pagamento?
6. Cosa va chiesto al **commercialista** prima di incassare?

Etichetta ogni cifra **[DA VERIFICARE]** con fonte dell'autorità fiscale del paese e rimando al professionista. Se il paese non è coperto, dichiara il limite invece di indovinare.

**Esempio: Italia** (se confermata nel brief): codice ATECO, regime forfettario o ordinario, contributi INPS (gestione separata o commercianti), partita IVA, scrittura privata tra soci, interviste fiscali Steam. Fonti: INPS, Agenzia delle Entrate. Intervalli, mai valori fissi.

Ogni file termina con TODO nel formato di `references/06-synthesis-output.md`.

---

## Cosa hanno fatto i B che vendono (dal mercato reale)

Prima di scegliere i canali, guarda in `calibration.json` → `marketing` (o `market_tracker.py timeline` sui B vincenti più vicini): quanti video di creator avevano prima e dopo l'uscita, quando è uscito il primo trailer, se c'era una demo e la Next Fest, quanti post Reddit, ogni quanto aggiornavano. I social sono raccolti con `entity_match.py`: conta solo ciò che parla davvero del gioco (precisione misurata su campioni etichettati a mano). TikTok, Instagram e X entrano nella timeline tramite Agent Reach (`reach.py`) quando `reach.py doctor` li dà pronti; per i canali non pronti le ricerche da fare a mano sono in `launch/ricerche-manuali.md` e i risultati si importano con `market_tracker.py manual --import`.

## Casi reali (social, creator, fest)

Da `references/09-reddit-casi.md` (257 casi da Reddit, 168 con fattori, 2026-11-03), da leggere prima di scegliere i canali:

- **Wishlist ogni 1.000 visualizzazioni** (mediana dei casi): YouTube con aggregatori o creator ~27, Instagram Reels ~11, X ~6, TikTok ~1,7, Shorts ~1,3, post Reddit ~0,7. Le view dei video brevi valgono poco: conta chi guarda.
- **Leve più confermate:** trailer agli aggregatori (Indie Games Hub, GameTrailers: 14 conferme, 3 smentite), showcase online (8 a 1), fest tematici di terzi (9 a 3), spinta dell'algoritmo (10 a 4). **Demo** e **Next Fest** sono pari (11 a 11, 17 a 11): moltiplicano quello che hai già.
- **Reddit:** i sub di tema del gioco danno 75-1.100 wishlist a post; r/IndieDev e r/gamedev quasi niente (350k view → 15). Il pianificatore ha abbassato r/IndieDev a "low".
- **Pubblicità:** Reddit Ads 0,5-2 $ a wishlist; creator TikTok pagati oltre 10 $.
- **Nei commenti dei successi** la causa più indicata sono creator, stampa e aggregatori (45% dei thread). `top_moves.py` propone "manda il trailer agli aggregatori" appena il trailer è pronto.
