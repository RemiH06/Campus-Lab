# Fragmento "Galería de tarjetas"

Una imagen a todo el ancho con su título, flechas a los lados y puntos para la posición. También se mueve con el dedo y con las flechas del teclado. Con una sola tarjeta no muestra controles. Avanza sola cada 5 segundos (Configuración > "Segundos entre imágenes"; 0 la deja fija). Se detiene con el botón Pausar, con el mouse encima, con foco de teclado, fuera de pantalla y en el editor; no avanza si el sistema pide menos movimiento. Usa fotos de unos 2880 px con proporción 2.45:1 (la de los banners: así caben sus créditos impresos hasta 1960 px de pantalla): el nombre del archivo en la columna Foto se pide tal cual.

## Las tarjetas

Viven en el archivo `tarjetas-campuslab` de Documentos y Medios y se editan en Excel (pasos en "Editar una lista en CSV" de `web/fragmentos/README.md`).

| Columna | Qué va |
|---|---|
| Grupo | Nombre del grupo; el fragmento muestra solo el suyo, por ejemplo `Portada arriba` o `Biodiversidad` |
| Título | Obligatorio |
| Texto | Opcional |
| Foto | Nombre del archivo en Documentos y Medios, o su dirección completa. Vacía: la tarjeta sale con color |
| Enlace | Obligatorio: a dónde lleva |

El orden de las filas es el orden en la página. Para cambiar de grupo: Configuración > "Grupo de tarjetas".
