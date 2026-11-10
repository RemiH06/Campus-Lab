/* Floración por mes: la pide a iNaturalist (observaciones anotadas con flor, por mes), porque ninguna base nuestra la
   registra. Si no hay datos lo dice, en vez de dibujar un año vacío que parezca que nunca florece */
(function () {
  var sec = fragmentElement.querySelector(".cl-fl");
  if (!sec) return;
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var enEditor = !!fragmentElement.closest(".page-editor");
  var urlDatos = (sec.dataset.datos || "").trim() || "/documents/d/campuslab/especies";
  var PARTES = ["fruto", "flor", "hoja", "tronco", "arbol_completo"]; /* de la médula hacia la corteza */
  var NOM = { arbol_completo: "Árbol completo", tronco: "Tronco", hoja: "Hoja", flor: "Flor", fruto: "Fruto" };
  var foto = function (nombre, tam) { return "/documents/d/campuslab/" + encodeURIComponent(nombre) + (tam === "chica" ? "?imageThumbnail=1" : tam === "grande" ? "?imagePreview=1" : ""); };
  var inat = function (e) { return "https://www.inaturalist.org/taxa/" + (e.inat || "search?q=" + encodeURIComponent(e.sci)); };
  /* la especie de esta página: ?id= hoy, /w/<especie> cuando exista la plantilla; en el editor, la de muestra */
  var especie = function (D) {
    var id = window.clEspecieId() || (enEditor ? sec.dataset.muestra : ""), e = null;
    D.especies.forEach(function (x) { if (x.id === id) e = x; });
    if (e) e.partes = PARTES.filter(function (p) { return e.fotos[p]; });
    return e;
  };
  var conDatos = function (fn) {
    var va = function () { window.clJSON(urlDatos).then(fn, function (err) { sec.querySelector(".cl-aviso-editor").hidden = false; sec.querySelector(".cl-aviso-editor").textContent = "Aviso para quien edita: " + err.message + ". Revisa la URL de los datos en la Configuración."; }); };
    if (window.clJSON) va(); else document.addEventListener("cl-base", va, { once: true });
  };

  var MES = ["E", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"], LARGO = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
  var lista = sec.querySelector(".cl-fl-m"), nota = sec.querySelector(".cl-fl-n"), lugar = (sec.dataset.lugar || "").trim() || "6793";
  var sinDatos = function () { lista.removeAttribute("aria-busy"); lista.hidden = true; nota.textContent = "Todavía no hay suficientes observaciones con flor de esta especie."; };
  conDatos(function (D) {
    var e = especie(D);
    if (e && (e.grupo === "Aves" || e.grupo === "Insectos")) { sec.style.display = "none"; return; }
    if (!e) { sinDatos(); return; }
    var q = e.inat ? "taxon_id=" + e.inat : "taxon_name=" + encodeURIComponent(e.sci);
    fetch("https://api.inaturalist.org/v1/observations/histogram?" + q + "&place_id=" + encodeURIComponent(lugar) + "&date_field=observed&interval=month_of_year&term_id=12&term_value_id=13&verifiable=true").then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }).then(function (j) {
      var m = j.results.month_of_year, v = MES.map(function (x, i) { return +m[i + 1] || 0; }), tope = Math.max.apply(null, v), total = v.reduce(function (a, b) { return a + b; }, 0);
      if (total < 3) { sinDatos(); return; }
      lista.removeAttribute("aria-busy");
      lista.innerHTML = MES.map(function (x, i) { return '<li aria-label="' + LARGO[i] + ": " + v[i] + ' observaciones"><span class="cl-fl-b"><i style="--h:' + (100 * v[i] / tope).toFixed(0) + '%"></i></span><span aria-hidden="true">' + x + "</span></li>"; }).join("");
      nota.textContent = "Según " + total + " observaciones con flor en iNaturalist, en México.";
    }).catch(sinDatos);
  });
})();
