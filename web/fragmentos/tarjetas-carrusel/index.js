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

  var escena = sec.querySelector(".cl-tc-escena"), botones = sec.querySelector(".cl-tc-botones"), pos = sec.querySelector(".cl-tc-pos"), T = [], cur = 0;
  /* distancia de cada tarjeta a la del frente, por el lado más corto: el carrusel da la vuelta */
  var coloca = function () {
    var n = T.length;
    T.forEach(function (t, i) {
      var d = (i - cur + n) % n; if (d >= n / 2) d -= n;
      var a = Math.abs(d), frente = d === 0;
      /* la tarjeta que da la vuelta cambia de lado sin cruzar por enfrente */
      var antes = +t.dataset.d;
      if (Math.abs(d - antes) > 2) { t.style.transition = "none"; requestAnimationFrame(function () { requestAnimationFrame(function () { t.style.transition = ""; }); }); }
      t.dataset.d = d;
      t.style.setProperty("--d", d); t.style.setProperty("--a", a);
      t.classList.toggle("cl-tc-fuera", a > 2);
      t.toggleAttribute("data-frente", frente);
      t.tabIndex = frente ? 0 : -1;
      t.setAttribute("aria-hidden", String(!frente));
    });
    pos.textContent = (cur + 1) + " de " + n;
  };
  var mueve = function (delta) { cur = (cur + delta + T.length) % T.length; coloca(); };
  leer(function (L) {
    escena.innerHTML = L.map(function (r) {
      return '<a class="cl-tc-t" ' + ligaAttr(r.enlace) + ">" + (r.foto ? '<img src="' + esc(foto(r.foto)) + '" alt="" loading="lazy">' : "") + "<h3>" + esc(r.titulo) + "</h3>" + (r.texto ? "<p>" + esc(r.texto) + "</p>" : "") + '<span class="cl-tc-mas">Ver más</span></a>';
    }).join("");
    T = [].slice.call(escena.children);
    botones.hidden = T.length < 2;
    if (T.length) coloca();
  });
  botones.addEventListener("click", function (ev) { var b = ev.target.closest("[data-d]"); if (b) mueve(+b.dataset.d); });
  /* tocar una tarjeta de lado la trae al frente; solo la del frente abre su enlace */
  var deslizo = false;
  escena.addEventListener("click", function (ev) {
    var t = ev.target.closest(".cl-tc-t"); if (!t) return;
    if (deslizo) { ev.preventDefault(); deslizo = false; return; }
    if (!t.hasAttribute("data-frente")) { ev.preventDefault(); cur = T.indexOf(t); coloca(); }
  });
  escena.addEventListener("keydown", function (ev) {
    if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") { ev.preventDefault(); mueve(ev.key === "ArrowRight" ? 1 : -1); }
  });
  var x0 = null;
  escena.addEventListener("pointerdown", function (ev) { x0 = ev.clientX; });
  escena.addEventListener("pointerup", function (ev) {
    if (x0 === null) return;
    var dx = ev.clientX - x0; x0 = null;
    if (Math.abs(dx) > 36) { deslizo = true; mueve(dx < 0 ? 1 : -1); setTimeout(function () { deslizo = false; }, 300); }
  });
  escena.addEventListener("dragstart", function (ev) { ev.preventDefault(); });
})();
