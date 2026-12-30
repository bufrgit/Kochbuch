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

  // Liste: [{ id: "chili-con-carne", am: "2026-11-16", tag: 0–6 (Mo–So) oder null }, …] – neueste zuerst
  const lesen = (k, n) => { try { const v = JSON.parse(localStorage.getItem(k)); return v == null ? n : v; } catch (e) { return n; } };
  const schreiben = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} };
  const laden = () => { const l = lesen(KEY, []); return Array.isArray(l) ? l : []; };
  const speichern = (l) => schreiben(KEY, l);

  /* Ein Schritt auf eine Liste anwenden */
  function anwenden(l, s) {
    l = l.slice();
    if (s.art === "neu") { if (!l.some((x) => x.id === s.id)) l.unshift({ id: s.id, am: s.am, tag: null }); }
    else if (s.art === "tag") l = l.map((x) => (x.id === s.id ? Object.assign({}, x, { tag: s.tag }) : x));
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
        const o = laden().slice().reverse().map((x) => [{ art: "neu", id: x.id, am: x.am }].concat(x.tag != null ? [{ art: "tag", id: x.id, tag: x.tag }] : [])).flat();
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
    })().catch(() => { status = "offline"; }).finally(() => { lauf = null; beiAenderung(); });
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

  /* ---------- Rezeptseite ---------- */
  function rezeptseite() {
    const B = document.body.dataset, id = B.id;
    const aufPlan = () => laden().some((x) => x.id === id);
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
    const WT = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"];
    const eintrag = () => laden().find((x) => x.id === id);
    const planZeigen = () => {
      const x = eintrag(); pl.setAttribute("aria-pressed", !!x);
      pl.textContent = !x ? "📅 Auf den Wochenplan" : x.tag != null ? "✓ Am " + WT[x.tag] : "✓ Auf dem Wochenplan";
    };
    let blatt = null;
    function tagFragen() {
      const x = eintrag(), hi = (new Date().getDay() + 6) % 7;
      if (!blatt) {
        blatt = document.createElement("div"); blatt.className = "blatt-hg";
        blatt.addEventListener("click", (e) => {
          if (e.target === blatt || e.target.closest("[data-zu]")) { blatt.hidden = true; return; }
          const b = e.target.closest("[data-wahl]"); if (!b) return;
          const w = b.dataset.wahl, vorher = eintrag();
          blatt.hidden = true;
          if (w === "weg") { aendern({ art: "weg", id: id }); toast("Vom Wochenplan genommen"); return; }
          if (!vorher) aendern({ art: "neu", id: id, am: heute() });
          const tag = w === "ohne" ? null : +w;
          if (!vorher || vorher.tag !== tag) aendern({ art: "tag", id: id, tag: tag });
          toast(tag == null ? 'Auf dem Wochenplan, noch ohne Tag · <a href="../">Zum Plan</a>' : "📅 " + WT[tag] + ' · <a href="../">Zum Plan</a>');
        });
        document.body.appendChild(blatt);
      }
      blatt.innerHTML = '<div class="blatt" role="dialog" aria-modal="true" aria-label="Tag wählen"><p class="kap">Wochenplan</p><h2>An welchem Tag?</h2>' +
        '<div class="tage">' + WT.map((n, i) => '<button data-wahl="' + i + '" aria-pressed="' + (!!x && x.tag === i) + '"' + (i === hi ? ' class="ht"' : "") + "><b>" + n.slice(0, 2) + "</b><small>" + (i === hi ? "heute" : n) + "</small></button>").join("") + "</div>" +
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
    const schritte = [...document.querySelectorAll("ol.schritte li")].map((li) => li.textContent);
    let nr = 0, km = null;
    function kmZeichnen() {
      km.querySelector(".km-nr").textContent = "Schritt " + (nr + 1) + " von " + schritte.length;
      km.querySelector(".km-text").textContent = schritte[nr];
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
          '<div class="km-mitte"><p class="km-nr"></p><p class="km-text" aria-live="polite"></p></div>' +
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

    const WT = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"];
    const KURZ = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
    const hIdx = () => (new Date().getDay() + 6) % 7;

    const bild = (r, cls) => r.bild
      ? '<img class="' + cls + '" src="bilder/klein/' + r.id + '.jpg" width="360" height="270" alt="" loading="lazy" decoding="async">'
      : '<span class="' + cls + ' ohne" style="--k:' + (D.farben[r.kapitel] || "#b4572a") + '">' + (D.motive[r.kapitel] || "") + "</span>";

    /* ===== Wochenplan ===== */
    const karte = (x) => {
      const r = R[x.id];
      return '<div class="karte"><div class="kz"><a href="' + r.id + '/">' + bild(r, "mini") + '<span class="kt">' + esc(r.titel) + "<small>" + esc([r.kapitel, r.zeit].filter(Boolean).join(" · ")) +
        '</small></span></a><button class="weg" data-weg="' + r.id + '" aria-label="' + esc(r.titel) + ' löschen">×</button></div>' +
        '<div class="tagwahl" role="group" aria-label="Tag für ' + esc(r.titel) + '">' + KURZ.map((k, i) =>
          '<button data-id="' + r.id + '" data-tag="' + i + '" aria-pressed="' + (x.tag === i) + '" aria-label="' + WT[i] + '"' + (i === hIdx() ? ' class="ht"' : "") + ">" + k + "</button>").join("") +
        "</div></div>";
    };

    const statusZeile = () => '<p class="sync">' + ({ lokal: "Nur auf diesem Gerät gespeichert", "lädt": "Wird abgeglichen …",
      ok: "✓ Gemeinsamer Plan – auf allen Geräten gleich", offline: "Gerade keine Verbindung – Änderungen werden später übertragen" }[status]) + "</p>";

    function planZeichnen() {
      const l = laden().filter((x) => R[x.id]);
      let html = '<p class="kap">Familienkochbuch</p><h1>Unser Wochenplan</h1>';
      if (!l.length) {
        el.innerHTML = html + '<div class="leer-plan"><p>' + (status === "lädt" ? "Plan wird geladen …" : "Noch nichts geplant.") +
          '</p><p class="small muted">Scanne im Buch den QR-Code neben einem Rezept oder tippe in einem Rezept auf „Auf den Wochenplan“ – dann steht es hier.</p></div>' +
          '<p><a class="btn voll" href="#rezepte">Rezepte ansehen</a></p>' + statusZeile();
        return;
      }
      const h = l.filter((x) => x.tag === hIdx());
      html += '<section class="heute"><p class="kap">Heute · ' + WT[hIdx()] + "</p>" + (h.length
        ? h.map((x) => '<a class="titel" href="' + x.id + '/">' + esc(R[x.id].titel) + "</a>").join("") + '<a class="btn voll" href="' + h[0].id + '/">Rezept öffnen</a>'
        : '<p class="leer">Für heute ist noch nichts eingeteilt.</p>') + "</section>";
      const offen = l.filter((x) => x.tag == null);
      if (offen.length) html += '<section class="pool"><h2>Noch ohne Tag</h2><p class="small muted" style="margin:0 0 4px">Tippe auf einen Tag, um das Rezept einzuteilen.</p>' + offen.map(karte).join("") + "</section>";
      WT.forEach((name, i) => {
        const t = l.filter((x) => x.tag === i);
        if (t.length) html += '<section class="tagblock' + (i === hIdx() ? " ist-heute" : "") + '"><h2>' + name + "</h2>" + t.map(karte).join("") + "</section>";
      });
      html += '<div class="unten"><a class="btn" href="#rezepte">＋ Rezept hinzufügen</a>' + (l.length > 1 ? '<button class="btn" data-alle>Alle löschen</button>' : "") + "</div>";
      el.innerHTML = html + statusZeile();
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

    /* ===== Umschalten ===== */
    const ansicht = () => ({ "#rezepte": "rezepte", "#favoriten": "favoriten" }[location.hash] || "plan");
    let zuletzt = null;
    function zeichne() {
      const a = ansicht();
      document.querySelectorAll(".leiste a").forEach((x) => (x.dataset.nav === a ? x.setAttribute("aria-current", "page") : x.removeAttribute("aria-current")));
      document.title = { plan: "Wochenplan", rezepte: "Rezepte", favoriten: "Favoriten" }[a] + " · Familienkochbuch";
      if (a === "plan") planZeichnen();
      else if (a === "favoriten") favZeichnen();
      else if (a !== zuletzt || !$("#q")) rezepteZeichnen();   // Rezeptliste nicht ständig neu (Tippen in der Suche)
      if (a !== zuletzt && zuletzt !== null) window.scrollTo(0, 0);
      zuletzt = a;
    }

    el.addEventListener("click", (e) => {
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
      const d = e.target.closest("[data-tag]");
      if (d) {   // Tag antippen = einteilen, nochmal antippen = wieder „ohne Tag“
        const x = laden().find((y) => y.id === d.dataset.id), t = +d.dataset.tag;
        if (!x) return;
        const neu = x.tag === t ? null : t;
        aendern({ art: "tag", id: x.id, tag: neu });
        if (neu != null) toast(esc(R[x.id].titel) + " → " + WT[t]);
        return;
      }
      const b = e.target.closest("[data-weg],[data-alle]"); if (!b) return;
      const vorher = laden();
      const titel = b.dataset.weg ? R[b.dataset.weg].titel : "Alle Rezepte";
      aendern(b.dataset.weg ? { art: "weg", id: b.dataset.weg } : { art: "alle" });
      toast(esc(titel) + ' gelöscht · <a href="#" id="rueck">Rückgängig</a>');
      $("#rueck").addEventListener("click", (ev) => { ev.preventDefault(); aendern({ art: "setzen", liste: vorher }); $(".toast").hidden = true; });
    });
    // Neu zeichnen: Plan geändert (hier, in anderem Tab, im Netz), App wieder im Vordergrund, alle 20 Sekunden abgleichen
    beiAenderung = () => { if (ansicht() === "plan") planZeichnen(); };
    window.addEventListener("hashchange", zeichne);
    window.addEventListener("storage", (ev) => { if (ev.key === KEY || ev.key === KEY_FAV) { if (ansicht() !== "rezepte") zeichne(); } });
    document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") { if (ansicht() !== "rezepte") zeichne(); abgleichen(); } });
    window.addEventListener("pageshow", (ev) => { if (ev.persisted) { zuletzt = null; zeichne(); } abgleichen(); });
    window.addEventListener("online", () => abgleichen());
    setInterval(() => { if (document.visibilityState === "visible") abgleichen(); }, 20000);
    zeichne();
  }

  document.body.dataset.seite === "rezept" ? rezeptseite() : app();

  if ("serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "localhost")) {
    navigator.serviceWorker.register(document.body.dataset.seite === "rezept" ? "../sw.js" : "sw.js").catch(() => {});
  }
})();
