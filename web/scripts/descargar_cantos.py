"""
Cantos de aves desde xeno-canto (API v3): crédito y licencia de todos, y descarga de los que faltan.

  cantos.json   por especie: archivo, número XC, quién grabó, licencia y país. Lo lee generar_datos_especies.py.
  audios/       canto-<especie>.mp3 de las aves que no tenían canto en la página vieja. Van a Home/especies/audios.

Uso (desde la raíz del repo; necesita xeno_canto_api_key en catalogo/config_local.json, se pide gratis en xeno-canto.org):
  python web/scripts/descargar_cantos.py

Elige por especie una grabación de calidad A o B, de preferencia de México y de 10 a 90 segundos. Los números XC ya
publicados solo se consultan para su crédito. Resumible: lo ya descargado o consultado no se repite.
Salida (gitignorada): catalogo/salida/liferay_subir/especies/
"""
import json
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SALIDA = REPO / "catalogo" / "salida" / "liferay_subir" / "especies"
API = "https://xeno-canto.org/api/3/recordings"
SINONIMOS = {  # nombre de nuestra lista -> el que usa xeno-canto
    "Amazilia beryllina": "Saucerottia beryllina", "Amazilia violiceps": "Leucolia violiceps", "Caracara cheriway": "Caracara plancus",
}


def consulta(q, key):
    u = f"{API}?query={urllib.parse.quote(q)}&key={key}&per_page=100"
    r = urllib.request.Request(u, headers={"User-Agent": "CampusLabITESO/1.0"})
    time.sleep(1)  # xeno-canto pide no saturar la API
    return json.loads(urllib.request.urlopen(r, timeout=60).read()).get("recordings", [])


def a_mp3(origen, destino):
    """xeno-canto suele entregar WAV: se pasa a MP3 mono de 128 kbps (un cambio de formato, que las licencias CC 4.0 permiten)."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(origen), "-ac", "1", "-b:a", "128k", str(destino)], check=True)
    origen.unlink()


def segundos(t):
    p = [int(x) for x in str(t or "0").split(":") if x.isdigit()]
    return sum(v * 60 ** i for i, v in enumerate(reversed(p)))


def mejor(recs):
    def puntos(r):
        s = segundos(r.get("length"))
        return ({"A": 0, "B": 1}.get(r.get("q"), 5), 0 if r.get("cnt") == "Mexico" else 1, 0 if 10 <= s <= 90 else 1, -int(r.get("id", 0)))
    buenas = [r for r in recs if r.get("q") in ("A", "B") and r.get("file")]
    return min(buenas, key=puntos) if buenas else None


def main():
    key = json.loads((REPO / "catalogo" / "config_local.json").read_text(encoding="utf-8")).get("xeno_canto_api_key")
    if not key:
        sys.exit("Falta xeno_canto_api_key en catalogo/config_local.json")
    datos = json.loads((SALIDA / "especies.json").read_text(encoding="utf-8"))["especies"]
    ruta = SALIDA / "cantos.json"
    cantos = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
    (SALIDA / "audios").mkdir(parents=True, exist_ok=True)
    for e in [x for x in datos if x["grupo"] == "Aves"]:
        actual = cantos.get(e["id"], {})
        if actual.get("rec"):
            continue
        c = e.get("canto") or {}
        try:
            if c.get("xc"):  # ya publicado: solo su crédito
                r = (consulta(f"nr:{c['xc']}", key) or [None])[0]
                if r:
                    cantos[e["id"]] = {"xc": c["xc"], "rec": r.get("rec", ""), "lic": r.get("lic", ""), "cnt": r.get("cnt", "")}
            elif not c:  # sin canto: se busca y se descarga uno
                g, s = SINONIMOS.get(e["sci"], e["sci"]).split()[:2]
                r = mejor(consulta(f'gen:{g} sp:{s}', key))
                if not r:
                    print("sin grabación buena:", e["sci"])
                    continue
                nombre = f"canto-{e['id']}"
                destino = SALIDA / "audios" / f"{nombre}.mp3"
                if not destino.exists():
                    req = urllib.request.Request(r["file"], headers={"User-Agent": "CampusLabITESO/1.0"})
                    crudo = destino.with_suffix(".original")
                    crudo.write_bytes(urllib.request.urlopen(req, timeout=120).read())
                    a_mp3(crudo, destino)
                cantos[e["id"]] = {"f": "/documents/d/campuslab/" + nombre, "xc": r["id"], "rec": r.get("rec", ""), "lic": r.get("lic", ""), "cnt": r.get("cnt", ""), "kb": destino.stat().st_size // 1024}
                print("descargado:", e["com"], "XC" + r["id"], r.get("rec"), r.get("cnt"), r.get("length"))
        except Exception as err:
            print("falló", e["sci"], str(err)[:80])
        ruta.write_text(json.dumps(cantos, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Con crédito: {sum(1 for v in cantos.values() if v.get('rec'))}; descargados: {sum(1 for v in cantos.values() if v.get('f'))}")


if __name__ == "__main__":
    main()
