/* Galería de tarjetas: lee sus tarjetas del CSV (guía en README.md) */
(function () {
  var sec = fragmentElement.querySelector(".cl-tg");
  if (!sec) return;
  var url = (sec.dataset.csv || "").trim() || "/documents/d/campuslab/tarjetas-campuslab", grupo = (sec.dataset.grupo || "").trim();
  var aviso = sec.querySelector(".cl-aviso-editor");
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var norm = function (s) { return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim(); };
  /* a todo el ancho, 1000 px se ven borrosos: un nombre de archivo se pide tal cual (fotos preparadas de 2880 px) y el celular baja
     la versión de 1000 px con srcset. Una ruta larga usa siempre la de 1000 px, porque esas originales pesan más de 7 MB */
  var foto = function (f) {
    if (!f) return "";
    if (/^(https?:)?\/\//.test(f)) return f;
    if (f.charAt(0) === "/") return f + (f.indexOf("?") < 0 ? "?" : "&") + "imagePreview=1";
    return "/documents/d/campuslab/" + encodeURIComponent(f.replace(/\.(jpe?g|png|webp)$/i, ""));
  };
  var imgAttr = function (f) {
    var u = foto(f), corta = u.indexOf("/documents/d/") === 0;
    return 'src="' + esc(u) + '"' + (corta ? ' srcset="' + esc(u + "?imagePreview=1 1000w, " + u + " 2880w") + '" sizes="100vw"' : "");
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

  var vista = sec.querySelector(".cl-tg-v"), fila = sec.querySelector(".cl-tg-fila"), puntos = sec.querySelector(".cl-tg-puntos"), flechas = sec.querySelectorAll(".cl-tg-f"), n = 0, cur = 0;
  var ve = function (i) {
    cur = (i + n) % n; fila.style.setProperty("--i", cur);
    [].forEach.call(fila.children, function (t, k) { t.tabIndex = k === cur ? 0 : -1; t.setAttribute("aria-hidden", String(k !== cur)); });
    [].forEach.call(puntos.children, function (b, k) { b.setAttribute("aria-current", String(k === cur)); });
  };
  leer(function (L) {
    n = L.length;
    fila.innerHTML = L.map(function (r) {
      return '<a class="cl-tg-t" ' + ligaAttr(r.enlace) + ">" + (r.foto ? "<img " + imgAttr(r.foto) + ' alt="" loading="lazy">' : "") + "<div><h3>" + esc(r.titulo) + "</h3>" + (r.texto ? "<p>" + esc(r.texto) + "</p>" : "") + "</div></a>";
    }).join("");
    if (n > 1) {
      puntos.innerHTML = L.map(function (r, i) { return '<button type="button" data-i="' + i + '" aria-label="' + esc(r.titulo) + '" title="' + esc(r.titulo) + '"></button>'; }).join("");
      [].forEach.call(flechas, function (b) { b.hidden = false; });
    }
    if (n) ve(0);
  });
  vista.addEventListener("click", function (ev) {
    var b = ev.target.closest("[data-d]"), p = ev.target.closest("[data-i]");
    if (b) ve(cur + +b.dataset.d); else if (p) ve(+p.dataset.i);
  });
  vista.addEventListener("keydown", function (ev) {
    if (n > 1 && (ev.key === "ArrowRight" || ev.key === "ArrowLeft")) { ev.preventDefault(); ve(cur + (ev.key === "ArrowRight" ? 1 : -1)); }
  });
  var x0 = null, deslizo = false;
  vista.addEventListener("pointerdown", function (ev) { x0 = ev.clientX; });
  vista.addEventListener("pointerup", function (ev) {
    if (x0 === null || n < 2) return;
    var dx = ev.clientX - x0; x0 = null;
    if (Math.abs(dx) > 36) { deslizo = true; ve(cur + (dx < 0 ? 1 : -1)); setTimeout(function () { deslizo = false; }, 300); }
  });
  fila.addEventListener("click", function (ev) { if (deslizo) { ev.preventDefault(); deslizo = false; } });
  fila.addEventListener("dragstart", function (ev) { ev.preventDefault(); });
})();
