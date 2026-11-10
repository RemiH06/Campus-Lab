# -*- coding: utf-8 -*-
"""Paquete local para revisar a mano las VARIANTE y REVISAR de Plan_F3_Imagenes.xlsx, sin red del ITESO.

Lee una vez cada imagen de "99. Por depurar" y su foto parecida del volumen, y deja miniaturas en salida/f3/revision/
con un index.html que se abre con doble clic. Las decisiones se guardan en el navegador y salen con el botón "Descargar
decisiones" como decisiones_f3.json. No copia, mueve ni borra nada. Resumible.

Uso: python paquete_revision_f3.py   (necesita la red del ITESO la primera vez, para las fotos fuera del espejo local)
"""
import json
import os
import shutil
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path

import pandas as pd
from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # catalogo/, para importar comun/
from comun.bd import resolver_ruta_legible  # noqa: E402
from comun.rutas import SALIDA, cargar_config  # noqa: E402
from aplicar_reestructura_sharepoint import larga, onedrive_corriendo  # noqa: E402
from copias_consulta import RAW, jpeg_de_raw  # noqa: E402
from fotos_luis_ponciano import LIBRE_MINIMO, liberar_espacio  # noqa: E402

Image.MAX_IMAGE_PIXELS = None  # fotos propias, algunas muy grandes
PLAN_F3 = SALIDA / "Plan_F3_Imagenes.xlsx"
CARPETA = SALIDA / "f3" / "revision"
MINIATURAS = CARPETA / "miniaturas"
LADO = 420


def miniatura(origen, destino):
    if destino.exists():
        return ""
    try:
        datos = Path(larga(origen)).read_bytes()
        if Path(origen).suffix.lower() in RAW:
            datos = jpeg_de_raw(datos)
        with Image.open(BytesIO(datos)) as img:
            img.draft("RGB", (LADO * 2, LADO * 2))
            m = ImageOps.exif_transpose(img).convert("RGB")
        m.thumbnail((LADO, LADO), Image.LANCZOS)
        m.save(destino, "JPEG", quality=78)
        return ""
    except Exception as e:  # dañada o formato que PIL no abre: la tarjeta lo dice y se decide por el nombre
        return str(e)[:80]


def preparar(f, carpeta_99):
    if shutil.disk_usage("C:/").free < LIBRE_MINIMO:
        raise SystemExit("Queda poco disco: OneDrive no alcanzó a liberar. Volver a correr más tarde.")
    ruta_99 = carpeta_99[unicodedata.normalize("NFC", f.nombre_nuevo).lower()]
    error = miniatura(ruta_99, MINIATURAS / f"{f.Index}_a.jpg")
    liberar_espacio(Path(ruta_99))
    fila = {"id": int(f.Index), "accion": f.accion_f3, "nombre": f.nombre_nuevo, "ruta": f.ruta_original,
            "origen": f.origen, "tam": int(f.tamano), "lado": None if pd.isna(f.lado_mayor) else int(f.lado_mayor),
            "error": error}
    if isinstance(f.foto_volumen, str):
        legible = resolver_ruta_legible(f.foto_volumen)
        fila["error_vol"] = miniatura(legible, MINIATURAS / f"{f.Index}_b.jpg") if legible else "sin acceso al volumen"
        fila.update(dist=int(f.distancia_dhash), foto_volumen=f.foto_volumen)
        try:
            fila["tam_vol"] = os.path.getsize(f.foto_volumen)
        except OSError:
            fila["tam_vol"] = None
    return fila


PAGINA = """<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Revisión F3</title>
<style>
:root{--f:#f7f4ec;--t:#23291f;--s:#6b7264;--l:#d9d5c7;--c:#fffdf7;--v:#2f6b3f;--r:#a4432c;--a:#a97a12}
@media(prefers-color-scheme:dark){:root{--f:#191c17;--t:#eae7dc;--s:#a4a99b;--l:#3a3f35;--c:#22261f;--v:#7cc48d;--r:#e79680;--a:#e2bb60}}
*{box-sizing:border-box}body{margin:0;background:var(--f);color:var(--t);font:15px/1.45 system-ui,sans-serif}
header{position:sticky;top:0;z-index:2;background:var(--f);border-bottom:1px solid var(--l);padding:10px 16px;display:flex;flex-wrap:wrap;gap:8px;align-items:center}
h1{font-size:17px;margin:0 12px 0 0}#avance{color:var(--s);margin-right:auto}
button,select{font:inherit;color:var(--t);background:var(--c);border:1px solid var(--l);border-radius:6px;padding:6px 10px;cursor:pointer}
main{display:grid;gap:12px;padding:16px;grid-template-columns:repeat(auto-fill,minmax(min(100%,470px),1fr))}
article{background:var(--c);border:1px solid var(--l);border-radius:8px;padding:10px}article.hecha{opacity:.6}
.fotos{display:grid;grid-template-columns:1fr 1fr;gap:8px}.fotos.una{grid-template-columns:1fr}
figure{margin:0}img{width:100%;height:210px;object-fit:contain;background:var(--l);border-radius:4px;display:block}
figcaption,.d{font-size:12.5px;color:var(--s);overflow-wrap:anywhere}.d{margin:6px 0}
.ops{display:flex;flex-wrap:wrap;gap:6px}.ops button[aria-pressed=true]{background:var(--t);color:var(--f);border-color:var(--t)}
.mayor{color:var(--a);font-weight:600}
</style>
<header><h1>Revisión de imágenes F3</h1><span id="avance"></span>
<select id="filtro" aria-label="Filtrar"><option value="VARIANTE0">Variantes casi iguales</option><option value="VARIANTE1">Variantes con diferencias</option><option value="REVISAR">Imágenes por revisar</option></select>
<button id="lote">Aplicar sugerencia a las de esta vista</button><button id="bajar">Descargar decisiones</button></header>
<main id="lista"></main>
<script>
const D=__DATOS__,K="decisiones_f3";let dec={};try{dec=JSON.parse(localStorage.getItem(K))||{}}catch(e){}
const OPS={VARIANTE:[["descartar","Descartar (basta la del volumen)"],["reemplazar","Esta es mejor que la del volumen"],["conservar","Es otra pieza, conservar"]],
REVISAR:[["conservar","Conservar como pieza o gráfico"],["volumen","Es foto, va al volumen"],["descartar","Descartar"]]};
const mb=n=>n==null?"?":(n/1048576).toFixed(n<1048576?2:1)+" MB",$=i=>document.querySelector(i);
const sug=d=>d.accion=="VARIANTE"?(d.tam_vol!=null&&d.tam>d.tam_vol*1.1?"reemplazar":"descartar"):null;
const vista=()=>{const f=$("#filtro").value;return D.filter(d=>f=="REVISAR"?d.accion=="REVISAR":d.accion=="VARIANTE"&&(f=="VARIANTE0"?d.dist==0&&sug(d)=="descartar":!(d.dist==0&&sug(d)=="descartar")))};
function guardar(){try{localStorage.setItem(K,JSON.stringify(dec))}catch(e){}}
function avance(){$("#avance").textContent=Object.keys(dec).length+" de "+D.length+" decididas"}
function tarjeta(d){const a=document.createElement("article");a.className=dec[d.id]?"hecha":"";
const fig=(s,t)=>`<figure><img loading="lazy" src="miniaturas/${d.id}_${s}.jpg" alt="${t}"><figcaption>${t}</figcaption></figure>`;
const m=d.tam_vol!=null&&d.tam>d.tam_vol*1.1;
a.innerHTML=`<div class="fotos ${d.foto_volumen?"":"una"}">${fig("a","Por depurar: "+mb(d.tam)+(d.lado?", "+d.lado+" px":""))}${d.foto_volumen?fig("b","Volumen: "+mb(d.tam_vol)):""}</div>
<p class="d">${d.nombre}<br>${d.origen||""}${m?'<br><span class="mayor">Pesa más que la del volumen</span>':""}${d.error?"<br>No se pudo abrir: "+d.error:""}</p><div class="ops"></div>`;
const o=a.querySelector(".ops");OPS[d.accion].forEach(([v,t])=>{const b=document.createElement("button");b.textContent=t;b.setAttribute("aria-pressed",dec[d.id]==v);
b.onclick=()=>{dec[d.id]=v;guardar();a.className="hecha";o.querySelectorAll("button").forEach(x=>x.setAttribute("aria-pressed",x==b));avance()};o.append(b)});return a}
function pintar(){const l=$("#lista");l.replaceChildren(...vista().map(tarjeta));avance()}
$("#filtro").onchange=pintar;
$("#lote").onclick=()=>{const v=vista().filter(d=>sug(d)&&!dec[d.id]);if(confirm("Aplicar la sugerencia a "+v.length+" tarjetas sin decidir?")){v.forEach(d=>dec[d.id]=sug(d));guardar();pintar()}};
$("#bajar").onclick=()=>{const u=URL.createObjectURL(new Blob([JSON.stringify(D.filter(d=>dec[d.id]).map(d=>({nombre:d.nombre,accion:d.accion,decision:dec[d.id],foto_volumen:d.foto_volumen||null})),null,1)],{type:"application/json"}));const a=document.createElement("a");a.href=u;a.download="decisiones_f3.json";a.click()};
pintar();
</script></html>
"""


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if not onedrive_corriendo():
        raise SystemExit("OneDrive.exe no está corriendo.")
    sp = Path(cargar_config(obligatorio=True)["ruta_sharepoint_sincronizado"])
    MINIATURAS.mkdir(parents=True, exist_ok=True)
    i = pd.read_excel(PLAN_F3, sheet_name="Imagenes")
    p = i[~i.repetida & i.accion_f3.isin(["VARIANTE", "REVISAR"])]
    # Muchos nombres están en NFD en disco: se busca por NFC, igual que en plan_f3_imagenes.py
    carpeta = {unicodedata.normalize("NFC", e.name).lower(): e.path for e in os.scandir(larga(sp / "99. Por depurar"))}
    with ThreadPoolExecutor(6) as hilos:
        filas = []
        for n, fila in enumerate(hilos.map(lambda f: preparar(f, carpeta), p.itertuples()), 1):
            filas.append(fila)
            if n % 100 == 0 or n == len(p):
                print(f"  {n:,}/{len(p):,}", flush=True)
    filas.sort(key=lambda d: (d["accion"], d.get("dist") or 0, d["origen"] or ""))
    (CARPETA / "index.html").write_text(PAGINA.replace("__DATOS__", json.dumps(filas, ensure_ascii=False)), encoding="utf-8")
    sin_a = sum(1 for f in filas if f["error"])
    sin_b = sum(1 for f in filas if f.get("error_vol"))
    print(f"Paquete: {CARPETA / 'index.html'}; {len(filas):,} tarjetas, {sin_a} sin miniatura propia, {sin_b} sin la del volumen")


if __name__ == "__main__":
    main()
