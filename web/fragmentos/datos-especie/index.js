/* Datos de la especie: pone además el título de la pestaña del navegador */
(function () {
  var sec = fragmentElement.querySelector(".cl-de2");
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

  var RASGO = { altura: "Altura", tronco: "Tronco", copa: "Copa", ramas: "Ramas", hojas: "Hojas", flores: "Flores", frutos: "Frutos" };
  var c = sec.querySelector(".cl-de2-c"), col = (sec.dataset.coleccion || "").trim() || "/arboles";
  conDatos(function (D) {
    var e = especie(D);
    if (!e) { c.innerHTML = '<h1>No encontramos esa especie</h1><p>Revisa el enlace o búscala en la colección.</p><a class="cl-btn cl-solid" href="' + esc(col) + '">Ir a la colección</a>'; return; }
    if (!enEditor) document.title = e.com + " (" + e.sci + ") · Campus Lab";
    c.innerHTML = '<p class="cl-ante">' + esc(e.fam || "Familia por confirmar") + "</p><h1>" + esc(e.com) + '</h1><i class="cl-de2-s">' + esc(e.sci) + '</i><a class="cl-de2-i" href="' + esc(inat(e)) + '" target="_blank" rel="noopener">Ver en iNaturalist<span class="cl-sr"> (se abre en otra pestaña)</span></a>' +
      '<dl class="cl-de2-d">' + (e.ori || !e.grupo || e.grupo === "Árboles" ? "<dt>Origen</dt><dd>" + esc(e.ori || "Sin dato todavía") + "</dd>" : "") + Object.keys(e.ras).map(function (k) { return "<dt>" + (RASGO[k] || esc(k)) + "</dt><dd>" + esc(e.ras[k]) + "</dd>"; }).join("") + "</dl>" +
      (e.canto ? '<figure class="cl-de2-canto"><figcaption>Canto</figcaption><audio controls loop preload="none" src="' + esc(encodeURI(e.canto.f)) + '"></audio><p class="cl-muted">' +
        (e.canto.xc ? 'Grabación <a href="https://xeno-canto.org/' + esc(e.canto.xc) + '" target="_blank" rel="noopener">XC' + esc(e.canto.xc) + "</a>" + (e.canto.rec ? " de " + esc(e.canto.rec) : "") + " en xeno-canto" +
          (e.canto.lic ? ', licencia <a href="' + esc(e.canto.lic) + '" target="_blank" rel="noopener">' + esc((e.canto.lic.match(/licenses\/([^/]+)/) || ["", "CC"])[1].toUpperCase().replace(/^/, "CC ")) + "</a>" : "") : "Grabación tomada de xeno-canto") + "</p></figure>" : "");
  });
})();
