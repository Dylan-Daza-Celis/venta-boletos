# Evidencias de validación

> Evidencias históricas de la implementación 02. Para la integración nativa vigente y sus pruebas consulta [Implementación 03](implementacion-03.md). El módulo académico mostrado en esta ejecución histórica ya no forma parte de la aplicación.

Ejecución realizada el **3 de diciembre de 2026**, en Windows, con Node.js 18.20.8 y Python 3.11.15. Las pruebas de mutación utilizaron bases sintéticas temporales; la base del usuario solo se leyó para verificar la migración.

## Resultado de pruebas

Comando final ejecutado:

```sh
npm test -- --basetemp=.private/pytest-final --tb=short --junitxml=.private/tests-final.xml
```

Resultado real: **40 passed in 239.05s**, sin fallos, errores ni omisiones. El informe JUnit se conserva localmente en `.private/tests-final.xml`, excluido de Git.

| Grupo | Evidencia cubierta |
| --- | --- |
| Ontología | RDF/XML y Turtle válidos, clases, propiedades, dominio y rango, jerarquía, restricciones e isomorfismo OWL/RDFS |
| Migración | Conteos, identificadores, hash scrypt, inventario restante, campos heredados, respaldo, idempotencia y rechazo de referencias inválidas |
| Inferencia | Subclases, jerarquía transitiva, subpropiedad, inversa, equivalencia con hasValue, retirada de inferencias obsoletas y actualización desde el repositorio |
| SPARQL | Las 15 preguntas, filtros combinados, agregaciones, búsqueda parametrizada, inyección, LIMIT/OFFSET y diferencia entre grafos |
| Integridad | Compra, edición, traslado de categoría, cancelación, eliminación/promoción de usuarios, precios actuales, persistencia, rollback y exclusión de escritores |
| Concurrencia | Dos compradores disputan la última existencia: una compra tiene éxito y otra se rechaza, sin inventario negativo |
| Autorización | Scrypt, registro, perfil, roles explícitos, propiedad de compras y denegación de privilegios por tipos OWL |
| Consola y privacidad | SELECT/ASK/CONSTRUCT/DESCRIBE, bloqueo por álgebra de SERVICE/FROM/updates/funciones externas, límite de 200 resultados y terminación del proceso por timeout |
| API | Rutas REST completas, reportes, exportaciones parseables, bloqueo de directorios privados y rutas manipuladas |
| Arranque | Health check, dos servicios, cierre, rechazo de un segundo escritor y conservación de la instancia existente ante otro intento de arranque |
| Inicialización | Seed de clon limpio, primer administrador sin contraseña fija, scrypt compatible y rechazo de reinicialización |
| Navegador | Acceso, catálogo, filtro de conciertos y usuarios, editor, módulo académico, consultas, demostración, rechazo de updates y ancho móvil sin desbordamiento |
| JavaScript | Comprobación sintáctica de todas las páginas originales y módulos nuevos |

La primera tanda detectó tres fallos de implementación —colisión del binding `name`, codificación del subproceso DESCRIBE en Windows y manejo de un bloqueo existente— que se corrigieron y volvieron a probar. Un selector de la prueba del formulario de acceso también se corrigió para reconocer su botón de envío implícito. La suite final anterior incluye todas las correcciones.

## Instalación y dependencias

Se ejecutó `npm run setup`: `npm ci` terminó correctamente y pip confirmó las versiones fijadas en `requirements.lock.txt`. Express se actualizó a **4.22.3** dentro de la misma serie principal. La auditoría npm posterior informó **0 vulnerabilidades**.

La prueba opcional de navegador utilizó Playwright 1.57.0 y Chrome ya instalado, sin descargar un navegador adicional. Las capturas son de datos sintéticos, por lo que sus conteos difieren de la migración real:

- `.private/catalogo-desktop.png`.
- `.private/semantica-desktop.png`.
- `.private/semantica-mobile.png`.

## Migración real y grafos

| Medida | Valor real |
| --- | ---: |
| Conciertos | 13 |
| Categorías de boletos | 34 |
| Compras | 33 |
| Usuarios | 20 |
| Artistas | 12 |
| Recintos | 6 |
| Individuos del dominio | 118 |
| Clases nombradas | 11 |
| Propiedades de objeto | 10 |
| Propiedades de datos | 31 |
| Tripletas ABox explícitas | 1,067 |
| Tripletas TBox | 356 |
| Unión explícita | 1,423 |
| Tripletas nuevas deducidas | 3,932 |
| Grafo expandido | 5,355 |
| Inferencias del dominio | 147 |
| Tripletas auxiliares deducidas | 3,785 |

El reporte de migración contiene **0 referencias inválidas**, **39 campos heredados** conservados y **2 advertencias**: un rol heredado y una discrepancia entre inventario actual y datos heredados. Los SHA-256 del XML y de la base Turtle coincidieron con los registrados al terminar la migración: las pruebas no modificaron esos datos.

Una comprobación adicional inició los dos servicios con la base real migrada en **http://localhost:3000/**. `GET /api/conciertos` devolvió los 13 conciertos, `GET /api/auth/me` devolvió null sin sesión y el acceso a `/data/knowledge.ttl` devolvió 404. Después se cerraron ambos procesos y se comprobó nuevamente que los SHA-256 del XML y Turtle permanecían idénticos. El resultado local está en `.private/local-smoke.json`.

El tiempo de razonamiento medido durante la generación de evidencias fue **5,239.941 ms** para el grafo privado. Varía por carga y tamaño; se calcula de nuevo en cada publicación. Cada transacción también prepara y razona la proyección académica antes de publicar.

## Inferencias reales

La misma consulta se ejecutó sobre la proyección explícita y su cierre académico. Las filas proceden de RDFLib y owlrl, sin insertar los resultados manualmente:

| Demostración | Sin inferencias | Con inferencias |
| --- | ---: | ---: |
| Eventos por participante e intérprete | 0 | 13 |
| ConciertoAnunciado por equivalencia | 0 | 2 |
| Compras por inversa realizaCompra | 0 | 33 |
| Personas por jerarquía de usuarios | 0 | 20 |
| Boletos por inversa perteneceAConcierto | 0 | 34 |
| Eventos por tipo inferido Evento | 0 | 13 |

Por ejemplo, `SELECT DISTINCT ?evento ?nombre WHERE { ?evento a s:Evento; s:nombre ?nombre }` produjo 13 filas con razonamiento y ninguna sin él. La consulta no utiliza una ruta de subclases que pueda sustituir al motor.

Las consultas de ventas, ingresos y precios promedio produjeron una fila por concierto: **13 filas**. La consulta de categorías con presupuesto máximo 1000 produjo **11 filas**. La consulta de conciertos sin compras registradas produjo **2 filas**. Las consultas completas y resultados por pregunta están en [preguntas de competencia](preguntas-competencia.md) y [resultados estructurados](resultados-semanticos.json).

## Límites y validaciones pendientes

- **Protégé:** sintaxis y axiomas comprobados automáticamente; validación visual y ejecución externa de HermiT pendientes. Se incluye el [procedimiento de evaluación](protege.md).
- **Linux:** instalador y arranque utilizan rutas y procesos multiplataforma; no se ejecutó una máquina Linux en esta sesión.
- **Ingresos históricos:** se usan precios actuales, como en la aplicación anterior. No se reconstruyen importes históricos inexistentes.
- **Escala:** un solo escritor y reconstrucción del cierre en memoria. El costo por transacción crece con el grafo.
- **OWL:** el perfil OWL 2 RL y el supuesto de mundo abierto no sustituyen validación operativa ni implican completitud de OWL 2 DL.
- **Datos heredados:** el rol `susuario` sigue registrado y requiere revisión; no concede acceso administrativo.
- **Historial Git:** los datos privados antiguos siguen presentes en la historia previa. No se hizo reescritura remota; corresponde revisar la exposición y rotar credenciales afectadas.
