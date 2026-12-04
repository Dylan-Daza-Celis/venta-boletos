# Implementación 03 · Integración nativa de Web Semántica

> La [Implementación 04](implementacion-04.md) añade la auditoría de todos los hechos migrados, el retiro físico del XML operativo y la prueba de persistencia tras cada CRUD con once arranques de servicios aislados.

## Resultado y referencia

Sonora conserva sus pantallas y funciones originales. OWL, RDF, RDFS, SPARQL y el razonador trabajan internamente, sin un módulo académico visible. La referencia de comparación fue `aa05c288999a029637cc894fed828f24515aed1c`, rama `master` del repositorio `Dylan-Daza-Celis/venta-boletos`.

La comparación demostró que `login.html`, `profile.html` y `admin-register.html` ya coincidían con la referencia. Se conservaron sin cambios. El CSS embebido y el encabezado de `index.html` también coinciden; las diferencias necesarias se limitan a la integración de datos, seguridad y el buscador del catálogo existente localmente.

El commit de referencia no contenía un buscador de conciertos. Siguiendo la excepción indicada en la solicitud, se conserva un único campo sencillo para buscar por nombre, artista o lugar, reutilizando los estilos existentes. Se eliminaron los filtros nuevos de fecha, precio, disponibilidad, estado y ordenamiento de la interfaz. Los buscadores originales de usuarios y el filtro de compras por evento permanecen.

## Archivos modificados

| Archivo | Corrección |
| --- | --- |
| `public/index.html` | Retira enlaces académicos y el panel avanzado; integra el campo único con solicitudes al backend; conserva tarjetas, encabezado, formularios, reportes y estilos |
| `src/app.js` | Retira las rutas académicas; devuelve HTML nativo en `/catalogo` y RDF autorizado en la ruta original |
| `semantic/service/main.py` | Conserva únicamente operaciones internas de Sonora, health check, catálogo y recurso RDF; no importa herramientas de evaluación |
| `semantic/service/graph_store.py` | Mantiene hechos explícitos, cierre y diferencia; elimina la proyección y el segundo razonamiento académico de cada arranque/modificación |
| `semantic/service/repository.py` | Consulta eventos y categorías inferidos, integra la búsqueda parametrizada y prepara el catálogo autorizado |
| `semantic/queries/conciertos.rq` | Usa `Evento`, `tieneParticipante`, `ConciertoAnunciado` y el binding `search` en consultas normales |
| `semantic/queries/boletos.rq` | Usa la inversa inferida `perteneceAConcierto` |
| `scripts/collect_evidence.py` | Ejecuta la evaluación exclusivamente por CLI con el nuevo módulo fuera del servicio |
| `tests/test_api.py`, `tests/test_browser.py`, `tests/test_sparql.py` | Verifican flujos originales, ausencia de las rutas retiradas y evaluación fuera de la interfaz |
| `README.md`, documentación de arquitectura, diseño y Protégé | Reflejan la integración nativa; los registros de la iteración 02 quedan identificados como históricos |

Archivos incorporados para reemplazar funciones existentes o comprobarlas:

- `views/catalogo.js`: plantilla HTML del catálogo original.
- `public/catalogo.css`: CSS extraído de la vista de referencia, sin transformación XSLT durante la ejecución.
- `semantic/service/public_model.py`: genera el recurso RDF original mediante una lista positiva de hechos autorizados.
- `semantic/queries/conciertos_explicitos.rq` y `boletos_explicitos.rq`: consultas para validar las premisas de transacciones candidatas.
- `semantic/evaluation/`: conserva consultas, proyección anónima y comparaciones como recursos de desarrollo, sin rutas web.
- `tests/test_native_integration.py`: pruebas de inferencias en consultas de producción, caché del cierre, eventos terminados y conservación visual.

`semantic/sonora.owl` y `semantic/conciertos.rdf` se conservaron como esquema canónico y su serialización sincronizada. Siguen declarando las 11 clases justificadas, propiedades, jerarquías, dominios, rangos, inversas y equivalencia con restricción OWL. No se añadieron individuos ficticios a la base real.

## Componentes innecesarios retirados

- `public/semantica.html`, `public/semantica.css` y `public/semantica.js`.
- Consola SPARQL, explorador, estadísticas, comparador, selector de preguntas y paneles de exportación de la interfaz.
- Enlaces a OWL, SPARQL y razonamiento añadidos a la barra de herramientas.
- Todas las rutas `/api/semantica/*` de Express y `/academic/*` de FastAPI.
- La construcción automática de grafos académicos durante operaciones de negocio.

`semantic/service/academic.py` y `query_worker.py` se trasladaron a `semantic/evaluation/`; no desaparecen las evidencias ni las pruebas del razonamiento. Las rutas y archivos eliminados devuelven 404 incluso para administradores. El recurso original `/semantic/conciertos.rdf` permanece autorizado exclusivamente para administradores.

## Funcionalidades originales conservadas

Se comprobaron acceso con scrypt, registro de clientes y administradores, actualización de perfiles, sesiones, permisos, administración de usuarios, registro y edición de conciertos, imágenes, conciertos actuales/anunciados/terminados, categorías, disponibilidad, compras, edición, cancelación, historial, filtro por evento, reportes y persistencia después de reiniciar.

`/catalogo` vuelve a mostrar tarjetas de conciertos, anuncios, categorías y compras autorizadas con la presentación original. Conserva la redirección al acceso para visitantes y el permiso administrativo. La sección original «Eventos actuales» del catálogo incluye conciertos no anunciados, como la vista XSLT; la página principal conserva la separación temporal de actuales y terminados. No se carga `database.xml` ni se transforma XSLT durante la ejecución.

## Consultas integradas en cada función

| Funcionalidad | Consultas internas y uso |
| --- | --- |
| Buscador y listados principales | `conciertos.rq`: SELECT de Evento y participantes inferidos; FILTER parametrizado para nombre/artista/recinto; OPTIONAL, ORDER BY y MIN de precios |
| Próximos eventos | `conciertos.rq`: filtro sobre la clase inferida ConciertoAnunciado |
| Eventos terminados/actuales | `conciertos.rq`: comparación de inicio con el instante de consulta; no filtra conciertos en JavaScript |
| Categorías e inventario | `boletos.rq`: SELECT por la inversa inferida perteneceAConcierto; precio y existencias tipados |
| Autenticación | `credenciales.rq`: recupera datos explícitos; la verificación scrypt permanece en Node.js |
| Usuarios y buscador original | `usuarios.rq`, `usuarios_conteo.rq`, `usuario_duplicado.rq`: búsqueda, COUNT, ASK y paginación LIMIT/OFFSET |
| Compras, historial y filtro original | `compras.rq`: bindings de cliente, compra o concierto, relaciones y total con BIND |
| Reportes originales | `ventas_concierto.rq`, `resumen_ventas.rq`: SUM, GROUP BY y OPTIONAL; cada compra se cuenta una vez |
| Catálogo original | Reutiliza conciertos, categorías y compras consultados con SPARQL, con autorización administrativa |
| Recurso RDF original | `publico.rq`: CONSTRUCT autorizado unido a la TBox real; excluye valores de usuarios y compras |
| CRUD y validación | Consultas explícitas, `existe.rq` ASK, `integridad.rq` e `inconsistencia.rq`; modificación directa del grafo candidato |

Los valores introducidos por usuarios se convierten a términos RDF y se pasan con `initBindings`. No se interpolan en el texto SPARQL. Las operaciones JavaScript que permanecen formatean resultados o mantienen la presentación; no seleccionan conciertos, compras o usuarios en sustitución de consultas de dominio.

## Razonamiento automático y conservación de datos

El razonador `owlrl` con semántica combinada OWL 2 RL + RDFS se ejecuta al abrir la base y una vez por modificación candidata. Las lecturas reutilizan el snapshot inferido publicado. La escritura atómica y el bloqueo de escritor se mantienen: una compra y su actualización de inventario forman una única transacción. La autorización sigue leyendo el rol explícito.

Las pruebas comprobaron que las búsquedas no invocan nuevamente el razonador, que editar un anuncio retira su clasificación obsoleta y que las inferencias no se persisten como hechos primarios. La interfaz no permite activar, desactivar ni inspeccionar el motor.

La comprobación sobre una copia de la base real obtuvo:

| Dato | Resultado |
| --- | ---: |
| Conciertos | 13 |
| Categorías de boletos | 34 |
| Compras | 33 |
| Usuarios que ya existían al inicio de esta iteración | 21 |
| Artistas / recintos | 12 / 6 |
| Tripletas ABox / TBox | 1,073 / 356 |
| Tripletas explícitas / nuevas inferidas | 1,429 / 3,952 |
| Consulta de producción de eventos, explícito / inferido | 0 / 13 |
| Consulta de producción de categorías por inversa, explícito / inferido | 0 / 34 |
| Conciertos anunciados inferidos | 2 |

Los SHA-256 del XML y Turtle activos coinciden con los registrados antes de modificar el proyecto. El migrador no volvió a ejecutarse. Las pruebas de escritura utilizaron datos sintéticos temporales. La cuenta adicional respecto del reporte histórico de migración de 20 usuarios ya estaba presente en la base al comenzar esta iteración y se conservó.

## Pruebas ejecutadas

```sh
npm test -- --basetemp=.private/implementation03/pytest-final --tb=short --junitxml=.private/implementation03/tests-final.xml
```

Resultado: **45 passed in 188.32s**, sin errores, fallos ni pruebas omitidas. Incluye pruebas RDF/OWL/RDFS, consultas parametrizadas, inyección, inferencias, autorización explícita, concurrencia y prevención de sobreventa, rollback, reinicio, inicialización segura y las funcionalidades originales de la API.

Chrome verificó la búsqueda principal mediante solicitudes de red, el buscador de usuarios, el editor de conciertos, `/catalogo`, vista móvil sin desbordamiento y compra/edición/cancelación desde la interfaz del cliente, sin errores JavaScript. El CSS y encabezado de la página principal y las tres pantallas de cuentas se compararon automáticamente contra el commit de referencia.

Los resultados JUnit, capturas y verificación privada están en `.private/implementation03/`, excluidos de Git. Las preguntas de competencia y resultados se mantienen en `docs/`, regenerados por CLI sobre una copia privada. No hay una interfaz académica publicada por la aplicación.

## Arranque y estado de Git

La base local ya está inicializada. Desde la raíz:

```sh
npm run setup
npm start
```

Si una instancia anterior estaba abierta, detén esa instancia antes de iniciar para cargar los cambios. En un clon limpio utiliza `npm run init:demo` y `npm run init:admin` antes de `npm start`. La aplicación se abre en **http://localhost:3000/** y el catálogo autorizado en **http://localhost:3000/catalogo**.

La rama activa es `master`, `origin` apunta a `https://github.com/Dylan-Daza-Celis/venta-boletos.git`, y su seguimiento y refspec de publicación apuntan a `master`. El estado previo, los archivos y los datos se respaldaron localmente; las ramas de las iteraciones anteriores se conservaron. El commit de esta entrega utiliza el mensaje solicitado: `Implementacion 03 - Integracion nativa de OWL RDFS SPARQL y razonamiento`. **No se hizo push.**

## Limitaciones

- La validación visual en Protégé/HermiT y la ejecución en Linux no se realizaron en esta sesión; se conserva el procedimiento documentado.
- Los ingresos mantienen los precios actuales, como el sistema original; no se inventan importes históricos.
- La base utiliza un solo escritor y cierre completo por modificación; no se ejecuta el cierre por búsqueda.
- El rol heredado `susuario` se conserva sin conceder permisos administrativos.
- El historial remoto anterior no se reescribió. Los archivos privados, respaldos, instalaciones y temporales siguen excluidos de los nuevos árboles de Git.
