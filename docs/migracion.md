# Migración de XML a RDF

> Registro de la migración histórica. En la implementación 04 se verificó que todos los hechos originales están en RDF y se archivaron los XML fuera de `data/`, en `.private/xml-archive/`. La operación normal solo utiliza Turtle y la ontología canónica. Consulta la [verificación definitiva](implementacion-04.md).

## Estado inicial

La copia local y `master` compartían el commit `e63fd542f2e784aff5f1322fa68f0c1d297100b5`. Se encontró la rama `feature/owl-reasoner`, con cambios locales de servidor y frontend, además de eliminaciones ya preparadas de XML, dependencias y logs. Antes de editar se guardaron los archivos, el estado Git y ambos diffs en `.private/initial/`, excluido de Git. La implementación trabaja en `feature/web-semantica-owl` y conserva esos cambios como punto de partida.

El análisis identificó `readDatabase/writeDatabase/collection/saveCollection` como persistencia XML; `usersOf/userDetails/userById` como búsquedas de cuentas; `purchasesFor/soldByTicket` y los reportes como consultas y agregaciones JavaScript; `validateItem/removeUserPurchases` como reglas mezcladas con persistencia; y `publicItem/publicPurchase/eventHasPassed` como transformación y estado. Esas responsabilidades están ahora en el cliente semántico, el repositorio SPARQL y las validaciones transaccionales. Se conservaron las validaciones personales y scrypt existentes en `src/auth-validation.js`.

## Ejecución y resultado local

```sh
npm run migrate -- --source RUTA_DEL_XML_HISTORICO --output data/knowledge.ttl
```

El script independiente `scripts/migrate_xml_to_rdf.py` lee XML únicamente cuando se invoca explícitamente. `scripts/verify_migration.py` realiza la auditoría histórica en un directorio temporal. Ninguno se importa ni ejecuta desde los servidores. El resultado de la migración original fue:

| Entidad | XML | RDF migrado |
| --- | ---: | ---: |
| Conciertos | 13 | 13 |
| Categorías | 34 | 34 |
| Compras | 33 | 33 |
| Usuarios | 20 | 20 |
| Artistas | nombres de concierto | 12 |
| Recintos | nombres de concierto | 6 |

La ABox tiene 1,067 tripletas explícitas y 118 individuos del dominio. No se inventó la compra número 34 sugerida como referencia en el enunciado: el XML local contiene 33. No se encontraron referencias inválidas durante la migración.

Los identificadores originales de conciertos, compras y usuarios se conservan en `s:id`, con IRIs escapadas de la forma `s:concierto_<id>`. Artistas y recintos comparten identidad determinista por tipo y nombre normalizado. Las categorías reciben un hash determinista del concierto y tipo; al editarlas, el frontend conserva su `id`. Cambiar el artista o recinto asociado selecciona otra entidad identificada por ese nombre, sin modificar la identidad de los recursos compartidos.

Los valores actuales de `boletos/boleto` prevalecen. `ticketTipo/ticketPrecio/ticketDisponibles` se preservan como propiedades heredadas de evidencia, sin sumarse al inventario. Las discrepancias se anotan en el reporte privado. Las compras históricas no vuelven a descontarse. Los hashes se copian literalmente, sin recuperar contraseñas.

Existe una cuenta con el rol heredado `susuario`: se conserva ese valor y el tipo `Usuario`, sin promoción a administrador. El reporte registra la anomalía para revisión. No se normaliza silenciosamente.

Fechas, horas, cantidades, precios y booleanos utilizan tipos XSD. Las horas vacías de anuncios representan ausencia de horario confirmado; se omiten como literales `xsd:time`. Las fechas de compra sin zona, si existen, se interpretan en `SONORA_TIMEZONE` y producen advertencia. `s:inicio` expresa fecha y hora local con desplazamiento para comparar correctamente en SPARQL.

## Repetición, errores y respaldo

La migración guarda `data/migration-report.json` con conteos originales y migrados, SHA-256 de fuente y resultado, campos heredados, advertencias y errores. El reporte es privado. El respaldo XML exacto está en `data/backups/database.<hash>.xml`.

Repetir la misma migración sin cambios devuelve `already_migrated` y no toca el archivo. Si la base cambió, el script se detiene. `--output` permite otra ruta. El parámetro explícito `--force` autoriza reemplazar una base inactiva, y el bloqueo de escritor sigue impidiendo reemplazar una base activa. No se utilizó ese parámetro para la base del usuario.

Los campos XML desconocidos, identificadores duplicados o referencias inválidas detienen la publicación para evitar pérdida silenciosa. La validación y el razonamiento completos se realizan en una base temporal antes de escribir el destino. El fallo conserva el estado anterior y genera reporte.

Los datos reales, respaldos y hashes no se incorporan a commits nuevos. El historial anterior no se modifica; requiere una revisión independiente de exposición y rotación de credenciales.
