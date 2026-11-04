/* Destacado con contacto: Liferay pone un recuadro gris cuando la foto no se ha elegido; en la página publicada se quita */
(function () {
  var img = fragmentElement.querySelector(".cl-de-f");
  if (!img || fragmentElement.closest(".page-editor")) return;
  if (!img.getAttribute("src") || /^data:image/.test(img.src)) { img.remove(); fragmentElement.querySelector(".cl-de-g").classList.add("cl-de-sola"); }
})();
