# Roadmap

Última actualización: 2026-12-29.

Fuente de verdad: https://github.com/veksir/wotlk-leveling-gear/issues/50

Este archivo es un snapshot para trabajar sin acceso a GitHub. Si cambia una issue, un milestone o una prioridad, actualiza este documento en el mismo PR.

## Estado de referencia

- Suite: **27/27**.
- Referencia BiS T10: **495/518 aciertos, 436 exactos**.
- HTML: **4,02 MiB** con **2.564 iconos**.
- Dataset: **24.265 objetos**, 31 especialidades, 51 mazmorras y 22 bandas.

## Milestones

| Orden | Milestone | Epic | Issues |
|---|---|---|---|
| 0 | [v0.9.0 — Fundación](https://github.com/veksir/wotlk-leveling-gear/milestone/1) | [#45](https://github.com/veksir/wotlk-leveling-gear/issues/45) | 7 |
| 1 | [v0.9.1 — Confiabilidad](https://github.com/veksir/wotlk-leveling-gear/milestone/2) | [#46](https://github.com/veksir/wotlk-leveling-gear/issues/46) | 9 |
| 2 | [v0.10.0 — Datos y offline](https://github.com/veksir/wotlk-leveling-gear/milestone/3) | [#47](https://github.com/veksir/wotlk-leveling-gear/issues/47) | 7 |
| 3 | [v0.11.0 — BiS completo](https://github.com/veksir/wotlk-leveling-gear/milestone/4) | [#48](https://github.com/veksir/wotlk-leveling-gear/issues/48) | 8 |
| 4 | [v1.0.0 — Producto y release](https://github.com/veksir/wotlk-leveling-gear/milestone/5) | [#49](https://github.com/veksir/wotlk-leveling-gear/issues/49) | 13 |

## Orden de ejecución

1. Fundación: #1–#7.
2. Confiabilidad: #8–#16.
3. Datos y offline: #17–#23.
4. BiS completo: #24–#31.
5. Producto y release: #32–#44.

## v0.9.0 — Fundación

- [x] [#1](https://github.com/veksir/wotlk-leveling-gear/issues/1) Versionar workflow, plantillas y controles del repositorio.
- [x] [#2](https://github.com/veksir/wotlk-leveling-gear/issues/2) Proteger main y exigir CI en pull requests.
- [x] [#3](https://github.com/veksir/wotlk-leveling-gear/issues/3) Crear `build_all.py` con el orden completo y modo `--check`.
- [x] [#4](https://github.com/veksir/wotlk-leveling-gear/issues/4) Conservar `fac`/`wg` en `compact` o reordenar los `apply_*`.
- [x] [#5](https://github.com/veksir/wotlk-leveling-gear/issues/5) Fijar fuentes upstream con lock y checksums.
- [x] [#6](https://github.com/veksir/wotlk-leveling-gear/issues/6) Añadir schema JSON y validaciones mínimas.
- [x] [#7](https://github.com/veksir/wotlk-leveling-gear/issues/7) Baseline: build con iconos, `run_all` y `check_reference=495`.

## v0.9.1 — Confiabilidad

- [x] [#8](https://github.com/veksir/wotlk-leveling-gear/issues/8) Validación central de armas y slots.
- [x] [#9](https://github.com/veksir/wotlk-leveling-gear/issues/9) Validar equipo importado por texto, hash y WowSims.
- [x] [#10](https://github.com/veksir/wotlk-leveling-gear/issues/10) Validar candidatos del editor y `setEquipped`.
- [x] [#11](https://github.com/veksir/wotlk-leveling-gear/issues/11) Respetar familias únicas en Tu ruta y alternativas.
- [x] [#12](https://github.com/veksir/wotlk-leveling-gear/issues/12) Mostrar bloqueo por profesión en el buscador.
- [x] [#13](https://github.com/veksir/wotlk-leveling-gear/issues/13) Mostrar pesos efectivos según el nivel.
- [x] [#14](https://github.com/veksir/wotlk-leveling-gear/issues/14) Escapar `wOverride` y validar `localStorage`.
- [x] [#15](https://github.com/veksir/wotlk-leveling-gear/issues/15) EVOWOW: SRI/CSP o tooltips locales.
- [x] [#16](https://github.com/veksir/wotlk-leveling-gear/issues/16) Corregir nota de offhand con Titan's Grip.

## v0.10.0 — Datos y offline

- [x] [#17](https://github.com/veksir/wotlk-leveling-gear/issues/17) Completar iconos y test de cobertura real.
- [x] [#18](https://github.com/veksir/wotlk-leveling-gear/issues/18) Completar moneda e importe de vendedores.
- [x] [#19](https://github.com/veksir/wotlk-leveling-gear/issues/19) Normalizar jefes, dificultades y facción del loot.
- [ ] [#20](https://github.com/veksir/wotlk-leveling-gear/issues/20) Resolver duplicados de nombre e importador BiS.
- [ ] [#21](https://github.com/veksir/wotlk-leveling-gear/issues/21) Corregir placeholders, fases y reliquias.
- [ ] [#22](https://github.com/veksir/wotlk-leveling-gear/issues/22) Unit tests de parsers, fetch y `apply_*`.
- [ ] [#23](https://github.com/veksir/wotlk-leveling-gear/issues/23) Test de reproducibilidad end-to-end.
- [x] [#73](https://github.com/veksir/wotlk-leveling-gear/issues/73) Corregir precios de honor PvP de Furious y Relentless (bug).

## v0.11.0 — BiS completo

- [ ] [#24](https://github.com/veksir/wotlk-leveling-gear/issues/24) Cerrar los 23 fallos de referencia T10.
- [ ] [#25](https://github.com/veksir/wotlk-leveling-gear/issues/25) Añadir guías BiS F80, PR, T7, T8 y T9.
- [ ] [#26](https://github.com/veksir/wotlk-leveling-gear/issues/26) Modelar bonus T7–T10 con 2 y 4 piezas.
- [ ] [#27](https://github.com/veksir/wotlk-leveling-gear/issues/27) Completar topes 31/31 e incluir gemas/encantamientos.
- [ ] [#28](https://github.com/veksir/wotlk-leveling-gear/issues/28) Incorporar encantamientos al scoring.
- [ ] [#29](https://github.com/veksir/wotlk-leveling-gear/issues/29) Completar gemas y meta-gemas.
- [ ] [#30](https://github.com/veksir/wotlk-leveling-gear/issues/30) Gate `check_reference` 497 y después 518.
- [ ] [#31](https://github.com/veksir/wotlk-leveling-gear/issues/31) Separar ICC y Ruby Sanctum.

## v1.0.0 — Producto y release

- [ ] [#32](https://github.com/veksir/wotlk-leveling-gear/issues/32) Perfiles de equipo nombrados.
- [ ] [#33](https://github.com/veksir/wotlk-leveling-gear/issues/33) Planificación PvP por temporada, rating y presupuesto.
- [ ] [#34](https://github.com/veksir/wotlk-leveling-gear/issues/34) Exportar set a WowSims.
- [ ] [#35](https://github.com/veksir/wotlk-leveling-gear/issues/35) Tooltips locales y offline real.
- [ ] [#36](https://github.com/veksir/wotlk-leveling-gear/issues/36) Selección de raza y raciales.
- [ ] [#37](https://github.com/veksir/wotlk-leveling-gear/issues/37) Catálogo global y coste agregado de farmeo.
- [ ] [#38](https://github.com/veksir/wotlk-leveling-gear/issues/38) Traducción completa de notas dinámicas.
- [ ] [#39](https://github.com/veksir/wotlk-leveling-gear/issues/39) Render incremental.
- [ ] [#40](https://github.com/veksir/wotlk-leveling-gear/issues/40) Accesibilidad y cross-browser.
- [ ] [#41](https://github.com/veksir/wotlk-leveling-gear/issues/41) Actualizar README, CONTRIBUTING y capturas.
- [ ] [#42](https://github.com/veksir/wotlk-leveling-gear/issues/42) Licencia y atribución de iconos.
- [ ] [#43](https://github.com/veksir/wotlk-leveling-gear/issues/43) Limpiar legacy, artefactos y archivos muertos.
- [ ] [#44](https://github.com/veksir/wotlk-leveling-gear/issues/44) Cerrar v1.0.0 y publicar notas.

## Mantenimiento

- Marca una casilla solo cuando la issue esté cerrada.
- Si una issue cambia de milestone, muévela en GitHub y actualiza este archivo.
- Si se añade una issue nueva, añádela al bloque correspondiente.
- No sustituyas las issues por este documento: es un snapshot, no la fuente de verdad.
