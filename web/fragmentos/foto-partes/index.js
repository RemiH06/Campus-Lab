/* Foto por partes. Avisa y escucha el evento cl-parte para ir junto con Anillos del tronco */
(function () {
  var sec = fragmentElement.querySelector(".cl-fp");
  if (!sec) return;
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var enEditor = !!fragmentElement.closest(".page-editor");
  var urlDatos = (sec.dataset.datos || "").trim() || "/documents/d/campuslab/especies";
  var PARTES = ["general", "fruto", "flor", "hoja", "tronco", "arbol_completo"]; /* de la médula hacia la corteza */
  var NOM = { general: "Foto", arbol_completo: "Árbol completo", tronco: "Tronco", hoja: "Hoja", flor: "Flor", fruto: "Fruto" };
  /* un nombre de archivo o, en aves y orquídeas ya publicadas, su ruta larga */
  var foto = function (nombre, tam) { return (nombre.charAt(0) === "/" ? encodeURI(nombre) : "/documents/d/campuslab/" + encodeURIComponent(nombre)) + (tam === "chica" ? "?imageThumbnail=1" : tam === "grande" ? "?imagePreview=1" : ""); };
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

  var marco = sec.querySelector(".cl-fp-m"), pie = sec.querySelector("figcaption"), tabs = sec.querySelector(".cl-tabs");
  conDatos(function (D) {
    var e = especie(D);
    if (!e) { marco.innerHTML = '<div class="cl-fp-v"><b>No encontramos esa especie</b></div>'; return; }
    var parte = e.partes[e.partes.length - 1] || null;
    if (!parte) { marco.innerHTML = '<div class="cl-fp-v"><b>Todavía no hay fotos de esta especie</b><span>Si tienes una, ayúdanos a completar el Itesodex.</span></div>'; return; }
    var pinta = function () {
      var f = e.fotos[parte];
      var largo = f.f.charAt(0) === "/" ? "" : ' srcset="' + esc(foto(f.f, "grande") + " 1000w, " + foto(f.f) + " 1600w") + '" sizes="(min-width: 1100px) 900px, 100vw"';
      marco.innerHTML = '<img src="' + esc(foto(f.f, "grande")) + '"' + largo + ' alt="' + esc(NOM[parte] + " de " + e.com) + '">';
      pie.innerHTML = "<span>" + (parte === "general" ? "" : NOM[parte]) + "</span><span>Foto: " + esc(f.a || "Campus Lab ITESO") + "</span>";
      tabs.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.parte === parte)); });
    };
    tabs.hidden = e.partes.length < 2;
    tabs.innerHTML = PARTES.slice().reverse().filter(function (p) { return e.fotos[p]; }).map(function (p) { return '<button class="cl-btn" type="button" data-parte="' + p + '">' + NOM[p] + "</button>"; }).join("");
    tabs.onclick = function (ev) { var b = ev.target.closest("[data-parte]"); if (!b) return; parte = b.dataset.parte; pinta(); document.dispatchEvent(new CustomEvent("cl-parte", { detail: parte })); };
    document.addEventListener("cl-parte", function (ev) { if (ev.detail !== parte && e.fotos[ev.detail]) { parte = ev.detail; pinta(); } });
    pinta();
  });
})();
