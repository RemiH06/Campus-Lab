# Bitácora: reestructura de activos digitales, Campus Lab

Registro semanal de avance, en el formato que pide ITESO para la beca (Tareas y aprendizajes / Compromisos para la siguiente semana, máx. 500 caracteres cada uno). Complementa al `CLAUDE.md`, que es la referencia técnica del proyecto; esta bitácora es la versión legible para quien no vaya a tocar código.

## Semana 1

**Tareas y aprendizajes**

Se levantó el inventario de SharePoint (11,992 elementos), se propuso una taxonomía cruzada con el Miro y se detectaron consolidaciones (Concurso Naturalista, sitio de aves) y duplicados por nombre+tamaño y por carpeta, documentado en un notebook reproducible. Se inició el escaneo del volumen de fotos con un parser de autor/especie por ruta. Aprendizaje: diagnosticar bloqueos de entorno y priorizar metadatos sobre contenido cuando bastan para decidir con confianza.

**Compromisos para la siguiente semana**

Correr el escaneo completo del volumen (FOTOS, ORQUIDEAS_GUIA) en Y:\Galería, revisar casos de baja/media confianza en autor y especie, y decidir el triage hacia las tablas normalizadas de la base de datos. Obtener acceso a Liferay el martes y revisar el instructivo para definir si hay API o si la publicación será manual. Confirmar con Maya si el repositorio será público o privado antes de crearlo. Avanzar en el cruce SharePoint-volumen y el README del proyecto.

## Semana 2

**Tareas y aprendizajes**

Se corrió la migración completa del volumen de fotos (6,074 archivos), con la convención RAMA-autor-especie-hash y hash determinístico (SHA1 de la ruta original) para evitar duplicados al repetir el proceso. Se obtuvo acceso a Liferay. Se construyó la interfaz de revisión humana de especies (confirmar/rechazar por texto, con auditoría y campos de familia/género). Aprendizaje: normalizar acentos igual en ambos lados de una comparación, o los nombres comunes nunca coinciden.

**Compromisos para la siguiente semana**

Explorar a fondo el panel de Liferay para entender permisos reales y si existe API o solo edición manual. Seguir resolviendo la cola de especies pendientes de revisión. Confirmar con Maya si el repositorio será público o privado. Avanzar el cruce SharePoint-volumen y esbozar el README/bitácora del proyecto.

## Semana 3

**Tareas y aprendizajes**

Al explorar Liferay: sin permisos de administrador; la exportación completa (LAR) falla por una referencia rota en una plantilla; se pidió a la OSI, vía Brenda, el export y más permisos. En paralelo: bloques de HTML reales (no inventados) para Espacios > Arboretum, entregada y en espera de aprobación, más un script de redimensionado de imágenes. En fotos: 943 resueltas por nombre común (61 especies), triage CLIP planta/animal/tipo sobre el resto, y renombrado físico de esas 943 en el volumen.

**Compromisos para la siguiente semana**

Usar la exportación de Liferay en cuanto la entregue la OSI (si la entrega). Terminar de construir y usar el nuevo revisor web (reemplaza el notebook) para la cola de especies pendientes, incluida la propagación por grupo de espécimen. Actualizar el filtro de candidatas de Pl@ntNet para aprovechar la clasificación CLIP. Seguir con más páginas de espacios (Huerto, Jardín meditativo) con el mismo enfoque de bloques reales.

## Semana 4

**Tareas y aprendizajes**

Se terminó y movió a producción el revisor web de especies (puerto 8040), con propagación por grupo de espécimen. Se resolvió la cola de Pl@ntNet por lotes y se corrigieron nombres comunes mal resueltos a nombre científico. Aprendizaje costoso: cualquier re-resolución automática debe excluir fotos ya rechazadas a mano, o un rechazo se revierte solo (pasó con 19 fotos reales, revertidas).

**Compromisos para la siguiente semana**

Construir la identificación por visión (BioCLIP/iNaturalist) para lo que Pl@ntNet no cubre (animales), y una herramienta de revisión humana para todo el catálogo, no solo plantas. Empezar a explorar agrupar fotos del mismo espécimen dentro de un género para reducir revisión foto por foto.

## Semana 5

**Tareas y aprendizajes**

Se construyó el pipeline de identificación con la API de visión de iNaturalist (con manejo de límite de peticiones y refresco de token) y la herramienta de revisión ave/insecto/mamífero/hongo/anfibio_reptil/planta (puerto 8042) para todo el catálogo. Se descubrieron y excluyeron 167 archivos no-imagen (RAW/video/documentos) colados en el escaneo original, y 18 fotos genuinamente corruptas (0 bytes). Se construyó el agrupamiento por espécimen dentro de un género (puerto 8043).

**Compromisos para la siguiente semana**

Decidir y ejecutar la estrategia de agrupar primero y confirmar por grupo completo después, en vez de foto por foto. Extender el agrupamiento para cubrir también las fotos de animales identificadas por iNaturalist, no solo plantas. Construir un buscador de foto individual por número para casos puntuales.

## Semana 6

**Tareas y aprendizajes**

Se adoptó agrupar antes de confirmar, con preconfirmado automático por umbral de similitud. Se construyó el buscador de foto por ID (8044) y un barrido de duplicados exactos en todo el catálogo (3,588 fotos), que reveló el patrón de "doble sujeto" (ave y planta en la misma escena, cada una con su propia fila). Se armó un catálogo navegable por especie/género/grupo con filtro de tamaño (8045) y un reporte de duplicados de SharePoint con links reales para Maya.

**Compromisos para la siguiente semana**

Seguir agrupando géneros pendientes en el puerto 8043, revisando de paso los casos de conflicto (2+ especies en un mismo grupo) y las etiquetas de género que quedan desincronizadas al confirmar una especie por otra vía.

## Semana 7

**Tareas y aprendizajes**

Se corrigió que el género no se sincronizaba al confirmar especie por otra vía. Se construyó un chequeo geográfico contra GBIF que validó casi todas las decisiones previas. Se construyó el confirmador de grupo completo (8046), con limbo por orden/familia y panel de especies similares. Pistas en el nombre de archivo y por OCR permitieron confirmar cientos de fotos. Se retomó el inventario de árboles: se encontró el mapa ArcGIS existente y se georreferenció el Jardín Contemplativo.

**Compromisos para la siguiente semana**

Confirmar los grupos de espécimen pendientes que no sean orquídeas ni suculentas (esos se revisan aparte, con ayuda de Hugo de Alba). Enviar el correo a Miriam Andrade para identificación de suculentas. Reunir y capturar a mano las placas metálicas sueltas de árboles antes de seguir con el inventario maestro.

## Semana 8

**Tareas y aprendizajes**

Se cruzó el mapa ArcGIS con el Inventario Forestal 2018: coincide el 73% y la numeración de 2018 se repite entre jardines. Se bajaron las 333 fichas de especie del sitio y una copia de sus componentes: todo está escrito a mano, sin campos. Se enviaron los correos a especialistas (primero la solicitud, el archivo solo si aceptan) y se ordenó el repositorio. Aprendizaje: sin panel de administración, el sitio tiene que leer sus datos de un archivo JSON.

**Compromisos para la siguiente semana**

Aplicar las respuestas de especialistas conforme lleguen. Construir una herramienta para etiquetar qué parte del árbol muestra cada foto, porque la clasificación automática con BioCLIP no acierta sola. Cruzar nuestras fotos con las observaciones de Naturalista ITESO para confirmar especies y encontrar las que faltan. Probar si se pueden subir archivos a Documentos y Medios de Liferay.

## Semana 9

**Tareas y aprendizajes**

Se construyó la herramienta de partes del árbol (8047) y se clasificaron las 1,681 fotos de 119 especies. Se cruzaron nuestras fotos con las 4,499 de Naturalista ITESO y se confirmaron 27 con su identificación. Se armaron rutas y una guía de campo por jardín para el recorrido del inventario. En Liferay se encontró que los fragmentos sí aceptan código y los Contenidos Web no; con eso se publicaron los prototipos del catálogo y el Marco que corrige el header del tema.

**Compromisos para la siguiente semana**

Pegar en Liferay las versiones nuevas del Marco y de los prototipos y revisarlas con sesión iniciada. Armar la Master Page con el Marco arriba y empezar a rehacer las páginas con fragmentos chicos y zonas editables sin código. Revisar con Maya las plantas del nivel 2 de Naturalista. Llevar a Juan Gabriel los puntos nuevos (Jardín Contemplativo, Prepa, estacionamiento nuevo) para que identifique las especies.

## Semana 10

**Tareas y aprendizajes**

Se reorganizó el repositorio en catálogo y web, con rutas centralizadas. Se hizo el fragmento Sección con zonas editables, el mapa 3D de los territorios del ITESO y el mapa del sitio tras el rework. Se publicó la landing de Naturalista (9 fragmentos y 3 CSV editables) y se eligieron 10 fotos para promoción. Se reemplazó una imagen reclamada por COPYTRACK en la página del CPC. Aprendizaje: cambiar un fragmento no actualiza las páginas que ya lo usan, hay que volver a colocarlo o propagarlo.

**Compromisos para la siguiente semana**

Retomar el inventario de árboles, que es lo más atrasado, y preparar las hojas de campo. Cerrar el plan de reestructura de SharePoint y mostrárselo a Maya. Compartir la landing con Mayra y completarla con las fotos y resultados que faltan. Decidir con un piloto cómo se editará cada especie en Liferay. Dar seguimiento a las respuestas de especialistas.

## Semana 11

**Tareas y aprendizajes**

Maya aprobó la nueva estructura de SharePoint y se aplicó: 1,699 archivos en 11 carpetas con historial intacto, 10,482 apartados en una carpeta por depurar y un mapa con reglas de uso. Las hojas de campo quedaron en Pixilate, con uso sin señal. Las 1,353 fotos únicas de Luis Ponciano ya estaban casi todas en el volumen sin autor: 1,792 recuperaron su crédito y se terminó de etiquetar parte y fotos destacadas. Aprendizaje: OneDrive no baja archivos con rutas de 260 caracteres o más.

**Compromisos para la siguiente semana**

Hacer la primera salida del recorrido del inventario. Revisar los archivos marcados para borrar en SharePoint y planear la fase de imágenes contra el volumen. Confirmar las 45 fotos nuevas de Luis Ponciano. Dar seguimiento a las respuestas de especialistas. Preparar los fragmentos del rework para la reunión de aprobación del equipo.

## Semana 12

**Tareas y aprendizajes**

Primera salida del recorrido (Arboretum II): 18 placas y 74 fotos, 37 ya confirmadas. Se registraron autor y título de 699 fotos del concurso, regla pedida por Maya. El plan de imágenes de SharePoint halló 6,580 de 8,975 ya en el volumen. Se hicieron 14 fragmentos del rework, una portada de prueba, el recetario de 22 páginas y los textos de 8 secciones. El Itesodex cruza en vivo con iNaturalist. Aprendizaje: una versión con crédito no es duplicado de su original.

**Compromisos para la siguiente semana**

Armar las páginas con texto listo (Qué es Campus Lab, Agua, Avistamientos, Biodiversidad, Experiencias y Mapas). Subir las fotos del carrusel y el CSV de tarjetas, y agregar capturas del editor al recetario. Seguir el recorrido del inventario. Revisar los archivos por borrar en SharePoint y aplicar la fase de imágenes desde la red del ITESO. Pasar a revisión el borrador del Huerto.

## Semana 13

**Tareas y aprendizajes**

Se subieron a SharePoint 3,274 copias de consulta de 1024 px con su índice, y 399 fotos que solo estaban en SharePoint se copiaron al volumen y entraron al catálogo. Las 98 piezas que no son fotos (ilustraciones del libro, logos, muestras de tierra) ya tienen carpeta. En Liferay se armaron las primeras páginas nuevas con el recetario. Aprendizaje: OneDrive se apaga solo y sin él los archivos en la nube no se pueden leer; hay que revisarlo antes de copiar.

**Compromisos para la siguiente semana**

Consolidar el volumen y fusionar las fotos repetidas del catálogo. Terminar de armar las páginas del rework y preparar la revisión para la presentación al rector.

## Semana 14

**Tareas y aprendizajes**

El volumen quedó consolidado: 502 fotos sueltas entraron al catálogo y 928 repetidas pasaron a cuarentena. Se fusionaron 1,862 filas repetidas del catálogo sin perder datos (de 6,989 a 5,127 fotos). Las 17 páginas nuevas ya existen en el sitio y se preparó la revisión para la presentación al rector. Se aplicaron los comentarios de Mayra a Naturalista. Aprendizaje: fusionar filas exige guardar la fila completa, no solo la ruta.

**Compromisos para la siguiente semana**

Subir a Liferay especies, fotos, cantos, guías y tarjetas. Publicar Naturalista con la convocatoria 2027 y crear las redirecciones de las páginas viejas.

## Semana 15

**Tareas y aprendizajes**

Naturalista quedó con la convocatoria 2027, el formulario de Mayra y la galería 2025. Se publicaron las nuevas especies, cantos y guías, 12 redirecciones permanentes, descripciones para buscadores y las fichas de jardín. Las 353 fichas viejas ahora avisan y redirigen a su página nueva. Se prepararon 35 especies nuevas con foto y se hizo la lista de 227 especies por fotografiar. Aprendizaje: en Liferay, la papelera no oculta un contenido que otra plantilla pinta por ID.

**Compromisos para la siguiente semana**

Salir a fotografiar las especies sin foto, empezando por los jardines con más faltantes. Resolver con Maya el jardín meditativo, los dos espacios del mapa y la página del Café Scientifique. Mandar a Juan Gabriel las fichas repetidas.


## Semana 16

**Tareas y aprendizajes**

Se acomodaron las 5,008 fotos en una fototeca por especie y terminó la fusión de repetidas. Se publicaron 49 fotos de iNaturalist, 68 especies de biodiversidad general, el Jardín Contemplativo y Communitas en los mapas, y un gabinete con stickers y láminas. Con LinNeo se hallaron 1,037 relaciones entre especies del campus y se completaron los créditos del concurso. Aprendizaje: regenerar un archivo corregido a mano debe fusionar, no reemplazar.

**Compromisos para la siguiente semana**

Revisar con Maya y publicar las relaciones entre especies, el constructor de datos y los nombres corregidos. Completar la presentación al rector con las personas atendidas. Dejar el inventario de árboles como tarea documentada en su Excel para el próximo becario, porque ya no habrá recorridos en persona.
