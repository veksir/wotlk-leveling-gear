# Contribuir

[English](CONTRIBUTING.md) | **Español**

Gracias por tomarte el tiempo de mejorar WotLK Leveling Gear. El proyecto es una página estática con un pipeline de datos en Python, así que la mayoría de cambios caen en tres áreas: datos de objetos, lógica de ranking o interfaz.

## Formas de contribuir

- Reportar errores de objetos (objeto incorrecto, nivel incorrecto, fuente incorrecta, facción incorrecta).
- Mejorar los pesos de estadísticas o el filtrado de armadura/armas.
- Añadir o corregir traducciones.
- Mejorar el diseño, la accesibilidad o el comportamiento móvil.
- Corregir errores o mejorar los scripts de generación.

## Antes de empezar

Para cambios pequeños, abre directamente un pull request. Para cambios grandes (nuevas funciones, cambio de fuente de datos, rediseño del ranking), abre primero un issue para acordar el enfoque.

## Protección de la rama main

La rama `main` está protegida:

- Todo cambio debe entrar mediante pull request.
- El check `tests` debe estar en verde antes de mergear.
- La rama debe estar actualizada con `main` antes del merge.
- Se bloquean force-push y borrado de la rama.
- La protección se aplica también a administradores.

No hagas push directo a `main`; el remoto lo rechazará.

## Integración continua

El workflow `tests` construye `tolltip.html` con iconos y lo publica como artefacto `tolltip-html`. Después ejecuta `validate_data.py` sobre `gear_data.json`, `tests/run_all.py` completo y `tests/check_reference.py --min=495`; si baja el baseline de 495 aciertos, el PR falla.

## Preparar el entorno

Requisitos:

- Python 3.10+
- Node.js 22.12+ (o 20.19+) y npm
- Playwright con Chromium para la prueba de humo

```bash
git clone https://github.com/veksir/wotlk-leveling-gear.git
cd wotlk-leveling-gear
npm ci
python -m pip install -r requirements.txt
python -m playwright install chromium
```

Genera los datos y la página con el orquestador:

```bash
python scripts/build_all.py
```

`build_all.py` es la fuente de verdad del pipeline: descarga los datos crudos, verifica `data/sources.lock.json` con `verify_sources.py --check`, ejecuta `build_loot.py`, `build_item_db.py`, `build_recommendations.py`, los seis `apply_*` en orden, `validate_data.py` y `build_page.py --out tolltip.html --icons assets/icons`. Usa `--offline` si ya tienes los `data/raw_*` (no descarga nada) y `--check --offline` para comparar los artefactos normalizados con los versionados sin dejar cambios. Antes de sobrescribir guarda una copia en `.build-backups/` y restaura los artefactos si falla un paso. `data/heirloom_stats.json` es una entrada versionada; solo se regenera con `python scripts/fetch_heirloom_stats.py` cuando cambian las reliquias.

Valida los esquemas de datos (los errores indican ruta y campo exactos):

```bash
python scripts/validate_data.py
python scripts/validate_data.py --require-all
```

Ejecuta las pruebas de humo y regresión:

```bash
python tests/smoke.py
python tests/sockets.py
python tests/gems.py
python tests/optimizer.py
python tests/check_reference.py
python tests/check_reference.py --ref=reference_bis_ids.json
python tests/check_reference.py --min=495
python tests/fresh80.py
python tests/heirlooms.py
python tests/spec_weights.py
python tests/features.py
python tests/reference_sets.py
python tests/reference_ids.py
python tests/pipeline.py
python tests/schemas.py
python tests/weapons.py
python tests/import_validation.py
python tests/editor_validation.py
python tests/bis.py
python tests/extras.py
python tests/ux.py
python tests/import_bis.py
python tests/icons.py
python tests/run_all.py
```

## Dónde hacer los cambios

- `src/index.html`: estructura de la página y DOM. Carga `styles/app.css` y `js/main.js`.
- `src/styles/app.css`: todos los estilos de la página.
- `src/styles/fonts.css`: declaraciones `@font-face` locales de las fuentes incluidas.
- `assets/fonts/`: archivos WOFF2 de Cinzel y Source Sans 3 con sus licencias OFL.
- `assets/icons/`: todos los iconos JPEG de objetos y reliquias de subida (2.564 archivos) que `scripts/build_all.py` incrusta automáticamente.
- `src/js/`: módulos ES del cliente (`core`, `data`, `engine`, `heroic`, `equipment`, `format`, `loot`, `bis`, `render`, `main`). `data.js` importa `data/gear_data.json`; `main.js` conecta los eventos y expone los globals de las pruebas.
- `schemas/`: esquemas JSON (`gear_data`, `items`, `loot` y `loot_wrath`) que documentan la forma de los artefactos.
- `scripts/build_all.py`: orquestador único; ordena descargas, datos, `apply_*`, validación de esquemas y página, con `--offline`, `--check` y backup/restauración.
- `scripts/validate_data.py`: valida artefactos contra `schemas/`; `validate_document()` se ejecuta antes de escribir en cada generador.
- `scripts/fetch_raw.py`: descarga todos los datos crudos ignorados del pipeline (objetos, zonas, AtlasLoot y base del planificador de Wowhead) desde las URLs fijadas y verificadas de `data/sources.lock.json`.
- `scripts/sources.py` y `scripts/verify_sources.py`: cargan el lock de fuentes y verifican los hashes locales (`--check`) o remotos (`--remote`).
- `scripts/build_loot.py`: convierte las tablas de AtlasLoot en botín por jefe y dificultad.
- `scripts/build_item_db.py`: parseo de objetos, estadísticas, niveles requeridos, armadura/armas y fuentes.
- `scripts/build_recommendations.py`: reglas por clase/especialidad, filtro de facción, elegibilidad de armadura/armas, puntuación y ranking. Las prioridades de nivel 80 están en `data/spec_weights.json`; también procesa gemas y meta-gemas de referencia, listas BiS y alternativas de encantamiento.
- `scripts/apply_emblem_vendors.py`, `apply_crafted.py`, `apply_wintergrasp.py`, `apply_sources_gp.py`, `apply_race_masks.py` y `apply_vendor_costs.py`: completan fuentes, profesiones, PvP, vendedores, facción y las monedas/importes reales desde `data/vendor_costs.json`; se ejecutan en ese orden desde `build_all.py` y validan `gear_data.json` antes de escribirlo.
- `scripts/import_bis_list.py`: importa una lista BiS por fase (`Cabeza: Objeto A; Objeto B`) a `data/reference_bis_phases.json`.
- `scripts/fetch_icons.py`: descarga los iconos de objeto que falten desde EVOWOW; `fetch_icons_github.py` usa texturas fijadas de Blizzard con respaldo en EVOWOW.
- `scripts/fetch_heirloom_stats.py`: estadísticas de reliquias nivel a nivel desde WoWWiki archive y Wowhead; solo se ejecuta al actualizar `data/heirloom_stats.json`.
- `scripts/build_page.py`: ejecuta el build single-file de Vite, comprime el módulo con gzip dentro de un bootstrap pequeño y escribe `tolltip.html`; `--plain` omite la compresión y `--icons assets/icons` incrusta los iconos descargados.
- `tests/smoke.py`: prueba de humo en navegador.
- `tests/sockets.py`: colores de socket, sockets meta y excepciones como el objeto 23232.
- `tests/gems.py`: activación de meta-gemas, elección de gemas por color y bonus de socket.
- `tests/optimizer.py`: búsqueda en haz de nivel 80, rendimiento (<750 ms) y que el nivel 79 no la use.
- `tests/weapons.py`: validación central `canUseInSlot` para `mainhand`, `offhand`, armas de una mano y Titan's Grip (solo Axe, Mace o Sword en offhand desde nivel 60); cubre Rogue, Shaman, Warrior y Fury bajo/sobre 60, y barre las 31 especialidades en niveles 1–80.
- `tests/import_validation.py`: `validateGearEntry` rechaza o corrige entradas inválidas por slot, clase, especialidad, nivel o facción al importar texto, hash y WowSims y al cargar/guardar la persistencia, con aviso y sin guardar estado inválido.
- `tests/editor_validation.py`: las sugerencias del editor ocultan candidatos por encima del nivel o inválidos, y `setEquipped` valida slot, pool/clase/especialidad y nivel con `validateGearEntry` sin guardar entradas rechazadas; cubre Shaman Elemental, Paladin Protection y Warrior Arms.
- `tests/check_reference.py`: auditoría de aciertos contra las listas BiS de Icy Veins para las 31 especialidades a nivel 80; `--ref=reference_bis_ids.json` usa la referencia por ID, `--min=495` es el baseline del CI y `--strict` es el objetivo final de 518/518.
- `tests/reference_bis_ids.json`: referencia por ID con alternativas; la valida `reference_ids.py`.
- `tests/heirlooms.py`: escalado de reliquias de subida, filtro fuera de especialidad, reglas de mano secundaria con 2H y búsqueda de reliquias.
- `tests/features.py`: gemas/sockets, bonus de set T10, abalorios/reliquias curados y familias únicas (Ashen Band) en Tu ruta, listas y alternativas BiS, y bloqueo por profesión en el buscador.
- `tests/reference_sets.py`: valida las piezas de los sets T10 usadas por el bonus de set.
- `tests/reference_ids.py`: comprueba que cada ID de referencia existe, tiene el nombre correcto y pertenece a una ranura compatible.
- `tests/spec_weights.py`: las 31 especialidades a nivel 80 y los pesos efectivos de la UI por nivel, con overrides y restablecimiento.
- `tests/fresh80.py`: cobertura de Recién 80 en las 31 especialidades y ambas facciones, además del checkbox, la ruta, la persistencia y su desactivación en PvP/«Con bandas».
- `tests/bis.py`, `tests/extras.py` y `tests/ux.py`: regresiones de funcionalidades, ranking y usabilidad; `ux.py` también comprueba la limpieza de `localStorage` ante formas, tipos y valores maliciosos sin XSS, y los tooltips locales sin conexión en ES/EN.
- `tests/import_bis.py` y `tests/icons.py`: importador de guías por fase; `icons.py` comprueba cobertura completa de iconos, magic bytes JPEG, `ICON_DATA` incrustado, iconos offline de la UI, descargador y build con iconos.
- `tests/schemas.py`: valida los esquemas y comprueba que los errores indiquen ruta y campo.
- `tests/run_all.py` ejecuta la suite completa.

**No** edites `tolltip.html` a mano. Es generado. Después de cambiar los módulos, los estilos o los datos, vuelve a ejecutar la generación.

## Reglas de datos

- No subas los datos crudos ni los intermedios: `data/raw_items.json`, `data/raw_zones.json`, `data/raw_atlasloot_wrath.lua`, `data/raw_atlasloot_pvp_wrath.lua`, `data/raw_atlasloot_collections_wrath.lua`, `data/raw_wowhead_gearplannerdb.txt`, `data/items.json`, `data/loot_wrath.json`, `data/loot.json`. Están ignorados a propósito, igual que `.build-backups/`.
- Propiedad de campos: `fac` lo define `scripts/apply_race_masks.py`; `wg` lo define `scripts/apply_wintergrasp.py`; `src` lo crea `scripts/build_item_db.py` y lo refinan los `apply_*`; `loot` se genera en `build_item_db.py` y se incrusta desde `build_recommendations.py`.
- Las fuentes crudas están fijadas por URL, commit y SHA-256 en `data/sources.lock.json`; no uses ramas móviles en scripts nuevos. Tras actualizar el lock, ejecuta `python scripts/verify_sources.py --check` y `python scripts/verify_sources.py --remote`.
- Si cambias la forma de `gear_data.json`, `items.json`, `loot.json` o `loot_wrath.json`, actualiza su esquema en `schemas/`. Ejecuta `python scripts/validate_data.py --require-all`; los generadores no escriben si el documento no valida.
- Incluye `data/gear_data.json` cuando cambien las recomendaciones.
- Incluye `data/heirloom_stats.json` cuando cambien las reliquias y `data/spec_weights.json` cuando cambien las prioridades. Cada especialidad conserva su fuente (Icy Veins y, si aplica, WowSims) y su prioridad; `data/reference_spec_stats.json` guarda los valores de calibración en bruto.
- Mantén las fuentes y la disponibilidad por facción con la mayor precisión posible. Si una fuente es desconocida, usa “Otra fuente” en vez de adivinar.
- Para vendedores de emblemas, fichas, reputación, oro y PvP, mantén `data/vendor_costs.json` como fuente versionada de `source.cur`, `source.cost` y el opcional `source.tok` (`[[id, cantidad], ...]`). Ejecuta `python scripts/apply_vendor_costs.py` (o `build_all.py`); falla listando los IDs que falten o sean inválidos, y `tests/fresh80.py` rechaza Frost, fichas de raid, equipo de banda y PvP. `tests/vendor_costs.py` garantiza la cobertura completa.
- Al actualizar `tests/reference_bis_ids.json`, comprueba que todos los objetos existan en el dataset y pertenezcan al slot que indica la guía. Ejecuta `python tests/reference_ids.py`.
- Las gemas, bonus de set T10, abalorios y reliquias de clase recomendados por las guías están en `data/reference_gems.json`, `data/reference_sets.json` y `data/reference_trinkets.json`. Las meta-gemas y su coste de activación están en `data/reference_meta_gems.json`. Conserva sus campos `source`/`contrast_source` y actualiza `data/gear_data.json`.
- No añadas botín de banda al ranking principal de subida salvo que cambie el alcance del proyecto.

## Reglas de interfaz

- Añade los textos nuevos al objeto `I18N` de `src/js/core.js` para **español e inglés**.
- Mantén coherentes las etiquetas de slots, estadísticas, fuentes y tramos entre idiomas.
- Revisa la página en escritorio y en móvil.
- Conserva el comportamiento de los tooltips (`rel="lvl=N noopener"` para reliquias, `rel="noopener"` para objetos normales y `data-item` para los tooltips locales).

## Estilo de commits

Usa commits cortos y atómicos. Se prefieren Conventional Commits:

```text
feat(ui): add faction selector
feat(engine): filter quests by faction
fix(data): correct required level for item 52572
test: cover English language toggle
docs: update build instructions
```

Evita mezclar cambios no relacionados en un mismo commit.

## Lista de comprobación para pull requests

- [ ] La página se genera con `python scripts/build_all.py`.
- [ ] Pasan `tests/run_all.py` y `tests/check_reference.py` (o los tests individuales afectados, incluido `tests/pipeline.py`).
- [ ] `data/gear_data.json` y `tolltip.html` están regenerados si hace falta.
- [ ] Los textos en español e inglés están actualizados.
- [ ] No se incluyen datos crudos, cachés ni `__pycache__`.
- [ ] Se adjuntan capturas si hay cambios visuales.

## Reportar un problema de objeto

Incluye:

```text
Clase/Especialidad:
Nivel:
Facción:
Slot:
Objeto esperado:
Objeto actual:
Por qué es incorrecto:
Captura (opcional):
```

Los problemas de objetos se corrigen mucho más rápido con clase, especialidad, nivel y facción exactos.

## Licencia

Al contribuir, aceptas que tus cambios se publiquen bajo la [licencia MIT](LICENSE).
