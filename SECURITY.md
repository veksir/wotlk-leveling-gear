# Seguridad

## Versiones soportadas

La rama `main` es la única versión soportada. Las releases anteriores no reciben parches de seguridad.

## Reportar una vulnerabilidad

No abras una issue pública para vulnerabilidades de seguridad.

Usa el reporte privado de GitHub:

https://github.com/veksir/wotlk-leveling-gear/security/advisories/new

Incluye:

- Descripción del problema y vector de ataque.
- Versión o commit afectado.
- Pasos de reproducción.
- Impacto esperado.
- Mitigación sugerida, si la tienes.

## Alcance

Entran en alcance:

- XSS o inyección en la página.
- Manipulación de `localStorage` o del hash `#eq=`.
- Dependencias externas sin integridad.
- Scripts de descarga o pipeline que puedan escribir fuera del repositorio.
- Exposición de datos privados o secretos.

No entran en alcance:

- Errores de datos de objetos sin impacto de seguridad.
- Problemas que requieran acceso físico al dispositivo.
- Ataques de denegación de servicio contra GitHub o EVOWOW.
