# Fragmento "Relaciones de la especie"

Va en la ficha de especie (`/especie?id=…`), debajo de los datos. Muestra con qué otras especies del campus se relaciona la de la página, agrupadas en frases: "Depreda a", "Sus depredadores", "Se alimenta de", "Alimenta a", "La polinizan", "Visitan sus flores", "Depende de", "Pone sus huevos en el nido de"… Cada tarjeta lleva foto, nombre común y científico, y liga a la ficha de la otra especie. Si la especie no tiene relaciones, la sección no se muestra.

| Qué | Cómo |
|---|---|
| Antetítulo, título y nota de la fuente | Clic |
| Archivos de datos | Configuración: `especies` y `interacciones` de Documentos y Medios |
| A dónde llevan las tarjetas | Configuración > "Dirección de la ficha de especie" |
| Especie que se ve en el editor | Configuración > "Especie de muestra" |

Los datos salen de `catalogo/scripts/interacciones_linneo.py`: las relaciones de GloBI (CC0) entre especies que viven en el campus, casadas con LinNeo. Son relaciones documentadas en cualquier parte del mundo, no necesariamente vistas aquí; por eso la nota al pie. Para actualizarlas: correr el script y subir `interacciones.json` como nueva versión del mismo documento.
