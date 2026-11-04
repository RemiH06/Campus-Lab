# Fragmento "Aviso de página mudada"

Para las páginas viejas: no se borran, porque hay QR, redes y correos que apuntan a ellas. Solo avisan y llevan a la nueva.

**En una página de contenido:** arrastra este fragmento, escribe el texto y cambia el botón con clic.

**En una ficha vieja (`/web/general/detalle?group_id=…`):** esas son Contenidos Web "Basica", donde un fragmento no entra. Abre el Contenido Web, entra a Código fuente y reemplaza todo con esto, cambiando la dirección:

```html
<p><strong>Esta página se mudó.</strong> Encontrarás lo mismo, y más, en su nueva página.</p>
<p><a href="/aqui-la-direccion-nueva">Ir a la página nueva</a></p>
```

No uses `<script>` ahí: ese editor los daña.
