# Arquitectura semántica

## Objetivo y alcance

Migrar el almacenamiento y las consultas de Sonora a recursos RDF, conservando las funciones y el diseño existentes. Objetivos específicos: modelar conciertos y ventas con RDFS/OWL, consultar con SPARQL, obtener inferencias reales, preservar el inventario y demostrar los requisitos académicos sin revelar información privada.

Antes, Express leía `database.xml`, reconstruía colecciones JavaScript y aplicaba búsquedas, agregaciones y escritura XML sin exclusión mutua. Ahora Express conserva la API, las sesiones y las validaciones de perfil. Un repositorio Python ejecuta consultas RDFLib, modifica los hechos explícitos y publica un nuevo snapshot inferido después de validar y persistir.

## Componentes y consistencia

La TBox canónica es `semantic/sonora.owl`. `scripts/build_ontology.py` la lee y genera `semantic/conciertos.rdf` con ejemplos sintéticos de `semantic/evaluation/academic_data.py`, sin sobrescribir el esquema ni acceder a la base activa. Las pruebas verifican isomorfismo entre el RDF completo y la unión de esa TBox con los individuos académicos. La ABox privada es `data/knowledge.ttl`. La unión de la TBox y esta ABox es el grafo explícito operativo. El cierre y la diferencia del cierre se mantienen separados en memoria.

`GraphStore.transact` mantiene un RLock durante la construcción de una copia candidata, la operación, la comprobación de integridad, un cierre OWL/RDFS y la escritura `fsync` + `os.replace`. El snapshot se publica en una sola asignación después del reemplazo. Un fallo deja intacto el estado anterior. El bloqueo de archivo del sistema operativo impide iniciar un segundo proceso escritor; no depende de borrar archivos de bloqueo después de un fallo. Las proyecciones y el segundo cierre de evaluación ya no forman parte del arranque ni de las transacciones.

Las compras y la resta de existencias ocurren en la misma transacción. Editar una compra primero devuelve su cantidad anterior dentro de la copia candidata y después descuenta la nueva. Una operación rechazada no llega al disco. Cancelar devuelve inventario, incluso después de la fecha, conservando la cancelación explícita previa. Al eliminar o promover un usuario se eliminan sus compras y solo se devuelve inventario de eventos aún no finalizados. Las compras de eventos terminados no pueden editarse ni trasladarse a otros eventos.

`disponibles` significa existencias restantes. La capacidad derivada es `vendidos + disponibles`. Editar existencias no exige que estas superen lo vendido. No se eliminan ni renombran categorías con ventas; sus IRIs permanecen estables. Los ingresos se agregan en SPARQL con precios actuales.

## Consultas

Los archivos `.rq` intervienen en las rutas originales del catálogo, búsqueda, usuarios, credenciales, compras, referencias, ventas, ingresos e inventario. Los parámetros llegan por `initBindings` como términos RDF. Las búsquedas normales operan sobre el snapshot inferido; las transacciones consultan la ABox candidata y los datos explícitos necesarios. JavaScript y Python transforman filas y realizan validaciones o aritmética transaccional, sin reconstruir las colecciones del XML.

`conciertos.rq` consulta `s:Evento` y `s:tieneParticipante`, ambos deducidos para los conciertos. La sección Próximamente filtra la clase equivalente `s:ConciertoAnunciado`. `boletos.rq` recorre la inversa inferida `s:perteneceAConcierto`. Las variantes `conciertos_explicitos.rq` y `boletos_explicitos.rq` consultan premisas almacenadas durante la validación de candidatos, sin simular ni persistir inferencias. Una búsqueda de lectura reutiliza el cierre publicado y no vuelve a ejecutar el razonador.

En el frontend, los antiguos filtros de dominio `find/filter/reduce` se sustituyen por solicitudes al backend. Las operaciones que permanecen formatean nombres, cuentan filas de presentación o paginan resultados ya consultados; no deciden qué usuarios, compras o conciertos coinciden con una búsqueda.

## Seguridad

El servicio se inicia en loopback, con un solo trabajador y un token interno de al menos 24 caracteres. Su health check también exige el token. Los identificadores de actor solo los transmite Express tras validar una sesión. El repositorio verifica el rol explícito al ejecutar cada operación. Las sesiones vuelven a leer credenciales explícitas en cada petición para reflejar eliminaciones y cambios de rol.

El recurso RDF original, restringido al administrador, usa una lista positiva. Incluye la TBox canónica y hechos públicos de conciertos, artistas, recintos y categorías; no incluye valores privados de cuentas ni compras. La TBox puede describir propiedades privadas sin exportar valores.

`semantic/service/rdf_document.py` organiza tanto el RDF académico como el recurso autorizado en ocho secciones comentadas: namespaces, ontología, clases, jerarquías, propiedades de objeto, propiedades de datos, axiomas y restricciones, e instancias por clase. Conserva los tipos explícitos y las referencias a nodos anónimos. Cada serialización se vuelve a cargar con RDFLib y se verifica con `rdflib.compare.isomorphic`; no se exporta el cierre inferido ni se altera la persistencia. El documento estático es exclusivamente un artefacto de entrega.

Se eliminaron la consola, el explorador y todos los endpoints académicos de Express y FastAPI. Los recursos de evaluación permanecen en `semantic/evaluation/`, `tests/` y `docs/`, accesibles únicamente desde herramientas de desarrollo. Sus proyecciones anónimas y sus comparaciones no se construyen durante la operación normal.

## Interfaz y catálogo

Las pantallas de acceso, perfil y registro administrativo coinciden con `aa05c28`; se mantienen el CSS y el encabezado originales de la página principal. Se retiró el formulario avanzado añadido en la iteración 02. La referencia no contenía un buscador de conciertos: se conserva un único campo sencillo de búsqueda del catálogo, sin filtros adicionales, que envía `q` al backend. Los controles originales de usuarios y compras conservan su presentación y consultan SPARQL.

`/catalogo` vuelve a ser un catálogo de tarjetas para administradores. Una plantilla HTML utiliza los mismos estilos y muestra conciertos, anuncios, categorías y compras autorizadas. El apartado original «Eventos actuales» incluye los conciertos no anunciados, como la vista XSLT de referencia; las secciones temporales de la página principal sí distinguen actuales y terminados. No se carga ni transforma XML/XSLT en ejecución.

## Razonamiento

Se utiliza `DeductiveClosure(RDFS_OWLRL_Semantics, rdfs_closure=True, axiomatic_triples=False, datatype_axioms=False)`. La semántica combinada ejecuta efectivamente las reglas RDFS y OWL 2 RL. Se expande una copia nueva al arrancar y después de cualquier cambio, de modo que las inferencias obsoletas desaparezcan al retirar sus premisas.

La autorización no depende de tipos inferidos. El supuesto de mundo abierto tampoco garantiza datos operativos completos: la aplicación verifica referencias, campos, fechas, roles, inventario y contradicciones de clases disjuntas. Las diferencias entre grafos se comprueban en pruebas y evidencias CLI, sin insertar resultados esperados en la ABox ni mostrarlos al usuario final.

Referencias técnicas consultadas: [OWL-RL: DeductiveClosure](https://owl-rl.readthedocs.io/en/latest/stubs/owlrl.DeductiveClosure.html), [semántica combinada](https://owl-rl.readthedocs.io/en/latest/OWLRL.html), [SPARQL con RDFLib](https://rdflib.readthedocs.io/en/stable/intro_to_sparql/) y [ciclo de vida FastAPI](https://fastapi.tiangolo.com/advanced/events/).
