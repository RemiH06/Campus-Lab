# -*- coding: utf-8 -*-
"""Índice de fotos consultable por id (pedido de Remi, 1-dic). Se genera completo desde la BD: nunca se edita a mano.

Hojas:
  Cómo usar   qué es cada columna y cómo buscar.
  Fotos       una fila por foto: id (el mismo número con que empieza el archivo en el volumen y en SharePoint),
              sección, especie, nombre común, reino a género, autor, estado, parte del árbol, ★, concurso, título,
              origen, liga al archivo del volumen y ruta de antes.
  Especies    una fila por especie con su taxonomía y cuántas fotos tiene (confirmadas y en total).
Con filtros en todas las columnas y la primera fila fija.

python indice_fototeca.py           escribe salida/fototeca/Indice de fotos.xlsx
python indice_fototeca.py --volumen además lo copia a Y:\\Galería\\Fototeca\\ (red del ITESO)
"""
import shutil
import sqlite3
import sys
from datetime import date
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comun.rutas import RUTA_BD, SALIDA  # noqa: E402

SALIDA_X = SALIDA / "fototeca" / "Indice de fotos.xlsx"
VOLUMEN = Path(r"Y:\Galería\Fototeca")
PARTES = {"arbol_completo": "Árbol completo", "tronco": "Tronco", "hoja": "Hoja", "flor": "Flor", "fruto": "Fruto",
          "detalle": "Detalle", "otro": "Otro"}
AYUDA = [
    ("Para qué sirve", "Encontrar cualquier foto de Campus Lab por su número (id), su especie, su autor o su grupo taxonómico."),
    ("Buscar por id", "Ctrl+B y escribe el número. El archivo en el volumen y su copia en SharePoint empiezan con ese mismo número."),
    ("Filtrar", "Usa las flechas de la primera fila. Por ejemplo, Clase = Aves y Estado = confirmada."),
    ("Abrir la foto", "La columna 'archivo' es una liga al original en el volumen (solo funciona dentro de la red del ITESO)."),
    ("Estado", "confirmada = la especie ya se revisó; pendiente = falta revisarla; rechazada = la sugerencia no era correcta."),
    ("Sección", "La carpeta de la Fototeca: la colección del sitio si la especie está publicada, si no su grupo taxonómico."),
    ("Concurso", "Fotos del concurso Naturalista: la versión 'Original' y la 'Con credito' son la misma foto (regla de Maya: se conservan las dos)."),
    ("No editar", "Este archivo se vuelve a generar desde la base de datos con catalogo/scripts/indice_fototeca.py. Lo que se escriba aquí se pierde."),
]
ESTADO = {"usable": "confirmada", "pendiente": "pendiente", "pendiente_revision": "rechazada"}


def datos():
    con = sqlite3.connect(f"file:{RUTA_BD}?mode=ro", uri=True)
    f = pd.read_sql("""
        SELECT f.id, f.ruta_actual, f.ruta_original, f.estado, f.origen, f.fecha_alta, f.tamano_bytes,
               e.nombre_cientifico especie, COALESCE(t.nombre_comun_es, e.nombre_comun) nombre_comun,
               t.seccion, t.reino, t.filo, t.clase, t.orden, t.familia, t.genero,
               COALESCE(k.autor, a.nombre) autor, p.parte, CASE WHEN d.foto_id IS NULL THEN '' ELSE '★' END destacada,
               k.edicion concurso, k.version version_concurso, k.titulo, n.categoria no_es_foto
        FROM fotos f LEFT JOIN especies e ON e.id = f.especie_id
        LEFT JOIN especies_taxonomia t ON t.especie_id = f.especie_id
        LEFT JOIN autores a ON a.id = f.autor_id
        LEFT JOIN fotos_concurso k ON k.foto_id = f.id
        LEFT JOIN partes_arbol_etiquetas p ON p.foto_id = f.id
        LEFT JOIN fotos_destacadas d ON d.foto_id = f.id
        LEFT JOIN archivos_no_procesables n ON n.foto_id = f.id
        ORDER BY f.id""", con)
    f["estado"] = f.estado.map(ESTADO).fillna(f.estado)
    f["parte"] = f.parte.map(PARTES).fillna(f.parte)
    f["carpeta"] = f.ruta_actual.str.extract(r"Fototeca\\(.*)\\[^\\]+$", expand=False)
    f["seccion"] = f.carpeta.str.split("\\").str[0].fillna(f.seccion)
    f["peso_MB"] = (f.tamano_bytes / 1e6).round(1)
    cols = ["id", "seccion", "especie", "nombre_comun", "reino", "filo", "clase", "orden", "familia", "genero", "autor", "estado",
            "parte", "destacada", "concurso", "version_concurso", "titulo", "origen", "fecha_alta", "peso_MB", "no_es_foto",
            "carpeta", "ruta_actual", "ruta_original"]
    esp = pd.read_sql("""SELECT t.nombre_aceptado especie, e.nombre_cientifico nombre_en_bd, t.nombre_comun_es nombre_comun, t.seccion,
                                t.reino, t.filo, t.clase, t.orden, t.familia, t.genero, t.rango, t.taxon_id taxon_inaturalist,
                                SUM(f.estado = 'usable') fotos_confirmadas, COUNT(f.id) fotos
                         FROM especies e LEFT JOIN especies_taxonomia t ON t.especie_id = e.id
                         LEFT JOIN fotos f ON f.especie_id = e.id
                         GROUP BY e.id ORDER BY t.seccion, t.familia, e.nombre_cientifico""", con)
    return f[cols], esp


def escribir(f, esp):
    SALIDA_X.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(SALIDA_X) as xl:
        pd.DataFrame(AYUDA, columns=["Tema", "Qué hacer"]).to_excel(xl, sheet_name="Cómo usar", index=False)
        f.to_excel(xl, sheet_name="Fotos", index=False)
        esp.to_excel(xl, sheet_name="Especies", index=False)
    wb = load_workbook(SALIDA_X)
    cab = PatternFill("solid", fgColor="E5F4E4")
    for ws in wb:
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for c in ws[1]:
            c.font, c.fill = Font(bold=True), cab
        for i, col in enumerate(ws.iter_cols(min_row=1, max_row=min(ws.max_row, 300)), 1):
            ws.column_dimensions[get_column_letter(i)].width = min(60, max(8, max(len(str(c.value or "")) for c in col) + 2))
    ws = wb["Fotos"]
    ruta_col = [c.value for c in ws[1]].index("ruta_actual") + 1
    for fila in range(2, ws.max_row + 1):  # liga al original
        c = ws.cell(fila, ruta_col)
        if c.value and str(c.value).startswith("Y:"):
            c.hyperlink, c.style = str(c.value), "Hyperlink"
    wb["Cómo usar"].column_dimensions["B"].width = 110
    wb["Cómo usar"].append([])
    wb["Cómo usar"].append(["Generado", date.today().isoformat()])
    wb.save(SALIDA_X)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    f, esp = datos()
    escribir(f, esp)
    print(f"{len(f):,} fotos, {len(esp):,} especies -> {SALIDA_X}")
    print(f.seccion.value_counts(dropna=False).to_string())
    if "--volumen" in sys.argv:
        VOLUMEN.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SALIDA_X, VOLUMEN / SALIDA_X.name)
        print(f"Copiado a {VOLUMEN / SALIDA_X.name}")


if __name__ == "__main__":
    main()
