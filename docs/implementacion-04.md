# Implementación 04 · Verificación definitiva de la migración semántica

Verificación realizada el 3 de diciembre de 2026 en Windows. Referencia original: `aa05c288999a029637cc894fed828f24515aed1c`. Estado inspeccionado: `baa2f30`, implementación 03, rama `master`.

La arquitectura semántica y el catálogo nativo de la implementación 03 ya estaban integrados. Esta iteración comprobó su ejecución, retiró físicamente los XML de `data/` después de auditar su contenido y añadió una prueba que reinicia ambos servicios después de cada operación de escritura. No se añadieron pantallas, filtros ni funcionalidades comerciales.

## 1. ¿En qué archivo se almacenan ahora los datos?

`data/knowledge.ttl` contiene los individuos RDF de conciertos, categorías, compras, usuarios, artistas y recintos, con sus atributos y relaciones. El esquema y esos individuos forman una única base de conocimiento operativa.

`semantic/service/graph_store.py` carga ese Turtle, gestiona el bloqueo del escritor y persiste los cambios. `semantic/service/repository.py` realiza las consultas y modifica directamente las tripletas del grafo candidato. `GraphStore.transact()` valida el candidato, calcula su cierre y escribe mediante `fsync` y reemplazo atómico; únicamente después publica el nuevo snapshot. Las compras y el inventario cambian en la misma transacción. Ni Express ni FastAPI leen o escriben la antigua base XML.

El SHA-256 del Turtle activo permaneció igual antes y después de las pruebas:

```text
13c4d20aff72947e77748773e5b8e088ca4b6a69fabf9c4df2c36816e577558d
```

## 2. ¿Qué archivo contiene la ontología OWL?

`semantic/sonora.owl` es el esquema canónico OWL/RDFS. `semantic/conciertos.rdf` conserva su serialización sincronizada; no es otra base de datos de usuarios o compras. `GraphStore` une la ontología con los individuos al cargar y validar el conocimiento.

Se conservaron las clases, jerarquías RDFS, propiedades, dominios, rangos, inversas, disyunciones y equivalencia OWL existentes. Las pruebas ontológicas verifican su coherencia y el uso de restricciones. No se agregaron individuos ficticios al archivo activo.

## 3. ¿Qué archivo o componente ejecuta SPARQL?

`semantic/service/queries.py` prepara los archivos `.rq` y ejecuta `Graph.query()` de RDFLib. `semantic/service/repository.py` selecciona las consultas y devuelve el contrato JSON de Sonora. Los parámetros se convierten a términos RDF y se pasan con `initBindings`; la paginación admite únicamente enteros validados.

| Función existente | Consultas utilizadas |
| --- | --- |
| Buscador principal, conciertos y clasificación temporal | `conciertos.rq` |
| Categorías y disponibilidad | `boletos.rq` |
| Autenticación | `credenciales.rq`; scrypt se valida en `src/auth-validation.js` |
| Usuarios, búsqueda y paginación | `usuarios.rq`, `usuarios_conteo.rq`, `usuario_duplicado.rq` |
| Historial y filtro de compras | `compras.rq` |
| Reportes originales | `ventas_concierto.rq`, `resumen_ventas.rq` |
| Catálogo | Reutiliza conciertos, categorías y compras del repositorio |
| Recurso RDF autorizado original | `publico.rq` mediante `semantic/service/public_model.py` |
| Validación de escrituras | `conciertos_explicitos.rq`, `boletos_explicitos.rq`, `existe.rq`, `integridad.rq`, `inconsistencia.rq` |

Los archivos están en `semantic/queries/`. La prueba de Chrome verifica que el buscador original envía `q` a `/api/conciertos` y muestra la respuesta del backend. Las pruebas parametrizadas incluyen términos con intentos de inyección. Las consultas de dominio no se sustituyen por filtros locales del frontend.

## 4. ¿Qué archivo o componente ejecuta el razonador?

`semantic/service/reasoner.py` ejecuta `owlrl.DeductiveClosure(RDFS_OWLRL_Semantics)` sobre la unión de la ontología y los individuos. `GraphStore.build()` lo invoca al abrir la base y al validar cada modificación candidata. Las búsquedas reutilizan el snapshot inferido; no recalculan el cierre por lectura. Los hechos explícitos, el grafo inferido y la diferencia permanecen separados en memoria; solo los hechos primarios se escriben en Turtle.

Evidencia automatizada:

- `tests/test_reasoner.py` comprueba inferencias RDFS de clases y propiedades, inversas OWL y la clase equivalente `ConciertoAnunciado`, además de retirar inferencias obsoletas.
- `test_normal_catalog_search_needs_inferred_events_and_participants` ejecuta las consultas de producción: los eventos y categorías se recuperan con el cierre y desaparecen al consultar únicamente los hechos explícitos; también comprueba el efecto de la clasificación equivalente en próximos eventos.
- `test_reasoner_runs_once_per_change_and_never_for_read_queries` registra cero llamadas adicionales durante búsquedas y una al editar un concierto; comprueba que desaparece su clasificación anunciada anterior.
- `test_application_rebuilds_announcement_inference_and_preserves_related_ids` verifica la actualización automática sin cambiar los identificadores del artista o recinto.

Estos controles se ejecutan en pruebas, sin botones, estadísticas ni detalles semánticos en las pantallas de Sonora.

## 5. ¿Qué provocaba el error del catálogo?

La implementación histórica `a608e5b` redirigía `/catalogo` a `/semantica.html#consultas`. Su ruta `/semantica.html` usaba `sendFile()` para abrir `public/semantica.html`; al retirar ese archivo, esa ruta producía el ENOENT indicado.

La inspección inicial de esta iteración no encontró servicios escuchando en 3000 ni 8001, por lo que no se atribuye el incidente a un proceso antiguo observado. El código local recibido ya tenía el reemplazo nativo de la implementación 03. Se revisaron sus rutas y se verificó su funcionamiento con procesos nuevos.

## 6. ¿Cómo fue corregido?

Se conservó la corrección existente en `src/app.js`: `/catalogo` solicita datos al backend semántico y devuelve `renderCatalog()` de `views/catalogo.js`. `public/catalogo.css` mantiene la presentación de `views/database.xsl` del commit base, sin ejecutar una transformación XSLT.

El catálogo conserva sus permisos: un visitante se redirige al acceso, un cliente no recibe permiso administrativo y un administrador autorizado obtiene HTTP 200. No incluye contraseñas ni hashes. La prueba aislada volvió a obtener HTTP 200, y Chrome verificó el catálogo, las compras autorizadas y la presentación móvil. `/semantica.html` devuelve 404. No hay referencias activas a ese módulo en los servidores, plantillas o frontend.

## 7. ¿Funciona la aplicación sin database.xml?

Sí. Se verificó en dos entornos:

1. Una copia aislada del código y de los 1,073 hechos RDF reales. Se copió el XML histórico, se respaldó fuera de la aplicación, se verificó su hash y se retiró antes del primer arranque. El servicio Python confirmó que cargaba el código de la copia. Express y Python arrancaron once veces, con login, catálogo, búsqueda, reportes y las diez escrituras descritas abajo. No se regeneró `database.xml`.
2. La aplicación local real, después de retirar los XML de `data/`. Se ejecutó `scripts/start.js`, la misma entrada de `npm start`, con los puertos predeterminados. Sirvió `/` con HTTP 200, devolvió 13 conciertos, una búsqueda sin coincidencias devolvió cero resultados, `/semantica.html` y el acceso directo a los datos privados devolvieron 404 y `/catalogo` sin sesión redirigió al acceso con HTTP 302. No cambió el hash del RDF ni reapareció el XML. Los procesos iniciados para esta comprobación se detuvieron al terminar.

`scripts/migrate_xml_to_rdf.py` permanece exclusivamente como herramienta histórica independiente. Su CLI exige `--source` explícito. `scripts/verify_migration.py` realiza la auditoría histórica en un directorio temporal y verifica que el RDF auditado no cambie; el informe no puede sobrescribir ninguno de los archivos de entrada. Ninguno de estos scripts se invoca desde el arranque.

## 8. ¿Qué operaciones CRUD fueron probadas?

`tests/test_xml_independence.py` realizó por HTTP las siguientes escrituras en la copia aislada. Después de **cada operación** comprobó un cambio en el archivo Turtle, detuvo ambos servicios, los inició nuevamente, volvió a iniciar sesión y comprobó el resultado persistido:

| Operación | Comprobación después del reinicio |
| --- | --- |
| Registrar cliente | Acceso con la cuenta recién registrada |
| Registrar administrador | Acceso y rol administrativo persistidos |
| Modificar perfil | Nombre actualizado |
| Crear concierto | Concierto consultable con sus categorías |
| Modificar concierto | Existencias actualizadas a 15 |
| Comprar boletos | Compra de 2 persistida, inventario 13 y relaciones RDF con usuario y concierto |
| Modificar compra | Cantidad 3 persistida, inventario 12 |
| Cancelar compra | Compra ausente e inventario restituido a 15 |
| Eliminar concierto de prueba | Consulta devuelve 404 |
| Eliminar usuario de prueba | Consulta devuelve 404 |

También se comprobó el reporte del concierto temporal: tres boletos, ingresos de 376.50. Cada reinicio conservó todos los hechos originales de la copia y el respaldo XML intacto. La cuenta de verificación y los registros de escritura se crearon exclusivamente en el directorio temporal; los datos activos no recibieron esas altas, cambios o bajas.

Las pruebas de integridad adicionales verifican concurrencia al comprar el último boleto —solo una compra tiene éxito—, rechazo de sobreventa, rollback ante fallo de disco, exclusión de un segundo escritor, permisos explícitos y protección de conciertos o categorías que ya tienen compras.

## 9. ¿Se conservaron todos los registros?

Sí. Antes de retirar XML se comparó una normalización independiente del archivo histórico con el RDF actual: **1,067 tripletas originales, cero faltantes y cero referencias inválidas**. La comparación incluye identificadores, atributos, hashes de contraseñas, imágenes, precios, fechas, existencias y relaciones; no depende únicamente del número de registros. Una prueba adicional elimina un atributo conservando el número de conciertos y confirma que el auditor detecta la pérdida.

| Entidad | XML histórico | RDF actual |
| --- | ---: | ---: |
| Conciertos | 13 | 13 |
| Categorías | 34 | 34 |
| Compras | 33 | 33 |
| Usuarios | 20 | 21 |
| Artistas / recintos normalizados | Derivados de conciertos | 12 / 6 |

El usuario adicional y sus seis hechos RDF ya existían antes de esta iteración; se conservaron. El RDF activo contiene 1,073 tripletas y su hash no cambió durante el trabajo.

Los dos XML encontrados bajo `data/` se copiaron y verificaron antes de retirar sus originales. El respaldo principal es `.private/xml-archive/a4e4a5b06bc21594-database.xml`; `manifest.json` conserva las rutas y los hashes. El SHA-256 del XML histórico es:

```text
a4e4a5b06bc21594a68607a64d387ea3ad106b690cecf6d54039aef804a5c832
```

Los respaldos, los datos reales y los resultados detallados permanecen privados y excluidos de Git. No quedan archivos XML en `data/`.

## 10. ¿Cuáles son los comandos exactos para ejecutar la aplicación?

Desde PowerShell:

```powershell
Set-Location -LiteralPath 'C:\Users\d_cel\Desktop\WEB SEMANTICA\proyecto'
npm start
```

Sonora: `http://localhost:3000/`. Catálogo administrativo: `http://localhost:3000/catalogo`. El comando inicia automáticamente Python/FastAPI en loopback y Express. Los datos locales ya están migrados; no se debe volver a migrar ni inicializar una base de demostración para arrancar esta copia.

Si faltan dependencias en otra instalación, ejecutar antes `npm run setup`. En un clon sin los datos privados se mantiene el procedimiento separado de inicialización documentado en el README.

Auditoría histórica de solo lectura, independiente del arranque:

```powershell
node scripts/python.js scripts/verify_migration.py --source .private/xml-archive/a4e4a5b06bc21594-database.xml --knowledge data/knowledge.ttl --report .private/implementation04/migration-verification.json
```

## Evidencia de pruebas

La prueba definitiva se ejecutó con:

```powershell
npm test -- tests/test_xml_independence.py --basetemp=.private/implementation04/pytest-independence --tb=short --junitxml=.private/implementation04/independence-results.xml
```

Resultado: **1 passed in 355.09s**, cero fallos, errores u omisiones. Su informe registra diez escrituras verificadas y once arranques de ambos servicios.

La regresión restante se ejecutó por separado para no repetir esos once arranques:

```powershell
npm test -- --ignore=tests/test_xml_independence.py --basetemp=.private/implementation04/pytest-regression --tb=short --junitxml=.private/implementation04/regression-results.xml
```

Resultado de regresión: **46 pruebas satisfactorias**, cero fallos, errores u omisiones; duración JUnit **204.630 s**. Incluye la prueba de Chrome, API, inventario, concurrencia, inferencias, búsquedas parametrizadas y conservación de la interfaz original.

En total, **47 pruebas distintas satisfactorias** en las dos ejecuciones. El [resumen de evidencia](implementacion-04-evidencia.json) contiene las cifras verificadas y los resultados agregados, sin credenciales ni datos personales. Las fuentes privadas son `migration-verification.json`, `xml-retirement.json`, `current-application-smoke.json`, los dos JUnit y `pytest-independence/**/independence-report.json`, dentro de `.private/implementation04/`.

## Cambios y límites de la entrega

- Nuevos: `scripts/verify_migration.py`, `tests/test_xml_independence.py`, este informe y su resumen de evidencia JSON.
- Actualizados: el CLI del migrador, `tests/test_migration.py`, README y documentación histórica.
- Retirados del directorio operativo: `data/database.xml` y su copia XML bajo `data/backups/`, conservados en el archivo privado.
- Conservados sin rediseño: frontend, plantilla del catálogo, esquema canónico, consultas, repositorio, razonador y persistencia semántica funcionales de la implementación 03.

La validación se realizó en Windows con RDFLib/OWL-RL y Chrome. No se ejecutó Protégé/HermiT ni se comprobó otro sistema operativo. Se mantiene el modelo de un único escritor y los precios actuales para reportes, como en el sistema original.

La rama y el seguimiento permanecen en `master`, con `origin` en `Dylan-Daza-Celis/venta-boletos`. No se hizo push.
