# Fragmento "Mosaico de especies"

Todas las especies de una colección como mosaico de fotos, con buscador y filtros. Cada especie es una pieza con su paspartú y lleva a su ficha.

| Qué | Cómo |
|---|---|
| Antetítulo y título | Clic |
| Qué colección | Configuración > "Colección que se muestra" |
| Con qué vista abre | Configuración > "Vista inicial": Mosaico, Lista por letra o Tabla. Quien visita puede cambiarla y la página la recuerda |
| A dónde llevan las fichas | Configuración > "Dirección de la ficha de especie" |

Lee el archivo `especies` de Documentos y Medios, que trae todas las colecciones: Árboles, Palmas, Aves, Orquídeas, Suculentas, Flores de La Primavera e Insectos. Sale de `web/scripts/generar_datos_especies.py`. En Configuración, "Colección que se muestra" lleva uno de esos nombres, y "Solo las de este jardín" usa el nombre del inventario (el Arboretum Oriente es `Arboretum II` y el Sur es `Arboretum Bonsai`). Una foto puede ser un nombre de archivo o la ruta larga de una foto ya publicada.

## Vistas

- **Mosaico:** las fotos de cada especie como piezas.
- **Lista por letra:** una letra a la vez; entra cada especie cuyo nombre común o científico empieza con esa letra. Si alguien escribe en el buscador, se muestran todas las que coinciden.
- **Tabla:** sin fotos, con nombre científico, común, familia, ejemplares y partes con foto; se ordena tocando el encabezado. El botón Descargar CSV baja lo que se ve (con el filtro y la búsqueda aplicados), y se arma en el navegador: no hace falta nada del servidor.
- **Árbol:** la clasificación de iNaturalist (reino, filo, clase, orden, familia, género) con las especies alineadas a la derecha y su foto en círculo. Es un árbol taxonómico, no una filogenia con distancias: los grupos son los vigentes, pero el largo de las ramas no significa nada. Cada grupo se cierra o se abre al tocarlo; "Solo familias" cierra todo hasta familia.
- **Cantos:** en las aves con canto, un botón en la pieza (y en la lista) lo reproduce; un solo canto suena a la vez.

## Descargar datos

El botón "Descargar datos" abre un constructor (en `cl-gabinete.js`, se baja solo al pulsarlo): una fila por especie o por relación entre especies, filtros (grupo, origen, nombre, solo con foto), columnas por bloque (nombres, clasificación, en el campus, ficha, fotos como liga y crédito, ligas, relaciones) y formato CSV para Excel o JSON. Todo se arma en el navegador. Solo datos por especie: nada por ejemplar (placas ni coordenadas, que son privadas). La licencia está en la constante `LICENCIA` del módulo (propuesta CC BY 4.0, por confirmar con Maya). Las relaciones salen de `interacciones` en Documentos y Medios (atributo `data-interacciones` de la sección).
