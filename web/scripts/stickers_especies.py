"""
Calcomanías (stickers) de especies para el árbol circular: la foto publicada de la especie sin fondo (rembg), recortada
a su contorno, con borde blanco de calcomanía. Hasta 6 por colección, de clases (u órdenes) distintas.

Descarta los recortes que no sirven: casi nada de primer plano (< 6 %), casi toda la foto (> 80 %: no separó el fondo)
o el sujeto en muchos pedazos. Lo descartado se intenta con la siguiente especie del mismo grupo.

Uso (desde la raíz del repo): python web/scripts/stickers_especies.py [--colecciones "Aves,Insectos"]
Salida: catalogo/salida/prototipos/stickers/<id>.png  +  stickers.json  ({colección: [[grupo, id, nombre], ...]})
"""
import argparse
import io
import json
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from rembg import new_session, remove

REPO = Path(__file__).resolve().parents[2]
ESPECIES = REPO / "catalogo" / "salida" / "liferay_subir" / "especies"
SALIDA = REPO / "catalogo" / "salida" / "prototipos" / "stickers"
PARTES = ["flor", "fruto", "hoja", "general", "arbol_completo", "tronco"]  # flor o fruto primero: un árbol completo no se recorta bien
# revisados a ojo (2-dic): el recorte no sirve (se lleva una viga, ramas secas, una mano, una hoja suelta)
RECHAZADOS = {"amazona-albifrons", "coragyps-atratus", "euphorbia-tirucalli", "bessera-elegans", "artocarpus-heterophyllus", "eucalyptus-citriodora", "celtis-australis",
              # revisión de Remi, 2-dic (hoja de contactos de --todas)
              "pitangus-sulphuratus", "tyrannus-crassirostris", "tyrannus-verticalis", "zenaida-macroura", "dianthera-secunda", "megacopta-punctatissima", "habenaria-jaliscana", "agave-vilmoriniana", "echinocactus-grusonii", "bauhinia-variegata", "beilschmiedia-pendula", "byrsonima-crassifolia", "cassia-hintonii", "ceiba-speciosa", "cupaniopsis-anacardioides", "delonix-regia", "eriobotrya-japonica", "ficus-benjamina", "ficus-pertusa", "inga-jinicuil", "oreopanax-peltatus", "pinus-douglasiana", "pinus-maximartinezii", "pseudobombax-ellipticum", "roseodendron-donnell-smithii", "salix-babylonica", "salix-humboldtiana", "stemmadenia-palmeri", "tabebuia-chrysantha", "tecoma-stans", "thevetia-thevetioides"}
POR_COLECCION, LADO, BORDE = 6, 420, 9


def foto(f):
    local = ESPECIES / "fotos" / f"{f}.jpg"
    if f[0] != "/" and local.exists():
        return Image.open(local).convert("RGB")
    url = "https://campuslab.iteso.mx" + (urllib.request.quote(f) if f[0] == "/" else "/documents/d/campuslab/" + urllib.request.quote(f))
    req = urllib.request.Request(url, headers={"User-Agent": "campuslab-iteso-catalogo/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return Image.open(io.BytesIO(r.read())).convert("RGB")


def piezas(alfa):
    """Cuántas manchas grandes tiene la máscara (sin scipy: rejilla gruesa y relleno por vecinos)."""
    m = np.array(alfa.resize((60, 60))) > 128
    visto, n = np.zeros_like(m), 0
    for y, x in zip(*np.nonzero(m)):
        if visto[y, x]:
            continue
        pila, tam = [(y, x)], 0
        visto[y, x] = True
        while pila:
            cy, cx = pila.pop()
            tam += 1
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = cy + dy, cx + dx
                if 0 <= ny < 60 and 0 <= nx < 60 and m[ny, nx] and not visto[ny, nx]:
                    visto[ny, nx] = True
                    pila.append((ny, nx))
        n += tam >= 12
    return n


def calcomania(im, sesion):
    im.thumbnail((1024, 1024))
    rgba = remove(im, session=sesion, post_process_mask=True)
    alfa = rgba.getchannel("A")
    cubre = (np.array(alfa) > 128).mean()
    if not 0.06 <= cubre <= 0.80 or piezas(alfa) > 2:
        return None, round(float(cubre), 2)
    rgba = rgba.crop(alfa.getbbox())
    rgba.thumbnail((LADO - 2 * BORDE, LADO - 2 * BORDE), Image.LANCZOS)
    lienzo = Image.new("RGBA", (rgba.width + 2 * BORDE, rgba.height + 2 * BORDE), (0, 0, 0, 0))
    lienzo.paste(rgba, (BORDE, BORDE), rgba)
    a = lienzo.getchannel("A").point(lambda v: 255 if v > 40 else 0)
    contorno = a.filter(ImageFilter.MaxFilter(2 * BORDE - 1)).filter(ImageFilter.GaussianBlur(1.2))
    blanco = Image.new("RGBA", lienzo.size, (251, 252, 252, 255))
    blanco.putalpha(contorno)
    blanco.alpha_composite(lienzo)
    return blanco, round(float(cubre), 2)


def main(colecciones):
    especies = json.loads((ESPECIES / "especies.json").read_text(encoding="utf-8"))["especies"]
    SALIDA.mkdir(parents=True, exist_ok=True)
    sesion = new_session("isnet-general-use")
    resultado = json.loads((SALIDA / "stickers.json").read_text(encoding="utf-8")) if (SALIDA / "stickers.json").exists() else {}
    for col in colecciones or sorted({e["grupo"] for e in especies}):
        lista = [e for e in especies if e["grupo"] == col and e["fotos"]]
        nivel = 2 if len({(e.get("lin") or [""] * 3)[2] for e in lista}) >= 4 else 3
        grupos = {}
        for e in lista:
            grupos.setdefault((e.get("lin") or [""] * 6)[nivel] or e["grupo"], []).append(e)
        elegidas = []
        # primero los grupos con más especies: son los que más se ven en la rueda
        for clave, es in sorted(grupos.items(), key=lambda t: -len(t[1])):
            for e in [x for x in es if x["id"] not in RECHAZADOS][:4]:
                f = next(e["fotos"][p]["f"] for p in PARTES if p in e["fotos"])
                destino = SALIDA / f"{e['id']}.png"
                try:
                    if destino.exists():
                        ok, cubre = True, "ya"
                    else:
                        st, cubre = calcomania(foto(f), sesion)
                        ok = st is not None
                        if ok:
                            st.save(destino)
                except Exception as err:
                    ok, cubre = False, str(err)[:40]
                print(f"  {col} · {clave} · {e['sci']}: {'sí' if ok else 'no'} ({cubre})")
                if ok:
                    elegidas.append([clave, e["id"], e["com"] if e["com"] != e["sci"] else e["sci"]])
                    break
            if len(elegidas) >= POR_COLECCION:
                break
        resultado[col] = elegidas
        print(col, len(elegidas))
        (SALIDA / "stickers.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")  # resumible
    (SALIDA / "stickers.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")


def todas():
    """Un sticker por especie con foto (para el generador de láminas). Resumible: lo hecho y lo fallido quedan en
    indice_todas.json ({id: parte} o {id: null}) y no se repite. Prueba hasta dos partes por especie."""
    especies = json.loads((ESPECIES / "especies.json").read_text(encoding="utf-8"))["especies"]
    SALIDA.mkdir(parents=True, exist_ok=True)
    ruta = SALIDA / "indice_todas.json"
    indice = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
    sesion = new_session("isnet-general-use")
    pendientes = [e for e in especies if e["fotos"] and e["id"] not in indice and e["id"] not in RECHAZADOS]
    print(f"{len(pendientes)} especies por intentar ({len(indice)} ya vistas)", flush=True)
    for k, e in enumerate(pendientes, 1):
        destino, hecho = SALIDA / f"{e['id']}.png", None
        if destino.exists():
            hecho = "ya"
        else:
            for p in [p for p in PARTES if p in e["fotos"]][:2]:
                try:
                    st, _ = calcomania(foto(e["fotos"][p]["f"]), sesion)
                except Exception:
                    st = None
                if st is not None:
                    st.save(destino)
                    hecho = p
                    break
        indice[e["id"]] = hecho
        ruta.write_text(json.dumps(indice, ensure_ascii=False), encoding="utf-8")
        if k % 25 == 0:
            print(f"{k}/{len(pendientes)} · con sticker: {sum(1 for v in indice.values() if v)}", flush=True)
    print(f"Listo: {sum(1 for v in indice.values() if v)} con sticker de {len(indice)}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--colecciones", default="")
    ap.add_argument("--todas", action="store_true", help="un sticker por especie con foto (resumible)")
    a = ap.parse_args()
    todas() if a.todas else main([c.strip() for c in a.colecciones.split(",") if c.strip()])
