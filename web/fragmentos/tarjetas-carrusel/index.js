/* Carrusel de tarjetas: lee sus tarjetas del CSV (guía en README.md) */
(function () {
  var sec = fragmentElement.querySelector(".cl-tc");
  if (!sec) return;
  var url = (sec.dataset.csv || "").trim() || "/documents/d/campuslab/tarjetas-campuslab", grupo = (sec.dataset.grupo || "").trim();
  var aviso = sec.querySelector(".cl-aviso-editor");
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var norm = function (s) { return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim(); };
  /* siempre la versión de 1000 px de Documentos y Medios: varias originales pesan más de 7 MB. Una dirección externa se usa tal cual */
  var foto = function (f) {
    if (!f) return "";
    if (/^(https?:)?\/\//.test(f)) return f;
    if (f.charAt(0) === "/") return f + (f.indexOf("?") < 0 ? "?" : "&") + "imagePreview=1";
    return "/documents/d/campuslab/" + encodeURIComponent(f.replace(/\.(jpe?g|png|webp)$/i, "")) + "?imagePreview=1";
  };
  var externo = function (u) { return /^https?:/.test(u) && u.indexOf(location.hostname) < 0; };
  var ligaAttr = function (u) { return 'href="' + esc(u || "#") + '"' + (externo(u) ? ' target="_blank" rel="noopener"' : ""); };
  var avisa = function (t) { aviso.hidden = false; aviso.textContent = "Aviso para quien edita: " + t; };
  var leer = function (pinta) {
    var va = function () {
      window.clCSV(url).then(function (filas) {
        var L = filas.filter(function (r) { return r.titulo && (!grupo || norm(r.grupo) === norm(grupo)); });
        if (!L.length) avisa('no hay tarjetas del grupo "' + grupo + '" en el CSV. Revisa la columna Grupo.');
        var mal = L.filter(function (r) { return !r.enlace; }).map(function (r) { return r._fila; });
        if (mal.length) avisa("en el CSV de tarjetas, las filas " + mal.join(", ") + " no tienen enlace.");
        pinta(L);
      }, function (e) { avisa(e.message + ". Revisa la URL del CSV en la Configuración del fragmento."); });
    };
    if (window.clCSV) va(); else document.addEventListener("cl-base", va, { once: true });
  };

  var pista = sec.querySelector(".cl-tc-pista"), botones = sec.querySelector(".cl-tc-botones");
  var quieto = window.matchMedia("(prefers-reduced-motion: reduce)");
  leer(function (L) {
    pista.innerHTML = L.map(function (r) {
      return '<a class="cl-tc-t" ' + ligaAttr(r.enlace) + '><div class="cl-tc-f">' + (r.foto ? '<img src="' + esc(foto(r.foto)) + '" alt="" loading="lazy">' : "") + '</div><div class="cl-tc-d"><h3>' + esc(r.titulo) + "</h3>" + (r.texto ? "<p>" + esc(r.texto) + "</p>" : "") + "</div></a>";
    }).join("");
    botones.hidden = pista.scrollWidth <= pista.clientWidth + 8;
  });
  botones.addEventListener("click", function (ev) {
    var b = ev.target.closest("[data-d]"); if (!b) return;
    pista.scrollBy({ left: +b.dataset.d * pista.clientWidth * .8, behavior: quieto.matches ? "auto" : "smooth" });
  });
})();
