# AGENTS.md

## Propósito

Este archivo es el punto de entrada para cualquier persona o agente que trabaje en el repositorio. Explica qué hace el proyecto, cómo construir y probar, qué reglas no se deben romper y dónde está el trabajo pendiente.

## Fuente de verdad

- **Issues de GitHub:** https://github.com/veksir/wotlk-leveling-gear/issues
- **Índice maestro:** issue [#50](https://github.com/veksir/wotlk-leveling-gear/issues/50)
- **Snapshot local:** `ROADMAP.md`
- **Auditoría de referencia:** `docs/AUDIT.md`

Las issues son la fuente de verdad. `ROADMAP.md` es un snapshot para agentes sin acceso a GitHub y debe actualizarse cuando cambie el estado de un milestone o el alcance de una issue.

## Estado de referencia

Fecha del snapshot: 2026-12-29.

- Suite: **28/28 pruebas correctas**.
- Referencia BiS T10: **495/518 aciertos, 436 exactos**.
- HTML actual: **4,02 MiB** con **2.564 iconos** embebidos.
- Dataset: **24.265 objetos**, 31 especialidades, 51 mazmorras y 22 bandas.
- Primer bloque de trabajo: **#1–#7** (`v0.9.0 — Fundación`).

## Comandos

Requisitos:

- Python 3.10+
- Node.js 22.12+ o 20.19+
- Playwright + Chromium

Instalación:

```bash
npm ci
python -m pip install -r requirements.txt
python -m playwright install chromium
```

Build de referencia:

```bash
python scripts/build_all.py
python scripts/build_all.py --offline
python scripts/build_all.py --check --offline
```

El primer comando descarga los `data/raw_*`; `--offline` exige que ya existan y `--check` compara los artefactos normalizados con los versionados sin dejar cambios. `build_all.py` guarda backup en `.build-backups/`, restaura si falla un paso y ejecuta `verify_sources.py --check` antes de construir. Las fuentes están fijadas en `data/sources.lock.json`; `python scripts/verify_sources.py --remote` comprueba las URLs fijadas. `python scripts/validate_data.py --require-all` valida `gear_data` y los intermedios contra `schemas/`; indica ruta y campo exactos.

Pruebas:

```bash
python tests/run_all.py
python tests/check_reference.py
```

El CI construye `tolltip.html` con `--icons assets/icons`, publica el artefacto `tolltip-html`, ejecuta `tests/run_all.py` y exige `tests/check_reference.py --min=495`.

No edites `tolltip.html` a mano. Es un artefacto generado.

## Pipeline de datos

`scripts/build_all.py` es la fuente de verdad del pipeline. Orden canónico:

1. `python scripts/fetch_raw.py` (se omite con `--offline`): descarga todos los `data/raw_*` desde `data/sources.lock.json`.
2. `python scripts/verify_sources.py --check`: falla si algún `data/raw_*` no coincide con su SHA-256.
3. `python scripts/build_loot.py`.
4. `python scripts/build_item_db.py`.
5. `python scripts/build_recommendations.py`.
6. `python scripts/apply_emblem_vendors.py data/raw_atlasloot_collections_wrath.lua`.
7. `python scripts/apply_crafted.py data/raw_wowhead_gearplannerdb.txt`.
8. `python scripts/apply_wintergrasp.py data/raw_atlasloot_pvp_wrath.lua`.
9. `python scripts/apply_sources_gp.py data/raw_wowhead_gearplannerdb.txt`.
10. `python scripts/apply_race_masks.py data/raw_wowhead_gearplannerdb.txt`.
11. `python scripts/apply_vendor_costs.py`.
12. `python scripts/validate_data.py`.
13. `python scripts/build_page.py --out tolltip.html --icons assets/icons`.

No omitas los `apply_*`: son los que conservan `fac` y `wg` en el dataset. Cada generador llama a `validate_document()` antes de escribir y `build_all.py` ejecuta `validate_data.py` antes de la página; los esquemas están en `schemas/` (`gear_data`, `items`, `loot`, `loot_wrath`). `data/heirloom_stats.json` es una entrada versionada; solo se regenera con `fetch_heirloom_stats.py` cuando cambian las reliquias. Ese generador omite los abalorios solo proc (`42991`, `42992`) y cualquier reliquia sin estadísticas reales; `build_recommendations.py` exige `hl` no vacío y marca `x: 1` (no recomendable, pero seleccionable en «Mi equipo actual») cuando falta.

Propiedad de campos:

- `fac`: `scripts/apply_race_masks.py`.
- `wg`: `scripts/apply_wintergrasp.py`.
- `ph`: `scripts/build_item_db.py`; fases WotLK 1–5, `0` para contenido sin fase (clásico/TBC, festivales o sin dato).
- `pvp`: `scripts/build_item_db.py` (nombre de rango/temporada o resiliencia) y `apply_wintergrasp.py`; clasifica el equipo PvP, no su fuente.
- `src`: `scripts/build_item_db.py`; lo refinan `apply_sources_gp.py`, `apply_crafted.py`, `apply_emblem_vendors.py`, `apply_wintergrasp.py` y `apply_vendor_costs.py` (moneda, importe y fichas desde `data/vendor_costs.json`).
- `loot`: `scripts/build_item_db.py` a partir de `build_loot.py`; se incrusta en `gear_data.json` desde `build_recommendations.py`.

## Invariantes

- No recomendar objetos que el personaje no pueda equipar.
- No romper restricciones de `mainhand`, `offhand` ni Titan's Grip.
- Toda validación de arma o slot pasa por `canUseInSlot()` en `src/js/engine.js`; no dupliques reglas de armas o manos.
- No ocultar objetos por máscaras raciales parciales.
- Mantener `fac` y `wg` en `data/gear_data.json`.
- `ph` solo admite 0–5; nunca emitir fases > 5 desde `contentPhase`.
- `pvp` y `src.t` son ejes independientes: `pvp` es la categoría del objeto y `src.t` la vía de obtención; el equipo PvP puede venir de vendedor, botín, raro o misión.
- Las reliquias con `hl` deben tener estadísticas reales; las de solo proc van con `x: 1` y sin `hl`.
- Generar el HTML con `--icons assets/icons`.
- Mantener la paridad ES/EN de los textos nuevos.
- No introducir secretos, tokens ni URLs privadas.
- No usar URLs de ramas móviles (`master`/`live`) para datos crudos; las fuentes se leen de `data/sources.lock.json` y se verifican contra su SHA-256.
- No editar datos generados sin ejecutar el pipeline.
- Si cambia la forma de un artefacto JSON, actualiza su esquema en `schemas/` y valida con `python scripts/validate_data.py --require-all`.
- Toda corrección funcional debe incluir un test de regresión.
- No bajar el baseline de `check_reference` sin documentar la excepción.

## Flujo de trabajo

`main` está protegida: todo cambio debe entrar por pull request, con el check `tests` en verde. No hagas push directo a `main`.

1. Lee la issue asignada y `ROADMAP.md`.
2. Crea una rama: `fix/...`, `feat/...`, `data/...` o `chore/...`.
3. Implementa el cambio con su test.
4. Ejecuta `python tests/run_all.py` y el build con iconos.
5. Abre un PR con `Closes #N`.
6. Actualiza `ROADMAP.md` y `docs/AUDIT.md` si cambia el estado o el alcance.

## Cuándo actualizar la documentación

- **`ROADMAP.md`:** al cerrar una issue, cambiar un milestone o reordenar prioridades.
- **`AGENTS.md`:** al cambiar comandos, arquitectura, baseline o invariantes.
- **`docs/AUDIT.md`:** solo si se repite la auditoría o se descubre un hallazgo estructural nuevo.
- **README/CONTRIBUTING:** cuando el cambio afecte a usuarios o contribuidores.

No dupliques el cuerpo completo de las issues en el repositorio. Enlaza la issue y resume solo lo necesario para trabajar sin conexión.
