#!/usr/bin/env python3
"""Descarga mareas del IHM y avisos de AEMET y los guarda como JSON estático en _site/data/.

Se ejecuta en GitHub Actions (el navegador no puede llamar a AEMET por CORS y la clave no debe ir en el cliente).
Solo usa la biblioteca estándar. Si una fuente falla, escribe {"ok": false, ...} y la app lo indica.
"""
import datetime as dt
import io
import json
import os
import tarfile
import urllib.request
import xml.etree.ElementTree as ET

OUT = os.path.join("_site", "data")
os.makedirs(OUT, exist_ok=True)
UTC = dt.timezone.utc
NOW = dt.datetime.now(UTC)
STAMP = NOW.strftime("%Y-%m-%dT%H:%M:%SZ")


def get(url, headers=None, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": "pesca-cadiz/1.0", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def save(name, obj):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)


def mareas():
    """Predicción oficial del IHM (horas en UTC) para el puerto de Cádiz, de ayer a +8 días."""
    base = "https://ideihm.covam.es/api-ihm/getmarea"
    pid, nombre = None, "Cádiz"
    try:
        lista = json.loads(get(base + "?request=getlist&format=json"))
        for p in lista["estaciones"]["puertos"]:
            if str(p.get("puerto", "")).strip().lower() in ("cádiz", "cadiz"):
                pid = p["id"]
    except Exception as e:
        print("IHM getlist falló:", e)
    pid = pid or 42  # id de Cádiz en el portal del IHM
    eventos, errores = [], 0
    for d in range(-1, 9):
        dia = (NOW + dt.timedelta(days=d)).date()
        try:
            j = json.loads(get(f"{base}?request=gettide&id={pid}&format=json&date={dia:%Y%m%d}"))
            items = j["mareas"]["datos"]["marea"]
            if isinstance(items, dict):
                items = [items]
            for m in items:
                hh, mm = str(m["hora"]).split(":")[:2]
                t = dt.datetime(dia.year, dia.month, dia.day, int(hh), int(mm), tzinfo=UTC)
                eventos.append({
                    "t": t.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "h": float(str(m["altura"]).replace(",", ".")),
                    "k": "p" if str(m["tipo"]).lower().startswith("pleam") else "b",
                })
        except Exception as e:
            errores += 1
            print("IHM marea", dia, "falló:", e)
    eventos.sort(key=lambda e: e["t"])
    uniq = {e["t"]: e for e in eventos}
    eventos = list(uniq.values())
    if len(eventos) < 20:
        save("mareas.json", {"ok": False, "updated": STAMP, "motivo": f"IHM devolvió {len(eventos)} eventos ({errores} errores)"})
        return
    save("mareas.json", {"ok": True, "updated": STAMP, "port": nombre, "id": pid, "source": "IHM", "events": eventos})
    print("mareas.json:", len(eventos), "eventos")


NS = {"c": "urn:oasis:names:tc:emergency:cap:1.2"}
VETAN = {"CO", "VI", "TO"}  # costeros, vientos, tormentas


def parse_cap(xml_bytes, out):
    root = ET.fromstring(xml_bytes)
    for info in root.findall("c:info", NS):
        if not (info.findtext("c:language", default="", namespaces=NS) or "").startswith("es"):
            continue
        area = info.find("c:area", NS)
        zona = (area.findtext("c:areaDesc", default="", namespaces=NS) if area is not None else "") or ""
        if "gaditano" not in zona.lower():  # Litoral gaditano y Costa - Litoral gaditano
            continue
        par = {p.findtext("c:valueName", namespaces=NS): p.findtext("c:value", namespaces=NS) for p in info.findall("c:parameter", NS)}
        fen = (par.get("AEMET-Meteoalerta parametro") or "").split(";")[0].strip()
        desde = info.findtext("c:onset", namespaces=NS) or info.findtext("c:effective", namespaces=NS)
        hasta = info.findtext("c:expires", namespaces=NS)
        if not desde or not hasta:
            continue
        d0 = dt.datetime.fromisoformat(desde).astimezone(UTC)
        d1 = dt.datetime.fromisoformat(hasta).astimezone(UTC)
        if d1 < NOW:
            continue
        nivel = par.get("AEMET-Meteoalerta nivel", "")
        titulo = info.findtext("c:headline", default="", namespaces=NS)
        out.append({
            "desde": d0.strftime("%Y-%m-%dT%H:%M:%SZ"), "hasta": d1.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "zona": zona, "nivel": nivel, "fenomeno": fen, "veta": fen in VETAN,
            "texto": (titulo or f"Aviso {nivel} en {zona}").strip(),
        })


def avisos():
    """Avisos CAP vigentes de AEMET OpenData (Andalucía, área 61), filtrados a 'gaditano'."""
    key = os.environ.get("AEMET_API_KEY", "").strip()
    if not key:
        save("avisos.json", {"ok": False, "updated": STAMP, "motivo": "sin AEMET_API_KEY"})
        print("avisos.json: sin clave AEMET_API_KEY")
        return
    try:
        r = json.loads(get("https://opendata.aemet.es/opendata/api/avisos_cap/ultimoelaborado/area/61", {"api_key": key, "cache-control": "no-cache"}))
        if r.get("estado") != 200:
            raise RuntimeError(f"AEMET respondió {r.get('estado')}: {r.get('descripcion')}")
        datos = get(r["datos"])
        out = []
        try:
            with tarfile.open(fileobj=io.BytesIO(datos), mode="r:*") as tf:
                for m in tf.getmembers():
                    if m.isfile():
                        parse_cap(tf.extractfile(m).read(), out)
        except tarfile.TarError:
            parse_cap(datos, out)  # por si devuelve un único XML
        save("avisos.json", {"ok": True, "updated": STAMP, "source": "AEMET OpenData", "avisos": out})
        print("avisos.json:", len(out), "avisos")
    except Exception as e:
        print("AEMET falló:", e)
        save("avisos.json", {"ok": False, "updated": STAMP, "motivo": str(e)[:200]})


if __name__ == "__main__":
    for fn in (mareas, avisos):
        try:
            fn()
        except Exception as e:  # nunca romper el despliegue por una fuente caída
            print(fn.__name__, "falló:", e)
