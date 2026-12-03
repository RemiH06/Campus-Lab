"""Fusión conservadora de especies.json: lo publicado es la base y lo regenerado solo agrega (2-dic).

Por qué: especies.json ya no sale solo de generar_datos_especies.py. Encima hay capas que viven únicamente en el
archivo publicado: especies agregadas con agregar_especies.py (sinónimos, Biodiversidad general), fotos de iNaturalist
con su crédito (fotos_inat_cc.py), marcas de sticker, autores y nombres corregidos a mano. Regenerar desde cero las
perdía. Con esta fusión, volver a correr el generador es seguro:

  - Especie que solo está en lo publicado: se queda.
  - Especie nueva (no está publicada ni por id ni por nombre científico): se agrega.
  - Especie en los dos: se conserva lo publicado. Solo se llenan huecos (campo vacío, parte sin foto, rasgo que falta)
    y se ACTUALIZAN los conteos del inventario (`n` ejemplares y `jar` jardines), que sí cambian con cada inventario.
  - Nunca se borra una especie, una foto, un crédito ni un texto. Para quitar algo, se hace a mano y a propósito.

Uso: from fusion_especies import fusionar; especies, reporte = fusionar(publicadas, regeneradas)
"""
REFRESCAR = ("n", "jar")  # vienen del inventario: lo nuevo manda


def vacio(v):
    return v in (None, "", {}, [], 0)


def fusionar(publicadas, nuevas):
    rep = {"nuevas": [], "conservadas": 0, "solo_publicadas": 0, "huecos": 0, "conteos": 0, "mismo_nombre": []}
    out = [dict(e) for e in publicadas]
    por_id = {e["id"]: e for e in out}
    por_sci = {e["sci"].lower(): e for e in out}
    vistas = set()
    for n in nuevas:
        e = por_id.get(n["id"])
        if e is None and n["sci"].lower() in por_sci:
            e = por_sci[n["sci"].lower()]
            rep["mismo_nombre"].append(f"{n['id']} -> {e['id']}")
        if e is None:
            out.append(n)
            rep["nuevas"].append(n["id"])
            continue
        vistas.add(e["id"])
        rep["conservadas"] += 1
        for k, v in n.items():
            if k in REFRESCAR:
                if not vacio(v) and v != e.get(k):
                    e[k] = v
                    rep["conteos"] += 1
            elif k == "fotos":
                f = e.setdefault("fotos", {})
                for parte, x in (v or {}).items():
                    if parte not in f:
                        f[parte] = x
                        rep["huecos"] += 1
            elif k == "ras":
                r = e.setdefault("ras", {})
                for clave, x in (v or {}).items():
                    if clave not in r and not vacio(x):
                        r[clave] = x
                        rep["huecos"] += 1
            elif vacio(e.get(k)) and not vacio(v):
                e[k] = v
                rep["huecos"] += 1
    rep["solo_publicadas"] = len(out) - len(rep["nuevas"]) - len(vistas)
    return out, rep


def resumen(rep):
    return (f"Fusión con lo publicado: {rep['conservadas']} en los dos (se conserva lo publicado), "
            f"{rep['solo_publicadas']} solo publicadas (se quedan), {len(rep['nuevas'])} nuevas, "
            f"{rep['huecos']} huecos llenados, {rep['conteos']} conteos del inventario actualizados"
            + (f"; mismo nombre con otro id: {', '.join(rep['mismo_nombre'][:10])}" if rep["mismo_nombre"] else "")
            + (f"\n  Nuevas: {', '.join(rep['nuevas'][:40])}" if rep["nuevas"] else ""))
