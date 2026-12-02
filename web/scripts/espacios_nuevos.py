"""
Agrega espacios nuevos (con nombre provisional) a los datos de los mapas, en una carpeta de BORRADOR: no toca lo que
se sube a Documentos y Medios hasta que alguien confirme el nombre y copie los archivos.

  Mapa 3D: territorio-campus.json gana una etiqueta en "etq" (y un polígono en "ver" si se pide con CONTORNO).
  Mapa 2D: mapa-campus.json gana la llave "esp": [[nombre, x, y, "M... Z" o ""]], que el fragmento Mapa 2D dibuja
           (nombre y, si hay, contorno punteado) desde la versión local de web/fragmentos/mapa-2d.

La etiqueta va en el punto mediano de los GPS del recorrido (SW Maps). El contorno NO sale de esos puntos: el
recorrido del Contemplativo (2-oct) fue árbol por árbol durante 42 min y cubre ~300 m, así que su envolvente
exagera el jardín. Cuando alguien marque el límite real, se pone en CONTORNO (lat, lon) y se vuelve a correr.
El 2D usa la misma proyección que generar_datos_arboles.py; se recupera ajustando placa por placa contra el inventario.

Uso (desde la raíz del repo): python web/scripts/espacios_nuevos.py
Salida: catalogo/salida/liferay_subir/mapas_borrador/
"""
import csv
import json
import math
import statistics
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SUBIR = REPO / "catalogo" / "salida" / "liferay_subir"
SALIDA = SUBIR / "mapas_borrador"
INVENTARIO = REPO / "catalogo" / "salida" / "inventario_arboles" / "arcgis_2014_2018_export.csv"
# nombre -> CSV de fotos de SW Maps (columnas Latitude, Longitude) o un punto (lat, lon)
ESPACIOS = {
    "Jardín Contemplativo": REPO / "perso" / "jardin_contemplativo" / "extraido" / "Project 1_PHOTOS.csv",
    "Jardín Communitas": (20.607964, -103.419030),  # atrás de la Prepa ITESO; punto que dio Remi (2-dic)
}
CONTORNO = {}  # nombre -> [(lat, lon), ...] del límite real, cuando se conozca


def ajuste_2d(mapa):
    """Coeficientes lineales lon->x y lat->y del 2D, por mínimos cuadrados contra las placas del inventario."""
    pos = {}
    with open(INVENTARIO, encoding="utf-8-sig") as fh:
        for f in csv.DictReader(fh):
            try:
                pos[int(f["Placa"])] = (float(f["Latitud"]), float(f["Longitud"]))
            except ValueError:
                pass
    pares = [(pos[p[0]], p[1], p[2]) for p in mapa["pts"] if p[0] in pos]

    def recta(xs, ys):
        n, mx, my = len(xs), sum(xs) / len(xs), sum(ys) / len(ys)
        a = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
        return a, my - a * mx

    ax = recta([q[0][1] for q in pares], [q[1] for q in pares])
    ay = recta([q[0][0] for q in pares], [q[2] for q in pares])
    err = max(math.hypot(ax[0] * q[0][1] + ax[1] - q[1], ay[0] * q[0][0] + ay[1] - q[2]) for q in pares)
    return ax, ay, err


def main():
    t3 = json.loads((SUBIR / "mapa3d" / "territorio-campus.json").read_text(encoding="utf-8"))
    m2 = json.loads((SUBIR / "arboles" / "mapa-campus.json").read_text(encoding="utf-8"))
    lat0, lon0 = t3["origen"]
    kx = math.cos(math.radians(lat0)) * 111320
    a3 = lambda lat, lon: (round((lon - lon0) * kx, 1), round((lat0 - lat) * 110574, 1))  # noqa: E731  (igual que Plano)
    ax, ay, err = ajuste_2d(m2)
    print(f"Ajuste del 2D contra el inventario: error máximo {err:.2f} unidades del lienzo")
    m2.setdefault("esp", [])
    for nombre, ruta in ESPACIOS.items():
        if isinstance(ruta, tuple):
            gps = [ruta]
        else:
            with open(ruta, encoding="utf-8-sig") as fh:
                gps = [(float(f["Latitude"]), float(f["Longitude"])) for f in csv.DictReader(fh)]
        mlat, mlon = statistics.median(g[0] for g in gps), statistics.median(g[1] for g in gps)
        cx, cz = a3(mlat, mlon)
        a2 = lambda lat, lon: (round(ax[0] * lon + ax[1], 1), round(ay[0] * lat + ay[1], 1))  # noqa: E731
        d = ""
        if nombre in CONTORNO:
            poli = [a3(*q) for q in CONTORNO[nombre]]
            t3["ver"].append([c for xz in poli for c in xz] + list(poli[0]))
            d = "M" + " L".join("%s,%s" % a2(*q) for q in CONTORNO[nombre]) + "Z"
        t3["etq"] = [e for e in t3["etq"] if e[3] != nombre] + [[cx, cz, 0, nombre]]
        m2["esp"] = [e for e in m2["esp"] if e[0] != nombre] + [[nombre, *a2(mlat, mlon), d]]
        dentro = t3["ext"][0] <= cx <= t3["ext"][2] and t3["ext"][1] <= cz <= t3["ext"][3]
        print(f"{nombre}: {len(gps)} puntos GPS, etiqueta en ({mlat:.6f}, {mlon:.6f}) = 3D ({cx}, {cz}),"
              f" {'dentro' if dentro else 'FUERA'} del territorio; 2D {a2(mlat, mlon)} en lienzo {m2['w']}x{m2['h']}")
    SALIDA.mkdir(parents=True, exist_ok=True)
    (SALIDA / "territorio-campus.json").write_text(json.dumps(t3, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (SALIDA / "mapa-campus.json").write_text(json.dumps(m2, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Borrador en {SALIDA}")


if __name__ == "__main__":
    main()
