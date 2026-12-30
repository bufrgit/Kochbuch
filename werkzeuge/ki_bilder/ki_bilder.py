"""KI-Bilder für die eigenen Rezepte: Prompts schreiben, Bilder mit ComfyUI (Z-Image Turbo) erzeugen, Auswahl treffen.

Läuft mit jedem Python ab 3.9 ohne Zusatzpakete (auch mit dem Python, das ComfyUI mitbringt).

    python ki_bilder.py prompts                         # prompts.json + prompts.csv neu schreiben
    python ki_bilder.py test                            # 6 Testgerichte, je 4 Varianten (Stil prüfen)
    python ki_bilder.py erzeugen [--varianten 4] [--nur id1,id2] [--server http://127.0.0.1:8000] [--ziel ORDNER]
    python ki_bilder.py erzeugen --nur vanillekipferl --vorlage kipferl.jpg --staerke 0.65   # mit Vorlagenfoto
    python ki_bilder.py auswahl [--ziel ORDNER]          # auswahl.html: pro Gericht die beste Variante anklicken
    python ki_bilder.py uebernehmen auswahl.json [--ziel ORDNER]   # gewählte Bilder nach ORDNER/final/<id>.png

ORDNER ist standardmäßig ki-bilder neben diesem Skript. Bereits vorhandene Bilder werden nie überschrieben,
ein abgebrochener Lauf kann also einfach neu gestartet werden.
"""
import argparse, csv, glob, hashlib, json, os, shutil, sys, time, urllib.parse, urllib.request, uuid

HIER = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HIER))
sys.path.insert(0, HIER)
from motive import MOTIVE  # noqa: E402

# Gemeinsamer Bildstil: passt zum Landhaus-Design des Buchs (Creme, Terrakotta, Olivgrün, warmes Tageslicht).
STIL = ("{vorne}Natural, appetizing food photograph for a family cookbook. {motiv} "
        "The finished dish is served ready to eat on a plate, in a bowl or on a wooden board as it would be on the dinner table, never in a frying pan, cast-iron skillet, wok or cooking pot (bakes and cakes may stay in their baking dish). "
        "Setting: {szene}. Simple uncluttered background, only ingredients that belong to this dish may appear as props. "
        "Natural light, warm and natural colors, "
        "{ansicht}, shallow depth of field, realistic textures, home-cooked and inviting, not overly styled. "
        "No people, no hands, no text, no labels, no logos, no packaging.")
ANSICHT = {
    "45": "shot from the side at a low 30-degree angle with a 50mm lens, not from above",
    "oben": "overhead flat lay, camera pointing straight down at 90 degrees",
    "seite": "shot at eye level from the side with a 85mm lens",
}
# Abwechslung: jedes Kapitel hat seine eigene Kulisse, innerhalb eines Kapitels bleibt sie gleich.
SZENE = {
    "Pfanne & Co": "a dark weathered wooden table, the finished dish served on a stoneware plate or a wooden board, warm golden evening light from the side",
    "Aufläufe": "a rustic pine kitchen table with a red-and-white checkered tea towel, soft morning daylight",
    "Pasta": "a white marble countertop with a natural linen napkin, bright Italian kitchen daylight",
    "Herzhaft gebacken": "a lightly floured wooden work surface and boards, warm daylight",
    "Suppen": "a grey-blue painted wooden table with a wool blanket edge in view, cozy soft overcast window light",
    "Fisch": "a pale blue-grey table with white linen, fresh bright coastal daylight",
    "Snacks": "a party table with wooden boards and parchment paper, warm cheerful light",
    "Salate, Dips & Saucen": "a light stone surface with a few fresh herbs, bright airy daylight",
    "Beilagen": "a light oak wooden table with a beige linen napkin, soft window daylight",
    "Kuchen & Backen": "a cream tablecloth with vintage cake plates, a coffee cup at the edge, soft afternoon sunlight",
    "Desserts": "a pale pink linen tablecloth, soft bright light",
    "Weihnachtsbäckerei": "a dark wooden table with fir twigs and blurred warm candle light, cozy Christmas mood",
    "Getränke": "a rustic wooden table outdoors or by a window, warm evening light, festive mood",
    "Rezepte von Freunden": "a cozy home dining table with a light wooden top and a soft natural linen napkin, a glass of water slightly blurred in the background, warm natural daylight",
}
VORNE = {"oben": "Top-down overhead photo. ", "45": "", "seite": ""}
BREITE, HOEHE = 1280, 960  # 4:3 wie der Bildrahmen im Buch (ca. 65 x 49 mm) -> rund 500 ppi, kein Hochskalieren nötig
TESTGERICHTE = ["flammkuchen", "gnocchi-auflauf", "backfisch-wie-auf-der-kirmes", "vanillekipferl", "brownies", "griechische-haehnchen-zaziki-bowl",
                "ofengemuese", "gefuellte-champignons-ziegenkaese", "melone-feta-minzsalat", "kaese-sahne-dessert"]  # bisher von oben bzw. nachgebessert, dazu Snacks/Beilagen/Desserts
MODELLE = {"unet": "z_image_turbo_bf16.safetensors", "clip": "qwen_3_4b.safetensors", "vae": "ae.safetensors"}


def rezepte():
    """Alle Rezepte mit Motiv, sortiert wie im Buch nach Kapitel und Titel (Freunde-Rezepte: Bild nur für die App)."""
    rs = [json.load(open(f, encoding="utf-8")) for f in glob.glob(os.path.join(ROOT, "rezepte", "*.json"))]
    return sorted(rs, key=lambda r: (r["oberkapitel"], r["kapitel"], r["titel"].lower()))


def seed(rid):
    return int(hashlib.sha1(rid.encode()).hexdigest()[:8], 16)


def prompt(rid, kapitel):
    motiv, ansicht = MOTIVE[rid]
    return STIL.format(vorne=VORNE[ansicht], motiv=motiv, szene=SZENE[kapitel], ansicht=ANSICHT[ansicht])


def liste():
    out = []
    for r in rezepte():
        if r["id"] not in MOTIVE:
            sys.exit(f"Kein Motiv für {r['id']} in motive.py")
        out.append({"id": r["id"], "titel": r["titel"], "kapitel": r["kapitel"], "seed": seed(r["id"]), "prompt": prompt(r["id"], r["kapitel"])})
    return out


def cmd_prompts(_):
    l = liste()
    json.dump(l, open(os.path.join(HIER, "prompts.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open(os.path.join(HIER, "prompts.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "titel", "kapitel", "seed", "prompt"], delimiter=";")
        w.writeheader(); w.writerows(l)
    print(len(l), "Prompts geschrieben")


def workflow(text, s, vorlage=None, staerke=0.65):
    """ComfyUI-API-Workflow, entspricht der offiziellen Vorlage 'Z-Image Turbo' (8 Schritte, CFG 1, res_multistep)."""
    return {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": MODELLE["unet"], "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": MODELLE["clip"], "type": "lumina2", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": MODELLE["vae"]}},
        "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": text}},
        "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
        "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": BREITE, "height": HOEHE, "batch_size": 1}},
        **({"11": {"class_type": "LoadImage", "inputs": {"image": vorlage}},
            "12": {"class_type": "ImageScale", "inputs": {"image": ["11", 0], "upscale_method": "lanczos", "width": BREITE, "height": HOEHE, "crop": "center"}},
            "13": {"class_type": "VAEEncode", "inputs": {"pixels": ["12", 0], "vae": ["3", 0]}}} if vorlage else {}),
        "8": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["13" if vorlage else "7", 0],
                                                  "seed": s, "steps": 8, "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple",
                                                  "denoise": staerke if vorlage else 1.0}},
        "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
        "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "kochbuch/ki"}},
    }


def server_finden(wunsch):
    for url in ([wunsch] if wunsch else ["http://127.0.0.1:8000", "http://127.0.0.1:8188"]):
        try:
            urllib.request.urlopen(url + "/system_stats", timeout=3).read()
            return url
        except OSError:
            pass
    sys.exit("ComfyUI läuft nicht (weder Port 8000 noch 8188). Bitte ComfyUI starten.")


def api(url, pfad, daten=None):
    req = urllib.request.Request(url + pfad, data=json.dumps(daten).encode() if daten is not None else None,
                                 headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=600).read()


def erzeuge_bild(url, text, s, datei, vorlage=None, staerke=0.65):
    cid = str(uuid.uuid4())
    pid = json.loads(api(url, "/prompt", {"prompt": workflow(text, s, vorlage, staerke), "client_id": cid}))["prompt_id"]
    while True:
        h = json.loads(api(url, f"/history/{pid}"))
        if pid in h:
            st = h[pid].get("status", {})
            if st.get("status_str") == "error":
                raise RuntimeError(json.dumps(st)[:500])
            bilder = [b for o in h[pid]["outputs"].values() for b in o.get("images", [])]
            if bilder:
                b = bilder[0]
                q = urllib.parse.urlencode({"filename": b["filename"], "subfolder": b["subfolder"], "type": b["type"]})
                open(datei, "wb").write(api(url, "/view?" + q))
                return
        time.sleep(0.5)


def cmd_erzeugen(a, nur=None):
    url = server_finden(a.server)
    l = liste()
    nur = nur or (a.nur.split(",") if a.nur else None)
    if nur:
        l = [x for x in l if x["id"] in nur]
    gesamt, t0, n = len(l) * a.varianten, time.time(), 0
    for x in l:
        os.makedirs(os.path.join(a.ziel, x["id"]), exist_ok=True)
        for k in range(1, a.varianten + 1):
            datei = os.path.join(a.ziel, x["id"], f"{x['id']}_v{k}.png")
            n += 1
            if os.path.exists(datei):
                continue
            erzeuge_bild(url, x["prompt"], x["seed"] + k, datei, getattr(a, "vorlage", None), getattr(a, "staerke", 0.65))
            rest = (time.time() - t0) / n * (gesamt - n)
            print(f"[{n}/{gesamt}] {x['titel']} v{k}  (noch ca. {rest / 60:.0f} Min.)", flush=True)
    print("Fertig. Jetzt: python ki_bilder.py auswahl")


def cmd_test(a):
    cmd_erzeugen(a, TESTGERICHTE)


def cmd_auswahl(a):
    karten = []
    for x in liste():
        vs = sorted(glob.glob(os.path.join(a.ziel, x["id"], f"{x['id']}_v*.png")))
        if not vs:
            continue
        bilder = "".join(f'<label><input type="radio" name="{x["id"]}" value="{os.path.basename(v)}"{" checked" if i == 0 else ""}>'
                         f'<img loading="lazy" src="{x["id"]}/{os.path.basename(v)}"></label>' for i, v in enumerate(vs))
        karten.append(f'<section><h2>{x["titel"]} <small>{x["kapitel"]}</small></h2>'
                      f'<label class="neu"><input type="checkbox" name="neu_{x["id"]}"> keins passt, neu erzeugen</label><div>{bilder}</div></section>')
    html = """<!doctype html><meta charset="utf-8"><title>KI-Bilder auswählen</title><style>
body{font:15px system-ui;margin:20px;background:#fbf5ea;color:#3a2e26}h2{font-size:17px;margin:24px 0 6px}h2 small{color:#7d6b5c;font-weight:400}
section div{display:flex;gap:8px;flex-wrap:wrap}label img{width:300px;border:5px solid transparent;border-radius:4px;display:block}
label input[type=radio]{display:none}label input:checked+img{border-color:#b4572a}.neu{font-size:13px;color:#7d6b5c}
button{position:fixed;top:12px;right:12px;font-size:16px;padding:10px 18px;background:#b4572a;color:#fff;border:0;border-radius:6px;cursor:pointer}
</style><button onclick="speichern()">Auswahl speichern</button><h1>Pro Gericht das schönste Bild anklicken</h1>""" + "".join(karten) + """
<script>function speichern(){const w={},neu=[];for(const s of document.querySelectorAll('section')){const r=s.querySelector('input[type=radio]:checked');
const c=s.querySelector('input[type=checkbox]');const id=r.name;if(c.checked)neu.push(id);else w[id]=r.value;}
const b=new Blob([JSON.stringify({auswahl:w,neu:neu},null,1)],{type:'application/json'});const a=document.createElement('a');
a.href=URL.createObjectURL(b);a.download='auswahl.json';a.click();}</script>"""
    p = os.path.join(a.ziel, "auswahl.html")
    open(p, "w", encoding="utf-8").write(html)
    print("Auswahlseite:", p, f"({len(karten)} Gerichte)")


def cmd_uebernehmen(a):
    d = json.load(open(a.datei, encoding="utf-8"))
    ziel = os.path.join(a.ziel, "final"); os.makedirs(ziel, exist_ok=True)
    for rid, datei in d["auswahl"].items():
        shutil.copy(os.path.join(a.ziel, rid, datei), os.path.join(ziel, rid + ".png"))
    print(len(d["auswahl"]), "Bilder nach", ziel, "| neu zu erzeugen:", ", ".join(d.get("neu", [])) or "keine")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("prompts", "test", "erzeugen", "auswahl", "uebernehmen"):
        s = sub.add_parser(name)
        s.add_argument("--ziel", default=os.path.join(HIER, "ki-bilder"))
        if name in ("test", "erzeugen"):
            s.add_argument("--server"); s.add_argument("--varianten", type=int, default=4); s.add_argument("--nur")
            # Bild-zu-Bild: Vorlage (Dateiname im Ordner ComfyUI/input) gibt Form und Aufbau vor; staerke 0..1 = wie stark neu gemalt wird
            s.add_argument("--vorlage"); s.add_argument("--staerke", type=float, default=0.65)
        if name == "uebernehmen":
            s.add_argument("datei")
    a = ap.parse_args()
    globals()["cmd_" + a.cmd](a)
