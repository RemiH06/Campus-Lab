"""
Lista para salir a fotografiar: las especies publicadas en especies.json que no tienen ninguna foto, por colección y
por jardín (cuando el inventario dice dónde están).

Las suculentas y orquídeas cuyo género tiene fotos en revisión con especialistas van en su propia hoja: puede que la
foto ya exista y solo falte el nombre.

Uso (desde la raíz del repo): python catalogo/scripts/especies_sin_foto.py
Salida: catalogo/salida/fotos_por_tomar/Especies_sin_foto.xlsx
"""
import collections
import json
import sqlite3
import sys
from pathlib import Path

import openpyxl
from openpyxl.styles import Font

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "catalogo"))
from comun.rutas import RUTA_BD  # noqa: E402

ESPECIES = REPO / "catalogo" / "salida" / "liferay_subir" / "especies" / "especies.json"
EXPERTOS = REPO / "catalogo" / "salida" / "revision_expertos"
SALIDA = REPO / "catalogo" / "salida" / "fotos_por_tomar"


def generos_en_revision():
    """colección -> géneros con fotos en los Excel de especialistas (columnas genero y mejor_candidato)."""
    out = {}
    for grupo, archivo in (("Orquídeas", "Revision_Orquideas.xlsx"), ("Suculentas", "Revision_Suculentas.xlsx")):
        g = set()
        for ws in openpyxl.load_workbook(EXPERTOS / archivo, read_only=True):
            for fila in ws.iter_rows(values_only=True):
                if len(fila) > 4 and isinstance(fila[1], int):
                    g |= {str(x).split()[0] for x in (fila[3], fila[4]) if x}
        out[grupo] = g
    return out


def main():
    pub = json.loads(ESPECIES.read_text(encoding="utf-8"))["especies"]
    con = sqlite3.connect(RUTA_BD)
    cc = collections.Counter(t for t, in con.execute(
        "SELECT o.taxon_id FROM inat_observaciones o JOIN inat_fotos f ON f.obs_id = o.obs_id WHERE f.licencia LIKE 'cc%'"))
    revision = generos_en_revision()
    sin = [e for e in pub if not e["fotos"]]
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    cab = ["Especie", "Nombre común", "Ejemplares en el inventario", "Dónde (jardín: ejemplares)", "Fotos CC en iNaturalist ITESO"]

    def hoja(nombre, filas, cabecera=cab):
        ws = wb.create_sheet(nombre[:31])
        ws.append(cabecera)
        for c in ws[1]:
            c.font = Font(bold=True)
        for f in filas:
            ws.append(f)
        for col, ancho in zip("ABCDE", (32, 32, 12, 70, 14)):
            ws.column_dimensions[col].width = ancho
        ws.freeze_panes = "A2"

    fila = lambda e: [e["sci"], e["com"] if e["com"] != e["sci"] else "", e["n"] or "",  # noqa: E731
                      ", ".join(f"{j}: {n}" for j, n in sorted(e["jar"].items(), key=lambda t: -t[1])), cc.get(e["inat"], 0) or ""]
    espera, resumen = [], []
    for grupo in sorted({e["grupo"] for e in sin}):
        es = sorted((e for e in sin if e["grupo"] == grupo), key=lambda e: (-e["n"], e["sci"]))
        aparte = [e for e in es if e["sci"].split()[0] in revision.get(grupo, ())]
        espera += [[grupo] + fila(e) for e in aparte]
        es = [e for e in es if e not in aparte]
        hoja(grupo, [fila(e) for e in es])
        resumen.append([grupo, len(es), len(aparte), sum(1 for e in es if e["jar"])])
    hoja("En espera de especialistas", espera, ["Colección"] + cab)
    por_jardin = collections.defaultdict(list)
    for e in sin:
        if e not in [x for x in sin if x["sci"].split()[0] in revision.get(x["grupo"], ())]:
            for j, n in e["jar"].items():
                por_jardin[j].append((e["grupo"], e["sci"], e["com"] if e["com"] != e["sci"] else "", n))
    filas = [[j, g, s, c, n] for j in sorted(por_jardin, key=lambda j: -len(por_jardin[j])) for g, s, c, n in sorted(por_jardin[j])]
    hoja("Por jardín", filas, ["Jardín", "Colección", "Especie", "Nombre común", "Ejemplares ahí"])
    ws = wb.create_sheet("Resumen", 0)
    ws.append(["Colección", "Sin foto (a fotografiar)", "En espera de especialistas", "Con ubicación en el inventario"])
    for r in resumen:
        ws.append(r)
    ws.append([])
    ws.append(["Fotos CC en iNaturalist ITESO: observaciones con licencia Creative Commons de esa especie en el proyecto; podrían cubrir la "
               "especie con crédito a su autor si Campus Lab lo decide."])
    SALIDA.mkdir(parents=True, exist_ok=True)
    wb.save(SALIDA / "Especies_sin_foto.xlsx")
    for r in resumen:
        print(r)
    print(f"Por jardín: {len(por_jardin)} jardines. Guardado en {SALIDA / 'Especies_sin_foto.xlsx'}")


if __name__ == "__main__":
    main()
