"""Corrige nombres científicos mal escritos en especies.json (los que LinNeo no pudo casar, 2-dic).

    python web/scripts/corregir_nombres_especies.py          # plan en seco
    python web/scripts/corregir_nombres_especies.py --real   # escribe especies.json (respaldo antes)

- RENOMBRAR: solo cambia `sci` (y `com` si era el mismo nombre con errata). El `id` NO cambia: de él
  dependen las ligas /especie?id=, las fotos de Documentos y Medios y las redirecciones de las fichas viejas.
- FUSIONAR: la errata ya existe bien escrita como otra especie. La errata trae los textos de la ficha vieja
  y la correcta trae foto e id de iNaturalist: los textos pasan a la correcta y la errata se quita. Las fichas
  viejas que redirigían a la errata se apuntan a la correcta con `mudar_contenido.py` ANTES de subir.

generar_datos_especies.py importa `aplicar()` para que regenerar no regrese las erratas.
"""
import json
import shutil
import sys
from datetime import date
from pathlib import Path

RENOMBRAR = {
    "macleania-rupestris-kunth": "Macleania rupestris",
    "agave-gypsophyla": "Agave gypsophila",
    "jazminum-l": "Jasminum",
    "lysiloma-microphylla": "Lysiloma microphyllum",
    "brassavola-cuculata": "Brassavola cucullata",
    "quercus-castania": "Quercus castanea",
    "schinus-terebinthifolius": "Schinus terebinthifolia",
    "oncidium-sphacellatum": "Oncidium sphacelatum",
    "prostechea-cochleata": "Prosthechea cochleata",
    "ferocactus-wislizenii": "Ferocactus wislizeni",
    "opuntia-polycantha": "Opuntia polyacantha",
}
FUSIONAR = {  # errata -> especie correcta que ya existe
    "malaxis-uniflora": "malaxis-unifolia",
    "prosthechea-fragans": "prosthechea-fragrans",
    "epidendrum-radicas": "epidendrum-radicans",
}


def aplicar(especies, log=print):
    por_id = {e["id"]: e for e in especies}
    for i, sci in RENOMBRAR.items():
        e = por_id.get(i)
        if not e or e["sci"] == sci:
            continue
        log(f"  renombrar {i}: {e['sci']} -> {sci}")
        if e.get("com") == e["sci"]:
            e["com"] = sci
        e["sci"] = sci
    for mala, buena in FUSIONAR.items():
        m, b = por_id.get(mala), por_id.get(buena)
        if not m or not b:
            continue
        log(f"  fusionar {mala} -> {buena} ({len(m.get('ras') or {})} textos)")
        b["ras"] = {**(m.get("ras") or {}), **(b.get("ras") or {})}
        b["jar"] = {**(m.get("jar") or {}), **(b.get("jar") or {})}
        b["ori"] = b.get("ori") or m.get("ori", "")
        b["n"] = max(b.get("n") or 0, m.get("n") or 0)
        if b.get("com") in ("", b["sci"]) and m.get("com") not in ("", m["sci"]):
            b["com"] = m["com"]
        for parte, f in (m.get("fotos") or {}).items():
            b.setdefault("fotos", {}).setdefault(parte, f)
        b["st"] = b.get("st") or m.get("st")
        if not b["st"]:
            b.pop("st")
        especies.remove(m)
    return especies


if __name__ == "__main__":
    ruta = Path(__file__).resolve().parents[2] / "catalogo" / "salida" / "liferay_subir" / "especies" / "especies.json"
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    antes = len(datos["especies"])
    aplicar(datos["especies"])
    print(f"{antes} -> {len(datos['especies'])} especies")
    if "--real" in sys.argv:
        shutil.copy2(ruta, ruta.with_name(f"especies_antes_nombres_{date.today():%Y%m%d}.json"))
        datos["generado"] = date.today().isoformat()
        ruta.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print("Escrito (respaldo especies_antes_nombres_*.json).")
    else:
        print("Plan en seco. Con --real se escribe.")
