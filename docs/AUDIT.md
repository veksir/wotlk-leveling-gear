# Auditoría técnica y funcional

Snapshot: 2026-12-21, sobre `HEAD 45033a9`.

Este documento resume la auditoría. La fuente de verdad del trabajo pendiente son las issues de GitHub y el índice [#50](https://github.com/veksir/wotlk-leveling-gear/issues/50).

## Veredicto

La herramienta es funcional y cubre 10 clases, 31 especialidades, niveles 1–80, ambas facciones, ES/EN, BiS por fase, ruta de mejoras, emblemas, PvP, gemas, encantamientos, botín e import/export. No está al 100 % por problemas de corrección, cobertura BiS y reproducibilidad del proyecto.

## Baseline verificado

- Suite: **21/21**.
- Referencia T10: **495/518 aciertos, 436 exactos**; `--min=497` falla.
- HTML: **2,80 MB** con **1.231 iconos**.
- Dataset: **24.265 objetos**, 31 especialidades, 51 mazmorras y 22 bandas.

## Hallazgos críticos

- **Armas inválidas por slot:** `mainhand`/`offhand` y Titan's Grip no se validan. Issue [#8](https://github.com/veksir/wotlk-leveling-gear/issues/8).
- **Importación sin validar:** texto, hash y WowSims aceptan slot, nivel o especialidad incorrectos. Issue [#9](https://github.com/veksir/wotlk-leveling-gear/issues/9).
- **Editor sin filtrar:** candidatos inválidos o por encima del nivel. Issue [#10](https://github.com/veksir/wotlk-leveling-gear/issues/10).
- **Familias únicas:** Tu ruta puede recomendar una segunda Ashen Band. Issue [#11](https://github.com/veksir/wotlk-leveling-gear/issues/11).
- **Profesión mal explicada:** el buscador dice “sin stats” cuando falta la profesión. Issue [#12](https://github.com/veksir/wotlk-leveling-gear/issues/12).
- **Pesos inconsistentes:** el panel muestra pesos que el motor no usa por debajo de 80. Issue [#13](https://github.com/veksir/wotlk-leveling-gear/issues/13).
- **XSS de defensa en profundidad:** `wOverride` se inserta sin escapar. Issue [#14](https://github.com/veksir/wotlk-leveling-gear/issues/14).
- **Dependencia externa:** `power.js` de EVOWOW sin SRI/CSP. Issue [#15](https://github.com/veksir/wotlk-leveling-gear/issues/15).

## Pipeline y datos

- CI versionado, actualizado a actions v7 y en verde; issue [#1](https://github.com/veksir/wotlk-leveling-gear/issues/1) cerrada.
- El pipeline documentado omite los `apply_*`; issue [#3](https://github.com/veksir/wotlk-leveling-gear/issues/3).
- `compact()` elimina `fac` y `wg`; issue [#4](https://github.com/veksir/wotlk-leveling-gear/issues/4).
- Fuentes upstream mutables; issue [#5](https://github.com/veksir/wotlk-leveling-gear/issues/5).
- Iconos offline incompletos: 1.333 nombres no embebidos y 1 icono de `refBis` ausente; issue [#17](https://github.com/veksir/wotlk-leveling-gear/issues/17).
- 376 vendedores sin moneda y 879 sin importe; issue [#18](https://github.com/veksir/wotlk-leveling-gear/issues/18).
- 3.239 entradas de loot con dificultad vacía y 39 zonas con jefe vacío; issue [#19](https://github.com/veksir/wotlk-leveling-gear/issues/19).
- 1.306 nombres duplicados y 72/407 discrepancias del importador BiS; issue [#20](https://github.com/veksir/wotlk-leveling-gear/issues/20).

## Cobertura funcional

- Solo T10 tiene BiS curado; faltan F80, PR, T7, T8 y T9; issue [#25](https://github.com/veksir/wotlk-leveling-gear/issues/25).
- Bonus de set solo T10 y con un umbral; issue [#26](https://github.com/veksir/wotlk-leveling-gear/issues/26).
- Topes en 22/31 especialidades y solo hit/exp; issue [#27](https://github.com/veksir/wotlk-leveling-gear/issues/27).
- Encantamientos fuera del scoring; issue [#28](https://github.com/veksir/wotlk-leveling-gear/issues/28).
- Gemas y meta-gemas incompletas; issue [#29](https://github.com/veksir/wotlk-leveling-gear/issues/29).
- Perfiles, PvP avanzado, export WowSims, offline real, raza, catálogo, i18n y rendimiento: issues [#32](https://github.com/veksir/wotlk-leveling-gear/issues/32)–[#40](https://github.com/veksir/wotlk-leveling-gear/issues/40).

## Documentación

- README con cifras antiguas: 493/518, 16 pruebas y 1,4 MB; issue [#41](https://github.com/veksir/wotlk-leveling-gear/issues/41).
- Fuentes incorrectas en CONTRIBUTING y lista de tests incompleta.
- El README afirma que el ranking BiS marca el mejor objeto de emblemas, pero `embs` no se renderiza.
- El README describe bonus T10 2/4 y T9 que el motor no modela como se indica.

## Mantenimiento

Actualiza este documento solo si se repite la auditoría o se descubre un hallazgo estructural nuevo. Para el trabajo diario, usa las issues y `ROADMAP.md`.
