/* Familienkochbuch – die App zum Buch.
   Startseite (index.html) mit drei Bereichen: Wochenplan, Rezepte (Kapitel + Suche) und Favoriten.
   Rezeptseiten (<id>/): Foto, Portionen umrechnen, Favorit, Kochmodus (Display bleibt an), Zu Bring!.

   Wochenplan: Jedes Rezept, dessen QR-Code im Buch gescannt wird, landet auf dem Wochenplan (Startseite).
   Dort teilt man es mit einem Tipp einem Wochentag zu; mit × wird es wieder gelöscht.

   Gemeinsamer Plan: Ist ein Online-Speicher eingetragen (data-speicher, siehe werkzeuge/speicher.txt),
   teilen sich alle Handys und PCs denselben Plan. Jede Änderung wird als kleiner Schritt gemerkt
   („hinzufügen“, „Tag setzen“, „löschen“), auf den neuesten Stand im Netz angewendet und zurückgeschrieben.
   Ohne Netz bleiben die Schritte im Browser liegen und werden beim nächsten Mal nachgeholt. */
(function () {
  "use strict";
  const KEY = "kochbuch.plan", KEY_OFFEN = "kochbuch.ausstehend", KEY_VERBUNDEN = "kochbuch.verbunden", KEY_FAV = "kochbuch.favoriten";
  const SPEICHER = document.body.dataset.speicher || "";

  // Liste: [{ id: "chili-con-carne", am: "2026-11-16", tag: 0–6 (Mo–So) oder null, datum: "2027-01-08" }, …] – neueste zuerst
  // „datum“ ist das echte Datum (seit 2027-01); „tag“ bleibt als Wochentag dazu, damit ältere App-Fassungen weiter funktionieren.
  // Vergangene Daten werden ausgeblendet. Passt der Wochentag nicht zum Datum (von einer alten Fassung geändert) oder
  // fehlt das Datum, gilt der nächste passende Tag ab heute und wird nachgetragen (siehe angleichen()).
  const lesen = (k, n) => { try { const v = JSON.parse(localStorage.getItem(k)); return v == null ? n : v; } catch (e) { return n; } };
  const schreiben = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} };
  const laden = () => { const l = lesen(KEY, []); return Array.isArray(l) ? l : []; };
  const speichern = (l) => schreiben(KEY, l);

  /* Ein Schritt auf eine Liste anwenden */
  function anwenden(l, s) {
    l = l.slice();
    if (s.art === "neu") {
      const alt = l.find((x) => x.id === s.id);
      // schon drauf? Nur ersetzen, wenn der alte Eintrag vorbei ist (Datum vor dem Tag des neuen Eintrags)
      if (!alt || (alt.tag != null && alt.datum && alt.datum < s.am)) {
        l = l.filter((x) => x.id !== s.id);
        l.unshift(Object.assign({ id: s.id, am: s.am, tag: s.tag != null ? s.tag : null, datum: s.datum || null }, s.titel ? { titel: s.titel } : {}));
      }
    }
    else if (s.art === "tag" || s.art === "datum") l = l.map((x) => (x.id === s.id ? Object.assign({}, x, { tag: s.tag, datum: s.datum || null }) : x));
    else if (s.art === "weg") l = l.filter((x) => x.id !== s.id);
    else if (s.art === "alle") l = [];
    else if (s.art === "setzen") l = s.liste;
    return l;
  }

  /* ---------- Abgleich mit dem Online-Speicher ---------- */
  let status = SPEICHER ? "lädt" : "lokal", lauf = null, beiAenderung = () => {};
  function aendern(s) {
    speichern(anwenden(laden(), s));
    if (SPEICHER) { const o = lesen(KEY_OFFEN, []); o.push(s); schreiben(KEY_OFFEN, o); }
    beiAenderung();
    return abgleichen();
  }
  function abgleichen() {
    if (!SPEICHER) return Promise.resolve();
    if (lauf) return lauf.then(() => (lesen(KEY_OFFEN, []).length ? abgleichen() : null));
    lauf = (async () => {
      // Beim allerersten Verbinden: was schon auf diesem Gerät stand, mit hochladen
      if (lesen(KEY_VERBUNDEN, "") !== SPEICHER) {
        const o = laden().slice().reverse().map((x) => [{ art: "neu", id: x.id, am: x.am }].concat(x.tag != null ? [{ art: "tag", id: x.id, tag: x.tag, datum: x.datum || null }] : [])).flat();
        schreiben(KEY_OFFEN, o.concat(lesen(KEY_OFFEN, [])));
        schreiben(KEY_VERBUNDEN, SPEICHER);
      }
      const r = await fetch(SPEICHER, { cache: "no-store", headers: { Accept: "application/json" } });
      if (!r.ok) throw new Error("Speicher " + r.status);
      const d = await r.json();
      let l = Array.isArray(d && d.liste) ? d.liste : [];
      const offen = lesen(KEY_OFFEN, []);
      if (offen.length) {
        offen.forEach((s) => (l = anwenden(l, s)));
        const p = await fetch(SPEICHER, { method: "PUT", keepalive: true, headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({ liste: l, geaendert: new Date().toISOString() }) });
        if (!p.ok) throw new Error("Speichern " + p.status);
        schreiben(KEY_OFFEN, lesen(KEY_OFFEN, []).slice(offen.length));   // nur die übertragenen Schritte streichen
        l = lesen(KEY_OFFEN, []).reduce(anwenden, l);
      }
      speichern(l);
      status = "ok";
    })().catch(() => { status = "offline"; }).finally(() => { lauf = null; if (status === "ok") angleichen(); beiAenderung(); });
    return lauf;
  }

  const pad = (n) => String(n).padStart(2, "0");
  const heute = () => { const d = new Date(); return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()); };
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const $ = (sel) => document.querySelector(sel);

  /* Favoriten (nur auf diesem Gerät) */
  const favoriten = () => { const f = lesen(KEY_FAV, []); return Array.isArray(f) ? f : []; };
  const istFav = (id) => favoriten().includes(id);
  const favUmschalten = (id) => { const f = favoriten().filter((x) => x !== id); if (f.length === favoriten().length) f.unshift(id); schreiben(KEY_FAV, f); return f.includes(id); };

  /* Zahlen hübsch: 0,5 → ½, 1,5 → 1½, 2,25 → 2¼ */
  const BRUCH = { 0.25: "¼", 0.5: "½", 0.75: "¾", 0.33: "⅓", 0.67: "⅔" };
  function zahlText(x) {
    if (x >= 10) return String(Math.round(x / (x >= 100 ? 5 : 1)) * (x >= 100 ? 5 : 1));
    const g = Math.floor(x), r = Math.round((x - g) * 100) / 100;
    for (const k in BRUCH) if (Math.abs(r - k) < 0.04) return (g || "") + BRUCH[k];
    if (r < 0.04) return String(g);
    if (r > 0.96) return String(g + 1);
    return String(Math.round(x * 10) / 10).replace(".", ",");
  }
  const WERT = { "½": 0.5, "¼": 0.25, "¾": 0.75, "⅓": 1 / 3, "⅔": 2 / 3 };
  function zahlLesen(t) {   // „1½“, „1,5“, „½“, „200“
    const m = /^(\d+(?:[.,]\d+)?)?([½¼¾⅓⅔])?$/.exec(t);
    if (!m || (!m[1] && !m[2])) return null;
    return (m[1] ? parseFloat(m[1].replace(",", ".")) : 0) + (m[2] ? WERT[m[2]] : 0);
  }
  /* „200 g“ × 1,5 → „300 g“; „1–2 EL“ → „1½–3 EL“; ohne Zahl („etwas“, „1 Prise“ bleibt sinngemäß) */
  function mengeRechnen(menge, f) {
    if (f === 1) return menge;
    const m = /^(ca\.\s*)?(\d+(?:[.,]\d+)?[½¼¾⅓⅔]?|[½¼¾⅓⅔])(\s*[–-]\s*(\d+(?:[.,]\d+)?[½¼¾⅓⅔]?|[½¼¾⅓⅔]))?(.*)$/.exec(menge.trim());
    if (!m) return menge;
    const a = zahlLesen(m[2]); if (a == null) return menge;
    let t = (m[1] || "") + zahlText(a * f);
    if (m[4]) { const b = zahlLesen(m[4]); if (b != null) t += "–" + zahlText(b * f); }
    return t + m[5];
  }

  /* Display anlassen (Wake Lock), solange gewünscht */
  const wach = (() => {
    let lock = null, an = false;
    const holen = async () => { try { if (an && !lock && "wakeLock" in navigator) { lock = await navigator.wakeLock.request("screen"); lock.addEventListener("release", () => (lock = null)); } } catch (e) {} };
    document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") holen(); });
    return { geht: "wakeLock" in navigator, an: () => { an = true; return holen(); }, aus: () => { an = false; if (lock) lock.release().catch(() => {}); lock = null; } };
  })();

  const vonHier = () => { try { return document.referrer && new URL(document.referrer).origin === location.origin; } catch (e) { return false; } };


  let toastT;
  function toast(html) {
    let t = $(".toast");
    if (!t) { t = document.createElement("div"); t.className = "toast"; t.setAttribute("role", "status"); document.body.appendChild(t); }
    t.innerHTML = html; t.hidden = false;
    clearTimeout(toastT); toastT = setTimeout(() => (t.hidden = true), 5000);
  }


  /* ---------- Vorrat (z. B. Tiefkühler): gemeinsame Liste, gleiche Technik wie der Wochenplan ----------
     Liegt im Online-Speicher unter …/vorrat.json (neben wochenplan.json). Ohne Freigabe in den Firebase-Regeln
     antwortet der Speicher mit „Permission denied“: dann bleibt alles auf dem Gerät und wird später übertragen. */
  const VORRAT = SPEICHER ? SPEICHER.replace(/wochenplan\.json(\?.*)?$/, "vorrat.json$1") : "";
  const KV = "kochbuch.vorrat", KV_OFFEN = "kochbuch.vorrat.ausstehend";
  const vLaden = () => { const l = lesen(KV, []); return Array.isArray(l) ? l : []; };
  function vAnwenden(l, s) {
    l = l.slice();
    if (s.art === "neu") { if (!l.some((x) => x.id === s.id)) l.unshift({ id: s.id, name: s.name, menge: s.menge || "", am: s.am, ort: s.ort || "tk" }); }
    else if (s.art === "ort") l = l.map((x) => (x.id === s.id ? Object.assign({}, x, { ort: s.ort }) : x));
    else if (s.art === "aendern") l = l.map((x) => (x.id === s.id ? Object.assign({}, x, { name: s.name, menge: s.menge || "" }) : x));
    else if (s.art === "weg") l = l.filter((x) => x.id !== s.id);
    else if (s.art === "setzen") l = s.liste;
    return l;
  }
  let vStatus = VORRAT ? "lädt" : "lokal", vLauf = null, vBeiAenderung = () => {};
  function vAendern(s) {
    schreiben(KV, vAnwenden(vLaden(), s));
    if (VORRAT) { const o = lesen(KV_OFFEN, []); o.push(s); schreiben(KV_OFFEN, o); }
    vBeiAenderung();
    return vAbgleichen();
  }
  function vAbgleichen() {
    if (!VORRAT) return Promise.resolve();
    if (vLauf) return vLauf.then(() => (lesen(KV_OFFEN, []).length ? vAbgleichen() : null));
    vLauf = (async () => {
      const r = await fetch(VORRAT, { cache: "no-store", headers: { Accept: "application/json" } });
      if (r.status === 401 || r.status === 403) { vStatus = "gesperrt"; return; }
      if (!r.ok) throw new Error("Vorrat " + r.status);
      const d = await r.json();
      let l = Array.isArray(d && d.liste) ? d.liste : [];
      const offen = lesen(KV_OFFEN, []);
      if (offen.length) {
        offen.forEach((s) => (l = vAnwenden(l, s)));
        const p = await fetch(VORRAT, { method: "PUT", keepalive: true, headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({ liste: l, geaendert: new Date().toISOString() }) });
        if (p.status === 401 || p.status === 403) { vStatus = "gesperrt"; return; }
        if (!p.ok) throw new Error("Vorrat speichern " + p.status);
        schreiben(KV_OFFEN, lesen(KV_OFFEN, []).slice(offen.length));
        l = lesen(KV_OFFEN, []).reduce(vAnwenden, l);
      }
      schreiben(KV, l);
      vStatus = "ok";
    })().catch(() => { vStatus = "offline"; }).finally(() => { vLauf = null; vBeiAenderung(); });
    return vLauf;
  }

  /* ---------- Datum (Ortszeit des Geräts) ---------- */
  const WTAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"];
  const tagPlus = (k) => { const d = new Date(); d.setHours(12, 0, 0, 0); d.setDate(d.getDate() + k); return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()); };
  const wtag = (iso) => { const [y, m, t] = iso.split("-").map(Number); return (new Date(y, m - 1, t, 12).getDay() + 6) % 7; };  // 0 = Montag
  const tageAb = () => [0, 1, 2, 3, 4, 5, 6].map(tagPlus);   // heute und die nächsten 6 Tage
  const naechster = (tag) => tagPlus((tag - wtag(heute()) + 7) % 7);
  const datumVon = (x) => (x.tag == null ? null : x.datum && wtag(x.datum) === x.tag ? x.datum : naechster(x.tag));
  const aktiv = (x) => { const d = datumVon(x); return d == null || d >= heute(); };
  const tagName = (iso) => { const k = tageAb().indexOf(iso); return k === 0 ? "heute" : k === 1 ? "morgen" : WTAGE[wtag(iso)]; };
  const kurzDatum = (iso) => { const [, m, t] = iso.split("-").map(Number); return t + "." + m + "."; };
  /* Einträge ohne passendes Datum (alt oder von einer älteren App-Fassung) bekommen den nächsten passenden Tag ab heute */
  function angleichen() {
    laden().forEach((x) => {
      if (x.tag != null && !(x.datum && wtag(x.datum) === x.tag)) aendern({ art: "datum", id: x.id, tag: x.tag, datum: naechster(x.tag) });
    });
  }
  /* Tagesauswahl (heute … in 6 Tagen) für die Blätter „An welchem Tag?“ */
  const tageKnoepfe = (attr, gewaehlt) => tageAb().map((d, k) => '<button ' + attr + '="' + d + '" aria-pressed="' + (d === gewaehlt) + '"' + (k === 0 ? ' class="ht"' : "") +
    "><b>" + WTAGE[wtag(d)].slice(0, 2) + "</b><small>" + (k < 2 ? tagName(d) : kurzDatum(d)) + "</small></button>").join("");

  /* ---------- Rezeptseite ---------- */
  function rezeptseite() {
    const B = document.body.dataset, id = B.id;
    const aufPlan = () => laden().some((x) => x.id === id && aktiv(x));
    // Über den QR-Code im Buch (also nicht aus der App heraus) geöffnet = automatisch auf den Wochenplan
    if (!vonHier() && !aufPlan()) aendern({ art: "neu", id: id, am: heute() });
    else abgleichen();

    // Zurück: innerhalb der App wie die Zurück-Taste (Suche und Position bleiben erhalten)
    const z = $(".zurueck");
    if (vonHier()) { z.textContent = "← Zurück"; z.addEventListener("click", (e) => { if (history.length > 1) { e.preventDefault(); history.back(); } }); }

    // Favorit
    const fav = $("#fav");
    const favZeigen = () => { const f = istFav(id); fav.setAttribute("aria-pressed", f); fav.setAttribute("aria-label", f ? "Favorit entfernen" : "Als Favorit merken"); };
    fav.addEventListener("click", () => { toast(favUmschalten(id) ? "♥ Bei den Favoriten gemerkt" : "Aus den Favoriten entfernt"); favZeigen(); });
    favZeigen();

    // Wochenplan: Knopf antippen = gleich fragen, an welchem Tag
    const pl = $("#plan");
    const eintrag = () => laden().find((x) => x.id === id && aktiv(x));
    const planZeigen = () => {
      const x = eintrag(), d = x && datumVon(x); pl.setAttribute("aria-pressed", !!x);
      pl.textContent = !x ? "📅 Auf den Wochenplan" : d ? (tagName(d) === "heute" || tagName(d) === "morgen" ? "✓ " + tagName(d)[0].toUpperCase() + tagName(d).slice(1) : "✓ Am " + WTAGE[wtag(d)]) : "✓ Auf dem Wochenplan";
    };
    let blatt = null;
    function tagFragen() {
      const x = eintrag();
      if (!blatt) {
        blatt = document.createElement("div"); blatt.className = "blatt-hg";
        blatt.addEventListener("click", (e) => {
          if (e.target === blatt || e.target.closest("[data-zu]")) { blatt.hidden = true; return; }
          const b = e.target.closest("[data-wahl]"); if (!b) return;
          const w = b.dataset.wahl, vorher = eintrag();
          blatt.hidden = true;
          if (w === "weg") { aendern({ art: "weg", id: id }); toast("Vom Wochenplan genommen"); return; }
          const datum = w === "ohne" ? null : w, tag = datum ? wtag(datum) : null;
          if (!vorher) aendern({ art: "neu", id: id, am: heute(), tag: tag, datum: datum });
          else if (datumVon(vorher) !== datum) aendern({ art: "tag", id: id, tag: tag, datum: datum });
          toast(datum == null ? 'Auf dem Wochenplan, noch ohne Tag · <a href="../">Zum Plan</a>' : "📅 " + WTAGE[tag] + " " + kurzDatum(datum) + ' · <a href="../">Zum Plan</a>');
        });
        document.body.appendChild(blatt);
      }
      blatt.innerHTML = '<div class="blatt" role="dialog" aria-modal="true" aria-label="Tag wählen"><p class="kap">Wochenplan</p><h2>An welchem Tag?</h2>' +
        '<div class="tage">' + tageKnoepfe("data-wahl", x ? datumVon(x) : "") + "</div>" +
        '<div class="blatt-fuss"><button class="btn" data-wahl="ohne">Noch ohne Tag</button>' + (x ? '<button class="btn" data-wahl="weg">Vom Plan nehmen</button>' : "") +
        '<button class="btn" data-zu>Abbrechen</button></div></div>';
      blatt.hidden = false;
    }
    pl.addEventListener("click", tagFragen);
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && blatt) blatt.hidden = true; });
    beiAenderung = planZeigen; planZeigen();

    // Schritte abhaken
    document.querySelectorAll("ol.schritte li").forEach((li) => li.addEventListener("click", () => li.classList.toggle("done")));

    // Portionen umrechnen
    const basis = parseFloat(B.basis) || 1, schritt = basis >= 2 ? 1 : 0.5;
    let anzahl = basis;
    const bring = $("#bring"), bringUrl = bring.href;
    function rechnen() {
      const f = anzahl / basis;
      document.querySelectorAll("ul.zut b[data-m]").forEach((b) => (b.textContent = mengeRechnen(b.dataset.m, f)));
      $("#pz").textContent = f === 1 && B.text ? B.text : zahlText(anzahl) + " " + B.einheit;
      $("#umgerechnet").hidden = f === 1;
      const u = new URL(bringUrl); u.searchParams.set("requestedQuantity", String(Math.max(1, Math.round(anzahl)))); bring.href = u.href;
      try { sessionStorage.setItem("kochbuch.portionen." + id, String(anzahl)); } catch (e) {}
    }
    document.querySelectorAll("[data-p]").forEach((b) => b.addEventListener("click", () => {
      anzahl = Math.max(schritt, Math.round((anzahl + schritt * +b.dataset.p) / schritt) * schritt); rechnen();
    }));
    $("#zurueckrechnen").addEventListener("click", () => { anzahl = basis; rechnen(); });
    try { const g = parseFloat(sessionStorage.getItem("kochbuch.portionen." + id)); if (g > 0) anzahl = g; } catch (e) {}
    rechnen();

    // Kochmodus: ein Schritt pro Bildschirm, große Schrift, Display bleibt an
    const schritteLi = [...document.querySelectorAll("ol.schritte li")];
    const schritte = schritteLi.map((li) => li.textContent);
    // Zutaten mit (umgerechneter) Menge, die in diesem Schritt vorkommen
    const schrittZutaten = (k) => (schritteLi[k].dataset.z || "").split(",").filter(Boolean).map((i) => {
      const li = document.querySelector('main ul.zut li[data-i="' + i + '"]');
      return li ? "<li><b>" + esc(li.querySelector("b").textContent) + "</b> " + esc(li.querySelector("span").textContent) + "</li>" : "";
    }).join("");
    let nr = 0, km = null;
    function kmZeichnen() {
      km.querySelector(".km-nr").textContent = "Schritt " + (nr + 1) + " von " + schritte.length;
      km.querySelector(".km-text").textContent = schritte[nr];
      const zz = schrittZutaten(nr), ul = km.querySelector(".km-zz");
      ul.innerHTML = zz; ul.hidden = !zz;
      km.querySelector(".km-balken i").style.width = ((nr + 1) / schritte.length) * 100 + "%";
      km.querySelector("[data-km=zurueck]").disabled = nr === 0;
      km.querySelector("[data-km=weiter]").textContent = nr === schritte.length - 1 ? "Fertig ✓" : "Weiter ›";
    }
    function kmOeffnen() {
      if (!km) {
        km = document.createElement("div");
        km.className = "km"; km.setAttribute("role", "dialog"); km.setAttribute("aria-modal", "true"); km.setAttribute("aria-label", "Kochmodus");
        km.innerHTML = '<div class="km-kopf"><button class="ico" data-km="zu" aria-label="Kochmodus beenden">×</button><div><p class="kap">Kochmodus</p><p class="km-titel"></p></div>' +
          '<button class="btn klein" data-km="zut" aria-expanded="false">Zutaten</button></div>' +
          '<div class="km-balken"><i></i></div><div class="km-zut" hidden></div>' +
          '<div class="km-mitte"><p class="km-nr"></p><p class="km-text" aria-live="polite"></p><ul class="km-zz" aria-label="Zutaten für diesen Schritt"></ul></div>' +
          '<p class="km-wach small muted"></p>' +
          '<div class="km-fuss"><button class="btn" data-km="zurueck">‹ Zurück</button><button class="btn voll" data-km="weiter">Weiter ›</button></div>';
        km.querySelector(".km-titel").textContent = B.titel;
        km.addEventListener("click", (e) => {
          const b = e.target.closest("[data-km]"); if (!b) return;
          const a = b.dataset.km;
          if (a === "zu") kmSchliessen();
          else if (a === "zurueck" && nr > 0) { nr--; kmZeichnen(); }
          else if (a === "weiter") { if (nr < schritte.length - 1) { nr++; kmZeichnen(); } else { kmSchliessen(); toast("Guten Appetit! 😋"); } }
          else if (a === "zut") { const zt = km.querySelector(".km-zut"); zt.hidden = !zt.hidden; b.setAttribute("aria-expanded", !zt.hidden); }
        });
        let x0 = null;   // Wischen nach links/rechts
        km.addEventListener("touchstart", (e) => (x0 = e.touches[0].clientX), { passive: true });
        km.addEventListener("touchend", (e) => {
          if (x0 == null) return; const dx = e.changedTouches[0].clientX - x0; x0 = null;
          if (Math.abs(dx) > 60) { if (dx < 0 && nr < schritte.length - 1) nr++; else if (dx > 0 && nr > 0) nr--; kmZeichnen(); }
        });
        document.body.appendChild(km);
      }
      km.querySelector(".km-zut").innerHTML = '<p class="km-pz">' + esc($("#pz").textContent) + "</p>" + $("ul.zut").outerHTML;
      km.querySelector(".km-wach").textContent = wach.geht ? "☀️ Das Display bleibt an, solange der Kochmodus offen ist." : "Hinweis: Dieses Gerät kann das Display nicht automatisch anlassen.";
      km.hidden = false; document.documentElement.classList.add("km-offen");
      wach.an(); kmZeichnen();
      if (history.state !== "km") history.pushState("km", "");
    }
    function kmSchliessen(ausHistory) {
      if (!km || km.hidden) return;
      km.hidden = true; document.documentElement.classList.remove("km-offen"); wach.aus();
      if (!ausHistory && history.state === "km") history.back();
    }
    window.addEventListener("popstate", () => kmSchliessen(true));
    document.addEventListener("keydown", (e) => {
      if (!km || km.hidden) return;
      if (e.key === "Escape") kmSchliessen();
      if (e.key === "ArrowRight" && nr < schritte.length - 1) { nr++; kmZeichnen(); }
      if (e.key === "ArrowLeft" && nr > 0) { nr--; kmZeichnen(); }
    });
    $("#kochmodus").addEventListener("click", kmOeffnen);
  }

  /* ---------- Startseite: Wochenplan · Rezepte · Favoriten ---------- */
  function app() {
    const D = JSON.parse($("#daten").textContent);
    const R = {};
    D.rezepte.forEach((r) => (R[r.id] = r));
    const el = $("#app");

    const WT = WTAGE;

    const bild = (r, cls) => r.bild
      ? '<img class="' + cls + '" src="bilder/klein/' + r.id + '.jpg" width="360" height="270" alt="" loading="lazy" decoding="async">'
      : '<span class="' + cls + ' ohne" style="--k:' + (D.farben[r.kapitel] || "#b4572a") + '">' + (D.motive[r.kapitel] || "") + "</span>";

    /* ===== Wochenplan ===== */
    // Eigener Eintrag (z. B. „Essen gehen“): steht nicht im Kochbuch, hat nur einen Titel
    const titelVon = (x) => (R[x.id] ? R[x.id].titel : x.titel || "");
    const karte = (x) => {
      const r = R[x.id] || { id: x.id, titel: x.titel };
      return '<div class="karte' + (R[x.id] ? "" : " eigen") + '"><div class="kz">' + (R[x.id]
          ? '<a href="' + r.id + '/">' + bild(r, "mini") + '<span class="kt">' + esc(r.titel) + "<small>" + esc([r.kapitel, r.zeit].filter(Boolean).join(" · ")) + "</small></span></a>"
          : '<span class="eigen-t"><span class="mini ohne eigen-i" aria-hidden="true">✎</span><span class="kt">' + esc(r.titel) + "<small>Eigener Eintrag</small></span></span>") +
        '<button class="weg" data-weg="' + esc(r.id) + '" aria-label="' + esc(r.titel) + ' löschen">×</button></div>' +
        '<div class="tagwahl" role="group" aria-label="Tag für ' + esc(r.titel) + '">' + tageAb().map((d, k) =>
          '<button data-id="' + esc(r.id) + '" data-datum="' + d + '" aria-pressed="' + (datumVon(x) === d) + '" aria-label="' + WT[wtag(d)] + " " + kurzDatum(d) + '"' + (k === 0 ? ' class="ht"' : "") + ">" + WT[wtag(d)].slice(0, 2) + "</button>").join("") +
        "</div></div>";
    };

    const statusZeile = () => '<p class="sync">' + ({ lokal: "Nur auf diesem Gerät gespeichert", "lädt": "Wird abgeglichen …",
      ok: "✓ Gemeinsamer Plan – auf allen Geräten gleich", offline: "Gerade keine Verbindung – Änderungen werden später übertragen" }[status]) + "</p>";

    function planZeichnen() {
      const l = laden().filter((x) => (R[x.id] || x.titel) && aktiv(x));   // Vergangenes wird ausgeblendet
      let html = '<p class="kap">Familienkochbuch</p><h1>Unser Wochenplan</h1>';
      if (!l.length) {
        el.innerHTML = html + '<div class="leer-plan"><p>' + (status === "lädt" ? "Plan wird geladen …" : "Noch nichts geplant.") +
          '</p><p class="small muted">Scanne im Buch den QR-Code neben einem Rezept oder tippe in einem Rezept auf „Auf den Wochenplan“ – dann steht es hier.</p></div>' +
          '<div class="unten"><a class="btn voll" href="#rezepte">Rezepte ansehen</a><button class="btn" data-eigen>✎ Eigener Eintrag</button></div>' + statusZeile();
        return;
      }
      const h = l.filter((x) => datumVon(x) === heute());
      html += '<section class="heute"><p class="kap">Heute · ' + WT[wtag(heute())] + "</p>" + (h.length
        ? h.map((x) => R[x.id] ? '<a class="titel" href="' + x.id + '/">' + esc(R[x.id].titel) + "</a>" : '<p class="titel">' + esc(x.titel) + "</p>").join("") +
          (h.some((x) => R[x.id]) ? '<a class="btn voll" href="' + h.find((x) => R[x.id]).id + '/">Rezept öffnen</a>' : "")
        : '<p class="leer">Für heute ist noch nichts eingeteilt.</p>') + "</section>";
      const offen = l.filter((x) => datumVon(x) == null);
      if (offen.length) html += '<section class="pool"><h2>Noch ohne Tag</h2><p class="small muted" style="margin:0 0 4px">Tippe auf einen Tag, um das Rezept einzuteilen.</p>' + offen.map(karte).join("") + "</section>";
      // nach Datum ab heute (später als in 6 Tagen kommt nur vor, wenn man es von Hand so eingetragen hat)
      const daten = [...new Set(tageAb().concat(l.map(datumVon).filter(Boolean)))].sort();
      daten.forEach((d, k) => {
        const t = l.filter((x) => datumVon(x) === d);
        if (t.length) html += '<section class="tagblock' + (k === 0 ? " ist-heute" : "") + '"><h2>' + WT[wtag(d)] + ' <small class="wann">' + (k < 2 ? tagName(d) + " · " : "") + kurzDatum(d) + "</small></h2>" + t.map(karte).join("") + "</section>";
      });
      html += '<div class="unten"><a class="btn" href="#rezepte">＋ Rezept hinzufügen</a><button class="btn" data-eigen>✎ Eigener Eintrag</button>' + (l.length > 1 ? '<button class="btn" data-alle>Alle löschen</button>' : "") + "</div>";
      el.innerHTML = html + statusZeile();
    }

    /* Eigener Eintrag: Titel eingeben und gleich einen Tag wählen */
    let eBlatt = null;
    function eigenFragen() {
      if (!eBlatt) {
        eBlatt = document.createElement("div"); eBlatt.className = "blatt-hg";
        eBlatt.addEventListener("click", (e) => {
          if (e.target === eBlatt || e.target.closest("[data-zu]")) { eBlatt.hidden = true; return; }
          const b = e.target.closest("[data-ewahl]"); if (!b) return;
          const inp = eBlatt.querySelector("input"), titel = inp.value.trim();
          if (!titel) { inp.focus(); inp.classList.add("fehlt"); return; }
          const datum = b.dataset.ewahl === "ohne" ? null : b.dataset.ewahl, tag = datum ? wtag(datum) : null;
          eBlatt.hidden = true;
          aendern({ art: "neu", id: "eigen-" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6), am: heute(), titel: titel.slice(0, 80), tag: tag, datum: datum });
          toast(esc(titel) + (datum == null ? " · noch ohne Tag" : " → " + WT[tag] + " " + kurzDatum(datum)));
        });
        eBlatt.addEventListener("keydown", (e) => { if (e.key === "Escape") eBlatt.hidden = true; });
        document.body.appendChild(eBlatt);
      }
      eBlatt.innerHTML = '<div class="blatt" role="dialog" aria-modal="true" aria-label="Eigener Eintrag"><p class="kap">Wochenplan</p><h2>Eigener Eintrag</h2>' +
        '<input class="e-titel" maxlength="80" placeholder="z. B. Essen gehen, bei Oma, Pizza bestellen" aria-label="Was gibt es?" autocomplete="off" enterkeyhint="done">' +
        '<p class="small muted" style="margin:12px 0 8px">An welchem Tag?</p><div class="tage">' +
        tageKnoepfe("data-ewahl", "") + "</div>" +
        '<div class="blatt-fuss"><button class="btn" data-ewahl="ohne">Noch ohne Tag</button><button class="btn" data-zu>Abbrechen</button></div></div>';
      eBlatt.hidden = false;
      const inp = eBlatt.querySelector("input");
      inp.addEventListener("input", () => inp.classList.remove("fehlt"));
      inp.addEventListener("keydown", (e) => { if (e.key === "Enter") inp.blur(); });
      inp.focus();
    }

    /* ===== Rezepte: Kapitel + Suche ===== */
    const norm = (t) => String(t || "").toLowerCase().replace(/ß/g, "ss").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/ae/g, "a").replace(/oe/g, "o").replace(/ue/g, "u");
    D.rezepte.forEach((r) => { r._t = norm(r.titel); r._s = norm(r.s); });
    let suche = "", filter = "";
    try { suche = sessionStorage.getItem("kochbuch.suche") || ""; filter = sessionStorage.getItem("kochbuch.filter") || ""; } catch (e) {}

    const kachel = (r) => '<a class="kachel" href="' + r.id + '/">' + bild(r, "kb") + (istFav(r.id) ? '<span class="kherz" aria-label="Favorit">♥</span>' : "") +
      '<span class="kn">' + esc(r.titel) + "</span><small>" + esc(r.freund ? "von " + r.freund : r.zeit || "") + "</small></a>";

    function treffer() {
      const w = norm(suche).split(/\s+/).filter(Boolean);
      return D.rezepte.filter((r) => w.every((x) => r._s.includes(x)))
        .map((r) => [r, w.filter((x) => r._t.includes(x)).length])
        .sort((a, b) => b[1] - a[1] || a[0].titel.localeCompare(b[0].titel, "de")).map((a) => a[0]);
    }

    function listeHtml() {
      if (suche.trim()) {
        const t = treffer();
        return '<p class="anzahl">' + (t.length ? t.length + (t.length === 1 ? " Rezept" : " Rezepte") + " gefunden" : "Nichts gefunden. Probier es mit einer Zutat, z. B. „Hack“ oder „Feta“.") + "</p>" +
          '<div class="kacheln">' + t.map(kachel).join("") + "</div>";
      }
      return D.ober.filter((o) => !filter || o.name === filter).map((o) =>
        o.kapitel.map((k) => {
          const rs = D.rezepte.filter((r) => r.kapitel === k);
          return rs.length ? '<section class="kapitel" style="--k:' + (D.farben[k] || o.farbe) + '"><h2>' + esc(k) + ' <small>' + rs.length + "</small></h2>" +
            '<div class="kacheln">' + rs.map(kachel).join("") + "</div></section>" : "";
        }).join("")).join("");
    }

    function rezepteZeichnen() {
      el.innerHTML = '<p class="kap">Familienkochbuch</p><h1>Alle Rezepte</h1>' +
        '<div class="suche"><input type="search" id="q" placeholder="Rezept oder Zutat suchen …" aria-label="Rezept oder Zutat suchen" autocomplete="off" enterkeyhint="search" value="' + esc(suche) + '">' +
        '<button class="ico" id="qweg" aria-label="Suche leeren"' + (suche ? "" : " hidden") + ">×</button></div>" +
        '<div class="chips" role="group" aria-label="Kapitel"' + (suche ? " hidden" : "") + ">" + [""].concat(D.ober.map((o) => o.name)).map((n) =>
          '<button data-filter="' + esc(n) + '" aria-pressed="' + (n === filter) + '">' + esc(n || "Alle " + D.rezepte.length) + "</button>").join("") + "</div>" +
        '<div id="liste">' + listeHtml() + "</div>";
      const q = $("#q");
      q.addEventListener("input", () => {
        suche = q.value; try { sessionStorage.setItem("kochbuch.suche", suche); } catch (e) {}
        $("#qweg").hidden = !suche; $(".chips").hidden = !!suche.trim();
        $("#liste").innerHTML = listeHtml();
      });
      q.addEventListener("keydown", (e) => { if (e.key === "Enter") q.blur(); });
    }

    /* ===== Favoriten ===== */
    function favZeichnen() {
      const f = favoriten().filter((id) => R[id]).map((id) => R[id]);
      el.innerHTML = '<p class="kap">Familienkochbuch</p><h1>Favoriten</h1>' + (f.length
        ? '<div class="kacheln">' + f.map(kachel).join("") + "</div>"
        : '<div class="leer-plan"><p>Noch keine Favoriten.</p><p class="small muted">Tippe in einem Rezept oben rechts auf das Herz ♡, dann findest du es hier wieder.</p></div><p><a class="btn voll" href="#rezepte">Rezepte ansehen</a></p>');
    }

    /* ===== Vorrat: zwei Reiter, Tiefkühler und Vorratsschrank =====
       Jeder Eintrag hat „ort“: "tk" oder "schrank"; ohne Angabe (ältere Einträge/App-Fassungen) = Tiefkühler.
       Ältere Fassungen behalten „ort“ beim Ändern (sie kopieren den Eintrag und setzen nur Name und Menge). */
    let vBearbeiten = null;
    const ORTE = { tk: { name: "Tiefkühler", ico: "❄️", satz: "Was noch im Tiefkühler ist", bsp: "Hackfleisch" },
                   schrank: { name: "Vorratsschrank", ico: "🥫", satz: "Was noch im Schrank oder Keller ist", bsp: "Dosentomaten" } };
    const ortVon = (x) => (x.ort === "schrank" ? "schrank" : "tk");
    let vOrt = "tk";
    try { vOrt = sessionStorage.getItem("kochbuch.vorrat.ort") === "schrank" ? "schrank" : "tk"; } catch (e) {}
    const datum = (d) => { const m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(d || ""); return m ? +m[3] + "." + +m[2] + "." + (m[1] !== String(new Date().getFullYear()) ? m[1] : "") : ""; };
    const vStatusZeile = () => '<p class="sync">' + ({ lokal: "Nur auf diesem Gerät gespeichert", "lädt": "Wird abgeglichen …",
      ok: "✓ Gemeinsamer Vorrat – auf allen Geräten gleich", offline: "Gerade keine Verbindung – Änderungen werden später übertragen",
      gesperrt: "Nur auf diesem Gerät: Der Online-Speicher für den Vorrat ist noch nicht freigeschaltet. Sobald er es ist, wird alles übertragen." }[vStatus]) + "</p>";
    function vorratZeichnen() {
      const alle = vLaden(), l = alle.filter((x) => ortVon(x) === vOrt), O = ORTE[vOrt], anderer = vOrt === "tk" ? "schrank" : "tk";
      const alt = $("#vneu"), wert = alt ? [alt.name.value, alt.menge.value, alt.contains(document.activeElement) ? document.activeElement.name : ""] : null;
      const zeile = (x) => x.id === vBearbeiten
        ? '<form class="v-zeile v-edit" data-vform="' + esc(x.id) + '"><input name="name" value="' + esc(x.name) + '" aria-label="Was" required>' +
          '<input name="menge" value="' + esc(x.menge) + '" aria-label="Menge" placeholder="Menge"><button class="btn klein voll">Speichern</button>' +
          '<button type="button" class="btn klein" data-vort="' + esc(x.id) + '">' + ORTE[anderer].ico + " In den " + ORTE[anderer].name + "</button></form>"
        : '<div class="v-zeile"><button class="v-text" data-vedit="' + esc(x.id) + '" aria-label="' + esc(x.name) + ' ändern"><b>' + esc(x.name) + "</b>" +
          (x.menge ? '<span class="v-menge">' + esc(x.menge) + "</span>" : "") + (x.am ? "<small>seit " + datum(x.am) + "</small>" : "") + "</button>" +
          '<button class="ico klein-ico" data-vsuche="' + esc(x.name) + '" aria-label="Rezepte mit ' + esc(x.name) + '" title="Rezepte dazu">🔍</button>' +
          '<button class="weg" data-vweg="' + esc(x.id) + '" aria-label="' + esc(x.name) + ' löschen">×</button></div>';
      el.innerHTML = '<p class="kap">Familienkochbuch</p><h1>Vorrat</h1>' +
        '<div class="reiter" role="tablist">' + ["tk", "schrank"].map((o) => '<button role="tab" data-vreiter="' + o + '" aria-selected="' + (o === vOrt) + '">' +
          ORTE[o].ico + " " + ORTE[o].name + ' <small>' + alle.filter((x) => ortVon(x) === o).length + "</small></button>").join("") + "</div>" +
        '<p class="hand">' + O.satz + "</p>" +
        '<form class="v-neu" id="vneu"><input name="name" placeholder="Was? z. B. ' + O.bsp + '" aria-label="Was" required autocomplete="off" enterkeyhint="next">' +
        '<input name="menge" placeholder="Menge, z. B. 500 g" aria-label="Menge" autocomplete="off" enterkeyhint="done"><button class="btn voll">＋ Eintragen</button></form>' +
        (l.length ? '<div class="v-liste">' + l.map(zeile).join("") + '</div><p class="small muted">Antippen zum Ändern · 🔍 zeigt Rezepte mit dieser Zutat</p>'
          : '<div class="leer-plan"><p>' + (vStatus === "lädt" ? "Wird geladen …" : "Noch nichts eingetragen.") + '</p><p class="small muted">Trag oben ein, was noch im ' + O.name + ' ist, dann habt ihr es beim Planen im Blick.</p></div>') +
        vStatusZeile();
      const f = el.querySelector("[data-vform] input"); if (f) f.focus();
      if (wert) { const n = $("#vneu"); n.name.value = wert[0]; n.menge.value = wert[1]; if (wert[2]) n[wert[2]].focus(); }
    }
    el.addEventListener("submit", (e) => {
      const f = e.target; e.preventDefault();
      const name = f.name.value.trim(), menge = f.menge.value.trim(); if (!name) return;
      if (f.id === "vneu") { f.reset(); vAendern({ art: "neu", id: Date.now().toString(36) + Math.random().toString(36).slice(2, 6), name, menge, am: heute(), ort: vOrt }); vorratZeichnen(); $("#vneu input").focus(); toast(ORTE[vOrt].ico + " " + esc(name) + " eingetragen"); }
      else { vBearbeiten = null; vAendern({ art: "aendern", id: f.dataset.vform, name, menge }); }
    });

    /* ===== Umschalten ===== */
    const ansicht = () => ({ "#rezepte": "rezepte", "#favoriten": "favoriten", "#vorrat": "vorrat" }[location.hash] || "plan");
    let zuletzt = null;
    function zeichne() {
      const a = ansicht();
      document.querySelectorAll(".leiste a").forEach((x) => (x.dataset.nav === a ? x.setAttribute("aria-current", "page") : x.removeAttribute("aria-current")));
      document.title = { plan: "Wochenplan", rezepte: "Rezepte", favoriten: "Favoriten", vorrat: "Vorrat" }[a] + " · Familienkochbuch";
      if (a === "plan") planZeichnen();
      else if (a === "favoriten") favZeichnen();
      else if (a === "vorrat") { if (a !== zuletzt) vBearbeiten = null; vorratZeichnen(); }
      else if (a !== zuletzt || !$("#q")) rezepteZeichnen();   // Rezeptliste nicht ständig neu (Tippen in der Suche)
      if (a !== zuletzt && zuletzt !== null) window.scrollTo(0, 0);
      zuletzt = a;
    }

    el.addEventListener("click", (e) => {
      if (e.target.closest("[data-eigen]")) { eigenFragen(); return; }
      const vr = e.target.closest("[data-vreiter]");
      if (vr) { vOrt = vr.dataset.vreiter; vBearbeiten = null; try { sessionStorage.setItem("kochbuch.vorrat.ort", vOrt); } catch (er) {} vorratZeichnen(); return; }
      const vo = e.target.closest("[data-vort]");
      if (vo) {   // in den anderen Reiter verschieben (geänderte Name/Menge aus dem Formular mitnehmen)
        const f = vo.closest("form"), x = vLaden().find((y) => y.id === vo.dataset.vort), ziel = vOrt === "tk" ? "schrank" : "tk";
        vBearbeiten = null;
        if (x && f.name.value.trim() && (f.name.value.trim() !== x.name || f.menge.value.trim() !== (x.menge || ""))) vAendern({ art: "aendern", id: x.id, name: f.name.value.trim(), menge: f.menge.value.trim() });
        vAendern({ art: "ort", id: vo.dataset.vort, ort: ziel });
        toast(ORTE[ziel].ico + " " + esc(x ? x.name : "Eintrag") + " → " + ORTE[ziel].name);
        return;
      }
      const ve = e.target.closest("[data-vedit]");
      if (ve) { vBearbeiten = ve.dataset.vedit; vorratZeichnen(); return; }
      const vs = e.target.closest("[data-vsuche]");
      if (vs) { suche = vs.dataset.vsuche; try { sessionStorage.setItem("kochbuch.suche", suche); } catch (er) {} location.hash = "#rezepte"; return; }
      const vw = e.target.closest("[data-vweg]");
      if (vw) {
        const vorher = vLaden(), x = vorher.find((y) => y.id === vw.dataset.vweg);
        vAendern({ art: "weg", id: vw.dataset.vweg });
        toast(esc(x ? x.name : "Eintrag") + ' gelöscht · <a href="#" id="vrueck">Rückgängig</a>');
        $("#vrueck").addEventListener("click", (ev) => { ev.preventDefault(); vAendern({ art: "setzen", liste: vorher }); $(".toast").hidden = true; });
        return;
      }
      const fi = e.target.closest("[data-filter]");
      if (fi) {
        filter = fi.dataset.filter === filter ? "" : fi.dataset.filter; try { sessionStorage.setItem("kochbuch.filter", filter); } catch (er) {}
        document.querySelectorAll("[data-filter]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.filter === filter));
        $("#liste").innerHTML = listeHtml();
        return;
      }
      if (e.target.closest("#qweg")) {
        suche = ""; try { sessionStorage.removeItem("kochbuch.suche"); } catch (er) {}
        rezepteZeichnen(); $("#q").focus(); return;
      }
      const d = e.target.closest("[data-datum]");
      if (d) {   // Tag antippen = einteilen, nochmal antippen = wieder „ohne Tag“
        const x = laden().find((y) => y.id === d.dataset.id), t = d.dataset.datum;
        if (!x) return;
        const neu = datumVon(x) === t ? null : t;
        aendern({ art: "tag", id: x.id, tag: neu ? wtag(neu) : null, datum: neu });
        if (neu != null) toast(esc(titelVon(x)) + " → " + WT[wtag(neu)] + " " + kurzDatum(neu));
        return;
      }
      const b = e.target.closest("[data-weg],[data-alle]"); if (!b) return;
      const vorher = laden();
      const titel = b.dataset.weg ? titelVon(vorher.find((y) => y.id === b.dataset.weg) || {}) : "Alle Rezepte";
      aendern(b.dataset.weg ? { art: "weg", id: b.dataset.weg } : { art: "alle" });
      toast(esc(titel) + ' gelöscht · <a href="#" id="rueck">Rückgängig</a>');
      $("#rueck").addEventListener("click", (ev) => { ev.preventDefault(); aendern({ art: "setzen", liste: vorher }); $(".toast").hidden = true; });
    });
    // Neu zeichnen: Plan geändert (hier, in anderem Tab, im Netz), App wieder im Vordergrund, alle 20 Sekunden abgleichen
    beiAenderung = () => { if (ansicht() === "plan") planZeichnen(); };
    vBeiAenderung = () => { if (ansicht() === "vorrat" && !vBearbeiten) vorratZeichnen(); };
    window.addEventListener("hashchange", zeichne);
    window.addEventListener("storage", (ev) => { if (ev.key === KEY || ev.key === KEY_FAV || ev.key === KV) { if (ansicht() !== "rezepte") zeichne(); } });
    document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") { if (ansicht() !== "rezepte") zeichne(); abgleichen(); vAbgleichen(); } });
    window.addEventListener("pageshow", (ev) => { if (ev.persisted) { zuletzt = null; zeichne(); } abgleichen(); vAbgleichen(); });
    window.addEventListener("online", () => { abgleichen(); vAbgleichen(); });
    setInterval(() => { if (document.visibilityState === "visible") { abgleichen(); vAbgleichen(); } }, 20000);
    // Tageswechsel (Ortszeit), auch wenn die App über Mitternacht offen bleibt
    let tagJetzt = heute();
    setInterval(() => { if (heute() !== tagJetzt) { tagJetzt = heute(); if (ansicht() === "plan") planZeichnen(); } }, 30000);
    if (!SPEICHER) angleichen();
    zeichne();
  }

  document.body.dataset.seite === "rezept" ? rezeptseite() : app();

  if ("serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "localhost")) {
    navigator.serviceWorker.register(document.body.dataset.seite === "rezept" ? "../sw.js" : "sw.js").catch(() => {});
  }
})();
