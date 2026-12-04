# Entrega de la migración semántica

> Registro histórico de la implementación 02. La interfaz y el estado operativo vigentes se describen en [Implementación 03](implementacion-03.md); las pantallas académicas enumeradas en este registro fueron retiradas.

Implementación realizada en `feature/web-semantica-owl`, sobre el commit local de `master` `e63fd542f2e784aff5f1322fa68f0c1d297100b5`. No se hizo merge ni push.

Se conservaron e incorporaron las pantallas locales de acceso, perfil y registro administrativo sin cambiar su contenido; son necesarias para reproducir el registro completo en un clon limpio. La interfaz principal y el servidor parten de los cambios locales existentes. El respaldo de archivos, estado de Git y diffs originales está en `.private/initial/`, excluido de Git.

El primer commit local es `0a1fc61` (persistencia RDF, SPARQL y razonamiento OWL-RL transaccional). El segundo integra interfaz, módulo académico, pruebas web y documentación; consulta su identificador con `git log -2 --oneline`.

## Archivos creados

- `.env.example`.
- `.gitignore`.
- `README.md`.
- `data/seed/demo.ttl`.
- `docs/arquitectura-semantica.md`.
- `docs/diseno-ontologico.md`.
- `docs/entrega.md`.
- `docs/evidencias-validacion.md`.
- `docs/migracion.md`.
- `docs/preguntas-competencia.md`.
- `docs/protege.md`.
- `docs/resultados-semanticos.json`.
- `public/semantica.css`.
- `public/semantica.html`.
- `public/semantica.js`.
- `pytest.ini`.
- `requirements-dev.txt`.
- `requirements.lock.txt`.
- `requirements.txt`.
- `scripts/build_ontology.py`.
- `scripts/collect_evidence.py`.
- `scripts/init_data.py`.
- `scripts/migrate_xml_to_rdf.py`.
- `scripts/python.js`.
- `scripts/runtime.js`.
- `scripts/setup.js`.
- `scripts/start.js`.
- `semantic/queries/administrador_existe.rq`.
- `semantic/queries/boletos.rq`.
- `semantic/queries/compras.rq`.
- `semantic/queries/conciertos.rq`.
- `semantic/queries/credenciales.rq`.
- `semantic/queries/entidad_por_nombre.rq`.
- `semantic/queries/estadisticas.rq`.
- `semantic/queries/existe.rq`.
- `semantic/queries/inconsistencia.rq`.
- `semantic/queries/integridad.rq`.
- `semantic/queries/jerarquia.rq`.
- `semantic/queries/preguntas_competencia/pc01.rq`.
- `semantic/queries/preguntas_competencia/pc02.rq`.
- `semantic/queries/preguntas_competencia/pc03.rq`.
- `semantic/queries/preguntas_competencia/pc04.rq`.
- `semantic/queries/preguntas_competencia/pc05.rq`.
- `semantic/queries/preguntas_competencia/pc06.rq`.
- `semantic/queries/preguntas_competencia/pc07.rq`.
- `semantic/queries/preguntas_competencia/pc08.rq`.
- `semantic/queries/preguntas_competencia/pc09.rq`.
- `semantic/queries/preguntas_competencia/pc10.rq`.
- `semantic/queries/preguntas_competencia/pc11.rq`.
- `semantic/queries/preguntas_competencia/pc12.rq`.
- `semantic/queries/preguntas_competencia/pc13.rq`.
- `semantic/queries/preguntas_competencia/pc14.rq`.
- `semantic/queries/preguntas_competencia/pc15.rq`.
- `semantic/queries/propiedades.rq`.
- `semantic/queries/proyeccion_compras.rq`.
- `semantic/queries/proyeccion_usuarios.rq`.
- `semantic/queries/publico.rq`.
- `semantic/queries/recurso.rq`.
- `semantic/queries/restricciones.rq`.
- `semantic/queries/resumen_ventas.rq`.
- `semantic/queries/usuario_duplicado.rq`.
- `semantic/queries/usuarios.rq`.
- `semantic/queries/usuarios_conteo.rq`.
- `semantic/queries/ventas_concierto.rq`.
- `semantic/service/__init__.py`.
- `semantic/service/academic.py`.
- `semantic/service/graph_store.py`.
- `semantic/service/main.py`.
- `semantic/service/queries.py`.
- `semantic/service/query_worker.py`.
- `semantic/service/reasoner.py`.
- `semantic/service/repository.py`.
- `semantic/service/run.py`.
- `semantic/service/validation.py`.
- `semantic/service/vocabulary.py`.
- `semantic/sonora.owl`.
- `src/app.js`.
- `src/auth-validation.js`.
- `src/semantic-client.js`.
- `tests/conftest.py`.
- `tests/test_api.py`.
- `tests/test_browser.py`.
- `tests/test_frontend.py`.
- `tests/test_initialization.py`.
- `tests/test_integrity.py`.
- `tests/test_migration.py`.
- `tests/test_ontology.py`.
- `tests/test_reasoner.py`.
- `tests/test_sparql.py`.

## Archivos modificados

- `package-lock.json`.
- `package.json`.
- `public/admin-register.html`.
- `public/index.html`.
- `public/login.html`.
- `public/profile.html`.
- `semantic/conciertos.rdf`.
- `server.js`.

## Archivos retirados del seguimiento

- `node_modules/`: 672 archivos anteriormente versionados. Se conserva la instalación local.
- `data/database.xml`: retirado de Git; la copia local se conserva y está excluida por `.gitignore`.
- `server-test-error.log`: retirado de Git; la copia local se conserva y está excluida por `.gitignore`.
- `server-test.log`: retirado de Git; la copia local se conserva y está excluida por `.gitignore`.

`schema/database.xsd` y `views/database.xsl` se conservan como referencia histórica y no participan en la ejecución.

## Resultado operativo

La ABox privada contiene 13 conciertos, 34 categorías, 33 compras, 20 usuarios, 12 artistas y 6 recintos, con 1,067 tripletas. La TBox tiene 11 clases nombradas, 10 propiedades de objeto, 31 propiedades de datos y 356 tripletas. El cierre agrega 3,932 tripletas a las 1,423 explícitas.

**40 pruebas pasaron** en la suite final, incluido Chrome y la inicialización de un clon limpio. `npm run setup` también terminó correctamente y npm informó cero vulnerabilidades.

Aplicación: `http://localhost:3000/`. Módulo académico: `http://localhost:3000/semantica.html`, con sesión administrativa. Para iniciar la base ya migrada: `npm start`. Los procesos de verificación se detuvieron al terminar.

Validaciones pendientes: revisión visual en Protégé/HermiT y ejecución en Linux. Limitaciones: ingresos a precios actuales, un solo escritor, costo del cierre completo, rol heredado `susuario` y exposición histórica de datos que requiere revisión/rotación de credenciales.

Los datos reales y las pruebas destructivas permanecen separados: XML, Turtle operativo, respaldos, registros y resultados temporales no se incorporaron a los commits. Consulta [evidencias](evidencias-validacion.md), [migración](migracion.md) y [diseño ontológico](diseno-ontologico.md).
