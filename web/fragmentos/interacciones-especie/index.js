/* Relaciones de la especie con otras especies del campus (GloBI, cruzado con LinNeo: catalogo/scripts/interacciones_linneo.py).
   Cada grupo es una frase ("Depreda a", "La polinizan") con tarjetas que llevan a la ficha de la otra especie. */
(function () {
  var sec = fragmentElement.querySelector(".cl-ie");
  if (!sec) return;
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var enEditor = !!fragmentElement.closest(".page-editor");
  var c = sec.querySelector(".cl-ie-c"), aviso = sec.querySelector(".cl-aviso-editor");
  var urlE = (sec.dataset.datos || "").trim() || "/documents/d/campuslab/especies";
  var urlR = (sec.dataset.relaciones || "").trim() || "/documents/d/campuslab/interacciones";
  var ficha = (sec.dataset.ficha || "").trim() || "/especie";
  var VISIBLES = 6;
  var foto = function (n) { return (n.charAt(0) === "/" ? encodeURI(n) : "/documents/d/campuslab/" + encodeURIComponent(n)) + "?imageThumbnail=1"; };
  var reino = function (e) { return (e.lin || [])[0] || ""; };
  var esAve = function (e) { return (e.lin || [])[2] === "Aves"; };

  /* Frase de cada relación, vista desde esta especie: [si ella es el sujeto, si es el objeto].
     Parten de las etiquetas de LinNeo (frontend/src/components/Interactions.jsx) y cambian según
     quién es quién: un animal que come a otro lo depreda; uno que vive sobre una planta depende de ella. */
  var frase = function (t, s, o) {
    var animal = reino(s) === "Animalia", presa = reino(o) === "Animalia" && (s.lin || [])[4] !== "Cathartidae"; /* un zopilote come carroña: no depreda */
    switch (t) {
      case "eats": return animal && presa ? ["Depreda a", "Sus depredadores"] : ["Se alimenta de", "Alimenta a"];
      case "pollinates": return ["Poliniza a", "La polinizan"];
      case "visitsFlowersOf": return ["Visita las flores de", "Visitan sus flores"];
      case "dispersesSeedsOf": return ["Dispersa las semillas de", "Dispersan sus semillas"];
      case "parasiteOf": return esAve(s) && esAve(o) ? ["Pone sus huevos en el nido de", "Ponen sus huevos en su nido"] : ["Parasita a", "Sus parásitos"];
      case "pathogenOf": return ["Enferma a", "La enferman"];
      case "vectorOf": return ["Transmite", "La transmiten"];
      case "hasHost": return animal && reino(o) === "Plantae" ? ["Depende de", "Dependen de ella"] : ["Vive sobre", "Viven sobre ella"];
      case "epiphyteOf": return ["Crece sobre", "Crecen sobre ella"];
      case "mycorrhizaOf": return ["Forma micorrizas con", "Forma micorrizas con"];
      default: return ["Se asocia con", "Se asocia con"]; /* mutualistOf, symbiontOf: van en los dos sentidos */
    }
  };
  var ORDEN = ["eats", "pollinates", "visitsFlowersOf", "dispersesSeedsOf", "hasHost", "parasiteOf", "pathogenOf", "vectorOf", "epiphyteOf", "mycorrhizaOf", "mutualistOf", "symbiontOf"];
  /* Familia de la relación para el filete de color: alimento, flores y semillas, dependencia, asociación */
  var TONO = { eats: "a", pollinates: "f", visitsFlowersOf: "f", dispersesSeedsOf: "f", hasHost: "d", parasiteOf: "d", pathogenOf: "d", vectorOf: "d", epiphyteOf: "d" };

  var tarjeta = function (e, refs) {
    var f = e.fotos && (e.fotos.general || e.fotos[Object.keys(e.fotos)[0]]), img;
    if (f) img = '<img loading="lazy" src="' + esc(foto(f.f)) + '" alt="" width="64" height="64">';
    else if (e.st) img = '<img loading="lazy" class="cl-ie-st" src="' + esc(foto(e.id + "-st")) + '" alt="" width="64" height="64">';
    else img = '<span class="cl-ie-sin" aria-hidden="true">' + esc((e.com || e.sci).charAt(0)) + "</span>";
    return '<li><a class="cl-ie-t" href="' + esc(ficha + (ficha.indexOf("?") < 0 ? "?" : "&") + "id=" + encodeURIComponent(e.id)) + '">' + img +
      '<span class="cl-ie-n"><span class="cl-ie-com">' + esc(e.com) + '</span><i class="cl-ie-sci">' + esc(e.sci) + "</i>" +
      '<span class="cl-ie-r">' + refs + (refs === 1 ? " referencia" : " referencias") + "</span></span></a></li>";
  };

  var pinta = function (E, R) {
    var porId = {};
    E.especies.forEach(function (x) { porId[x.id] = x; });
    var id = window.clEspecieId() || (enEditor ? sec.dataset.muestra : ""), yo = porId[id];
    if (!yo) { sec.hidden = !enEditor; if (enEditor) c.innerHTML = '<p class="cl-muted">No hay especie de muestra: revisa la Configuración.</p>'; return; }
    var grupos = {};
    R.pares.forEach(function (p) {
      var lado = p[0] === id ? 0 : p[1] === id ? 1 : -1;
      if (lado < 0) return;
      var otra = porId[p[1 - lado]], t = p[2][0];
      if (!otra) return;
      var texto = frase(t, porId[p[0]], porId[p[1]])[lado], g = grupos[texto];
      if (!g) g = grupos[texto] = { texto: texto, t: t, items: {} };
      var prev = g.items[otra.id];
      if (!prev || prev.refs < p[3]) g.items[otra.id] = { e: otra, refs: p[3] };
    });
    var lista = Object.keys(grupos).map(function (k) { return grupos[k]; })
      .sort(function (a, b) { return ORDEN.indexOf(a.t) - ORDEN.indexOf(b.t); });
    if (!lista.length) { sec.hidden = !enEditor; if (enEditor) c.innerHTML = '<p class="cl-muted">Esta especie no tiene relaciones registradas con otras del campus; en la página publicada la sección no se muestra.</p>'; return; }
    sec.hidden = false;
    c.innerHTML = lista.map(function (g, i) {
      var items = Object.keys(g.items).map(function (k) { return g.items[k]; })
        .sort(function (a, b) { return b.refs - a.refs || a.e.com.localeCompare(b.e.com, "es"); });
      var hid = sec.getAttribute("aria-labelledby") + "-g" + i, extra = items.length - VISIBLES;
      return '<div class="cl-ie-g" data-tono="' + (TONO[g.t] || "s") + '"><h3 id="' + hid + '">' + esc(g.texto) + ' <span class="cl-ie-cuenta">' + items.length + "</span></h3>" +
        '<ul class="cl-ie-l" aria-labelledby="' + hid + '">' + items.map(function (x, j) { return tarjeta(x.e, x.refs).replace("<li>", j < VISIBLES ? "<li>" : "<li hidden>"); }).join("") + "</ul>" +
        (extra > 0 ? '<button type="button" class="cl-ie-mas" aria-expanded="false">Ver ' + extra + " más</button>" : "") + "</div>";
    }).join("");
  };

  c.addEventListener("click", function (ev) {
    var b = ev.target.closest(".cl-ie-mas");
    if (!b) return;
    var abre = b.getAttribute("aria-expanded") !== "true", ocultas = b.previousElementSibling.querySelectorAll("li");
    [].forEach.call(ocultas, function (li, j) { if (j >= VISIBLES) li.hidden = !abre; });
    b.setAttribute("aria-expanded", String(abre));
    b.textContent = abre ? "Ver menos" : "Ver " + (ocultas.length - VISIBLES) + " más";
  });

  var va = function () {
    Promise.all([window.clJSON(urlE), window.clJSON(urlR)]).then(function (d) { pinta(d[0], d[1]); }, function (err) {
      sec.hidden = !enEditor;
      aviso.hidden = false;
      aviso.textContent = "Aviso para quien edita: " + err.message + ". Revisa las URL en la Configuración.";
    });
  };
  if (window.clJSON) va(); else document.addEventListener("cl-base", va, { once: true });
})();
