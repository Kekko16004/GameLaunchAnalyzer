---
description: Genera 5 idee di gioco con prove dal mercato Steam vero, controlla i cloni, poi porta quella scelta a un concept pronto per game-developer
argument-hint: "[niente | la tua idea in una frase | prova | concept <nome>]"
---

Carica la skill `game-launch-strategist` in modalità **Idea** e seguila. Se il tuo ambiente non ha uno strumento per caricare le skill (per esempio Codex), leggi tu `SKILL.md` dalla cartella della skill (`~/.agents/skills/game-launch-strategist/`, o il link `~/.claude/skills/game-launch-strategist/`) e poi `references/12-generatore-idee.md`. Richiesta dell'utente: $ARGUMENTS

1. **Vuota:** il giro completo, dalle domande alle 5 idee. **Una frase:** è l'idea grezza, entra tra le 5 e viene giudicata come le altre. **`prova`:** la prova rapida dell'idea scelta. **`concept <nome>`:** il concept completo dell'idea scelta.
2. Non proporre idee prima di avere letto il mercato (`idea_lab.py market`) e pescato gli spunti (`idea_lab.py sparks`). Non mostrarle prima che `idea_lab.py check` sia pulito.
3. Proponi sempre una versione più forte (`idea_lab.py improve`, sezione 4b), anche se non viene chiesta. Obiettivo: 45% prudente; se non ci si arriva, dillo.
4. Scrivi solo in `launch/`. Il `GDD.md` è di `game-developer`.
