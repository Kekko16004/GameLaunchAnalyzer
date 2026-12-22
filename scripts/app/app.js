// The page of app.py. All text from the project's files goes in as text, never as markup; documents arrive already escaped by the server.
(() => {
  "use strict";
  const root = document.getElementById("app"), say = document.getElementById("say"), key = document.querySelector("meta[name=key]").content;
  const embedded = document.getElementById("data") && JSON.parse(document.getElementById("data").textContent);
  let V = embedded ? embedded.view : null, timer = 0;

  const h = (tag, a, ...kids) => {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(a || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else if (k === "class") e.className = v; else if (k in e && typeof v !== "string") e[k] = v; else e.setAttribute(k, v === true ? "" : v);
    }
    e.append(...kids.flat(3).filter(x => x !== null && x !== undefined && x !== false && x !== ""));
    return e;
  };
  const S = (tag, a, ...kids) => { const e = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const [k, v] of Object.entries(a || {})) e.setAttribute(k, v); e.append(...kids); return e; };
  const pct = x => x < .01 ? "meno dell'1%" : x > .99 ? "oltre il 99%" : Math.round(100 * x) + "%";
  const it = (n, d) => Number(n).toLocaleString("it-IT", { maximumFractionDigits: d ?? 0, minimumFractionDigits: d && n % 1 ? d : 0, useGrouping: "always" });
  const usd = n => it(n, 2) + " $";
  const day = s => { const d = new Date(String(s).slice(0, 10) + "T12:00"); return isNaN(d) ? String(s || "") : d.toLocaleDateString("it-IT", { day: "numeric", month: "short", year: "numeric" }); };
  const WHO = { me: "Tu", claude: "Claude", both: "Tu e Claude", dev: "GameDeveloperSkill" };

  const tell = (t, bad) => { clearTimeout(timer); say.className = bad ? "bad" : ""; say.textContent = t; timer = setTimeout(() => say.textContent = "", bad ? 7000 : 2600); };
  const call = async (path, body) => {
    let r, d;
    try {
      r = await fetch("/api/" + path, { method: body ? "POST" : "GET", headers: { "X-Key": key, ...(body ? { "Content-Type": "application/json" } : {}) }, body: body && JSON.stringify(body) });
      d = await r.json();
    } catch { throw new Error("L'app è chiusa. Riaprila da Claude o dal terminale, poi ricarica la pagina."); }
    if (!r.ok) throw new Error(d.error || "Qualcosa non ha funzionato.");
    return d;
  };
  const change = async (path, body, ok) => { try { V = await call(path, body); draw(true); if (ok) tell(ok); return true; } catch (e) { tell(e.message, true); return false; } };
  const copy = async (t, ok) => {
    try { await navigator.clipboard.writeText(t); }
    catch { const x = h("textarea", { style: "position:fixed;opacity:0" }); x.value = t; document.body.append(x); x.select(); document.execCommand("copy"); x.remove(); }
    tell(ok || "Copiato");
  };

  // ------------------------------------------------------------------ frame
  const pages = () => [["previsione", "Previsione"], ["mercato", "Mercato"], ["contenuti", "Contenuti"], ["invii", "Dove mandarlo"], ["telefono", "Telefono"], ["documenti", "Documenti"]].filter(([id]) => V && (id !== "contenuti" || V.contents) && (id !== "invii" || V.places) && (id !== "telefono" || V.phone && (V.phone.ok || !V.readonly)));
  const now = () => V.stages.find(s => s.state === "now");
  const where = () => { const [a, b] = decodeURIComponent(location.hash.slice(1)).split("/"); return [a || "percorso", b || ""]; };

  function rail(page, sub) {
    const cur = page === "percorso" ? (V.stages.some(s => s.id === sub) ? sub : now().id) : "";
    return h("aside", { class: "rail" }, h("p", { class: "game" }, V.game),
      (V.projects || []).length > 1 && h("details", {}, h("summary", {}, "Cambia gioco"), V.projects.filter(p => p.folder !== V.folder).map(p => h("button", { type: "button", title: p.folder, onclick: async () => { if (await change("open", { folder: p.folder })) location.hash = ""; } }, p.name))),
      h("nav", { "aria-label": "Percorso" }, h("ol", { class: "path" }, V.stages.map(s => h("li", {}, h("a", { class: s.state, href: "#percorso/" + s.id, "aria-current": s.id === cur ? "page" : null },
        h("i", { "aria-hidden": "true" }, s.state === "done" ? "✓" : ""), h("span", {}, s.name), s.state === "now" ? h("em", {}, "sei qui") : s.state === "gap" ? h("em", {}, "saltata") : null))))),
      h("nav", { class: "more", "aria-label": "Altre pagine" }, pages().map(([id, n]) => h("a", { href: "#" + id, "aria-current": page === id ? "page" : null }, n))),
      !V.readonly && h("p", { class: "end" }, h("button", { class: "link small", type: "button", onclick: async () => { try { await call("quit", {}); root.replaceChildren(h("p", { class: "boot" }, "App chiusa. Puoi chiudere anche questa scheda.")); } catch (e) { tell(e.message, true); } } }, "Chiudi l'app")));
  }

  function draw(keep) {
    const [page, sub] = where(), y = scrollY, id = keep && document.activeElement && document.activeElement.id;
    document.title = V.game + " · " + (pages().find(p => p[0] === page) || [0, "Percorso"])[1];
    const body = ({ previsione: forecast, mercato: market, contenuti: V.contents && contents, invii: V.places && places, telefono: V.phone && phone, documenti: () => docs(sub) }[page] || (() => path(sub)))();
    root.replaceChildren(h("div", { class: "frame" }, rail(page, sub), body));
    root.querySelectorAll("[data-late]").forEach(e => e.late());
    const list = root.querySelector(".path"), at = list && (list.querySelector("[aria-current]") || list.querySelector(".now"));
    if (at && list.scrollWidth > list.clientWidth) list.scrollLeft = at.offsetLeft - 60;
    if (keep) { scrollTo(0, y); id && document.getElementById(id)?.focus({ preventScroll: true }); } else scrollTo(0, 0);
  }

  // ------------------------------------------------------------------ the path
  function path(sub) {
    const s = V.stages.find(x => x.id === sub) || now(), open = s.steps.filter(x => !x.done), done = s.steps.filter(x => x.done);
    const late = s.state === "now" ? V.stages.filter(x => x !== s).flatMap(x => x.steps.filter(y => y.late).map(y => ({ ...y, from: x.name }))) : [];
    const lines = [...late, ...open];
    return h("main", { class: "two" }, h("div", { class: "work" },
      h("h1", {}, s.name), h("p", { class: "lead" }, s.line), V.empty && h("p", { class: "note hot" }, "Qui non c'è ancora un progetto. Comincia da Claude: copia la richiesta del primo passo."),
      V.only_gdd && s.state === "now" && h("p", { class: "note hot" }, "Ho trovato il GDD, ma nessuna analisi di lancio. Se il gioco è già più avanti, apri la tappa giusta nel percorso e segna come fatte quelle prima."),
      s.state === "gap" && h("p", { class: "note" }, "Il progetto è andato oltre, ma nei file non c'è la prova che questa tappa sia stata superata. Se è stata fatta, segnala qui sotto."),
      s.state === "done" && h("p", { class: "note" }, "Tappa finita" + (s.on ? " il " + day(s.on) : "") + "."),
      V.notes.map(n => h("p", { class: "note small" }, n)),
      lines.length > 0 && h("ol", { class: "steps" }, limited(lines, 7, (x, i) => step(x, i === 0 && s.state === "now", s))),
      done.length > 0 && h("details", { class: "row" }, h("summary", { class: "mut" }, done.length === 1 ? "1 passo fatto" : done.length + " passi fatti"), h("ol", { class: "steps" }, done.map(x => step(x, false, s)))),
      !V.readonly && adder(s), tool(s), s.state === "now" && s.id !== "pezzo" && quality(), !V.readonly && closer(s, open.length)), side());
  }

  function limited(items, n, make) {
    if (items.length <= n + 2) return items.map(make);
    const li = h("li", {}, h("span"), h("button", { class: "link", type: "button", onclick: () => li.replaceWith(...items.slice(n).map((x, i) => make(x, i + n))) }, `Mostra gli altri ${items.length - n}`));
    return [...items.slice(0, n).map(make), li];
  }

  function step(x, first, s) {
    const id = "s-" + x.id.replace(/\W/g, "-"), bot = ["claude", "dev", "both"].includes(x.owner);
    const set = v => change("step", { id: x.id, done: v }, v ? "Fatto" : "Riaperto");
    return h("li", { class: (first ? "first" : "") + (x.done ? " is-done" : "") }, h("input", { type: "checkbox", id, checked: x.done, disabled: V.readonly, "aria-label": "Fatto: " + x.text, onchange: e => set(e.target.checked) }),
      h("div", {}, h("h3", {}, h("label", { for: id }, x.text)), x.why && h("p", {}, x.why), (x.due || x.from) && h("p", { class: "small" }, x.late && h("span", { class: "stop" }, "In ritardo: "), x.due && "entro il " + day(x.due), x.from && ` · tappa ${x.from}`)),
      h("span", { class: "who" }, WHO[x.owner] || ""),
      !V.readonly && !x.done && (first || bot) && h("div", { class: "do" }, bot && h("button", { type: "button", class: first ? "go" : "", onclick: () => copy(request(x, s), "Richiesta copiata: incollala in Claude Code") }, "Copia la richiesta per Claude"), first && !bot && h("button", { type: "button", class: "go", onclick: () => set(true) }, "Segna come fatto")));
  }

  const request = (x, s) => `Usa la skill ${x.owner === "dev" ? "game-developer" : "game-launch-strategist"} sul progetto «${V.game}» (cartella di lancio: ${V.folder}).\nTappa: ${s.name}. ${s.line}\nPasso da fare: ${x.text}.${x.why ? "\n" + x.why : ""}\n` +
    (x.owner === "dev" && s.id === "prova" ? "Parti da launch/idea/GDD-bozza.md, se c'è.\n" : "") + `Quando hai finito, segna il passo con: app.py --launch-dir "${V.folder}" step done --id "${x.id}"`;

  function adder(s) {
    const box = h("div"), open = h("button", { class: "link", type: "button", onclick: () => {
      const t = h("input", { maxLength: 200, required: true, id: "new-step" }), o = h("select", {}, Object.entries(WHO).map(([k, v]) => h("option", { value: k }, v)));
      const f = h("form", { class: "add", onsubmit: e => { e.preventDefault(); change("step/add", { stage: s.id, text: t.value, owner: o.value }, "Aggiunto"); } }, h("label", {}, h("span", {}, "Cosa c'è da fare"), t), h("label", {}, h("span", {}, "Chi lo fa"), o), h("button", {}, "Aggiungi"));
      box.replaceChildren(f); t.focus();
    } }, "Aggiungi un passo");
    box.append(open);
    return box;
  }

  function closer(s, left) {
    if (s.state === "next") return h("p", { class: "row" }, h("button", { class: "link", type: "button", onclick: () => change("stage", { id: s.id, done: true }, "Tappa segnata") }, "Questa tappa è già fatta"));
    if (s.state === "done") return h("p", { class: "row" }, h("button", { class: "link", type: "button", onclick: () => change("stage", { id: s.id, done: false }, "Tappa riaperta") }, "Riapri questa tappa"));
    const go = async () => { if (await change("stage", { id: s.id, done: true }, "Tappa finita")) location.hash = ""; }, box = h("div", { class: "row" });
    box.append(h("button", { type: "button", class: left ? "" : "go", onclick: () => {
      if (!left || s.state === "gap") return go();
      box.replaceChildren(h("p", { class: "full" }, left === 1 ? "Resta un passo aperto. Vuoi andare avanti lo stesso?" : `Restano ${left} passi aperti. Vuoi andare avanti lo stesso?`), h("button", { type: "button", onclick: go }, "Vai avanti"), h("button", { type: "button", onclick: () => draw(true) }, "Resta qui"));
    } }, "Tappa finita"));
    return box;
  }

  function side() {
    const f = V.forecast, al = V.market.alerts;
    return h("aside", { class: "side" }, h("h2", {}, "Probabilità di riuscita"),
      f && f.ok ? [h("p", { class: "big est", style: "margin:14px 0 8px" }, String(Math.round(100 * f.careful)), h("small", {}, "%")), h("p", { class: "mut" }, "Stima prudente. «Riuscita» vuol dire oltre 30 recensioni nel primo mese."),
        h("dl", { class: "facts" }, f.facts.map(x => h("div", {}, h("dt", {}, cap(x.label)), h("dd", {}, pct(x.p)))), key3(f).map(x => h("div", {}, h("dt", {}, x.demo ? `Demo con ${x.demo} recensioni` : cap(x.label)), h("dd", { class: "est" }, pct(x.p))))),
        h("p", { class: "mut small", style: "margin-top:14px" }, "Bianco: dato vero. Azzurro: stima."), h("p", { class: "small", style: "margin-top:8px" }, h("a", { href: "#previsione" }, "Cosa la sposta"))]
        : [h("p", { class: "mut", style: "margin-top:12px" }, f && f.why ? "Per questo gioco il modello non dà un numero: " + f.why + "." : "Mancano il prezzo e i tag del gioco: con quelli il numero arriva subito."), h("p", { style: "margin-top:12px" }, h("a", { href: "#previsione" }, "Vai alla previsione"))],
      (V.soon || []).length > 0 && h("div", { style: "margin-top:34px" }, h("h2", {}, "Prossime scadenze"), h("ul", { class: "soon" }, V.soon.map(x => h("li", {}, h("a", { href: "#" + x.page }, x.text), h("span", { class: x.late ? "stop small" : "mut small" }, (x.late ? "in ritardo: " : "") + (x.estimated ? "verso il " : "") + day(x.on)))))),
      al.length > 0 && h("div", { style: "margin-top:34px" }, h("h2", {}, "Novità dal mercato"), h("ul", { style: "margin-top:8px;display:grid;gap:10px" }, al.slice(0, 3).map(a => h("li", {}, a.text))), al.length > 3 && h("p", { class: "small", style: "margin-top:8px" }, h("a", { href: "#mercato" }, `Tutte le ${al.length} novità`))));
  }
  const brief = t => { t = String(t || ""); if (t.length < 160) return t; const c = t.slice(0, 160); return c.slice(0, Math.max(c.lastIndexOf(" "), 100)).replace(/[\s,;:.]+$/, "") + "…"; };
  const cap = t => t.charAt(0).toUpperCase() + t.slice(1);
  const key3 = f => f.points.filter(p => !p.demo || p.demo === (f.points.filter(x => x.demo)[1] || {}).demo);

  // the tool that belongs to the stage
  function tool(s) {
    if (s.id === "concept" && V.questions.length) return h("section", {}, h("h2", {}, "Domande ancora aperte"), h("ul", { class: "copy" }, V.questions.map(q => h("li", {}, q))));
    if (s.id === "prova") return tests();
    if (s.id === "pezzo") return quality();
    if (s.id === "pagina" && V.store.length) return h("section", {}, h("h2", {}, "Testi da incollare in Steamworks"), h("ol", { class: "copy" }, limited(V.store, 8, x => h("li", {}, h("div", {}, h("p", { class: "mut small" }, x.label), h("pre", {}, x.value)), h("button", { type: "button", onclick: () => copy(x.value) }, "Copia")))));
    if (s.id === "demo" && V.forecast && V.forecast.ok) return exam();
    if (s.id === "lancio" && !V.readonly) return date();
    if (s.id === "dopo") return after();
    return null;
  }

  const STATE = { "da fare": "da fare", "poche persone": "servono altre persone", passata: "superata", fallita: "non superata", incerta: "incerta" }, TEST = { racconto: "Si racconta?", gesto: "Il gesto diverte?", scelta: "Lo sceglierebbero?" };
  function tests() {
    const t = V.tests;
    if (!t.rows.length) return null;
    return h("section", {}, h("h2", {}, "Registra la prova"), h("p", { class: "mut" }, "Le soglie sono fissate prima di vedere i risultati. Amici e parenti non contano."),
      t.other && h("p", { class: "note small" }, `In questa cartella c'è già la prova di «${t.other}». Al primo risultato viene messa da parte, non cancellata.`),
      t.started && h("p", { class: "note" }, cap(t.call) + "."),
      h("ol", { class: "tests" }, t.rows.map(r => {
        const yes = h("input", { type: "number", min: 0, max: 1000, required: true }), n = h("input", { type: "number", min: 1, max: 1000, required: true });
        return h("li", {}, h("h3", {}, TEST[r.key] || r.key), h("p", { class: "mut", style: "max-width:66ch" }, r.what), h("p", { class: "small", style: "margin-top:6px" }, `Un sì quando ${r.yes_when}. Servono ${r.need} persone: avanti da ${pct(r.go)}, stop sotto ${pct(r.stop)}.`),
          r.asked > 0 && h("p", { style: "margin-top:8px" }, h("b", {}, `${r.yes} sì su ${r.asked}: `), h("span", { class: r.state === "fallita" ? "stop" : "" }, STATE[r.state]), h("span", { class: "mut" }, `. Il valore vero può stare fra ${pct(r.range[0])} e ${pct(r.range[1])}.`)),
          !V.readonly && h("form", { onsubmit: e => { e.preventDefault(); if (+yes.value > +n.value) return tell("I sì non possono essere più delle persone sentite.", true); change("test", { key: r.key, yes: +yes.value, asked: +n.value }, "Registrato"); } }, h("label", {}, h("span", {}, "Persone sentite"), n), h("label", {}, h("span", {}, "Sì"), yes), h("button", {}, "Aggiungi")));
      })));
  }

  function quality() {
    const q = V.quality;
    if (!q) return null;
    const G = { pass: "superato", fail: "non superato", pending: "in attesa", unknown: "non documentato" };
    return h("section", {}, h("h2", {}, "Ultima analisi" + (q.updated ? ", " + day(q.updated) : "")), q.summary && h("p", { class: "mut" }, (q.color ? `Giudizio ${q.color}. ` : "") + q.summary),
      q.gates.length > 0 && h("dl", { class: "facts" }, q.gates.map(g => h("div", {}, h("dt", {}, g.name, g.note && h("span", { class: "small", style: "display:block" }, g.note)), h("dd", { class: g.state === "fail" ? "stop" : "" }, G[g.state])))),
      q.risks.length > 0 && [h("h3", { style: "margin-top:20px" }, "Rischi"), h("ul", { style: "display:grid;gap:6px;margin-top:6px" }, q.risks.map(r => h("li", { class: "mut" }, r)))]);
  }

  function exam() {
    const f = V.forecast, inp = h("input", { type: "number", min: 0, max: 100000, required: true, value: String(f.inputs.demo_reviews || 0), id: "demo-n" });
    return h("section", {}, h("h2", {}, "L'esame della demo"), h("p", { class: "mut" }, "Le recensioni della demo sono un risultato, non una leva: comprarle o chiederle non cambia il gioco."),
      h("dl", { class: "facts", style: "max-width:460px" }, h("div", {}, h("dt", {}, `Oggi, con ${f.inputs.demo_reviews || 0} recensioni`), h("dd", { class: "est" }, pct(f.careful))), f.points.filter(p => p.demo).map(p => h("div", {}, h("dt", {}, `Se arriva a ${p.demo}`), h("dd", { class: "est" }, pct(p.p))))),
      !V.readonly && h("form", { class: "row", onsubmit: e => { e.preventDefault(); change("plan", { change: { demo_reviews: +inp.value }, why: `demo a ${inp.value} recensioni` }, "Salvato, previsione rifatta"); } }, h("label", {}, h("span", {}, "Recensioni della demo, oggi"), inp), h("button", {}, "Salva")));
  }

  function date() {
    const d = h("input", { type: "date", value: V.release || "", id: "rel" });
    return h("section", {}, h("h2", {}, "Data di uscita"), h("p", { class: "mut" }, "Con la data, la pagina Mercato avvisa se un gioco vicino esce negli stessi giorni."), h("form", { class: "row", onsubmit: e => { e.preventDefault(); change("release", { date: d.value }, "Salvato"); } }, h("label", {}, h("span", {}, "Uscita prevista"), d), h("button", {}, "Salva")));
  }

  function after() {
    const f = V.forecast && V.forecast.ok ? V.forecast : {}, exp = { copies_30d: f.copies_30d, copies_year1: f.copies };
    return h("section", {}, h("h2", {}, "Previsione e realtà"), h("p", { class: "mut" }, "I numeri veri stanno in Steamworks. Scriverli qui serve anche a sapere quanto fidarsi delle prossime previsioni."),
      h("ol", { class: "copy" }, V.actual.map(a => {
        const i = h("input", { type: "number", min: 0, required: true, value: a.value === null ? "" : String(a.value), "aria-label": a.label, id: "m-" + a.key, style: "width:130px" }), e = exp[a.key];
        return h("li", {}, h("div", {}, h("h3", {}, a.label), e && h("p", { class: "est" }, `Previsto: da ${it(e.low)} a ${it(e.high)}, al centro ${it(e.mid)}`)), V.readonly ? h("b", {}, a.value === null ? "non ancora" : it(a.value)) : h("form", { class: "row", style: "margin:0;flex-wrap:nowrap", onsubmit: x => { x.preventDefault(); change("metric", { key: a.key, value: +i.value }, "Salvato"); } }, i, h("button", {}, "Salva")));
      })));
  }

  // ------------------------------------------------------------------ forecast
  function forecast() {
    const f = V.forecast;
    if (!f || !f.ok) return h("main", {}, h("div", { class: "wide" }, h("h1", {}, "Previsione"), h("p", { class: "lead" }, f && f.why ? `Il modello non dà un numero: ${f.why}.` : "Bastano il prezzo e i tag. Quello che non sai lascialo com'è: il modello userà il gioco medio e lo dirà."), !V.readonly && start(f ? f.inputs : {}), trust()));
    const holder = h("div", { class: "scale" });
    holder.dataset.late = ""; holder.late = () => scale(holder, f, null);
    return h("main", {}, h("div", { class: "wide" }, h("h1", {}, "Previsione"),
      h("div", { class: "top" }, h("p", { class: "big est" }, String(Math.round(100 * f.careful)), h("small", {}, "%")), h("p", {}, h("b", {}, "di superare 30 recensioni nel primo mese."), h("br"), h("span", { class: "mut" }, `Stima prudente: il modello dice ${pct(f.p)}, abbassato di quanto ha sbagliato in passato. ` + (f.missing.length ? "Quello che non hai ancora scritto vale come nel gioco medio." : f.basis === "piano" ? "Conta un buon piano di lancio, che devi ancora fare." : "Con i dati del gioco di oggi."))),
        f.copies && h("dl", { class: "money" }, h("div", {}, h("dt", {}, "Copie, primo anno"), h("dd", { class: "est" }, it(f.copies.mid), h("span", {}, `da ${it(f.copies.low)} a ${it(f.copies.high)}`))), f.net && h("div", {}, h("dt", {}, "Netto, primo anno"), h("dd", { class: "est" }, it(f.net.mid) + " $", h("span", {}, `da ${it(f.net.low)} a ${it(f.net.high)}`))))),
      holder, h("p", { class: "mut small" }, "Sopra, in azzurro: stime per " + V.game + ". Sotto, in bianco: quanti ce l'hanno fatta davvero nell'ultimo anno."), f.facts.filter(x => x.hits).map(x => h("p", { class: "mut small" }, `«Giochi come il tuo»: ${x.hits} su ${x.n} piccoli studi con gli stessi tag principali (${x.tags.join(", ")}), prezzo e lingue simili. È la media di oggi, non una promessa: i gruppi migliori l'anno dopo di solito calano.`)),
      f.missing.length > 0 && h("details", { class: "note small" }, h("summary", {}, f.missing.length === 1 ? "Manca un'informazione: al suo posto c'è il gioco medio" : `Mancano ${f.missing.length} informazioni: al loro posto c'è il gioco medio`), h("ul", { style: "margin-top:8px" }, f.missing.map(x => h("li", { class: "mut" }, cap(x.replace(/^[a-z_0-9]+: /, "")))))),
      !V.readonly && whatif(f, holder),
      f.levers.length > 0 && h("section", {}, h("h2", {}, "Cosa hanno in più quelli che ce la fanno"), h("p", { class: "mut" }, "Sono somiglianze, non garanzie: conta su metà del guadagno."), h("dl", { class: "facts" }, f.levers.map(l => h("div", {}, h("dt", {}, l.label), h("dd", { class: "est" }, `fino a +${Math.round(100 * l.gain)} punti`))))),
      f.history.length > 1 && h("section", {}, h("h2", {}, "Come è cambiata"), h("dl", { class: "facts" }, [...f.history].reverse().map(x => h("div", {}, h("dt", {}, day(x.on) + ": " + x.why), h("dd", { class: "est" }, pct(x.p)))))),
      trust()));
  }

  function start(i) {
    const p = h("input", { type: "number", step: "0.01", min: .49, max: 99.99, required: true, value: i.price ? String(i.price) : "", id: "st-p" }), t = h("input", { required: true, value: (i.tags || []).join(", "), placeholder: "Incremental, Automation, Co-op", id: "st-t" }), l = h("input", { type: "number", min: 1, max: 60, value: i.languages ? String(i.languages) : "", id: "st-l" });
    return h("form", { style: "display:grid;gap:18px;max-width:560px;margin-top:26px", onsubmit: e => { e.preventDefault(); change("plan", { change: { price: +p.value, tags: t.value, ...(l.value ? { languages: +l.value } : {}) }, why: "prima previsione" }, "Previsione fatta"); } },
      h("label", {}, h("span", {}, "Tag di Steam in inglese, dal più importante"), t), h("label", {}, h("span", {}, "Prezzo in dollari"), p), h("label", {}, h("span", {}, "Lingue, se lo sai"), l), h("div", {}, h("button", { class: "go" }, "Fai la previsione")));
  }

  function whatif(f, holder) {
    const i = f.inputs, base = { price: i.price, languages: i.languages || 0, demo_reviews: i.demo_reviews ?? -1, multiplayer: !!i.multiplayer, next_fest: !!i.next_fest, tags: i.tags.join(", ") }, cur = { ...base };
    const out = h("p", { style: "min-height:3em" }), save = h("button", { type: "button", disabled: true }, "Salva come dati del gioco"), back = h("button", { type: "button", class: "link" }, "Rimetti com'era");
    let t = 0, seq = 0;
    const diff = () => Object.fromEntries(Object.entries(cur).filter(([k, v]) => v !== base[k]));
    const keepable = () => { const { demo_reviews, ...rest } = diff(); return rest; };      // a guess about the demo is never saved as a fact
    const run = async () => {
      const d = diff(), n = ++seq;
      save.disabled = !Object.keys(keepable()).length;
      if (!Object.keys(d).length) { out.textContent = "Muovi qualcosa: il segno bianco sulla scala mostra dove arriveresti."; scale(holder, f, null); return; }
      try {
        const r = await call("whatif", { change: d });
        if (n !== seq) return;
        const g = Math.round(100 * r.careful) - Math.round(100 * f.careful);
        out.replaceChildren(h("b", { class: "est" }, "Così sarebbe " + pct(r.careful)), ` (${g > 0 ? "+" : ""}${g} ${Math.abs(g) === 1 ? "punto" : "punti"}). ` + (r.copies ? `Copie nel primo anno: al centro ${it(r.copies.mid)}, da ${it(r.copies.low)} a ${it(r.copies.high)}. ` : ""),
          h("span", { class: "mut" }, ["demo_reviews" in d && "Le recensioni della demo si guadagnano, non si scelgono: si scrivono nella tappa Demo pubblica, quando ci sono.",
            (("price" in d && cur.price > base.price) || ("languages" in d && cur.languages > base.languages)) && "Prezzo e lingue valgono solo se il gioco dura quanto quelli che riescono così, con traduzioni curate.", ("multiplayer" in d || "tags" in d) && "Co-op e tag valgono solo se nel gioco ci sono davvero e si vedono nei primi minuti."].filter(Boolean).join(" ")));
        scale(holder, f, r.careful);
      } catch (e) { if (n === seq) { out.replaceChildren(h("span", { class: "stop" }, e.message)); save.disabled = true; } }
    };
    const later = () => { clearTimeout(t); t = setTimeout(run, 140); };
    const slide = (k, name, lo, hi, st, show) => { const b = h("b", {}, show(cur[k])), x = h("input", { type: "range", min: lo, max: Math.max(hi, base[k]), step: st, value: String(cur[k]), oninput: () => { cur[k] = +x.value; b.textContent = show(cur[k]); later(); } }); return h("label", {}, h("span", {}, name, b), x); };
    const tick = (k, name) => { const x = h("input", { type: "checkbox", checked: cur[k], onchange: () => { cur[k] = x.checked; later(); } }); return h("label", { class: "check" }, x, name); };
    const tags = h("textarea", { rows: 2, id: "wi-tags", oninput: () => { cur.tags = tags.value.trim() === "" ? base.tags : tags.value; later(); } });
    tags.value = cur.tags;
    const names = { price: "prezzo", languages: "lingue", demo_reviews: "demo", multiplayer: "co-op", next_fest: "Next Fest", tags: "tag" };
    save.onclick = () => { const d = keepable(); change("plan", { change: d, why: Object.keys(d).map(k => names[k]).join(", ") }, "Salvato, previsione rifatta"); };
    back.onclick = () => draw(true);
    const prices = v => usd(v);
    const sec = h("section", {}, h("h2", {}, "E se…"), h("div", { class: "try" }, slide("price", "Prezzo", .99, 29.99, 1, prices), slide("languages", "Lingue", i.languages ? 1 : 0, 30, 1, v => v ? String(v) : "non detto"), slide("demo_reviews", "Recensioni della demo", i.demo_reviews === undefined || i.demo_reviews === null ? -1 : 0, 50, 1, v => v < 0 ? "non detto" : String(v)),
      tick("multiplayer", "Co-op o multigiocatore"), tick("next_fest", "Steam Next Fest"), h("label", { class: "full" }, h("span", {}, "Tag, dal più importante"), tags)), h("div", { style: "margin-top:18px;max-width:72ch" }, out), h("div", { class: "row" }, save, back));
    run();
    return sec;
  }

  const width = (() => { const c = document.createElement("canvas").getContext("2d"); return (t, f) => { c.font = f; return c.measureText(t).width; }; })();
  function scale(box, f, trial) {
    const W = Math.max(280, box.clientWidth), pad = 16, X = p => pad + p * (W - 2 * pad), demo = f.points.filter(p => p.demo), row = 24, items = [];
    const put = (list, x, text, font, min) => { const w = width(text, font) + 14, c = Math.min(W - w / 2, Math.max(w / 2, x)); let l = min || 0; while (list.some(o => o.l === l && Math.abs(o.c - c) < (o.w + w) / 2)) l++; const o = { l, c, w }; list.push(o); return o; };
    const F = "400 15px Barlow, sans-serif", B = "600 18px Barlow, sans-serif";
    const small = f.points.map(p => ({ p, at: put(items, X(p.p), p.demo ? String(p.demo) : p.label, F) }));
    const group = demo.length > 1 && put(items, (X(demo[0].p) + X(demo[demo.length - 1].p)) / 2, "recensioni della demo", F, Math.max(...small.filter(s => s.p.demo).map(s => s.at.l)) + 1);
    const today = put(items, X(f.careful), "oggi", B, 1), test = trial === null ? null : put(items, X(trial), "la tua prova", "600 15px Barlow, sans-serif", 1);
    const top = (Math.max(...items.map(o => o.l)) + 1) * row + 34, y = o => top - 36 - o.l * row, below = [], svg = S("svg", { role: "img", height: 10, "aria-label": `Scala da 0 a 100. Oggi ${pct(f.careful)}. ` + f.points.map(p => `${p.demo ? "Demo con " + p.demo + " recensioni" : p.label}: ${pct(p.p)}`).join(". ") + ". " + f.facts.map(x => `${x.label}: ${pct(x.p)}`).join(". ") });
    const step = W < 560 ? 5 : 2;
    for (let v = 0; v <= 100; v += step) { const big = v % 10 === 0; svg.append(S("line", { x1: X(v / 100), x2: X(v / 100), y1: top - (big ? 18 : 9), y2: top, stroke: big ? "#7A8188" : "#41474D", "stroke-width": big ? 1.5 : 1 })); }
    svg.append(S("line", { x1: X(0), x2: X(1), y1: top, y2: top, stroke: "#7A8188", "stroke-width": 1.5 }));
    for (let v = 0; v <= 100; v += 20) svg.append(S("text", { x: X(v / 100), y: top + 22, "text-anchor": v === 0 ? "start" : v === 100 ? "end" : "middle", dx: v === 0 ? -4 : v === 100 ? 4 : 0 }, String(v)));
    const dot = (p, o, text, name, st) => {
      const g = S("g", { class: "pt", tabindex: 0, role: "img", "aria-label": `${name}: ${pct(p)}` }), x = X(p);
      g.append(S("rect", { x: x - 14, y: y(o) - 16, width: 28, height: top - y(o) + 28, fill: "transparent" }), S("line", { x1: x, x2: x, y1: y(o) + 6, y2: top, stroke: st.c, "stroke-width": st.w, ...(st.d ? { "stroke-dasharray": "3 4" } : {}) }), S("circle", { cx: x, cy: top, r: st.r, fill: st.f, stroke: st.c, "stroke-width": 2 }), S("text", { x: o.c, y: y(o), "text-anchor": "middle", class: st.t }, text));
      const on = () => { tip.textContent = `${name}: ${pct(p)}`; document.body.append(tip); const r = g.querySelector("circle").getBoundingClientRect(); tip.style.left = Math.min(innerWidth - tip.offsetWidth - 8, Math.max(8, r.x + r.width / 2 - tip.offsetWidth / 2)) + "px"; tip.style.top = r.bottom + 8 + "px"; }, off = () => tip.remove();
      g.addEventListener("mouseenter", on); g.addEventListener("focus", on); g.addEventListener("mouseleave", off); g.addEventListener("blur", off);
      svg.append(g);
    };
    small.forEach(({ p, at }) => dot(p.p, at, p.demo ? String(p.demo) : p.label, p.demo ? `Demo con ${p.demo} recensioni` : cap(p.label), { c: "#6FB1F5", w: 1.5, d: 1, r: 5, f: "#131517", t: "" }));
    if (group) svg.append(S("path", { d: `M${X(demo[0].p)} ${y(group) + 14}v-7H${X(demo[demo.length - 1].p)}v7`, fill: "none", stroke: "#7A8188" }), S("text", { x: group.c, y: y(group), "text-anchor": "middle" }, "recensioni della demo"));
    dot(f.careful, today, "oggi", "Oggi", { c: "#6FB1F5", w: 3, r: 8, f: "#6FB1F5", t: "t-now" });
    if (test) dot(trial, test, "la tua prova", "La tua prova", { c: "#F1F2F0", w: 2, r: 7, f: "#131517", t: "t-try" });
    f.facts.forEach(x => { const o = put(below, X(x.p), x.label, F), t0 = top + 34 + o.l * 62; svg.append(S("path", { d: `M${X(x.p)} ${top + 30}l7 12h-14z`, fill: "#F1F2F0" }), ...(o.l ? [S("line", { x1: X(x.p), x2: X(x.p), y1: top + 42, y2: t0 + 10, stroke: "#7A8188" })] : []), S("text", { x: X(x.p), y: t0 + 28, "text-anchor": "middle", class: "t-fact" }, pct(x.p)), S("text", { x: o.c, y: t0 + 48, "text-anchor": "middle" }, x.label)); });
    svg.setAttribute("height", top + 90 + Math.max(0, ...below.map(o => o.l)) * 62);
    box.replaceChildren(svg);
  }
  const tip = h("div", { id: "tip" });

  function trust() {
    const a = V.accuracy, W = 300;
    const mark = r => { const X = p => 6 + p * (W - 12), s = S("svg", { viewBox: `0 0 ${W} 22`, "aria-hidden": "true" }); s.append(S("line", { x1: 6, x2: W - 6, y1: 11, y2: 11, stroke: "#41474D", "stroke-width": 2 }), S("line", { x1: X(r.said), x2: X(r.happened), y1: 11, y2: 11, stroke: "#A3A9AE", "stroke-width": 2 }), S("circle", { cx: X(r.said), cy: 11, r: 5, fill: "#131517", stroke: "#6FB1F5", "stroke-width": 2 }), S("circle", { cx: X(r.happened), cy: 11, r: 4.5, fill: "#F1F2F0" })); return s; };
    const M = { reviews_30d: "Recensioni nei primi 30 giorni", copies_30d: "Copie nei primi 30 giorni", copies_year1: "Copie nel primo anno", copies_90d: "Copie in 90 giorni", wishlists: "Wishlist" };
    return h("section", {}, h("h2", {}, "Quanto ci prende"), h("p", { class: "mut" }, `Provato su ${it(a.n)} giochi veri che il modello non aveva mai visto, in ${a.months} mesi diversi. Presi due giochi, uno riuscito e uno no, li mette nell'ordine giusto ${Math.round(100 * a.auc)} volte su 100. A caso sarebbero 50.`),
      h("ol", { class: "said" }, a.rows.map(r => h("li", {}, h("span", {}, "Quando diceva ", h("b", { class: "est" }, pct(r.said)), ", è successo nel ", h("b", {}, pct(r.happened)), h("span", { class: "mut" }, ` dei casi (${it(r.n)} giochi)`)), mark(r)))),
      h("p", { class: "mut small", style: "margin-top:12px" }, "Cerchio azzurro: detto. Punto bianco: successo. Più sono vicini, meglio è."),
      a.own.rows.length > 0 && [h("h3", { style: "margin-top:28px" }, "Le previsioni di questo progetto"), h("p", { class: "mut" }, a.own.evaluated ? `${a.own.hits} giuste su ${a.own.evaluated} già verificabili.` : "Nessuna è ancora verificabile: servono i numeri veri dopo l'uscita."),
        h("div", { class: "wrap" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Cosa"), h("th", {}, "Detto il"), h("th", { class: "n" }, "Previsto"), h("th", { class: "n" }, "Vero"), h("th", {}, "Esito"))), h("tbody", {}, a.own.rows.map(r => h("tr", {}, h("td", {}, M[r.what] || String(r.what || "").replace(/_/g, " "), r.kind === "SIMULATO" && h("span", { class: "mut" }, " (simulato)")), h("td", {}, day(r.date)), h("td", { class: "n est" }, r.said.filter(x => x !== null && x !== undefined).map(x => it(x, 1)).join(" - ")), h("td", { class: "n" }, r.actual === null || r.actual === undefined ? "" : it(r.actual, 1)), h("td", { class: r.hit === false ? "stop" : "mut" }, r.hit === true ? "giusta" : r.hit === false ? "sbagliata" : r.status))))))]);
  }

  // ------------------------------------------------------------------ market, contents, places, documents
  function market() {
    const m = V.market, status = h("p", { class: "mut small", style: "margin-top:10px" }, m.searched ? "Ultima ricerca: " + day(m.searched) : "");
    const poll = async () => { try { const d = await call("view"); if (d.job.state === "running") return setTimeout(poll, 2000); V = d; if (where()[0] === "mercato") draw(true); tell(d.job.text || "Fatto", d.job.state === "error"); } catch (e) { tell(e.message, true); } };
    const go = h("button", { type: "button", onclick: async () => { try { await call("search", {}); go.disabled = true; status.textContent = "Leggo Steam: può volerci qualche minuto. Puoi cambiare pagina."; setTimeout(poll, 1500); } catch (e) { tell(e.message, true); } } }, "Cerca giochi vicini");
    if (V.job && V.job.state === "running") { go.disabled = true; status.textContent = "Ricerca in corso…"; setTimeout(poll, 2000); }
    const rv = m.near.some(x => x.reviews !== undefined), pr = m.near.some(x => x.price !== undefined), dt = m.near.some(x => x.date);
    return h("main", {}, h("div", { class: "wide" }, h("h1", {}, "Mercato"), h("p", { class: "lead" }, "Chi si contende gli stessi giocatori, e cosa è cambiato dall'ultima volta."),
      m.alerts.length > 0 && h("section", {}, h("h2", {}, "Novità"), h("ul", { class: "copy" }, m.alerts.map(a => h("li", {}, a.text)))),
      h("section", {}, h("h2", {}, "Giochi vicini al tuo"), m.near.length ? h("div", { class: "wrap" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Gioco"), h("th", {}, "Cosa sapere"), rv && h("th", { class: "n" }, "Recensioni"), pr && h("th", { class: "n" }, "Prezzo"), dt && h("th", {}, "Uscita"))),
        h("tbody", {}, m.near.map(x => h("tr", {}, h("td", {}, x.url ? h("a", { href: x.url, target: "_blank", rel: "noopener noreferrer" }, x.name) : x.name, x.verdict === "vicino" && h("span", { class: "mut", style: "display:block" }, "molto vicino")), h("td", { class: "mut", style: "min-width:260px" }, x.note ? cap(x.note) : brief(x.about)), rv && h("td", { class: "n" }, x.reviews === undefined ? "" : it(x.reviews)), pr && h("td", { class: "n" }, x.price === undefined ? "" : usd(x.price)), dt && h("td", { style: "white-space:nowrap" }, x.date ? day(x.date) : "")))))) : h("p", { class: "mut" }, "Nessun gioco ancora."),
        !V.readonly && (m.can_search && m.has_base ? h("div", { class: "row" }, go) : h("p", { class: "note small" }, m.can_search ? "Per cercare da qui serve l'archivio dei giochi Steam: chiedi a Claude di avviare la raccolta." : "Per cercare da qui servono la frase del gioco in inglese e i tag, che arrivano con il concept.")), status),
      m.gaps.length > 0 && h("section", {}, h("h2", {}, "Dove i piccoli studi riescono più spesso"), h("p", { class: "mut" }, `La media è ${pct(m.average)}. Riuscire qui vuol dire stare fra il 20% più recensito del mese di uscita.`), h("div", { class: "wrap" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Combinazione"), h("th", { class: "n" }, "Riescono"), h("th", { class: "n" }, "Su quanti"), h("th", {}, "Esempi"))), h("tbody", {}, m.gaps.map(g => h("tr", {}, h("td", {}, g.tags.join(" + ")), h("td", { class: "n" }, pct(g.share)), h("td", { class: "n mut" }, it(g.n)), h("td", { class: "mut" }, g.examples.join(", "))))))))));
  }

  const opened = new Set();
  const fold = (id, title, make, start) => {
    if (start && !opened.has("-" + id)) opened.add(id);
    const box = h("div"), d = h("details", { class: "fold", id: "f-" + id.replace(/\W/g, "-"), open: opened.has(id), ontoggle: () => { if (d.open) { opened.add(id); opened.delete("-" + id); box.childNodes.length || box.append(...[make()].flat(3).filter(Boolean)); } else { opened.delete(id); opened.add("-" + id); } } }, h("summary", {}, title), box);
    if (d.open) box.append(...[make()].flat(3).filter(Boolean));
    return d;
  };
  const ask = (t, first) => h("button", { type: "button", class: first ? "go" : "", onclick: () => copy(`Usa la skill game-launch-strategist sul progetto «${V.game}» (cartella di lancio: ${V.folder}). ${t}`, "Richiesta copiata: incollala in Claude Code") }, "Copia la richiesta per Claude");
  const field = (name, input) => h("label", {}, h("span", {}, name), input);
  const line = (name, text) => text && h("li", {}, h("div", {}, h("p", { class: "mut small" }, name), h("p", { class: "text" }, text)), h("button", { type: "button", onclick: () => copy(text) }, "Copia"));

  // the three dates everything else is counted from; the same form on both pages
  function dates() {
    const d = V.contents.dates, s = V.contents.suggest, box = {}, out = [];
    if (V.readonly) return h("dl", { class: "facts" }, [["Pagina Steam", d.page], ["Demo", d.demo], ["Uscita", d.release]].map(([n, v]) => h("div", {}, h("dt", {}, n), h("dd", {}, v ? day(v) : "da decidere"))));
    for (const [k, n] of [["page", "Pagina Steam online"], ["demo", "Demo pubblica"], ["release", "Uscita"]]) { box[k] = h("input", { type: "date", id: "d-" + k, value: d[k] || "" }); out.push(field(n, box[k])); }
    const send = v => change("dates", v, "Date salvate, scadenze ricalcolate");
    return h("div", {}, h("form", { class: "dates", onsubmit: e => { e.preventDefault(); send(Object.fromEntries(Object.entries(box).map(([k, x]) => [k, x.value]))); } }, out, h("button", {}, "Salva le date")),
      s.page && h("p", { class: "note" }, `Contando all'indietro dall'uscita: pagina il ${day(s.page)}, demo il ${day(s.demo)}. `, h("button", { class: "link", type: "button", onclick: () => send(s) }, "Usa queste date")),
      V.contents.date_notes.map(t => h("p", { class: "note hot" }, t)));
  }

  // ------------------------------------------------------------------ what to make
  function contents() {
    const c = V.contents, d = c.dates, any = d.page || d.demo || d.release, phase = [["page", "Prima della pagina Steam"], ["demo", "Prima della demo"], ["release", "Prima dell'uscita"]];
    const live = phase.find(([k]) => c.items.some(x => x.before === k && !x.done)), next = c.items.find(x => !x.done);
    return h("main", {}, h("div", { class: "wide" }, h("h1", {}, "Contenuti"), h("p", { class: "lead" }, "Cosa registrare, scrivere e pubblicare, ed entro quando."),
      h("section", {}, h("h2", {}, "Le date del gioco"), !any && !V.readonly && h("p", { class: "mut" }, "Basta quella di uscita, anche indicativa: il resto si propone da solo."), dates()),
      h("section", {}, h("h2", {}, "Da preparare"), phase.map(([k, n]) => { const xs = c.items.filter(x => x.before === k), done = xs.filter(x => x.done).length; return fold("mk-" + k, h("span", {}, h("b", {}, n), h("span", { class: "mut" }, ` ${done} su ${xs.length} pronti${d[k] ? ", " + day(d[k]) : ""}`)), () => h("ol", { class: "steps" }, xs.map(x => item(x, x === next))), live && live[0] === k); })),
      clips(c), calendar(c), learned(c),
      c.evidence.length > 0 && h("section", {}, fold("evidence", "Da dove vengono queste misure e questi ritmi", () => h("ul", { class: "copy" }, c.evidence.map(x => h("li", {}, h("div", {}, h("p", {}, x.claim), h("p", { class: "mut small" }, x.kind + " · ", h("a", { href: x.source, target: "_blank", rel: "noopener noreferrer" }, x.from || "fonte"))))))))));
  }

  function item(x, first) {
    const id = "m-" + x.id;
    return h("li", { class: (first ? "first" : "") + (x.done ? " is-done" : "") }, h("input", { type: "checkbox", id, checked: x.done, disabled: V.readonly, "aria-label": "Pronto: " + x.title, onchange: e => change("content", { id: x.id, done: e.target.checked }, e.target.checked ? "Pronto" : "Riaperto") }),
      h("div", {}, h("h3", {}, h("label", { for: id }, x.title)), h("p", {}, x.spec), h("p", {}, x.why, x.source && [" ", h("a", { href: x.source, target: "_blank", rel: "noopener noreferrer" }, "Regole di Steam")]), x.owner !== "me" && WHO[x.owner] && h("p", { class: "small" }, WHO[x.owner])),
      h("span", { class: "who due" }, x.due && !x.done && [x.late && h("span", { class: "stop" }, "in ritardo, "), "entro il " + day(x.due)]), !V.readonly && !x.done && x.owner !== "me" && h("div", { class: "do" }, ask(`Prepara questo contenuto: ${x.title}. ${x.spec}`, first)));
  }

  function clips(c) {
    const bare = c.clips.filter(x => !x.hooks.length).length;
    return h("section", {}, h("h2", {}, "Clip da registrare"), !c.clips.length ? [h("p", { class: "mut" }, "I momenti da registrare arrivano con il concept."), !V.readonly && h("div", { class: "row" }, ask("Scrivi in launch/clips.json almeno 5 clip di questo gioco: cosa si vede, come si registra, due testi d'apertura e una didascalia per ognuna."))] :
      [h("p", { class: "mut" }, "Verticali, 15-30 secondi, si capiscono senza audio. Una clip fatta bene si usa più volte, con un testo diverso."),
        bare > 0 && !V.readonly && h("div", { class: "note hot" }, h("p", {}, bare === c.clips.length ? "Mancano i testi da mettere sulle clip. Devono parlare di questo gioco, quindi vanno scritti: non ne uso di già fatti." : `A ${bare} clip mancano i testi.`), h("div", { class: "row" }, ask("Completa launch/clips.json: per ogni clip due testi d'apertura, didascalia, titolo per Reddit e come registrarla. Solo cose vere di questo gioco, niente frasi che andrebbero bene per qualunque gioco."))),
        h("ol", { class: "steps" }, c.clips.map(x => { const id = "c-" + x.id; return h("li", { class: x.recorded ? "is-done" : "" }, h("input", { type: "checkbox", id, checked: x.recorded, disabled: V.readonly, "aria-label": "Registrata: " + x.title, onchange: e => change("clip", { id: x.id, done: e.target.checked }, e.target.checked ? "Registrata" : "Da registrare") }),
          h("div", {}, h("h3", {}, h("label", { for: id }, x.title)), (x.how || x.shots.length > 0 || x.hooks.length > 0) && fold("clip-" + x.id, "Come si registra e cosa scriverci", () => [x.how && h("p", {}, x.how), x.shots.length > 0 && h("ul", { class: "shots" }, x.shots.map(s => h("li", {}, h("b", {}, s.t), " ", s.screen))), h("ul", { class: "copy" }, x.hooks.map((t, i) => line("Testo " + "ABC"[i] + " sulla clip", t)), line("Didascalia", x.caption), line("Titolo per Reddit", x.reddit))])),
          h("span", { class: "who" }, x.recorded ? "registrata" : "")); }))]);
  }

  function calendar(c) {
    const r = c.rhythm, t = V.today, ago = new Date(new Date(t + "T12:00") - 7 * 864e5).toISOString().slice(0, 10), open = c.posts.filter(x => !x.done && x.date >= ago), past = c.posts.filter(x => x.done || x.date < ago);
    const hrs = h("input", { type: "number", id: "hours", min: 1, max: 60, step: .5, value: r.said ? String(r.hours) : "", placeholder: "3" });
    const pace = r.every_two_weeks ? "una clip ogni due settimane" : r.clips === 1 ? "una clip a settimana" : `${r.clips} clip a settimana`;
    return h("section", {}, h("h2", {}, "Calendario dei post"), h("p", {}, r.said ? `${it(r.hours, 1)} ore a settimana bastano per ${pace}. ` : `3 ore a settimana bastano per ${pace}. Scrivi le tue. `, h("span", { class: "mut" }, "La stessa clip va su TikTok, Shorts e Reels, più un post su Reddit ogni due settimane. Oltre le tre clip a settimana il calendario non sale, anche con più ore.")),
      h("p", { class: "mut" }, !c.dates.page ? "I post partono quando la pagina Steam è online: scrivi la data qui sopra." : c.dates.page > t ? `I post partono con la pagina Steam, il ${day(c.dates.page)}: prima chi li vede non può mettere il gioco in lista. Fino ad allora registra le clip.` : ""),
      !V.readonly && h("div", { class: "row" }, h("form", { class: "inline", onsubmit: e => { e.preventDefault(); change("hours", { value: +hrs.value }, "Ritmo aggiornato"); } }, field("Ore a settimana per i contenuti", hrs), h("button", {}, "Salva")), c.clips.length > 0 && c.dates.page && h("button", { type: "button", class: open.length ? "" : "go", onclick: () => change("calendar", {}, "Calendario pronto") }, open.length ? "Rifai le prossime 8 settimane" : "Prepara 8 settimane")),
      open.length > 0 && h("ol", { class: "posts" }, limited(open, 6, post)), past.length > 0 && fold("past", `Già passati: ${past.length}`, () => h("ol", { class: "posts" }, [...past].reverse().map(post))));
  }

  function post(x) {
    const red = x.sub, box = {}, nums = x.platforms.some(p => p.views !== null);
    const save = e => { e.preventDefault(); const n = {}; for (const p of x.platforms) n[p.id] = Object.fromEntries(["views", "wishlists"].map(k => [k, box[p.id + k].value === "" ? null : +box[p.id + k].value])); change("post", { id: x.id, numbers: n }, "Numeri salvati"); };
    return h("li", { class: x.done ? "is-done" : "" }, h("p", { class: "when" }, h("b", {}, day(x.date).replace(/ \d{4}$/, "")), h("span", { class: x.late ? "stop small" : "mut small" }, x.late ? "non segnato" : x.done ? "pubblicato" : new Date(x.date + "T12:00").toLocaleDateString("it-IT", { weekday: "long" }))),
      h("div", {}, h("h3", {}, x.title), h("p", { class: "mut" }, red ? "Reddit, " + x.sub : x.platforms.map(p => p.name).join(", ")),
        !x.done && (x.text ? h("ul", { class: "copy" }, line(red ? "Titolo" : "Testo sulla clip", x.text), line("Didascalia", [x.caption, x.cta].filter(Boolean).join(" · "))) : h("p", { class: "mut" }, red ? "Il titolo è da scrivere: racconta cosa hai fatto e perché, senza chiedere wishlist." : "Il testo sulla clip è da scrivere.")),
        red && !x.done && h("p", { class: "small" }, h("a", { href: "https://www.reddit.com/" + x.sub + "/about/rules", target: "_blank", rel: "noopener noreferrer" }, "Leggi le regole prima di pubblicare")),
        x.done && fold("n-" + x.id, nums ? "Numeri: " + x.platforms.filter(p => p.views !== null).map(p => `${p.name} ${it(p.views)}`).join(", ") : "Aggiungi i numeri", () => V.readonly ? "" : h("form", { class: "nums", onsubmit: save }, x.platforms.map(p => [h("b", {}, p.name), ...[["views", "Visualizzazioni"], ["wishlists", "Wishlist arrivate"]].map(([k, n]) => field(n, box[p.id + k] = h("input", { type: "number", min: 0, value: p[k] === null ? "" : String(p[k]) })))]), h("button", {}, "Salva i numeri")))),
      !V.readonly && h("div", { class: "act" }, x.done ? !nums && h("button", { class: "link small", type: "button", onclick: () => change("post", { id: x.id, done: false }, "Riaperto") }, "Non è uscito") : h("button", { type: "button", onclick: () => change("post", { id: x.id }, "Segnato come pubblicato") }, "Pubblicato")));
  }

  function learned(c) {
    const l = c.learned;
    if (!l.platforms.length) return null;
    const say = xs => h("ul", { class: "copy" }, xs.map(x => h("li", {}, h("div", {}, cap(x.what)), h("span", { class: "mut" }, `${it(x.lift, 1)} volte il tuo solito, su ${x.n} post`))));
    return h("section", {}, h("h2", {}, "Cosa funziona"), h("p", { class: "mut" }, "Dai numeri che hai scritto. Il calendario successivo ripropone di più quello che rende."),
      h("div", { class: "wrap" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Dove"), h("th", { class: "n" }, "Post"), h("th", { class: "n" }, "Visualizzazioni, valore centrale"), h("th", { class: "n" }, "Wishlist ogni 1.000"))), h("tbody", {}, l.platforms.map(p => h("tr", {}, h("td", {}, p.name), h("td", { class: "n" }, it(p.n)), h("td", { class: "n" }, it(p.median_views)), h("td", { class: "n" }, p.wishlists_per_1k === null ? "" : it(p.wishlists_per_1k, 1))))))),
      l.good.length > 0 && [h("h3", { style: "margin-top:24px" }, "Da rifare"), say(l.good)], l.bad.length > 0 && [h("h3", { style: "margin-top:24px" }, "Da lasciare"), say(l.bad)], l.few.map(t => h("p", { class: "mut small", style: "margin-top:10px" }, t + ".")));
  }

  // ------------------------------------------------------------------ where to send it
  const CHANCE = { alta: "buone possibilità", media: "possibile", bassa: "difficile" }, SENT = { mandato: "mandato", si: "risposta: sì", no: "risposta: no", scartato: "scartato" };
  let kind = "";
  function places() {
    const p = V.places, rows = p.rows.filter(x => !kind || x.group === kind), todo = rows.filter(x => !x.state), now = todo.filter(x => x.now), later = todo.filter(x => !x.now), sent = rows.filter(x => x.state && x.state !== "scartato"), off = rows.filter(x => x.state === "scartato");
    const pick = h("select", { id: "kind", onchange: () => { kind = pick.value; draw(true); } }, h("option", { value: "" }, `Tutti (${p.rows.length})`), Object.entries(p.groups).filter(([k]) => p.rows.some(x => x.group === k)).map(([k, n]) => h("option", { value: k, selected: k === kind }, `${n} (${p.rows.filter(x => x.group === k).length})`)));
    const list = (xs, n) => h("ol", { class: "places" }, limited(xs, n, spot));
    return h("main", {}, h("div", { class: "wide" }, h("h1", {}, "Dove mandarlo"), h("p", { class: "lead" }, "Eventi, stampa, creator e publisher adatti a questo gioco. L'app prepara i messaggi, a mandarli sei tu."),
      !p.ok && h("section", {}, h("h2", {}, "Servono due date"), h("p", { class: "mut" }, "Quasi tutti accettano solo giochi con la pagina Steam, e molti solo prima dell'uscita. Con le date so chi ti può prendere e quando."), dates()),
      facts(p), h("div", { class: "row pick" }, field("Mostra", pick)),
      now.length > 0 && h("section", {}, h("h2", {}, "Si può fare adesso"), list(now, 8)),
      later.length > 0 && h("section", {}, h("h2", {}, "Più avanti"), h("p", { class: "mut" }, "In ordine di scadenza, con quello che manca oggi."), list(later, 10)),
      !todo.length && h("p", { class: "mut", style: "margin-top:24px" }, "Niente da mandare in questo gruppo."),
      sent.length > 0 && h("section", {}, h("h2", {}, "Già mandati"), list(sent, 10)), off.length > 0 && h("section", {}, fold("off", `Scartati da te: ${off.length}`, () => h("ol", { class: "places" }, off.map(spot)))),
      p.ok && p.left.length > 0 && h("section", {}, fold("left", `Non adatti a questo gioco: ${p.left.length}`, () => h("ul", { class: "copy" }, p.left.map(x => h("li", {}, h("div", {}, x.name, " ", x.only && !V.readonly && h("button", { class: "link", type: "button", onclick: () => change("place/mine", { key: x.only, on: true }, "Aggiunto alla lista") }, "Vale per noi")), h("span", { class: "mut" }, x.why)))))),
      p.physical.length > 0 && h("section", {}, fold("fiere", "E le fiere dal vivo?", () => [h("p", { class: "mut", style: "margin-top:8px" }, p.physical_note), h("ul", { class: "copy" }, p.physical.map(x => h("li", {}, h("a", { href: x.url, target: "_blank", rel: "noopener noreferrer" }, x.name), h("span", { class: "mut" }, x.cost || ""))))])),
      !V.readonly && h("section", {}, newplace()), h("p", { class: "mut small", style: "margin-top:34px" }, `Elenco controllato online il ${day(p.read_on)}. Le date con «verso» non sono ancora pubblicate: vengono dagli anni scorsi.`)));
  }

  function facts(p) {
    if (V.readonly) return null;
    const F = [["studio", "Nome dello studio"], ["team", "Quante persone"], ["country", "Paese (IT)"], ["email", "Email di contatto"], ["steam", "Link alla pagina Steam"], ["trailer", "Link al trailer"], ["demo_link", "Link alla demo"], ["press_kit", "Link alla cartella stampa"]], f = p.facts, box = {}, n = F.filter(([k]) => f[k]).length;
    return h("section", {}, fold("facts", h("span", {}, h("b", {}, "I tuoi dati per i messaggi"), h("span", { class: "mut" }, ` ${n} su ${F.length}`)), () => h("form", { class: "facts-form", onsubmit: e => { e.preventDefault(); change("facts", { change: Object.fromEntries(F.map(([k]) => [k, box[k].value])) }, "Dati salvati"); } }, F.map(([k, t]) => field(t, box[k] = h("input", { id: "fa-" + k, value: f[k] === null || f[k] === undefined ? "" : String(f[k]) }))), h("button", {}, "Salva i dati")), p.ok && !n));
  }

  function spot(x) {
    const when = x.deadline ? (x.estimated ? "verso il " : "entro il ") + day(x.deadline) : x.frm && !x.now ? "dal " + day(x.frm) : "sempre aperto";
    const set = (state, ok) => change("place", { key: x.key, state, note: x.said }, ok);
    return h("li", { class: x.priority === "alta" && !x.state ? "top-pick" : "" }, fold("p-" + x.key, h("span", { class: "spot" }, h("b", {}, x.name), h("span", { class: "mut" }, V.places.groups[x.group] + (x.chance ? " · " + CHANCE[x.chance] : "") + (x.cost ? " · " + (x.cost === "gratis" ? "gratis" : "a pagamento") : "")),
      h("span", { class: "when" }, x.state ? SENT[x.state] + (x.on ? " il " + day(x.on) : "") : when), !x.state && x.missing.length > 0 && h("span", { class: "need" }, "Prima serve: " + x.missing.join(", "))), () => {
      const out = h("div"), note = h("input", { maxLength: 300, value: x.said, placeholder: "Per esempio: a chi hai scritto, cosa hanno risposto", onchange: () => change("place", { key: x.key, state: x.state, note: note.value }, "Nota salvata") });
      const write = async () => { try { const m = await call("message", { key: x.key }); out.replaceChildren(h("ul", { class: "copy" }, line(x.group === "community" ? "Titolo" : "Oggetto", m.subject), line("Testo", m.body)), ...(m.blanks.length ? [h("p", { class: "note hot" }, "Da completare tu: " + m.blanks.join(" "))] : [])); } catch (e) { tell(e.message, true); } };
      return [x.why && h("p", {}, cap(x.why).replace(/([^.!?])$/, "$1.")), x.usual && h("p", { class: "mut" }, "Di solito: " + x.usual + "."), (x.then || []).length > 0 && h("p", { class: "mut" }, "Poi di nuovo: " + x.then.join(", ") + "."), x.note && h("p", { class: "mut" }, "Cosa vogliono: " + x.note.replace(/([^.!?])$/, "$1.")), x.cost && x.cost !== "gratis" && h("p", {}, "Costo: " + x.cost), x.reach && h("p", { class: "mut" }, cap(x.reach)), x.contact && h("p", {}, "Contatto: " + x.contact), x.chase && h("p", {}, `Se non rispondono, un solo sollecito dal ${day(x.chase)}.`),
        h("p", { class: "small" }, x.url && h("a", { href: x.url, target: "_blank", rel: "noopener noreferrer" }, "Apri la pagina"), x.source && x.source !== x.url && /^https?:/.test(x.source) && [" · ", h("a", { href: x.source, target: "_blank", rel: "noopener noreferrer" }, "Fonte della data")], x.read_on && h("span", { class: "mut" }, ` · controllato il ${day(x.read_on)}`)),
        !V.readonly && h("div", { class: "row" }, !x.state && h("button", { type: "button", class: x.now ? "go" : "", onclick: write }, "Prepara il messaggio"), !x.state && h("button", { type: "button", onclick: () => set("mandato", "Segnato come mandato") }, "L'ho mandato"), x.state === "mandato" && [h("button", { type: "button", onclick: () => set("si", "Bene!") }, "Hanno detto sì"), h("button", { type: "button", onclick: () => set("no", "Segnato") }, "Hanno detto no")], !x.state && h("button", { class: "link", type: "button", onclick: () => set("scartato", "Scartato") }, "Non fa per me"), x.state && h("button", { class: "link", type: "button", onclick: () => set(null, "Riaperto") }, "Rimetti da mandare"), x.key.startsWith("own:") && h("button", { class: "link", type: "button", onclick: () => change("place/remove", { key: x.key }, "Tolto") }, "Togli dalla lista")),
        x.state && !V.readonly && field("Nota", note), out];
    }));
  }

  function newplace() {
    const n = h("input", { id: "np-name", maxLength: 120, required: true }), u = h("input", { id: "np-url", type: "url", placeholder: "https://" }), d = h("input", { id: "np-day", type: "date" });
    return fold("new", "Aggiungi un posto che conosci tu", () => h("form", { class: "facts-form", onsubmit: e => { e.preventDefault(); change("place/add", { name: n.value, url: u.value, deadline: d.value }, "Aggiunto"); } }, field("Nome", n), field("Link", u), field("Scadenza, se c'è", d), h("button", {}, "Aggiungi")));
  }

  // ------------------------------------------------------------------ phone
  function phone() {
    const p = V.phone, s = p.state, put = (c, ok) => change("mobile", { change: c }, ok || "Salvato"), src = (u, t) => h("a", { href: u, target: "_blank", rel: "noopener noreferrer" }, t || "fonte");
    const choice = V.readonly ? null : h("div", { class: "row" }, [["port", "Portare questo gioco da Steam al telefono"], ["new", "È un gioco nato per il telefono"]].map(([k, t]) => h("button", { type: "button", onclick: () => put({ kind: k }) }, t)));
    if (!p.ok) return h("main", {}, h("div", { class: "wide" }, h("h1", {}, "Telefono"), h("p", { class: "lead" }, "Conviene farlo uscire anche su telefono, come guadagnare e dove mostrarlo senza pagare pubblicità."), h("section", {}, h("h2", {}, "Da dove si parte?"), h("p", { class: "mut" }, "Sono due strade diverse, con numeri diversi."), choice)));
    const port = s.kind === "port", way = p.ways.find(w => w.id === p.chosen);
    return h("main", {}, h("div", { class: "wide" }, h("h1", {}, p.verdict.title), h("p", { class: "lead" }, p.verdict.why),
      h("section", {}, h("h2", {}, "Come guadagnare"), h("p", { class: "mut" }, port ? "Download di giochi veri, di dimensione simile su Steam, usciti anche su Android." : `Primo anno, stimato su ${it(p.n)} giochi presi a caso da Google Play.`), earn(p, put)),
      h("section", {}, h("h2", {}, "I tuoi dati"), phonedata(p, put)),
      h("section", {}, h("h2", {}, "È adatto al telefono?"), h("p", { class: "mut" }, "Rispondi con il gioco in mano, su un telefono vero."), h("ul", { class: "asks" }, p.fit.map(f => h("li", {}, h("div", {}, h("p", {}, f.ask), f.ok === false && h("p", { class: "mut small" }, f.bad)), yesno(f, put))))),
      h("section", {}, h("h2", {}, "Cosa fare"), !s.release && h("p", { class: "mut" }, "Con la data di uscita su telefono, ogni passo ha la sua scadenza."), h("ol", { class: "steps" }, limited(p.steps.filter(x => !x.done), 6, (x, i) => todo(x, i === 0))), p.steps.some(x => x.done) && h("details", { class: "row" }, h("summary", { class: "mut" }, `Già fatti: ${p.steps.filter(x => x.done).length}`), h("ol", { class: "steps" }, p.steps.filter(x => x.done).map(x => todo(x, false))))),
      p.places.length > 0 && h("section", {}, h("h2", {}, "Dove mostrarlo senza pagare"), h("p", { class: "mut" }, "Le date si contano dall'uscita su telefono. A scrivere sei sempre tu."), Object.entries(p.whens).map(([k, n]) => { const xs = p.places.filter(x => x.when === k); return xs.length > 0 && fold("ph-" + k, h("span", {}, h("b", {}, n), h("span", { class: "mut" }, ` ${xs.length}`)), () => h("ol", { class: "places" }, xs.map(phonespot)), k === "prima"); }), fold("ph-closed", "Da lasciar perdere", () => h("ul", { class: "copy" }, p.closed.map(x => h("li", {}, x.name, h("span", { class: "mut" }, x.why)))))),
      port && p.like.length > 0 && h("section", {}, h("h2", {}, "Giochi Steam simili, su Android"), h("div", { class: "wrap" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Gioco"), h("th", { class: "n" }, "Recensioni su Steam"), h("th", { class: "n" }, "Download su Android"), h("th", { class: "n" }, "Prezzo"))), h("tbody", {}, p.like.map(r => h("tr", {}, h("td", {}, src(r.url, r.name)), h("td", { class: "n" }, it(r.reviews)), h("td", { class: "n" }, it(r.downloads)), h("td", { class: "n" }, r.free ? "gratis" : usd(r.price)))))))),
      p.sizes.length > 0 && h("section", {}, h("h2", {}, "Quanto conta andare bene su Steam"), h("p", { class: "mut" }, "Giochi a pagamento anche su telefono."), h("div", { class: "wrap" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Recensioni su Steam"), h("th", { class: "n" }, "Giochi"), h("th", { class: "n" }, "Download, uno su due"), h("th", { class: "n" }, "Da - a, otto su dieci"))), h("tbody", {}, p.sizes.map(r => h("tr", {}, h("td", {}, r.hi ? `${it(r.lo)}-${it(r.hi)}` : `oltre ${it(r.lo)}`), h("td", { class: "n" }, it(r.n)), h("td", { class: "n" }, it(r.mid)), h("td", { class: "n" }, `${it(r.low)} - ${it(r.high)}`))))))),
      p.market.length > 0 && h("section", {}, h("h2", {}, "Quanto conta il genere"), h("p", { class: "mut" }, "Su 100 primi giochi, quanti vengono trovati nel primo anno."), h("div", { class: "wrap" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Genere"), h("th", { class: "n" }, "Giochi guardati"), h("th", { class: "n" }, "1.000 download"), h("th", { class: "n" }, "10.000 download"))), h("tbody", {}, p.market.map(r => h("tr", {}, h("td", {}, r.id === s.category ? h("b", {}, r.name + " (il tuo)") : r.name), h("td", { class: "n" }, it(r.n)), h("td", { class: "n est" }, pct(r.first || r.reach["1000"])), h("td", { class: "n est" }, pct(r.first10 || r.reach["10000"])))))))),
      h("section", {}, h("h2", {}, "Com'è andata ad altri"), h("ul", { class: "copy" }, p.cases.map(c => h("li", {}, h("div", {}, h("h3", {}, c.game), h("p", { class: "mut" }, c.text)), src(c.source))))),
      h("section", {}, fold("ph-basis", "Da dove vengono questi numeri", () => h("ul", { class: "copy" }, [
        port ? `I download li conta Google. Sono ${it(p.ports_n)} giochi Steam a pagamento usciti anche su Android da almeno sei mesi, dello stesso studio. Quelli tolti dallo store mancano: la media vera è più bassa.` : `Il modello è stato provato su studi mai visti e sulle uscite più recenti. ${p.tested.usable ? "Indovina meglio della media e del genere." : "Non è abbastanza buono: qui ci sono solo le frequenze."} I giochi tolti dallo store mancano: la media vera è più bassa.`,
        port && "Per i giochi gratis il valore «di solito» è quello superato da tre su quattro: molti avevano pubblicità o un editore, tu no.", p.basis.paid_basis, p.basis.ads_basis, p.basis.unlock_basis,
        `Quante persone tornano, secondo ${p.retention.note}: il giorno dopo ${p.retention.d1[0]} su 100 nel gioco medio e ${p.retention.d1[1]} nel miglior quarto; dopo una settimana ${p.retention.d7[0]} e ${p.retention.d7[1]}.`,
        `Lingue: tra ${it(p.iphone_n)} giochi iPhone recenti, ne supera 100 voti negli USA il ${pct(p.languages["6+"])} di quelli in almeno 6 lingue e il ${pct(p.languages["1-2"])} di quelli in una o due.`].filter(Boolean).map(t => h("li", {}, h("p", {}, t))))), h("p", { class: "mut small", style: "margin-top:14px" }, `Dati del ${day(p.trained_on)}, regole lette il ${day(p.read_on)}.`)),
      !V.readonly && h("p", { class: "row" }, h("button", { class: "link", type: "button", onclick: () => put({ kind: port ? "new" : "port" }) }, port ? "È invece un gioco nato per il telefono" : "È invece un gioco Steam da portare su telefono"))));
  }

  function earn(p, put) {
    const lo = 1, hi = 7, at = n => Math.max(0, Math.min(100, 100 * (Math.log10(Math.max(10, n)) - lo) / (hi - lo))), ticks = [[100, "100"], [1e4, "10.000"], [1e6, "1 milione"]];
    return h("div", { class: "earn" }, h("div", { class: "axis", "aria-hidden": "true" }, h("span", {}), h("div", {}, ticks.map(([n, t]) => h("i", { style: `left:${at(n)}%` }, t)))),
      p.ways.map(w => h("div", { class: "way" + (w.id === p.chosen ? " mine" : "") }, h("div", {}, h("h3", {}, w.name), h("p", { class: "mut small" }, w.price ? usd(w.price) : "annunci nel gioco")),
        h("div", { class: "strip", role: "img", "aria-label": `Download: se va male ${it(w.downloads.low)}, di solito ${it(w.downloads.mid)}, se va molto bene ${it(w.downloads.high)}` }, h("u", { style: `left:${at(w.downloads.low)}%;right:${100 - at(w.downloads.high)}%` }), h("b", { style: `left:${at(w.downloads.mid)}%` }, h("span", {}, it(w.downloads.mid)))),
        h("dl", {}, h("dt", {}, "Netto, di solito"), h("dd", { class: "est" }, it(w.net.mid) + " $"), h("dd", { class: "mut small" }, `da ${it(w.net.low)} a ${it(w.net.high)}`)),
        !V.readonly && (w.id === p.chosen ? h("p", { class: "picked" }, p.state.money ? "Scelta da te" : "La più adatta") : h("button", { type: "button", onclick: () => put({ money: w.id }, "Scelta salvata") }, "Scegli")))),
      !V.readonly && p.state.money && h("button", { class: "link", type: "button", onclick: () => put({ money: null }, "Decide l'app") }, "Fai decidere all'app"));
  }

  function phonedata(p, put) {
    const s = p.state, opt = (o, v) => Object.entries(o).map(([k, t]) => h("option", { value: k, selected: k === v }, t));
    const facts = h("dl", { class: "facts" }, [["Uscita su telefono", s.release ? day(s.release) : "da decidere"], ["Prezzo", usd(s.price)], ["Genere sullo store", p.genres[s.category]]].map(([a, b]) => h("div", {}, h("dt", {}, a), h("dd", {}, b))));
    if (V.readonly) return facts;
    const d = h("input", { id: "ph-day", type: "date", value: s.release || p.suggest || "" }), pr = h("input", { id: "ph-price", type: "number", min: .49, max: 99.99, step: .01, value: String(s.price) }), g = h("select", { id: "ph-genre" }, opt(p.genres, s.category));
    const acc = h("select", { id: "ph-acc" }, opt({ unknown: "Non lo so", old: "Personale, di prima del 13 nov 2023", new: "Personale, più recente", org: "Di un'azienda" }, s.account)), ap = h("input", { id: "ph-apps", type: "number", min: 0, max: 500, step: 1, value: String(s.apps) });
    const box = (id, t, on) => { const i = h("input", { type: "checkbox", id, checked: on }); return [i, h("label", { class: "check", for: id }, i, t)]; }, [ios, li] = box("ph-ios", "Anche su iPhone", s.platforms.includes("ios")), [web, lw] = box("ph-web", "Ho una versione per browser", s.web);
    return h("form", { class: "facts-form", style: "margin-top:16px", onsubmit: e => { e.preventDefault(); put({ release: d.value || null, price: pr.value ? Number(pr.value) : null, category: g.value, account: acc.value, apps: Number(ap.value) || 0, platforms: ios.checked ? ["android", "ios"] : ["android"], web: web.checked }, "Dati salvati"); } },
      field(!s.release && p.suggest ? "Uscita su telefono (proposta: 3 mesi dopo Steam)" : "Uscita su telefono", d), field("Prezzo in dollari", pr), field("Genere sullo store", g), field("Account Google Play", acc), field("Giochi già pubblicati su telefono", ap), h("div", {}, li, lw), h("button", {}, "Salva i dati"));
  }

  function yesno(f, put) {
    if (V.readonly) return h("span", { class: "mut" }, f.ok === true ? "sì" : f.ok === false ? "no" : "da provare");
    return h("div", { class: "yn", role: "group", "aria-label": f.ask }, [[true, "Sì"], [false, "No"]].map(([v, t]) => h("button", { type: "button", id: `fit-${f.id}-${v}`, "aria-pressed": String(f.ok === v), onclick: () => put({ fit: { [f.id]: v } }) }, t)));
  }

  function todo(x, first) {
    const id = "ph-s-" + x.id;
    return h("li", { class: (first ? "first" : "") + (x.done ? " is-done" : "") }, h("input", { type: "checkbox", id, checked: x.done, disabled: V.readonly, "aria-label": "Fatto: " + x.title, onchange: e => change("mobile/step", { id: x.id, done: e.target.checked }, e.target.checked ? "Fatto" : "Riaperto") }),
      h("div", {}, h("h3", {}, h("label", { for: id }, x.title)), h("p", {}, x.why, x.source && [" ", h("a", { href: x.source, target: "_blank", rel: "noopener noreferrer" }, "Pagina ufficiale")]), x.who !== "me" && WHO[x.who] && h("p", { class: "small" }, WHO[x.who])),
      h("span", { class: "who due" }, x.due && !x.done && [x.late && h("span", { class: "stop" }, "in ritardo, "), (x.days < 0 ? "dal " : "entro il ") + day(x.due)]), !V.readonly && !x.done && ["claude", "both", "dev"].includes(x.who) && h("div", { class: "do" }, ask(`Versione per telefono, passo da fare: ${x.title}. ${x.why}`, first)));
  }

  function phonespot(x) {
    const set = (state, ok) => change("mobile/place", { key: x.key, state, note: x.said }, ok);
    return h("li", {}, fold("p-" + x.key, h("span", { class: "spot" }, h("b", {}, x.name), h("span", { class: "mut" }, CHANCE[x.chance] + (x.cost === "gratis" ? " · gratis" : "")), h("span", { class: "when" }, x.state ? SENT[x.state] + (x.on ? " il " + day(x.on) : "") : x.deadline ? "entro il " + day(x.deadline) : x.best ? "dal " + day(x.best) : "")), () => {
      const out = h("div"), write = async () => { try { const m = await call("mobile/message", { key: x.key }); out.replaceChildren(h("ul", { class: "copy" }, line("Oggetto", m.subject), line("Testo", m.body)), ...(m.blanks.length ? [h("p", { class: "note hot" }, "Da completare tu: " + m.blanks.join(" "))] : [])); } catch (e) { tell(e.message, true); } };
      return [h("p", {}, x.gives), h("p", { class: "mut" }, x.why), h("p", { class: "mut" }, "Cosa chiedono: " + x.asks.join("; ") + "."), x.cost !== "gratis" && h("p", {}, "Costo: " + x.cost + "."), !x.checked && h("p", { class: "note" }, "La pagina ufficiale non si è potuta leggere: controllala prima."),
        h("p", { class: "small" }, x.url && h("a", { href: x.url, target: "_blank", rel: "noopener noreferrer" }, "Apri la pagina"), x.source && x.source !== x.url && [x.url ? " · " : "", h("a", { href: x.source, target: "_blank", rel: "noopener noreferrer" }, "Fonte")], h("span", { class: "mut" }, ` · controllato il ${day(x.read_on)}`)),
        !V.readonly && h("div", { class: "row" }, !x.state && ["stampa", "creator", "publisher"].includes(x.kind) && h("button", { type: "button", onclick: write }, "Prepara il messaggio"), !x.state && h("button", { type: "button", onclick: () => set("mandato", "Segnato come fatto") }, "Fatto"), x.state === "mandato" && [h("button", { type: "button", onclick: () => set("si", "Bene!") }, "Hanno detto sì"), h("button", { type: "button", onclick: () => set("no", "Segnato") }, "Hanno detto no")], x.state && h("button", { class: "link", type: "button", onclick: () => set(null, "Riaperto") }, "Riapri")), out];
    }));
  }

  function docs(id) {
    if (id) {
      const box = h("div", { class: "wide" }, h("p", {}, h("a", { href: "#documenti" }, "Tutti i documenti")), h("p", { class: "mut", style: "margin-top:20px" }, "Apro il documento…"));
      const show = d => { const a = h("article"); a.innerHTML = d.html; box.replaceChildren(box.firstChild, h("h1", { style: "margin-top:20px" }, d.title), h("p", { class: "mut small", style: "margin-top:8px" }, d.file), a); };
      const d = embedded ? embedded.docs[id] && Promise.resolve(embedded.docs[id]) : call("doc?id=" + encodeURIComponent(id));
      d ? d.then(show, e => box.lastChild.textContent = e.message) : box.lastChild.textContent = "Documento non trovato.";
      return h("main", {}, box);
    }
    const G = ["Gioco", "Idea", "Lancio", "Ondate"], list = h("div"), q = h("input", { type: "search", id: "q", placeholder: "Cerca per nome", "aria-label": "Cerca un documento per nome", style: "max-width:360px", oninput: () => fill() });
    const fill = () => { const w = q.value.trim().toLowerCase(), d = V.docs.filter(x => (x.title + " " + x.file).toLowerCase().includes(w)); list.replaceChildren(...(d.length ? G.filter(g => d.some(x => x.group === g)).map(g => h("section", {}, h("h2", {}, g), h("div", { class: "docs" }, d.filter(x => x.group === g).map(x => h("a", { href: "#documenti/" + x.id, title: x.file }, x.title, h("span", {}, day(x.on))))))) : [h("p", { class: "mut", style: "margin-top:24px" }, w ? "Nessun documento con questo nome." : "Nessun documento ancora.")])); };
    fill();
    return h("main", {}, h("div", { class: "wide" }, h("h1", {}, "Documenti"), h("p", { class: "lead" }, "Tutto quello che la skill ha scritto su questo gioco."), V.docs.length > 8 && h("div", { style: "margin-top:22px" }, q), list));
  }

  // ------------------------------------------------------------------ start
  addEventListener("hashchange", () => V && draw());
  let rw = innerWidth, rt = 0;
  addEventListener("resize", () => { if (innerWidth === rw || !V) return; rw = innerWidth; clearTimeout(rt); rt = setTimeout(() => root.querySelectorAll("[data-late]").forEach(e => e.late()), 120); });
  const load = async () => { try { V = await call("view"); draw(); if (!V.forecast?.facts?.some(x => x.hits) && V.market.has_base) setTimeout(async () => { try { V = await call("view"); if (!/^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement.tagName)) draw(true); } catch { /* the page already works */ } }, 6000); } catch (e) { root.replaceChildren(h("p", { class: "boot" }, e.message)); } };
  if (embedded) (document.fonts?.ready || Promise.resolve()).then(() => draw()); else (document.fonts ? Promise.all([document.fonts.load("400 15px Barlow"), document.fonts.load("600 18px Barlow"), document.fonts.load('500 30px "Barlow Condensed"')]).catch(() => 0) : Promise.resolve()).then(load);
  // files change while Claude works: read again when the person comes back to the page
  let left = 0;
  document.addEventListener("visibilitychange", async () => { if (embedded || !V) return; if (document.hidden) { left = Date.now(); return; } if (Date.now() - left > 4000 && !/^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement.tagName)) try { V = await call("view"); draw(true); } catch { /* shown at the next click */ } });
})();
