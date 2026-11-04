/* Agenda: pide los eventos al servicio de ITESO, el mismo de la portada actual. Liferay.Service solo existe dentro de
   Liferay; si no responde o no hay eventos, se invita a ver la agenda completa en vez de dejar un hueco */
(function () {
  var sec = fragmentElement.querySelector(".cl-ag");
  if (!sec) return;
  var lista = sec.querySelector(".cl-ag-lista"), aviso = sec.querySelector(".cl-aviso-editor");
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var ids = (sec.dataset.categorias || "806,892,906,1901").split(",").map(function (x) { return +x.trim(); }).filter(Boolean);
  var maximo = +sec.dataset.maximo || 10;
  var vacio = function (t) { lista.removeAttribute("aria-busy"); lista.innerHTML = '<li class="cl-ag-vacio">' + esc(t) + "</li>"; };
  var pinta = function (E) {
    if (!E || !E.length) { vacio("No hay actividades próximas por ahora."); return; }
    lista.removeAttribute("aria-busy");
    lista.innerHTML = E.map(function (e) {
      return '<li class="cl-ag-e"><a href="' + esc(e.urlEvento) + '" target="_blank" rel="noopener"><div class="cl-ag-c"><span>' + esc(e.fecha) + "</span><span>" + esc(e.hora) + '</span></div><div class="cl-ag-f">' +
        (e.urlImagen ? '<img src="' + esc(e.urlImagen) + '" alt="" loading="lazy">' : "") + '</div><div class="cl-ag-d"><b>' + esc(e.lugar) + "</b><span>" + esc(e.nombreEvento) + "</span></div></a></li>";
    }).join("");
  };
  /* window.CL_AGENDA: solo para la vista previa local */
  if (window.CL_AGENDA) { pinta(window.CL_AGENDA); return; }
  if (!window.Liferay || !Liferay.Service) { vacio("Consulta las actividades en la agenda del ITESO."); return; }
  Liferay.Service("/itesoagenda.evento/Get-published-by-category", { noMaximoEventos: maximo, idsCategoria: ids }, function (r) {
    try { pinta(JSON.parse(r)); } catch (e) { vacio("Consulta las actividades en la agenda del ITESO."); aviso.hidden = false; aviso.textContent = "Aviso para quien edita: la agenda no respondió como se esperaba."; }
  });
})();
