import { DATA } from "./data.js";
import { state, $, t, L, esc, currentSpec, specSlots, equippedMap, gearKey, gearItem, itemLink, persist, renderSeg, scheduleRefresh, SLOT_LABEL, levelItem, eqNorm, iconSrc, STORE, load, save, profLocked } from "./core.js";
import { ENG, GEAR_ITEMS, gemColors, computeGear, weightsFor, freshAccessible, raidGated, itemFactions, evalItem, uniqueFamily, conflictsWithEquipped } from "./engine.js";
import { evalEquip } from "./equipment.js";
import { averageItemLevel, fmtIlvl, isHeroicOnlyDrop, heroicRequirement } from "./heroic.js";
import { partLabel, badgeHtml, obtainInfo, bisLabel, rankPill, diffLabel, currencyLabel, CURRENCY_LABEL, srcText } from "./format.js";
const BIS_PHASES = [
  { key: "PR", scope: "noraid", phase: 0, raidOpen: 0, es: "Pre-banda: todo lo que no es de banda, de todas las fases del servidor (las mazmorras ya están abiertas): heroicas de ToC, Forja/Foso/Salas de ICC, reputaciones, profesiones y emblemas. Quedan fuera los vendedores de Frost y el botín de banda: esperan a su tier.", en: "Pre-raid: everything that is not raid gear, from every phase of the server (dungeons are already open): ToC, Forge/Pit/Halls of ICC heroics, reputations, professions and emblems. Frost vendors and raid loot are left out: they wait for their tier." },
  { key: "T7", scope: "raid", phase: 1, raidOpen: 1, es: "Se abre la fase 1 de banda: Naxxramas, Obsidian Sanctum y Eye of Eternity, más todo lo anterior.", en: "Raid phase 1 opens: Naxxramas, Obsidian Sanctum and Eye of Eternity, plus everything before." },
  { key: "T8", scope: "raid", phase: 2, raidOpen: 2, es: "Se abre la fase 2 de banda: Ulduar, más todo lo anterior.", en: "Raid phase 2 opens: Ulduar, plus everything before." },
  { key: "T9", scope: "raid", phase: 3, raidOpen: 3, es: "Se abre la fase 3 de banda: Trial of the Crusader, más todo lo anterior.", en: "Raid phase 3 opens: Trial of the Crusader, plus everything before." },
  { key: "T10", scope: "raid", phase: 5, raidOpen: 5, es: "Se abren las fases 4 y 5 de banda: Icecrown Citadel y Ruby Sanctum (y los vendedores de Frost), más todo lo anterior.", en: "Raid phases 4 and 5 open: Icecrown Citadel and Ruby Sanctum (and Frost vendors), plus everything before." }
];

const BIS_F80 = { key: "F80", fresh: true, scope: "noraid", phase: 0,
  es: "Primer paso a nivel 80, sin heroicas: misiones, reputaciones, mazmorras normales, emblemas de Triunfo y crafting. Pasa a «PR» (con heroicas) cuando tu iLvl medio llegue a 180 (200 para ToC5, FoS y PoS; 219 para HoR).",
  en: "First step at level 80, no heroics: quests, reputations, normal dungeons, Triumph emblems and crafting. Move on to \"PR\" once your average item level reaches 180 (200 for ToC5, FoS and PoS; 219 for HoR)." };

const BIS_TABS = [BIS_F80].concat(BIS_PHASES);

const bisTabShort = (p) => (p.key === "F80" ? L("Recién 80", "Fresh 80") : p.key);

const bisTabLabel = (p) => ({ F80: L("Recién 80", "Fresh 80"), PR: L("Heroicas (PR)", "Heroics (PR)"), T7: "T7 Naxxramas", T8: "T8 Ulduar", T9: L("T9 Cruzado", "T9 Crusader"), T10: "T10 Icecrown" }[p.key] || p.key);

const bisOpts = (ph) => (ph.fresh
  ? { level: 80, faction: state.faction, scope: "noraid", phase: 0, pvp: false, fresh: true, assumeAvg: 0 }
  : { level: 80, faction: state.faction, scope: ph.scope, phase: 0, raidOpen: ph.raidOpen, pvp: false, fresh: false, noHeroicGate: true });

const BIS_ALTS = 6;

const bisCache = new Map();

const bisCtx = () => [state.cls, state.spec, state.faction, state.showHeirlooms ? 1 : 0, state.bisGuide ? 1 : 0, (state.profs || []).join(), JSON.stringify((state.wOverride || {})[state.cls + "|" + state.spec] || 0)].join("|");


function bisRows(spec, gear) {
  const rows = [];
  specSlots(spec).forEach((slot) => {
    if (slot === "ring2" || slot === "trinket2") return;
    const sl = gear.slots[slot];
    if (!sl) return;
    let list = sl.list, pair = false;
    if (slot === "ring1" || slot === "trinket1") {
      pair = true;
      const other = gear.slots[slot.slice(0, -1) + "2"];
      const seen = new Set(), fams = new Set(), merged = [];
      [list[0], other && other.list[0]].concat(list.slice(1), other ? other.list.slice(1) : []).forEach((e) => {
        if (!e) return;
        const fam = uniqueFamily(e.it);
        if (seen.has(e.it.n) || (fam && fams.has(fam))) return;
        seen.add(e.it.n);
        if (fam) fams.add(fam);
        merged.push(e);
      });
      list = merged;
    }
    const embs = list.filter((e) => isEmblemItem(e.it)).slice(0, pair ? 2 : 1);
    rows.push({ slot, pair, embs, top: list[0] || null, list: list.slice(0, (pair ? 2 : 1) + BIS_ALTS) });
  });
  return rows;
}

const EMBLEM_CUR = new Set(["heroism", "valor", "conquest", "triumph", "frost"]);

const isEmblemItem = (it) => !!it && !!it.src && it.src.t === "Vendor" && EMBLEM_CUR.has(it.src.cur);

const bisGuideFor = (ph) => {
  const key = state.cls + "|" + state.spec;
  return ((ENG.refBisPhases || {})[key] || {})[ph.key] || (ph.key === "T10" ? (ENG.refBis || {})[key] : null) || null;
};

function applyRefBis(rows, ph) {
  const ref = bisGuideFor(ph);
  if (!ref) return;
  rows.forEach((r) => {
    const ids = ref[r.pair ? (r.slot === "ring1" ? "ring" : "trinket") : r.slot === "relic" ? "ranged" : r.slot];
    if (!ids || !ids.length) return;
    const seen = new Set(), fams = new Set(), head = [];
    ids.forEach((id) => {
      const it = gearItem(id);
      if (!it || seen.has(it.n)) return;
      const f = itemFactions(it);
      if (!f.has("both") && !f.has(state.faction)) return;
      if (profLocked(it)) return; // la guía incluye piezas de profesión: no valen para quien no la tiene
      const fam = uniqueFamily(it);
      if (fam && fams.has(fam)) return;
      seen.add(it.n);
      if (fam) fams.add(fam);
      const found = r.list.find((e) => e.it.n === it.n);
      head.push(Object.assign({}, found || { id, it, score: 0 }, { curated: true }));
    });
    if (!head.length) return;
    r.list = head.concat(r.list.filter((e) => { const fam = uniqueFamily(e.it); return !seen.has(e.it.n) && !(fam && fams.has(fam)); })).slice(0, (r.pair ? 2 : 1) + BIS_ALTS);
  });
}

function bisData(ph) {
  const key = bisCtx() + "|" + ph.key;
  if (bisCache.has(key)) return bisCache.get(key);
  const spec = currentSpec();
  const gear = computeGear(spec, bisOpts(ph));
  const rows = bisRows(spec, gear);
  if (state.bisGuide) applyRefBis(rows, ph);
  const ranks = {};
  rows.forEach((r) => r.list.forEach((e, i) => {
    const prev = ranks[e.it.n];
    if (!prev || prev.i > i) ranks[e.it.n] = { i, label: bisLabel(i, r.pair) };
  }));
  const pos = {};
  Object.entries(gear.pools).forEach(([pk, list]) => list.forEach((e, i) => { const prev = pos[e.it.n]; if (!prev || i < prev.i) pos[e.it.n] = { i, n: list.length, pk }; }));
  const data = { rows, ranks, totals: gear.totals, caps: gear.caps, pos, pools: gear.pools };
  bisCache.set(key, data);
  if (bisCache.size > 18) bisCache.delete(bisCache.keys().next().value);
  return data;
}
/* Pieza pensada para esta especialidad: la estadística principal es la de la especialidad y, si es un tanque de placa, lleva
   estadísticas defensivas (defensa, esquiva, parada, bloqueo); si no lo es, no las lleva (p. ej. una pieza de
   Retribución no sale para un paladín tanque, ni una de tanque para un Retribución). */

const TANK_STATS = ["def", "dodge", "parry", "block", "blockval"];

function emblemFits(it, spec, w) {
  const st = it.st || {}, main = ["str", "agi", "int"].filter((k) => st[k] > 0);
  if (main.length && !main.includes(spec.primary)) return false;
  const tank = spec.role === "tank", hasTank = TANK_STATS.some((k) => st[k] > 0);
  if (tank) return hasTank || !main.length;
  return !hasTank || TANK_STATS.some((k) => (w[k] || 0) > 0);
}

const EMB_ORDER = ["heroism", "valor", "conquest", "triumph", "frost"];

const emblemCtx = { data: null };

const EMB_SHOW = 6;

function emblemGain(it, sc, cur) {
  if (cur.names.has(it.n)) return '<span class="emb-gain have">✓ ' + L("lo llevas", "equipped") + "</span>";
  if (!cur.hasAny || !(cur.score > 0)) return '<span class="emb-gain pos">' + L("pieza vacía", "empty slot") + "</span>";
  const g = (sc - cur.score) / cur.score, n = Math.abs(g * 100), txt = g > 3 ? ">300" : n.toFixed(n < 10 ? 1 : 0).replace(".", state.lang === "en" ? "." : ",");
  return '<span class="emb-gain ' + (g >= 0 ? "pos" : "neg") + '" title="' + esc(L("Frente a lo que llevas en este slot", "Versus what you wear in this slot")) + '">' + (g >= 0 ? "+" : "−") + txt + " %</span>";
}

function embCostOf(it) {
  const T = (DATA.pvpCosts || {}).emblemCosts;
  const byIlvl = T && T[it.src.cur] && T[it.src.cur][it.ilvl];
  if (!byIlvl) return null;
  const isSet = !!it.cl && ["head", "shoulder", "chest", "hands", "legs"].includes(it.s);
  const g = (isSet ? byIlvl.set : byIlvl.nonset) || {};
  const key = it.s === "thrown" || it.s === "ranged" ? "wand" : it.s === "offhand" && it.sub === "Shield" ? "shield" : it.s;
  return g[key] || null;
}
function emblemLine(x, cur) {
  const icon = x.it.i ? '<img class="bis-ic" src="' + esc(iconSrc(x.it.i)) + '" alt="" loading="lazy" onerror="this.style.visibility=\'hidden\'">' : '<span class="bis-ic"></span>';
  return "<li" + (x.ok ? "" : ' class="later"') + ">" + icon + "<div>" + itemLink(x.id, false, "bis-name") + emblemGain(x.it, x.sc, cur) + (x.ok ? "" : '<span class="emb-later" title="' + esc(L("Aún no disponible en la fase elegida", "Not yet available in the chosen phase")) + '">' + L("desde ", "from ") + esc(embFrom(x.it)) + "</span>") + '<span class="bis-sub">iLvl ' + x.it.ilvl + (embCostOf(x.it) ? ' · <span class="pvp-cost">' + embCostOf(x.it) + " " + L("emblemas", "emblems") + "</span>" : "") + " · " + srcText(x.it) + "</span></div></li>";
}
/* ---------- Equipo PvP: costos en honor, puntos de arena y emblemas (tabla data/pvp_costs.json) ---------- */

const PVP_NAME = /Gladiator's|^Battlemaster's|^Medallion of the (Alliance|Horde)$/;

const PVP_SET = ["head", "chest", "legs", "shoulders", "hands"];

function pvpSlotKey(it) {
  const s = it.s, sub = it.sub, st = it.st || {};
  if (s === "shoulder") return "shoulders";
  if (["head", "chest", "legs", "hands", "waist", "feet", "neck", "back", "wrist"].includes(s)) return s;
  if (s === "ring") return "finger";
  if (s === "relic" || s === "thrown" || (s === "ranged" && sub === "Wand")) return "relic";
  if (s === "ranged" || s === "twohand") return "twohand";
  if (s === "held" || (s === "offhand" && sub === "Shield")) return "offhand";
  if (s === "offhand") return "onehand";
  if (s === "mainhand" || s === "onehand") return st.sp > 0 ? "mainhand_caster" : "onehand";
  return null;
}

function pvpCostOf(it) {
  const C = DATA.pvpCosts;
  if (it.wg) {
    const W = C && C.wintergrasp;
    if (!W) return { cost: null, emblem: null, wg: true };
    const key = it.s === "trinket" ? (it.ilvl === 213 ? "trinket213" : null) : it.s;
    const V = W.vendors[state.faction === "horde" ? "horde" : "alliance"];
    return { cost: null, emblem: null, wg: true, marks: key ? W.marks[key] || null : null, vendor: it.ilvl >= 245 ? V.high : V.base };
  }
  if (!C) return { cost: null, emblem: null };
  const m = /^(Savage|Hateful|Deadly|Furious|Relentless|Wrathful) Gladiator's/.exec(it.n), season = m ? m[1].toLowerCase() : null, slot = pvpSlotKey(it);
  let cost = null, emblem = null;
  if (season && slot) {
    const S = C.seasons[season];
    if (S) {
      if (PVP_SET.includes(slot)) cost = (S.set || {})[slot];
      else if (slot === "relic") cost = S.relic;
      else if (S.offset && S.offset[slot]) cost = S.offset[slot];
      else { const W = it.ilvl >= 277 ? S.weaponsT2 : S.weaponsT1; cost = W ? W[slot] : null; }
    }
    const E = C.emblemAlt[season];
    if (E && PVP_SET.includes(slot) && E[slot]) emblem = { cur: E.cur, n: E[slot] };
  } else if (/^Battlemaster's/.test(it.n) && it.ilvl === 245) cost = C.misc.battlemaster245;
  else if (/^Medallion of the/.test(it.n) && it.ilvl === 264) cost = C.misc.medallion264;
  cost = cost || null;
  return { cost, emblem };
}

function pvpKind(c) {
  if (c.wg) return "wg";
  if (c.cost && c.cost.honor > 0 && c.cost.arena > 0) return "both";
  if (c.cost && c.cost.arena > 0) return "arena";
  if (c.cost && c.cost.honor > 0) return "honor";
  return c.emblem ? "emblem" : "none";
}

const PVP_KINDS = ["honor", "arena", "both", "wg", "emblem", "none"];

const PVP_KIND_LABEL = { honor: ["Solo honor", "Honor only"], arena: ["Solo puntos de arena", "Arena points only"], both: ["Arena + honor", "Arena + honor"], wg: ["Wintergrasp", "Wintergrasp"], emblem: ["Solo emblemas", "Emblems only"], none: ["Sin dato de costo", "No cost data"] };

const pvpFmt = (n) => Number(n).toLocaleString(state.lang === "en" ? "en-US" : "es-CO");

function pvpCostHtml(c) {
  const parts = [];
  if (c.cost) {
    if (c.cost.honor > 0) parts.push(pvpFmt(c.cost.honor) + " " + L("honor", "honor"));
    if (c.cost.arena > 0) parts.push(pvpFmt(c.cost.arena) + " " + L("puntos de arena", "arena points"));
  }
  if (c.wg) {
    const v = c.vendor ? '<span class="pvp-alt">' + esc(c.vendor) + "</span>" : "";
    return c.marks
      ? '<span class="pvp-cost">' + c.marks + " " + L("marcas de Wintergrasp", "Wintergrasp marks") + "</span>" + v
      : '<span class="pvp-alt">' + L("Wintergrasp · costo sin dato", "Wintergrasp · cost unknown") + "</span>" + v;
  }
  let h = parts.length ? '<span class="pvp-cost">' + parts.join(" + ") + "</span>" : "";
  if (c.cost && c.cost.rating > 0) h += '<span class="bis-emb">rating ' + c.cost.rating + "</span>";
  if (c.emblem) h += '<span class="pvp-alt">' + (parts.length ? L("o ", "or ") : "") + c.emblem.n + " " + esc(CURRENCY_LABEL[c.emblem.cur][state.lang === "en" ? 1 : 0]) + "</span>";
  return h || '<span class="pvp-alt">' + L("costo sin dato", "cost unknown") + "</span>";
}

const pvpCtx = { data: null };

function pvpLine(x, cur) {
  const icon = x.it.i ? '<img class="bis-ic" src="' + esc(iconSrc(x.it.i)) + '" alt="" loading="lazy" onerror="this.style.visibility=\'hidden\'">' : '<span class="bis-ic"></span>';
  return "<li>" + icon + "<div>" + itemLink(x.id, false, "bis-name") + emblemGain(x.it, x.sc, cur) + '<span class="bis-sub">iLvl ' + x.it.ilvl + " · " + pvpCostHtml(x.c) + "</span></div></li>";
}

function renderPvp(data) {
  pvpCtx.data = data;
  const spec = currentSpec(), w = weightsFor(spec, true, 80), o80 = { level: 80, faction: state.faction };
  const byKey = {};
  data.rows.forEach((r) => { const k = r.slot.replace(/\d$/, ""); (byKey[k] = byKey[k] || { items: [], seen: new Set() }); });
  for (const id in GEAR_ITEMS) {
    const raw = GEAR_ITEMS[id];
    if (!raw.pvp || raw.req !== 80 || raw.ilvl < 200 || !(raw.wg || PVP_NAME.test(raw.n))) continue;
    const fm = /of the (Alliance|Horde)$/.exec(raw.n);
    if (fm && fm[1].toLowerCase() !== state.faction) continue; // el medallón de la otra facción no sirve
    const it = levelItem(raw, 80), r = evalItem(it, spec, w, o80, true, false);
    if (!r) continue;
    if (!state.pvpAllSpecs) {
      const st = it.st || {}, main = ["str", "agi", "int"].filter((k) => st[k] > 0);
      if (!r.rel || (main.length && !main.includes(spec.primary))) continue;
    }
    const c = pvpCostOf(raw);
    r.pk.forEach((k) => {
      const b = byKey[k], key = it.n + "|" + it.ilvl;
      if (!b || b.seen.has(key)) return;
      b.seen.add(key);
      b.items.push({ id, it, sc: bisScore(spec, w, raw), c, kind: pvpKind(c) });
    });
  }
  const all = {};
  Object.values(byKey).forEach((b) => b.items.forEach((x) => { all[x.kind] = (all[x.kind] || 0) + 1; }));
  const kinds = PVP_KINDS.filter((k) => all[k]);
  const picked = (state.pvpTypes || []).filter((k) => kinds.includes(k));
  const show = picked.length ? picked : kinds;
  $("pvpHeading").textContent = L("Equipo PvP", "PvP gear");
  $("pvpIntro").textContent = L("Todas las piezas PvP de nivel 80 con su costo, de mejor a peor por slot (puntuación con resistencia PvP). El porcentaje compara con la pieza que llevas puesta en ese slot. Separa lo que se compra solo con honor de lo que pide puntos de arena. «rating» es la valoración de arena que exige la pieza.", "All level 80 PvP pieces with their cost, best to worst per slot (scored with PvP resilience). The percentage compares with the piece you wear in that slot. It separates what is bought with honor only from what needs arena points. “rating” is the arena rating the piece requires.");
  $("pvpAllSpecsText").textContent = L("Incluir piezas de otras especialidades de mi clase", "Include pieces for other specs of my class");
  $("pvpAllSpecs").checked = !!state.pvpAllSpecs;
  $("pvpFilter").innerHTML = kinds.map((k) => '<button type="button" data-pvp="' + k + '" aria-pressed="' + picked.includes(k) + '">' + esc(PVP_KIND_LABEL[k][state.lang === "en" ? 1 : 0]) + "<small>" + all[k] + "</small></button>").join("") +
    (picked.length ? '<button type="button" data-pvp="*">' + L("Ver todos", "Show all") + "</button>" : "");
  let covered = 0, total = 0;
  $("pvpGrid").innerHTML = data.rows.map((r) => {
    const b = byKey[r.slot.replace(/\d$/, "")], cur = rowCurrent(r, spec, w);
    const list = (b ? b.items : []).filter((x) => show.includes(x.kind)).sort((a, c) => c.sc - a.sc || c.it.ilvl - a.it.ilvl);
    if (list.length) covered++;
    total += list.length;
    const worn = cur.items.map((it) => it.n).join(" · ");
    const head = '<div class="emb-cur">' + (worn ? L("Llevas: ", "Wearing: ") + esc(worn) : L("Sin pieza indicada", "No piece set")) + "</div>";
    const body = list.length ? "<ol>" + list.slice(0, EMB_SHOW).map((x) => pvpLine(x, cur)).join("") + "</ol>" +
      (list.length > EMB_SHOW ? '<details class="emb-more"><summary>' + L("Ver " + (list.length - EMB_SHOW) + " más", "See " + (list.length - EMB_SHOW) + " more") + "</summary><ol>" + list.slice(EMB_SHOW).map((x) => pvpLine(x, cur)).join("") + "</ol></details>" : "")
      : '<div class="bis-empty">' + L("Sin piezas PvP para este slot", "No PvP pieces for this slot") + "</div>";
    return '<article class="bis-card emb-card"><h3>' + esc(bisPairLabel(r.slot)) + "</h3>" + head + body + "</article>";
  }).join("");
  $("pvpCount").textContent = total + L(" piezas en ", " pieces in ") + covered + " / " + data.rows.length + " slots";
}
$("pvpAllSpecs").addEventListener("change", (e) => {
  state.pvpAllSpecs = e.target.checked;
  persist();
  if (pvpCtx.data) renderPvp(pvpCtx.data);
});
$("pvpFilter").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-pvp]");
  if (!b) return;
  const k = b.dataset.pvp, cur = new Set(state.pvpTypes || []);
  if (k === "*") cur.clear(); else if (cur.has(k)) cur.delete(k); else cur.add(k);
  state.pvpTypes = PVP_KINDS.filter((x) => cur.has(x));
  persist();
  if (pvpCtx.data) renderPvp(pvpCtx.data);
});

function embAvailable(it, ph) {
  const o = bisOpts(ph);
  if (o.fresh && !freshAccessible(it)) return false;
  return !(o.raidOpen != null ? raidGated(it) && it.ph > o.raidOpen : o.phase && it.ph > o.phase);
}

const embFrom = (it) => { const t = BIS_TABS.find((ph) => embAvailable(it, ph)); return t ? bisTabShort(t) : ""; };

function renderEmblems(data, ph) {
  emblemCtx.data = data; emblemCtx.ph = ph;
  const spec = currentSpec(), w = weightsFor(spec, false, 80), o80 = { level: 80, faction: state.faction };
  const byKey = {};
  data.rows.forEach((r) => { const k = r.slot.replace(/\d$/, ""); (byKey[k] = byKey[k] || { r, items: [], seen: new Set() }); });
  for (const id in GEAR_ITEMS) {
    const raw = GEAR_ITEMS[id];
    if (!isEmblemItem(raw) || (!state.showHeirlooms && DATA.heirlooms[id])) continue;
    const it = levelItem(raw, 80), r = evalItem(it, spec, w, o80, true, false);
    if (!r) continue;
    if (!state.embAllSpecs && !(r.rel && emblemFits(it, spec, w))) continue;
    r.pk.forEach((k) => {
      const b = byKey[k];
      if (!b || b.seen.has(it.n)) return;
      b.seen.add(it.n);
      b.items.push({ id, it, sc: bisScore(spec, w, raw), ok: embAvailable(it, ph) });
    });
  }
  const all = {};
  Object.values(byKey).forEach((b) => b.items.forEach((x) => { if (!state.embOnlyPhase || x.ok) all[x.it.src.cur] = (all[x.it.src.cur] || 0) + 1; }));
  const types = EMB_ORDER.filter((k) => all[k]);
  const picked = (state.embTypes || []).filter((k) => types.includes(k));
  const show = picked.length ? picked : types;
  $("emblemHeading").textContent = L("Equipo de emblemas", "Emblem gear");
  $("emblemIntro").textContent = L("Todo lo que se compra con emblemas, de mejor a peor por slot. El porcentaje compara con la pieza que llevas puesta en ese slot (márcalas en «Tu equipo actual»). Las piezas de fases posteriores salen atenuadas con la fase en que abren. Elige uno o varios tipos de emblema; sin elegir ninguno se ven todos.", "Everything that can be bought with emblems, best to worst per slot. The percentage compares with the piece you wear in that slot (set them in “Your current gear”). Pieces from later phases are dimmed with the phase they open in. Pick one or several emblem types; with none picked all are shown.");
  $("embOnlyPhaseText").textContent = L("Solo lo disponible en la fase elegida", "Only what is available in the chosen phase");
  $("embAllSpecsText").textContent = L("Incluir piezas de otras especialidades de mi clase", "Include pieces for other specs of my class");
  $("embOnlyPhase").checked = !!state.embOnlyPhase;
  $("embAllSpecs").checked = !!state.embAllSpecs;
  $("emblemFilter").innerHTML = types.map((k) => '<button type="button" data-emb="' + k + '" aria-pressed="' + picked.includes(k) + '">' + esc(CURRENCY_LABEL[k][state.lang === "en" ? 1 : 0]) + "<small>" + all[k] + "</small></button>").join("") +
    (picked.length ? '<button type="button" data-emb="*">' + L("Ver todos", "Show all") + "</button>" : "");
  let covered = 0, total = 0;
  $("emblemGrid").innerHTML = data.rows.map((r) => {
    const b = byKey[r.slot.replace(/\d$/, "")], cur = rowCurrent(r, spec, w);
    const list = (b ? b.items : []).filter((x) => show.includes(x.it.src.cur) && (!state.embOnlyPhase || x.ok)).sort((a, c) => c.sc - a.sc || c.it.ilvl - a.it.ilvl);
    if (list.length) covered++;
    total += list.length;
    const worn = cur.items.map((it) => it.n).join(" · ");
    const head = '<div class="emb-cur">' + (worn ? L("Llevas: ", "Wearing: ") + esc(worn) : L("Sin pieza indicada", "No piece set")) + "</div>";
    const body = list.length ? "<ol>" + list.slice(0, EMB_SHOW).map((x) => emblemLine(x, cur)).join("") + "</ol>" +
      (list.length > EMB_SHOW ? '<details class="emb-more"><summary>' + L("Ver " + (list.length - EMB_SHOW) + " más", "See " + (list.length - EMB_SHOW) + " more") + "</summary><ol>" + list.slice(EMB_SHOW).map((x) => emblemLine(x, cur)).join("") + "</ol></details>" : "")
      : '<div class="bis-empty">' + L("Sin piezas de emblemas para este slot", "No emblem pieces for this slot") + "</div>";
    return '<article class="bis-card emb-card"><h3>' + esc(bisPairLabel(r.slot)) + "</h3>" + head + body + "</article>";
  }).join("");
  $("emblemCount").textContent = total + L(" piezas en ", " pieces in ") + covered + " / " + data.rows.length + " slots";
}
["embOnlyPhase", "embAllSpecs"].forEach((id) => $(id).addEventListener("change", (e) => {
  state[id] = e.target.checked;
  persist();
  if (emblemCtx.data) renderEmblems(emblemCtx.data, emblemCtx.ph);
}));
$("emblemFilter").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-emb]");
  if (!b) return;
  const k = b.dataset.emb, cur = new Set(state.embTypes || []);
  if (k === "*") cur.clear(); else if (cur.has(k)) cur.delete(k); else cur.add(k);
  state.embTypes = EMB_ORDER.filter((x) => cur.has(x));
  persist();
  if (emblemCtx.data) renderEmblems(emblemCtx.data, emblemCtx.ph);
});

function bisCompletes(e, data) {
  if (!data.totals || !data.caps) return "";
  const ks = Object.keys(data.caps).filter((k) => (data.totals[k] || 0) < data.caps[k] && ((e.it.st || {})[k] || 0) > 0);
  return ks.length ? '<span class="bis-fill">' + L("completa ", "fills ") + esc(ks.map((k) => partLabel(k).toLowerCase()).join(" + ")) + "</span>" : "";
}

function bisPairLabel(slot) { return slot === "ring1" ? t("bisPairRing") : slot === "trinket1" ? t("bisPairTrinket") : (SLOT_LABEL[state.lang] || SLOT_LABEL.es)[slot] || slot; }

function bisOwned(r) {
  const g = equippedMap(), slots = r.pair ? [r.slot, r.slot.slice(0, -1) + "2"] : [r.slot];
  const names = new Set(slots.map((sl) => g[sl] && gearItem(g[sl]) && gearItem(g[sl]).n).filter(Boolean));
  return names;
}
/* ---------- Gemas y encantamientos (Icy Veins / Wowhead por especialidad) ---------- */

const GEM_COLORS = { red: ["Roja", "Red"], yellow: ["Amarilla", "Yellow"], blue: ["Azul", "Blue"], prismatic: ["Prismática", "Prismatic"], meta: ["Meta", "Meta"] };

const ES_MARK = /\b(si|para|el|la|los|las|con|una|un|solo|ranura|ranuras|gema|gemas|cuando|hasta|tras|una vez|que|del|en|de|se|ya|aún|alcanzado|alcanzó|llegó|falta|bonus es|variante|perfil|máximo|amenaza|menor|inferior|débiles|ignorando|alternativa|ignora|busca|tiene|está|por|mejor|pieza|demás|resto|azules|azul|roja|rojas|activa|activar)\b/i;

const NOTE_EN = [
  [/\+1 ranura/g, "+1 socket"], [/\bo (?=[A-Z+])/g, "or "], [/ o (?=[A-Z+])/g, " or "], [/si falta golpe/g, "if hit is missing"], [/si falta Hit para el cap de/g, "if short of Hit for the cap of"],
  [/si falta Hit para los/g, "if short of Hit for"], [/si falta Hit/g, "if Hit is missing"], [/si falta Defense/g, "if Defense is missing"], [/si se ignora el bonus/g, "if the socket bonus is ignored"],
  [/en el resto de ranuras azules/g, "in the remaining blue sockets"], [/en todas las demás ranuras azules/g, "in all other blue sockets"], [/en las demás ranuras azules/g, "in the other blue sockets"],
  [/1 sola en la pieza con mejor bonus de (\w+) para activar/g, "just 1 on the piece with the best $1 bonus to activate"], [/1 sola en la pieza con mejor bonus para activar/g, "just 1 on the piece with the best bonus to activate"],
  [/1 sola para activar/g, "just 1 to activate"], [/1 sola/g, "just 1"], [/una vez alcanzado el hard cap de/g, "once the hard cap of"], [/una vez alcanzado el cap de/g, "once the cap of"],
  [/hasta alcanzar exactamente/g, "up to exactly"], [/hasta alcanzar/g, "up to"], [/hasta el cap de/g, "up to the cap of"], [/solo si falta para el cap de/g, "only if short of the cap of"],
  [/o bonus >= /g, "or bonus >= "], [/para activar meta o bonus >= /g, "to activate the meta or bonus >= "], [/para máximo EHP/g, "for maximum EHP"], [/para amenaza/g, "for threat"],
  [/si el bonus es >= /g, "if the bonus is >= "], [/cuando el bonus sea >= /g, "when the bonus is >= "], [/para activar la meta/g, "to activate the meta"], [/para activar/g, "to activate"]
];

function noteText(str) {
  if (!str) return "";
  if (state.lang !== "en") return str.replace(/ ID: \d+/g, "");
  const dict = ENG.gemNotesEn || {};
  return str.replace(/\(([^)]*)\)/g, (m, g) => {
    const k = g.replace(/ ID: \d+/g, "").trim();
    if (dict[k]) return "(" + dict[k] + ")";
    let x = g;
    NOTE_EN.forEach(([re, to]) => { x = x.replace(re, to); });
    return ES_MARK.test(x) ? "" : "(" + x + ")";
  }).replace(/ ID: \d+/g, "").replace(/\s+\(\)/g, "").replace(/\s+$/, "");
}

const gemColorName = (c) => (GEM_COLORS[c] || [c, c])[state.lang === "en" ? 1 : 0];

const gemLink = (g) => '<a class="gem-link" href="https://wotlk.evowow.com/?item=' + g.id + '" target="_blank" rel="noopener">' + esc(g.name) + "</a>";

const enchLink = (g) => (g.kind === "item" && g.id ? '<a class="gem-link" href="https://wotlk.evowow.com/?item=' + g.id + '" target="_blank" rel="noopener">' + esc(g.name) + "</a>" : '<a class="gem-link" href="https://wotlk.evowow.com/?search=' + encodeURIComponent(g.name) + '" target="_blank" rel="noopener">' + esc(g.name) + "</a>");

const refFor = () => (ENG.refGems || {})[state.cls + "|" + state.spec] || null;
// La hebilla de cinturón (encantamiento «Eternal Belt Buckle» de la guía) añade un socket prismático.

const extraSocketsFor = (key, ref) => (key === "waist" && ref.enchants.waist && /Belt Buckle/i.test(ref.enchants.waist.name) ? ["prismatic"] : []);

function gemPlan(it, ref, w, extra) {
  const cols = (it.sg || []).concat(extra || []);
  if (!cols.length) return null;
  const gv = (g) => Object.entries(g.st || {}).reduce((a, [k, v]) => a + v * (w[k] || 0), 0);
  const best = (list) => (list || []).reduce((m, g) => (!m || gv(g) > gv(m) ? g : m), null);
  const pool = [].concat(ref.red, ref.yellow, ref.blue).filter((g, i, a) => a.findIndex((h) => h.name === g.name) === i);
  const fitting = (c) => (c === "prismatic" ? pool : pool.filter((g) => gemColors(g.name).includes(c)));
  const any = best(pool);
  const matched = cols.map((c) => best(fitting(c)) || any);
  const bonusVal = Object.entries(it.sb || {}).reduce((a, [k, v]) => a + v * (w[k] || 0), 0);
  const sumM = matched.reduce((a, g) => a + (g ? gv(g) : 0), 0) + bonusVal;
  const sumA = cols.length * (any ? gv(any) : 0);
  const respect = bonusVal > 0 && sumM >= sumA;
  return { gems: respect ? matched : cols.map(() => any), respect, bonus: it.sb || {}, cols };
}

const gemColorOf = (ref, g) => { const c = gemColors(g && g.name).slice().sort().join(); return { red: "red", yellow: "yellow", blue: "blue", "blue,red": "purple", "red,yellow": "orange", "blue,yellow": "green", "blue,red,yellow": "prismatic" }[c] || "prismatic"; };
// Kit de armadura de peletería (+18 Aguante): alternativa para tanques en pecho y pies (ID de objeto confirmado en Wowhead).

const ENCH_EXTRA = [{ name: "Heavy Borean Armor Kit", id: 38376, kind: "item", slots: ["chest", "feet"], st: { sta: 18 }, stats: "+18 Stamina", kit: true }];

const sameStatKeys = (a, b) => { const ka = Object.keys(a.st || {}).sort().join(), kb = Object.keys(b.st || {}).sort().join(); return !!ka && ka === kb; };

const statTotal = (g) => Object.values(g.st || {}).reduce((a, v) => a + v, 0);

function enchChoices(slot, ref, spec) {
  const prim = ref.enchants[slot];
  if (!prim) return null;
  const extras = spec.role === "tank" ? ENCH_EXTRA.filter((x) => x.slots.includes(slot)) : [];
  const others = (prim.alts || []).concat(extras).filter((x, i, arr) => x.name !== prim.name && arr.findIndex((y) => y.name === x.name) === i);
  let best = prim;
  others.forEach((x) => { if (sameStatKeys(best, x) && statTotal(x) > statTotal(best)) best = x; });
  const key = (x) => (sameStatKeys(best, x) ? statTotal(x) : -1);
  return { prim, best, others: [prim].concat(others).filter((x) => x !== best).sort((a, b) => key(b) - key(a)) };
}

function enchHtml(slot, ref, spec, w, compact) {
  const c = enchChoices(slot, ref, spec);
  if (!c) return "";
  const stat = (g) => (g.stats ? " " + noteText(g.stats) : "");
  const val = (g) => enchValueText(g, spec, w);
  let h = enchLink(c.best) + ' <span class="bis-fx-st">' + esc(noteText(c.best.stats || "")) + val(c.best) + "</span>";
  const short = (g) => noteText(g.stats || "").replace(/\s*\(.*$/, "");
  if (c.best !== c.prim) {
    const stName = partLabel(Object.keys(c.best.st)[0]).toLowerCase(), why = /speed/i.test(c.prim.stats || "") ? L("por la velocidad", "for the speed") : L("por su efecto extra", "for its extra effect");
    h += '<span class="bis-fx-note">' + L("La guía de Icy Veins recomienda " + c.prim.name + " (" + short(c.prim) + ") " + why + "; esta opción da más " + stName + ".", "The Icy Veins guide recommends " + c.prim.name + " (" + short(c.prim) + ") " + why + "; this option gives more " + stName + ".") + "</span>";
  }
  if (!compact && c.others.length) h += '<span class="bis-fx-note">' + L("Otras opciones: ", "Other options: ") + c.others.map((x) => esc(x.name) + (short(x) ? " (" + esc(short(x)) + ")" : "")).join(" · ") + "</span>";
  return h;
}

function bisFx(r) {
  const ref = refFor(), e = r.list[0];
  if (!ref || !e) return "";
  const parts = [], spec = currentSpec(), w = weightsFor(spec, false, 80);
  const plan = gemPlan(e.it, ref, w, extraSocketsFor(r.slot, ref));
  if (plan || e.it.mt) {
    const counts = [];
    (plan ? plan.gems : []).filter(Boolean).forEach((g) => { const f = counts.find((c) => c.g === g); if (f) f.n++; else counts.push({ g, n: 1 }); });
    const gems = counts.map((c) => '<span class="gem g-' + gemColorOf(ref, c.g) + '"></span>' + (c.n > 1 ? c.n + "× " : "") + gemLink(c.g));
    if (e.it.mt && ref.meta) gems.unshift('<span class="gem g-meta"></span>' + gemLink(ref.meta));
    const bonusTxt = plan && Object.keys(plan.bonus).length ? Object.entries(plan.bonus).map(([k, v]) => "+" + v + " " + partLabel(k)).join(" ") : "";
    const how = !plan || !bonusTxt ? "" : plan.respect ? ' <span class="bis-fx-st">· ' + L("respeta los colores: bonus ", "match colors: bonus ") + esc(bonusTxt) + "</span>" : ' <span class="bis-fx-st">· ' + L("ignora el bonus (", "ignore the bonus (") + esc(bonusTxt) + ")</span>";
    if (gems.length) parts.push('<div class="bis-fx-row"><b>' + t("gemSockets") + "</b> " + gems.join(" · ") + how + "</div>");
  }
  if (ref.enchants[r.slot]) parts.push('<div class="bis-fx-row"><b>' + t("gemEnchant") + "</b> " + enchHtml(r.slot, ref, spec, w, true) + "</div>");
  return parts.length ? '<div class="bis-fx">' + parts.join("") + "</div>" : "";
}

function enchValueText(en, spec, w) {
  const total = Object.entries(en.st || {}).reduce((a, [k, v]) => a + v * (w[k] || 0), 0), main = w[spec.primary] || 0;
  if (!total || !main) return "";
  return " · " + L("equivale a ≈ ", "worth ≈ ") + Math.round(total / main) + " " + partLabel(spec.primary);
}

function renderGems() {
  const ref = refFor(), box = $("gemBody");
  $("gemSpec").textContent = state.cls + " · " + state.spec;
  if (!ref) { box.innerHTML = ""; return; }
  const col = (title, list) => '<article class="bis-card"><h3>' + esc(title) + "</h3>" + (list.length ? "<ol class=\"gem-list\">" + list.map((g, i) => "<li>" + (i === 0 ? rankPill("1ª") : rankPill(i + 1 + "ª")) + "<div>" + gemLink(g) + '<span class="bis-sub">' + esc(noteText(g.stats)) + "</span></div></li>").join("") + "</ol>" : '<div class="bis-empty">—</div>') + "</article>";
  const metaList = ref.meta ? [ref.meta] : [];
  // Cada columna solo muestra gemas que encajan con ese color de ranura (una gema azul pura no va en la roja ni en la amarilla).
  const fitColor = (list, c) => (list || []).filter((g) => gemColors(g.name).includes(c));
  const slotsOrder = ["head", "shoulder", "back", "chest", "wrist", "hands", "waist", "legs", "feet", "mainhand", "offhand", "ranged"];
  const labels = SLOT_LABEL[state.lang] || SLOT_LABEL.es;
  const ench = slotsOrder.filter((k) => ref.enchants[k]).map((k) => "<li><span class=\"gem-slot\">" + esc(labels[k] || k) + '</span><div class="gem-ench-cell">' + enchHtml(k, ref, currentSpec(), weightsFor(currentSpec(), false, 80), false) + "</div></li>").join("");
  const rule = state.lang === "en" ? ref.ruleEn || "" : ref.rule;
  const own = ownGems();
  const ench2 = slotsOrder.filter((k) => ref.enchants[k]).map((k) => '<li class="gown">' + iconBox(null, glyphFor(k), { s: 36 }) + '<div class="gown-t"><span class="mute">' + esc(labels[k] || k) + '</span></div><div class="gem-ench-cell gown-g">' + enchHtml(k, ref, currentSpec(), weightsFor(currentSpec(), false, 80), false) + "</div></li>").join("");
  box.innerHTML = own.html + '<div class="gem-ench-wrap"><h3>' + t("gemEnchants") + '</h3><ol class="gem-ench gem-list">' + ench2 + "</ol></div>" +
    '<details class="gem-ref"><summary>' + L("Gemas recomendadas por color", "Recommended gems by color") + '</summary><div class="bis-grid">' + col(t("gemMeta"), metaList) + col(gemColorName("red"), fitColor(ref.red, "red")) + col(gemColorName("yellow"), fitColor(ref.yellow, "yellow")) + col(gemColorName("blue"), fitColor(ref.blue, "blue")) + "</div></details>" +
    (rule ? '<p class="gem-rule"><b>' + t("gemRule") + "</b> " + esc(rule) + "</p>" : "");
}

function bisScore(spec, w, it) {
  const r = evalEquip(levelItem(it, 80), spec, w, { level: 80, faction: state.faction });
  return r ? r.score : 0;
}

const GLYPH_PATH = { head: "M5 15a7 7 0 0 1 14 0v4H5zM5 15h14M12 8v7", neck: "M5 4c0 7 3 10 7 10s7-3 7-10M12 14l-3 4 3 3 3-3z", shoulder: "M3 16c0-5 4-9 9-9s9 4 9 9v2H3zM9 18v-5M15 18v-5", back: "M8 4h8l3 16H5zM12 4v16", chest: "M8 4L3 8l3 4v8h12v-8l3-4-5-4-2 2h-4z", wrist: "M5 8h14v9H5zM5 11h14M5 14h14", hands: "M7 20v-6L5 9l2-1 2 3V4h2v7V3h2v8V5h2v9l2-3 1 1-3 8z", waist: "M3 9h18v5H3zM9 8v7h6V8z", legs: "M7 3h10l1 18h-5l-1-9-1 9H6z", feet: "M9 3h5v9l6 3v5H5v-4l4-2z", ring: "M12 21a6 6 0 1 1 0-12 6 6 0 0 1 0 12zM10 3h4l-2 4z", trinket: "M12 3l7 7-7 11-7-11zM5 10h14", weapon: "M18 3l3 3L10 17l-3-3zM6 15l3 3-3 3-3-3z", shield: "M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z", relic: "M12 3v18M7 8h10M9 21h6", gem: "M7 4h10l4 5-9 11L3 9zM3 9h18M9 4l3 5 3-5", coin: "M12 21a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM12 8v8M9 10.5h4.5", arch: "M5 21V10a7 7 0 0 1 14 0v11zM12 14v4", scroll: "M6 4h12v14l-3 3H6zM9 8h6M9 12h6" };
document.body.insertAdjacentHTML("afterbegin", '<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>' + Object.entries(GLYPH_PATH).map(([k, d]) => '<symbol id="s-' + k + '" viewBox="0 0 24 24"><path d="' + d + '"/></symbol>').join("") + "</defs></svg>");

const GLYPH_OF = { ring1: "ring", ring2: "ring", trinket1: "trinket", trinket2: "trinket", mainhand: "weapon", offhand: "shield", ranged: "relic", relic: "relic" };

const glyphFor = (slot) => (GLYPH_PATH[slot] ? slot : GLYPH_OF[slot] || "trinket");

function iconBox(it, glyph, o) {
  o = o || {};
  const bd = o.bd ? '<i class="bd' + (o.ok ? " k" : "") + '">' + esc(o.bd) + "</i>" : "";
  return '<span class="ic q' + (it ? it.q || 0 : 0) + (o.empty ? " e" : "") + '" style="--s:' + (o.s || 44) + 'px"><svg><use href="#s-' + glyph + '"/></svg>' + (it && it.i ? '<img src="' + esc(iconSrc(it.i)) + '" alt="" loading="lazy" onerror="this.remove()">' : "") + bd + "</span>";
}

const srcGlyph = (kind) => (/vend/i.test(kind) ? "coin" : /misi|quest/i.test(kind) ? "scroll" : "arch");

const srcLine = (it) => { const o = obtainInfo(it); return '<svg viewBox="0 0 24 24"><use href="#s-' + srcGlyph(o.kind) + '"/></svg>' + esc(String(o.detail || o.kind || "").replace(/\s·\s/g, ", ")); };

let routeCtx = { sig: "" };

const ROUTE_LEFT = ["head", "neck", "shoulder", "back", "chest", "wrist"], ROUTE_RIGHT = ["hands", "waist", "legs", "feet", "ring1", "ring2", "trinket1", "trinket2"], ROUTE_WEAP = ["mainhand", "offhand", "ranged", "relic"];

function routeTile(x, sel) {
  const have = x.cur.items[0], best = x.ups[0], state = !x.cur.hasAny ? "empty" : x.ups.length ? "upg" : "max";
  const gain = best && best.gain !== Infinity ? gainTxt(best.gain) : "", glyph = glyphFor(x.key);
  const showIt = have || (best && best.it);
  const bd = state === "max" ? "✓" : state === "upg" ? gain : best ? L("nuevo", "new") : "";
  return '<button type="button" class="rt ' + state + (sel ? " sel" : "") + '" data-slot="' + esc(x.key) + '" aria-pressed="' + (sel ? "true" : "false") + '">' + iconBox(have, glyph, { empty: !have, bd, ok: state === "max", s: 48 }) +
    '<span class="tx"><span class="mute">' + esc(x.label) + '</span><span class="nm q' + (have ? have.q || 0 : 0) + '">' + (have ? esc(have.n) : '<span class="mute">' + L("sin pieza", "empty") + "</span>") + "</span></span></button>";
}

function routeDrawer(x, hasGear) {
  if (!x) return "";
  const ref = refFor(), spec = currentSpec(), w = weightsFor(spec, false, 80), have = x.cur.items[0], glyph = glyphFor(x.key);
  const pos = have ? (() => { const i = x.r.list.findIndex((e) => e.it.n === have.n); return i >= 0 ? bisLabel(i, x.r.pair) : L("fuera del top", "outside the top"); })() : "";
  const line = (u, i) => '<li class="u"><span class="p' + (u.gain === Infinity ? " empty" : "") + '">' + (u.gain === Infinity ? L("nueva", "new") : gainTxt(u.gain)) + "</span>" + iconBox(u.it, glyph, { s: 40 }) + '<div><span class="nm q' + (u.it.q || 0) + '">' + itemLink(gameId(u.it), false, "bis-name") + "</span>" + (i === 0 && x.r.list[0] && x.r.list[0].it.n === u.it.n ? '<span class="rd-best">' + L("mejor opción", "best option") + "</span>" : "") + "<small>iLvl " + u.it.ilvl + " " + srcLine(u.it) + "</small></div></li>";
  const shown = x.ups.slice(0, 4), rest = x.ups.slice(4, 30);
  const fx = [];
  if (ref && ref.enchants[x.r.slot]) fx.push("<span><b>" + t("gemEnchant") + "</b>" + enchHtml(x.r.slot, ref, spec, w, true) + "</span>");
  const sk = have && ((have.sg || []).length || have.mt) ? "<span><b>" + t("gemSockets") + "</b>" + (have.mt ? L("meta", "meta") + ", " : "") + (have.sg || []).map((c) => gemColorLabelOf(c)).join(", ") + ' · <a href="#gemPanel">' + L("ver gemas", "see gems") + "</a></span>" : "";
  if (sk) fx.unshift(sk);
  return '<div class="rd-head">' + iconBox(have, glyph, { empty: !have, s: 56 }) + "<div><h3>" + esc(x.label) + '</h3><span class="mute">' + (have ? esc(have.n) + ", iLvl " + have.ilvl + (pos ? ", " + L("tu puesto: ", "your rank: ") + pos : "") : L("Sin pieza equipada", "Nothing equipped")) + "</span></div></div>" +
    (x.ups.length ? '<p class="rd-have">' + (hasGear && have ? L("Estas piezas te mejoran:", "These pieces upgrade you:") : L("Lo primero que te conviene conseguir:", "What to get first:")) + '</p><ol class="rd-list">' + shown.map(line).join("") + "</ol>" +
      (rest.length ? '<details class="rd-more"><summary>' + L("Ver " + rest.length + " mejoras más", "See " + rest.length + " more upgrades") + '</summary><ol class="rd-list">' + rest.map(line).join("") + "</ol></details>" : "") : '<p class="rd-have rd-ok">✓ ' + L("Ya llevas lo mejor de esta etapa en este slot.", "You already wear the best of this stage in this slot.") + "</p>") +
    (fx.length ? '<div class="rd-fx">' + fx.join("") + "</div>" : "");
}

function expandPairs(rows, data) {
  const spec = currentSpec(), w = weightsFor(spec, false, 80), labels = SLOT_LABEL[state.lang] || SLOT_LABEL.es, out = [];
  rows.forEach((x) => {
    if (!x.r.pair) { out.push(Object.assign({}, x, { key: x.r.slot })); return; }
    const keys = [x.r.slot, x.r.slot.slice(0, -1) + "2"], full = rowCurrent(x.r, spec, w);
    keys.forEach((k) => {
      const it = full.bySlot[k] || null, score = it ? bisScore(spec, w, it) : 0;
      const cur = { items: it ? [it] : [], bySlot: full.bySlot, names: full.names, score, sum: score, hasAny: !!it };
      out.push({ r: x.r, key: k, label: labels[k] || k, cur, ups: rowUpgrades(x.r, data, spec, w, cur, k) });
    });
  });
  return out;
}

function renderRouteBoard(rows, withUps, hasGear) {
  const by = {};
  expandPairs(rows, routeCtx.data).forEach((x) => { by[x.key] = x; });
  const sig = state.bisPhase + "|" + JSON.stringify(equippedMap());
  if (routeCtx.sig !== sig) { routeCtx.sig = sig; state.routeSlotUser = false; }
  const bestKey = Object.keys(by).filter((k) => by[k].ups.length).sort((a, b) => (by[b].ups[0].gain === Infinity ? 1e9 : by[b].ups[0].gain) - (by[a].ups[0].gain === Infinity ? 1e9 : by[a].ups[0].gain))[0];
  if (!state.routeSlotUser || !by[state.routeSlot]) state.routeSlot = bestKey || Object.keys(by)[0];
  const col = (keys) => '<div class="rcol">' + keys.filter((k) => by[k]).map((k) => routeTile(by[k], k === state.routeSlot)).join("") + "</div>";
  $("routeBoard").innerHTML = col(ROUTE_LEFT) + col(ROUTE_RIGHT) + '<div class="rweap">' + ROUTE_WEAP.filter((k) => by[k]).map((k) => routeTile(by[k], k === state.routeSlot)).join("") + "</div>";
  $("routeDrawer").innerHTML = routeDrawer(by[state.routeSlot], hasGear);
}
$("routeBoard").addEventListener("click", (e) => {
  const b = e.target.closest(".rt");
  if (!b || !routeCtx.data) return;
  state.routeSlot = b.dataset.slot;
  state.routeSlotUser = true;
  renderRoute(routeCtx.data, routeCtx.ph);
});

const gainTxt = (g) => (g > 3 ? ">300 %" : "+" + Math.round(g * 100) + " %");

const ROUTE_MIN_GAIN = 0.03;

const rowSlots = (r) => (r.pair ? [r.slot, r.slot.slice(0, -1) + "2"] : [r.slot]);

const rowPool = (r) => (r.slot === "relic" ? "ranged" : r.slot.replace(/\d$/, ""));

function equippedMark(r, it) {
  const i = r.list.findIndex((e) => e.it.n === it.n);
  return ' <span class="up-mine">✓ ' + L("lo llevas", "equipped") + "</span>" + (i >= 0 ? " " + rankPill(bisLabel(i, r.pair)) : ' <span class="up-out">' + L("fuera del top", "outside the top") + "</span>");
}

function rowCurrent(r, spec, w) {
  const eq = equippedMap(), slots = rowSlots(r), bySlot = {}, items = [];
  slots.forEach((sl) => {
    const id = eq[sl], it = (id && gearItem(id)) || null;
    bySlot[sl] = it;
    if (it) items.push(it);
  });
  const scores = slots.map((sl) => (bySlot[sl] ? bisScore(spec, w, bySlot[sl]) : 0));
  return { items, bySlot, names: new Set(items.map((it) => it.n)), score: r.pair ? Math.min(...scores) : scores[0] || 0, sum: scores.reduce((a, c) => a + c, 0), hasAny: items.length > 0 };
}

function rowUpgrades(r, data, spec, w, cur, target) {
  const weapon = ["mainhand", "offhand", "ranged", "relic"].includes(r.slot);
  const cands = (weapon ? [] : (data.pools[rowPool(r)] || []).slice(0, 90).map((e) => e.it)).concat(r.list.map((e) => e.it));
  const seen = new Set(), out = [], slots = target ? [target] : rowSlots(r), eq = equippedMap();
  const baseFor = (sl) => {
    if (cur && cur.bySlot && sl in cur.bySlot) { const e = cur.bySlot[sl]; return e ? bisScore(spec, w, e) : 0; }
    if (target && sl === target && cur && cur.score != null) return cur.score;
    const id = eq[sl], e = id && gearItem(id);
    return e ? bisScore(spec, w, e) : 0;
  };
  cands.forEach((it) => {
    if (seen.has(it.n) || (cur.names && cur.names.has(it.n))) return;
    seen.add(it.n);
    const sc = bisScore(spec, w, it);
    if (!sc) return;
    let gain = -Infinity;
    slots.forEach((sl) => {
      if (conflictsWithEquipped(it, sl, cur)) return;
      const base = baseFor(sl), g = base > 0 ? (sc - base) / base : Infinity;
      if (g > gain) gain = g;
    });
    if (gain >= ROUTE_MIN_GAIN) out.push({ it, sc, gain });
  });
  return out.sort((a, b) => b.sc - a.sc);
}

function upLine(x, r, withGain) {
  const i = r.list.findIndex((e) => e.it.n === x.it.n), lab = i >= 0 ? bisLabel(i, r.pair) : "";
  const gain = !withGain ? '<span class="up-gain empty">' + L("conseguir", "get") + "</span>" : x.gain === Infinity ? '<span class="up-gain empty">' + L("pieza vacía", "empty slot") + "</span>" : '<span class="up-gain">' + gainTxt(x.gain) + "</span>";
  return "<li>" + gain + "<span>" + itemLink(gameId(x.it), false, "bis-name") + ' <span class="bis-sub" style="display:inline">iLvl ' + x.it.ilvl + " · " + badgeHtml(obtainInfo(x.it)) + "</span>" + (lab ? " " + rankPill(lab) : "") + "</span></li>";
}

function gameId(it) { return Object.keys(GEAR_ITEMS).find((id) => GEAR_ITEMS[id] === it || GEAR_ITEMS[id].n === it.n) || ""; }

function renderRoute(data, ph) {
  const spec = currentSpec(), w = weightsFor(spec, false, 80), labels = SLOT_LABEL[state.lang] || SLOT_LABEL.es;
  renderEmblems(data, ph);
  renderPvp(data);
  $("routeHeading").textContent = L("Tu ruta a nivel 80", "Your level 80 route");
  $("routeIntro").textContent = L("Tres pasos: indica lo que ya tienes, elige hasta dónde está abierto tu servidor y mira qué te mejora y dónde conseguirlo. Todo se calcula para nivel 80.", "Three steps: enter what you already have, choose how far your server is open, and see what upgrades you and where to get it. Everything is calculated for level 80.");
  $("routeSpec").textContent = state.cls + " · " + state.spec;
  $("routeS1").textContent = L("Tu equipo actual", "Your current gear");
  $("routeS1Hint").textContent = L("Marca lo que llevas puesto (o pulsa «Importar»). Si empiezas de cero, déjalo vacío y verás qué conseguir primero.", "Mark what you are wearing (or press \"Import\"). If you are starting from scratch, leave it empty and you will see what to get first.");
  $("routeS2").textContent = L("Etapa de tu servidor", "Your server's stage");
  $("routeS2Hint").textContent = L("Elige hasta dónde tienes abierto: «Recién 80» no usa heroicas; «Heroicas» suma todas las mazmorras; de T7 a T10 se van abriendo las bandas.", "Choose how far you are open: \"Fresh 80\" uses no heroics; \"Heroics\" adds every dungeon; T7 to T10 open the raids one by one.");
  $("routeS3").textContent = L("Qué te mejora y dónde conseguirlo", "What upgrades you and where to get it");
  const eqN = Object.keys(equippedMap()).length, hasGear = eqN > 0;
  const gemN = Object.values(state.gems[gearKey()] || {}).reduce((a, x) => a + (x.g || []).filter(Boolean).length, 0);
  $("eqStatus").textContent = eqN ? L(eqN + " piezas indicadas" + (gemN ? " y " + gemN + " gemas" : ""), eqN + " pieces set" + (gemN ? " and " + gemN + " gems" : "")) : L("Aún no has indicado piezas", "No pieces set yet");
  $("eqGridLabel").textContent = L("Editar pieza por pieza", "Edit piece by piece");
  if (Math.abs(eqN - (routeCtx.eqN || 0)) >= 3) $("eqGridBox").open = eqN === 0;
  routeCtx.eqN = eqN;
  let tgt = 0, got = 0;
  const rows = data.rows.filter((r) => r.list.length).map((r) => {
    const cur = rowCurrent(r, spec, w), ups = rowUpgrades(r, data, spec, w, cur), take = r.pair ? 2 : 1;
    tgt += r.list.slice(0, take).reduce((a, e) => a + bisScore(spec, w, e.it), 0);
    got += cur.sum;
    return { r, cur, ups, label: r.pair ? bisPairLabel(r.slot) : labels[r.slot] || r.slot };
  });
  const pct = tgt ? Math.min(100, Math.round((got / tgt) * 100)) : 0;
  const withUps = rows.filter((x) => x.ups.length), without = rows.filter((x) => !x.ups.length);
  withUps.sort((a, b) => (b.ups[0].gain === Infinity ? 1e9 : b.ups[0].gain) - (a.ups[0].gain === Infinity ? 1e9 : a.ups[0].gain));
  const stage = bisTabLabel(ph);
  $("routeSummary").innerHTML = hasGear
    ? L("En <b>" + esc(stage) + "</b> tu equipo actual cubre un <b>" + pct + " %</b> del BiS. Tienes mejoras posibles en <b>" + withUps.length + "</b> de " + rows.length + " slots; empieza por los de arriba (mayor mejora).", "In <b>" + esc(stage) + "</b> your current gear covers <b>" + pct + "%</b> of the BiS. You have possible upgrades in <b>" + withUps.length + "</b> of " + rows.length + " slots; start with the ones on top (biggest upgrade).")
    : L("Aún no indicaste tu equipo (paso 1). Esto es lo primero que te conviene conseguir en cada slot en <b>" + esc(stage) + "</b>.", "You have not entered your gear yet (step 1). This is what to get first in each slot in <b>" + esc(stage) + "</b>.");
  if (hasGear) {
    const og = ownGems();
    if (og.status) $("routeSummary").insertAdjacentHTML("beforeend", '<div class="route-gems">' + (og.status === "ok" ? '<b class="gem-ok">✓ ' + L("La meta-gema de tu set actual queda activa con las gemas recomendadas.", "The meta gem of your current set stays active with the recommended gems.") + "</b>" : '<b class="gem-bad">✗ ' + (og.status === "nometa" ? L("Tu casco no tiene socket meta: la meta-gema no se activa.", "Your helmet has no meta socket: the meta gem is not active.") : og.status === "unknown" ? L("No sé el color de alguna gema que llevas: indícalo para saber si la meta está activa.", "I do not know the color of some gem you wear: set it to know whether the meta is active.") : L("Con tu set actual la meta-gema no se activa sola: revisa el cambio de gemas.", "With your current set the meta gem does not activate on its own: check the gem swap.")) + "</b>") + ' <a href="#gemPanel">' + L("Ver gemas de tu set", "See your set's gems") + "</a></div>");
  }
  if (hasGear) $("routeSummary").insertAdjacentHTML("beforeend", ' <button type="button" class="mini-btn" id="openRank">' + L("Ver el ranking con tus piezas marcadas", "See the ranking with your pieces marked") + "</button>");
  const shown = hasGear ? 3 : 2;
  $("routeUpgrades").innerHTML = withUps.map((x) => {
    const have = x.cur.hasAny ? L("Llevas: ", "You wear: ") + x.cur.items.map((it) => esc(it.n) + " (iLvl " + it.ilvl + ")" + equippedMark(x.r, it)).join(" · ") : L("Sin pieza", "Nothing equipped");
    const head = x.ups.slice(0, shown), rest = hasGear ? x.ups.slice(shown, 30) : [];
    return '<div class="up-row"><div class="up-head"><span class="up-slot">' + esc(x.label) + '</span><span class="up-have">' + have + '</span></div><ul class="up-list">' + head.map((u) => upLine(u, x.r, hasGear)).join("") + "</ul>" +
      (rest.length ? '<details class="up-more"><summary>' + L("Ver " + rest.length + " mejoras más", "See " + rest.length + " more upgrades") + '</summary><ul class="up-list">' + rest.map((u) => upLine(u, x.r, hasGear)).join("") + "</ul></details>" : "") + "</div>";
  }).join("") + (hasGear && without.length ? '<div class="up-done">✓ ' + L("Sin mejoras en esta etapa (ya llevas lo mejor): ", "No upgrades in this stage (you already wear the best): ") + without.map((x) => '<span class="up-chip">' + esc(x.label) + (x.cur.items[0] ? equippedMark(x.r, x.cur.items[0]).replace(/<span class="up-mine">.*?<\/span>/, "") : "") + "</span>").join(" ") + "</div>" : "");
  routeCtx = Object.assign(routeCtx || {}, { data, ph });
  $("allUpsLabel").textContent = L("Lista completa de mejoras por slot (" + withUps.length + " slots)", "Full list of upgrades by slot (" + withUps.length + " slots)");
  renderRouteBoard(rows, withUps, hasGear);
  renderPlan(withUps, hasGear);
}

function sourceGroup(it) {
  const s = it.src || {}, o = obtainInfo(it);
  if (s.t === "Drop") return { key: "D|" + (s.zid || s.z) + "|" + (s.n || ""), title: [s.z, s.n || L("drop de la zona", "zone drop"), s.df ? diffLabel(s.df) : ""].filter(Boolean).join(", "), o };
  if (s.t === "Vendor") return { key: "V|" + (s.n || "") + "|" + (s.cur || ""), title: [s.n, s.cur === "gold" ? L("Oro", "Gold") : s.cur === "reputation" ? L("Reputación", "Reputation") : s.cur ? currencyLabel(s.cur) : ""].filter(Boolean).join(", "), o };
  return { key: "X|" + s.t + "|" + o.detail, title: o.detail, o };
}

function renderPlan(withUps, hasGear) {
  const groups = new Map();
  withUps.forEach((x) => {
    const u = x.ups[0], g = sourceGroup(u.it);
    if (!groups.has(g.key)) groups.set(g.key, Object.assign({ items: [] }, g));
    groups.get(g.key).items.push({ r: x.r, u });
  });
  const list = [...groups.values()].sort((a, b) => b.items.length - a.items.length || a.title.localeCompare(b.title));
  $("bisPlan").innerHTML = !list.length ? "" : "<h3>" + L("Dónde farmearlo", "Where to farm it") + '</h3><p class="rd-have" style="margin:2px 0 12px">' + L("La mejor mejora de cada slot, agrupada por fuente.", "The best upgrade for each slot, grouped by source.") + '</p><ol class="farm-list">' + list.map((g) => "<li>" + iconBox(null, srcGlyph(g.o.kind), { s: 36 }).replace('class="ic q0"', 'class="ic q3"') + '<div class="fw"><b>' + esc(g.title) + "</b><span>" + esc(g.o.kind) + '</span><span class="farm-mini">' + g.items.map((x) => iconBox(x.u.it, glyphFor(x.r.slot), { s: 22 })).join("") + '</span></div><span class="fc">' + g.items.length + " " + (g.items.length === 1 ? L("pieza", "piece") : L("piezas", "pieces")) + "</span></li>").join("") + "</ol>";
}

function bisLater(r, ph) {
  const start = BIS_TABS.findIndex((t) => t.key === ph.key);
  let prev = r.list[0] && r.list[0].it.n;
  const out = [];
  for (let i = start + 1; i < BIS_TABS.length; i++) {
    const row = bisData(BIS_TABS[i]).rows.find((x) => x.slot === r.slot);
    const top = row && row.list[0];
    if (top && top.it.n !== prev) { out.push({ tab: BIS_TABS[i], it: top.it, id: top.id }); prev = top.it.n; }
  }
  return out;
}

function bisLaterHtml(r, ph) {
  const later = bisLater(r, ph).slice(0, 3);
  if (!later.length) return "";
  return '<div class="bis-later"><b>' + L("Más adelante", "Later") + "</b> " + later.map((x) => "<span><em>" + esc(bisTabShort(x.tab)) + "</em> " + itemLink(x.id, false, "gem-link") + "</span>").join(" · ") + "</div>";
}

function bisCard(r, data, ph) {
  const owned = bisOwned(r);
  const items = r.list.map((e, i) => {
    const lab = bisLabel(i, r.pair), isAlt = lab.startsWith("ALT");
    const icon = e.it.i ? '<img class="bis-ic" src="' + esc(iconSrc(e.it.i)) + '" alt="" loading="lazy" onerror="this.style.visibility=\'hidden\'">' : '<span class="bis-ic"></span>';
    const have = owned.has(e.it.n);
    return '<li' + (have ? ' class="owned"' : "") + ">" + rankPill(lab) + icon + "<div>" + itemLink(e.id, false, "bis-name") + (e.curated ? '<span class="bis-guide-tag" title="Icy Veins">' + L("guía", "guide") + "</span>" : "") + (have ? '<span class="bis-have">✓ ' + t("bisHave") + "</span>" : "") + (isAlt ? bisCompletes(e, data) : "") +
      '<span class="bis-sub">iLvl ' + e.it.ilvl + " · " + srcText(e.it) + "</span></div></li>";
  }).join("");
  return '<article class="bis-card"><h3>' + esc(bisPairLabel(r.slot)) + "</h3>" + (items ? "<ol>" + items + "</ol>" + bisLaterHtml(r, ph) + bisFx(r) : '<div class="bis-empty">' + t("bisEmptySlot") + "</div>") + "</article>";
}

const colorWord = (c, n) => ({ red: ["roja", "rojas", "red"], yellow: ["amarilla", "amarillas", "yellow"], blue: ["azul", "azules", "blue"] }[c] || [c, c, c]);

const colorNoun = (c, n) => { const w = colorWord(c, n); return state.lang === "en" ? w[2] : n > 1 ? w[1] : w[0]; };
/* Plan de meta-gema del set BiS: parte de las gemas recomendadas por pieza, cuenta los colores REALES de cada gema
   (una morada cuenta como roja y azul; el Nightmare Tear, como las tres) y, si falta alguno, cambia las gemas que
   menos valor pierdan, cuidando de no perder el bonus de socket donde ya se aprovechaba. */

const GEM_BY_ID = (() => {
  const m = {};
  Object.values(ENG.refGems || {}).forEach((v) => [].concat(v.red, v.yellow, v.blue, v.meta ? [v.meta] : []).forEach((g) => { if (g && g.id && !m[g.id]) m[g.id] = { id: g.id, name: g.name, st: g.st || {}, meta: !!(v.meta && v.meta.id === g.id) }; }));
  return m;
})();

const GEM_COLOR_KEYS = { red: ["red"], yellow: ["yellow"], blue: ["blue"], purple: ["red", "blue"], orange: ["red", "yellow"], green: ["yellow", "blue"], prismatic: ["red", "yellow", "blue"] };

function gemRef(id) {
  if (!id) return null;
  const k = GEM_BY_ID[id];
  if (k) return { id, name: k.name, st: k.st, colors: gemColors(k.name), known: true, meta: k.meta };
  const info = (state.gemInfo || {})[id];
  return { id, name: L("Gema ID ", "Gem ID ") + id, st: {}, colors: info && GEM_COLOR_KEYS[info.c] ? GEM_COLOR_KEYS[info.c] : [], known: false, color: info ? info.c : "" };
}

const colorsOf = (g) => (g && (g.colors || gemColors(g.name))) || [];

function curGems(slot) {
  const rec = (state.gems[gearKey()] || {})[slot], eq = equippedMap()[slot];
  return rec && String(rec.id) === String(eq) ? rec.g || [] : [];
}

function entriesFromRows(data) {
  const labels = SLOT_LABEL[state.lang] || SLOT_LABEL.es, out = [];
  data.rows.forEach((r) => r.list.slice(0, r.pair ? 2 : 1).forEach((e) => out.push({ key: r.slot, slot: r.pair ? bisPairLabel(r.slot) : labels[r.slot] || r.slot, name: e.it.n, it: e.it })));
  return out;
}

function entriesFromEquipped() {
  const labels = SLOT_LABEL[state.lang] || SLOT_LABEL.es, out = [];
  Object.entries(equippedMap()).forEach(([sl, id]) => { const it = gearItem(id); if (it) out.push({ key: sl, slot: labels[sl] || sl, name: it.n, it, g: curGems(sl) }); });
  return out;
}
/* Plan de gemas de un set (el BiS de la pestaña o lo que llevas puesto): parte de las gemas recomendadas por pieza, cuenta los
   colores REALES de cada gema (una morada vale como roja y azul; el Nightmare Tear, como las tres) y, si falta alguno, cambia las
   gemas que menos valor pierdan cuidando de no perder el bonus de socket donde ya se aprovechaba. */

function setGemPlan(entries) {
  const spec = currentSpec(), G = (ENG.gems || {})[state.cls + "|" + state.spec], M = G && G.meta, ref = refFor();
  if (!ref) return null;
  const w = weightsFor(spec, false, 80);
  const gv = (g) => (g && g.known === false ? 0 : Object.entries((g && g.st) || {}).reduce((a, [k, v]) => a + v * (w[k] || 0), 0));
  const fitsC = (g, c) => !g || c === "prismatic" || colorsOf(g).includes(c);
  const socks = [];
  let metaHave = null;
  entries.forEach((e) => {
    const plan = gemPlan(e.it, ref, w, extraSocketsFor(e.key, ref));
    if (!plan) return;
    const raw = e.g || [], normal = e.it.mt ? raw.slice(1) : raw;
    if (e.it.mt && raw[0]) metaHave = gemRef(raw[0]);
    const have = plan.cols.map((c, i) => (normal[i] ? gemRef(normal[i]) : null));
    const bonusVal = Object.entries(e.it.sb || {}).reduce((a, [k, v]) => a + v * (w[k] || 0), 0);
    const pieceVal = (gems) => gems.reduce((a, g) => a + gv(g), 0) + (bonusVal > 0 && plan.cols.every((c, i) => fitsC(gems[i], c)) ? bonusVal : 0);
    const keepAll = have.length && have.every(Boolean) && (have.some((g) => g.known === false) || pieceVal(have) >= pieceVal(plan.gems) * 0.98);
    const finals = plan.cols.map((c, i) => {
      const cur = have[i], rec = plan.gems[i];
      if (!cur) return { gem: rec, action: "add" };
      if (keepAll || cur.known === false || gv(cur) >= gv(rec) * 0.98) return { gem: cur, action: cur.known === false ? "keep-unknown" : "keep" };
      return { gem: rec, action: "change" };
    });
    const bonusOn = bonusVal > 0 && plan.cols.every((c, i) => fitsC(finals[i].gem, c));
    plan.cols.forEach((c, i) => socks.push({ slot: e.slot, key: e.key, name: e.it.n, it: e.it, c, gem: finals[i].gem, cur: have[i], rec: plan.gems[i], action: finals[i].action, bonus: bonusOn && c !== "prismatic" ? bonusVal / Math.max(1, (e.it.sg || []).length) : 0, swap: null }));
  });
  const out = { M, ref, w, socks, hasMetaSocket: entries.some((e) => e.it.mt), metaHave, unmet: 0, need: {}, tear: null, active: false, unknownColors: socks.filter((x) => x.action === "keep-unknown" && !colorsOf(x.gem).length).length };
  if (!M || !M.requires || !w.gc || !(w.gc.meta > 0)) return out;
  const have = { red: 0, yellow: 0, blue: 0 };
  socks.forEach((x) => colorsOf(x.gem).forEach((c) => { have[c]++; }));
  const need = {};
  Object.entries(M.requires).forEach(([c, n]) => { need[c] = Math.max(0, n - have[c]); });
  out.reqTxt = Object.entries(M.requires).map(([c, n]) => n + " " + colorNoun(c, n)).join(" + ");
  if (Object.values(need).some((n) => n > 0) && out.unknownColors > 0) { out.need = need; out.unmet = Object.values(need).reduce((a, n) => a + n, 0); out.pending = true; return out; }
  const pool = [].concat(ref.red, ref.yellow, ref.blue).filter((g, i, a) => a.findIndex((h) => h.name === g.name) === i);
  const tear = ENG.metaGems && ENG.metaGems.wildcard ? { id: ENG.metaGems.wildcard.id, name: ENG.metaGems.wildcard.name, st: ENG.metaGems.wildcard.st } : null;
  if (tear) pool.push(tear);
  let tearUsed = socks.some((x) => x.gem && /Nightmare Tear/i.test(x.gem.name));
  const unmet = () => Object.values(need).reduce((a, n) => a + n, 0);
  while (unmet() > 0) {
    let best = null;
    socks.forEach((x) => {
      if (x.swap || x.action === "keep-unknown") return;
      pool.forEach((g) => {
        if (g === tear && tearUsed) return;
        const gain = gemColors(g.name).filter((c) => need[c] > 0).length;
        if (!gain) return;
        const loss = Math.max(0, gv(x.gem) - gv(g)) + (x.bonus && !fitsC(g, x.c) ? x.bonus : 0);
        const score = loss / gain;
        if (!best || score < best.score - 1e-9 || (Math.abs(score - best.score) < 1e-9 && gain > best.gain)) best = { x, g, gain, score };
      });
    });
    if (!best) break;
    best.x.swap = best.g;
    if (best.g === tear) tearUsed = true;
    gemColors(best.g.name).forEach((c) => { if (need[c] > 0) need[c]--; });
  }
  out.need = need; out.unmet = unmet(); out.tear = tear; out.active = unmet() === 0;
  out.reqTxt = Object.entries(M.requires).map(([c, n]) => n + " " + colorNoun(c, n)).join(" + ");
  return out;
}

function metaText(plan, who) {
  const M = plan.M, head = "<b>" + L("Meta-gema", "Meta gem") + ": " + esc(M.name) + "</b> — " + L("requiere ", "requires ") + esc(plan.reqTxt) + ". ";
  const swaps = plan.socks.filter((x) => x.swap);
  if (plan.pending) return head + '<b class="gem-warn">? ' + L("No sé el color de " + plan.unknownColors + " gema(s) que llevas, así que no puedo saber si la meta está activa: indica su color abajo («Indicar las gemas que ya llevas»).", "I do not know the color of " + plan.unknownColors + " gem(s) you wear, so I cannot tell whether the meta is active: set their color below (\"Set the gems you already wear\").") + "</b>";
  if (plan.unmet > 0) {
    const lack = Object.entries(plan.need).filter(([, n]) => n > 0).map(([c, n]) => n + " " + colorNoun(c, n)).join(" + ");
    return head + "<b class=\"gem-bad\">✗ " + L("Con " + who + " no se puede activar: faltan " + lack + " (no hay sockets suficientes).", "With " + who + " it cannot be activated: " + lack + " missing (not enough sockets).") + "</b>" + (swaps.length ? " " + L("Lo más cerca que llegas: ", "Closest you can get: ") + esc(swapSteps(plan, swaps)) + "." : "");
  }
  if (!swaps.length) return head + "<b class=\"gem-ok\">✓ " + (plan.socks.some((x) => x.cur) ? L("Con las gemas que llevas ya se activa, sin cambios.", "With the gems you wear it is already active, no changes needed.") : L("Con las gemas recomendadas ya se activa, sin cambios.", "The recommended gems already activate it, no changes needed.")) + "</b>";
  return head + L("Para activarla cambia ", "To activate it, swap in ") + esc(swapSteps(plan, swaps)) + ".";
}

function swapSteps(plan, swaps) {
  const groups = new Map(), tear = plan.tear;
  swaps.forEach((x) => { const k = x.swap.name; if (!groups.has(k)) groups.set(k, { g: x.swap, where: [] }); groups.get(k).where.push(x.slot + " (" + x.name + ")"); });
  const colorsOf = (g) => gemColors(g.name).map((c) => colorNoun(c, 1)).join("/");
  return [...groups.values()].map(({ g, where }) => where.length + " × " + g.name + (tear && g.name === tear.name ? "" : " (" + colorsOf(g) + ")") + " " + L("en ", "in ") + where.join(", ")).join(" · ");
}

function metaPlan(data) {
  const plan = setGemPlan(entriesFromRows(data));
  if (!plan || !plan.M || !plan.M.requires || !plan.hasMetaSocket || !plan.socks.length || !plan.w.gc || !(plan.w.gc.meta > 0)) return "";
  return metaText(plan, L("este set", "this set"));
}
/* Gemas de lo que llevas puesto: cada socket con su gema, si el bonus de socket se activa y si la meta-gema queda activa. */

const GEM_COLOR_LABEL = { "": ["¿color?", "color?"], red: ["Roja", "Red"], yellow: ["Amarilla", "Yellow"], blue: ["Azul", "Blue"], purple: ["Morada", "Purple"], orange: ["Naranja", "Orange"], green: ["Verde", "Green"], prismatic: ["Prismática", "Prismatic"] };

function gemEditor(entries) {
  const known = Object.values(GEM_BY_ID).filter((g) => !g.meta).sort((a, b) => a.name.localeCompare(b.name)), metas = Object.values(GEM_BY_ID).filter((g) => g.meta);
  const eq = equippedMap(), unknownIds = new Set();
  const opt = (g, cur) => '<option value="' + g.id + '"' + (String(cur) === String(g.id) ? " selected" : "") + ">" + esc(g.name) + "</option>";
  const rows = entries.filter((e) => (e.it.sg || []).length || e.it.mt || extraSocketsFor(e.key, refFor()).length).map((e) => {
    const raw = e.g || [], slots = [];
    const ref = refFor(), nNormal = (e.it.sg || []).length + extraSocketsFor(e.key, ref).length;
    const mk = (idx, isMeta, label) => {
      const cur = raw[idx] || "", list = isMeta ? metas : known;
      if (cur && !GEM_BY_ID[cur]) unknownIds.add(String(cur));
      return '<label class="gem-edit-sock">' + esc(label) + ' <select class="gem-pick" data-slot="' + esc(e.key) + '" data-raw="' + idx + '" data-meta="' + (isMeta ? 1 : 0) + '"><option value="">' + L("— sin gema —", "— no gem —") + "</option>" + (cur && !GEM_BY_ID[cur] ? '<option value="' + esc(cur) + '" selected>' + L("Gema ID ", "Gem ID ") + esc(cur) + "</option>" : "") + list.map((g) => opt(g, cur)).join("") + "</select></label>";
    };
    if (e.it.mt) slots.push(mk(0, true, L("Meta", "Meta")));
    for (let i = 0; i < nNormal; i++) slots.push(mk(i + (e.it.mt ? 1 : 0), false, L("Socket ", "Socket ") + (i + 1) + " (" + gemColorLabelOf((e.it.sg || [])[i] || "prismatic") + ")"));
    return '<div class="gem-edit-row"><b>' + esc(e.slot) + " · " + esc(e.it.n) + "</b>" + slots.join("") + "</div>";
  }).join("");
  const colors = [...unknownIds].map((id) => '<label class="gem-edit-sock">' + L("Color de la gema ID ", "Color of gem ID ") + esc(id) + ' <select class="gem-color" data-id="' + esc(id) + '">' + Object.keys(GEM_COLOR_LABEL).map((k) => '<option value="' + k + '"' + (((state.gemInfo[id] || {}).c || "") === k ? " selected" : "") + ">" + GEM_COLOR_LABEL[k][state.lang === "en" ? 1 : 0] + "</option>").join("") + "</select></label>").join("");
  return '<details class="gem-edit"' + (unknownIds.size ? " open" : "") + "><summary>" + L("Indicar las gemas que ya llevas", "Set the gems you already wear") + '</summary><p class="gem-own-hint" style="padding:6px 0">' + L("Si las indicas (o importas tu equipo en formato JSON de WoWSims), la herramienta las respeta y solo te recomienda cambios que de verdad mejoran. Las gemas que no conozco las mantengo tal cual; dime su color para contar la meta-gema.", "If you set them (or import your gear as WoWSims JSON), the tool keeps them and only recommends changes that really improve. Gems I do not know are kept as they are; tell me their color so the meta gem is counted.") + "</p>" + (colors ? '<div class="gem-edit-row">' + colors + "</div>" : "") + rows + "</details>";
}

const gemColorLabelOf = (c) => ({ red: L("roja", "red"), yellow: L("amarilla", "yellow"), blue: L("azul", "blue"), prismatic: L("prismático", "prismatic") }[c] || c);
/* Gemas de lo que llevas puesto: cada socket con su gema (la que ya llevas si la indicaste, o la recomendada), si el bonus de
   socket se activa y si la meta-gema queda activa. */

function ownGems() {
  const entries = entriesFromEquipped();
  if (!entries.length) return { html: '<p class="gem-own-hint">' + L("Indica tu equipo en el paso 1 de «Tu ruta» y aquí verás qué gema poner en cada socket de tus piezas y si la meta-gema queda activa.", "Enter your gear in step 1 of \"Your route\" and here you will see which gem goes in each socket of your pieces and whether the meta gem stays active.") + "</p>", status: "" };
  const plan = setGemPlan(entries);
  if (!plan) return { html: "", status: "" };
  const fits = (g, c) => !g || c === "prismatic" || colorsOf(g).includes(c);
  const groups = new Map();
  plan.socks.forEach((x) => { const k = x.slot + "|" + x.name; if (!groups.has(k)) groups.set(k, { slot: x.slot, key: x.key, it: x.it, list: [] }); groups.get(k).list.push(x); });
  const lines = [...groups.values()].map((gr) => {
    const gems = gr.list.map((x) => {
      const g = x.swap || x.gem;
      if (!g) return "";
      const link = g.known === false ? '<span class="gem-unknown">' + esc(g.name) + "</span>" : gemLink(g);
      const tag = x.swap ? (x.cur ? ' <span class="gem-tag chg">' + L("cambia " + x.cur.name + " → esta, para activar la meta", "swap " + x.cur.name + " → this to activate the meta") + "</span>" : "")
        : x.action === "keep" ? ' <span class="gem-tag ok">✓ ' + L("ya la llevas", "you already wear it") + "</span>"
        : x.action === "change" ? ' <span class="gem-tag chg">' + L("cambia " + x.cur.name + " → esta (mejor)", "swap " + x.cur.name + " → this (better)") + "</span>"
        : x.action === "keep-unknown" ? ' <span class="gem-tag">' + L("tu gema", "your gem") + "</span>" : "";
      return '<span class="gic gc-' + gemColorOf(plan.ref, g) + '"><svg><use href="#s-gem"/></svg></span>' + link + tag;
    }).filter(Boolean).join('<br>');
    const finals = gr.list.map((x) => x.swap || x.gem), allFit = gr.list.every((x, i) => fits(finals[i], x.c)), unk = finals.some((g) => g && g.known === false && !colorsOf(g).length);
    const bonus = Object.entries(gr.it.sb || {}).map(([k, v]) => "+" + v + " " + partLabel(k)).join(" ");
    const bonusTxt = bonus ? ' <span class="bis-fx-st">· ' + L("bonus " + bonus + ": ", "bonus " + bonus + ": ") + (unk ? '<b class="gem-warn">' + L("no sé (falta el color de tu gema)", "unknown (your gem's color is missing)") + "</b>" : allFit ? '<b class="gem-ok">✓ ' + L("activo", "active") + "</b>" : '<b class="gem-warn">' + L("no se activa: la gema no encaja con el color del socket", "not active: the gem does not match the socket color") + "</b>") + "</span>" : "";
    return '<li class="gown">' + iconBox(gr.it, glyphFor(gr.key), { s: 40 }) + '<div class="gown-t"><span class="mute">' + esc(gr.slot) + '</span><b class="q' + (gr.it.q || 0) + '">' + esc(gr.it.n) + '</b></div><div class="gown-g">' + gems + "</div>" + (bonusTxt ? '<div class="gown-b">' + bonusTxt.replace(/^ <span class="bis-fx-st">· /, '<span class="bis-fx-st">') + "</div>" : "") + "</li>";
  }).join("");
  let meta = "", status = "";
  if (plan.M && plan.w.gc && plan.w.gc.meta > 0) {
    if (plan.hasMetaSocket) {
      meta = metaText(plan, L("tu set actual", "your current set"));
      if (plan.metaHave && plan.metaHave.name !== plan.M.name) meta += ' <span class="gem-tag">' + L("Tu meta-gema es " + plan.metaHave.name + "; la guía recomienda " + plan.M.name + ".", "Your meta gem is " + plan.metaHave.name + "; the guide recommends " + plan.M.name + ".") + "</span>";
      status = plan.pending ? "unknown" : plan.active ? "ok" : "bad";
    } else if (entries.some((e) => e.slot === ((SLOT_LABEL[state.lang] || SLOT_LABEL.es).head))) { meta = "<b>" + L("Meta-gema", "Meta gem") + ": " + esc(plan.M.name) + "</b> — <b class=\"gem-bad\">✗ " + L("tu casco actual no tiene socket meta, así que no se activa. Busca un casco con socket meta (mira «Tu ruta»).", "your current helmet has no meta socket, so it is not active. Look for a helmet with a meta socket (see \"Your route\").") + "</b>"; status = "nometa"; }
  }
  const tone = status === "ok" ? "ok" : status === "bad" || status === "nometa" ? "bad" : "warn";
  return { html: '<article class="gem-own"><h3>' + L("Gemas de tu set actual", "Gems for your current set") + "</h3>" + (meta ? '<div class="gem-banner ' + tone + '"><span class="gic gc-' + (tone === "ok" ? "green" : tone === "bad" ? "red" : "yellow") + '"><svg><use href="#s-gem"/></svg></span><p class="gem-own-meta">' + meta + "</p></div>" : "") + (lines ? '<ol class="gem-list">' + lines + "</ol>" : '<p class="gem-own-hint">' + L("Ninguna de tus piezas tiene sockets.", "None of your pieces has sockets.") + "</p>") + gemEditor(entries) + "</article>", status, plan };
}
/* ---------- Buscador: ¿me sirve este objeto? ---------- */

const BIS_FIRST = (it) => { if (!raidGated(it)) return "PR"; const n = it.ph || 4; return n <= 1 ? "T7" : n === 2 ? "T8" : n === 3 ? "T9" : "T10"; };

function bisItemStatus(it, ph) {
  const spec = currentSpec(), w = weightsFor(spec, false, 80), o = bisOpts(ph), it80 = levelItem(it, 80);
  const r = evalItem(it80, spec, w, o, true, false);
  if (!r) return { kind: "class" };
  if (!r.rel) return { kind: "useless" };
  const rs = [];
  if (profLocked(it80)) rs.push("prof");
  if (o.fresh && !freshAccessible(it80)) rs.push("fresh");
  if (it80.pvp) rs.push("pvp");
  if (it80.raid && o.scope !== "raid") rs.push("raid");
  if (o.raidOpen != null ? raidGated(it80) && it80.ph > o.raidOpen : o.phase && it80.ph > o.phase) rs.push("phase");
  const avg = o.noHeroicGate ? null : o.assumeAvg != null ? o.assumeAvg : averageItemLevel(spec);
  if (avg != null && isHeroicOnlyDrop(it80) && avg < heroicRequirement(it80.src.zid)) rs.push("heroic");
  if (rs.length) return { kind: "blocked", reasons: rs, it: it80 };
  const p = bisData(ph).pos[it.n];
  return p ? { kind: "pos", i: p.i, n: p.n, pk: p.pk } : { kind: "useless" };
}

function bisStatusText(st) {
  if (st.kind === "top") return rankPill(st.label);
  if (st.kind === "pos") return L("puesto " + (st.i + 1) + " de " + st.n + " (fuera del top)", "rank " + (st.i + 1) + " of " + st.n + " (outside the top)");
  if (st.kind === "blocked") {
    const it = st.it, first = BIS_FIRST(it), req = it.src && it.src.zid ? heroicRequirement(it.src.zid) : "?";
    const why = { phase: L("aún no: se abre en " + first, "not yet: opens in " + first), raid: L("es de banda", "raid item"), pvp: "PvP", prof: L("requiere la profesión", "needs the profession"), fresh: L("no entra en Recién 80", "not part of Fresh 80"),
      heroic: L("heroica: se abre con iLvl medio " + req, "heroic: opens at average item level " + req) };
    return st.reasons.map((r) => why[r] || r).join(" · ");
  }
  return "—";
}

function bisFindShow(id) {
  const it = gearItem(id), out = $("bisFindOut");
  if (!it) { out.innerHTML = ""; return; }
  const who = state.cls + " " + state.spec, labels = SLOT_LABEL[state.lang] || SLOT_LABEL.es;
  const rows = BIS_TABS.map((ph) => {
    const data = bisData(ph);
    for (const r of data.rows) { const i = r.list.findIndex((e) => e.it.n === it.n); if (i >= 0) return { ph, st: { kind: "top", label: bisLabel(i, r.pair), row: r } }; }
    return { ph, st: bisItemStatus(it, ph) };
  });
  const first = BIS_FIRST(it), zone = it.src && it.src.z ? it.src.z : "";
  const avail = !raidGated(it) ? L("Se consigue sin entrar a banda: disponible desde PR.", "No raid needed: available from PR.") : L("Es de banda" + (zone ? " (" + zone + ")" : "") + ": solo estará disponible cuando abra " + first + ".", "Raid gear" + (zone ? " (" + zone + ")" : "") + ": it will only be available once " + first + " opens.");
  const tops = rows.filter((x) => x.st.kind === "top"), poss = rows.filter((x) => x.st.kind === "pos");
  const usable = rows.some((x) => x.st.kind === "top" || x.st.kind === "pos" || x.st.kind === "blocked");
  let cls = "maybe", msg;
  if (!usable) {
    cls = "no";
    msg = rows.every((x) => x.st.kind === "class") ? L("No te sirve (" + who + "): tu clase no puede equiparlo (tipo de armadura o de arma).", "It does not suit you (" + who + "): your class cannot equip it (armor or weapon type).") : L("No te sirve (" + who + "): no aporta estadísticas útiles a esta especialidad.", "It does not suit you (" + who + "): it has no useful stats for this spec.");
  } else if (tops.length) {
    cls = "yes";
    const byLabel = new Map();
    tops.forEach((x) => { const k = x.st.label; byLabel.set(k, (byLabel.get(k) || []).concat(bisTabShort(x.ph))); });
    msg = L("Sí te sirve (" + who + "): ", "Yes, it suits you (" + who + "): ") + [...byLabel].map(([k, v]) => k + L(" en ", " in ") + v.join(", ")).join("; ") + ".";
  } else if (poss.length) {
    const b = poss.slice().sort((a, c) => a.st.i / a.st.n - c.st.i / c.st.n)[0];
    msg = L("Te sirve, pero hay mejores opciones: en su mejor pestaña (" + bisTabShort(b.ph) + ") es el puesto " + (b.st.i + 1) + " de " + b.st.n + ".", "It works for you, but there are better options: in its best tab (" + bisTabShort(b.ph) + ") it ranks " + (b.st.i + 1) + " of " + b.st.n + ".");
  } else msg = L("Podría servirte, pero hoy está bloqueado: " + bisStatusText(rows.find((x) => x.st.kind === "blocked").st) + ".", "It could suit you, but it is blocked today: " + bisStatusText(rows.find((x) => x.st.kind === "blocked").st) + ".");
  // comparación con el BiS de la pestaña que estás viendo
  let cmp = "", rowSel = null;
  const cur = rows.find((x) => x.ph.key === state.bisPhase);
  if (cur && (cur.st.kind === "top" || cur.st.kind === "pos")) {
    const data = bisData(cur.ph), spec = currentSpec(), w = weightsFor(spec, false, 80);
    const row = (rowSel = cur.st.kind === "top" ? cur.st.row : data.rows.find((r) => r.slot.replace(/\d$/, "") === cur.st.pk));
    if (row && row.list[0] && row.list[0].it.n !== it.n) {
      const mine = bisScore(spec, w, it), best = bisScore(spec, w, row.list[0].it);
      if (best > 0) cmp = '<p class="bis-find-cmp">' + L("En «" + bisTabShort(cur.ph) + "» el BiS de " + (row.pair ? bisPairLabel(row.slot) : labels[row.slot] || row.slot) + " es " + row.list[0].it.n + ": tu objeto vale un " + Math.round((mine / best) * 100) + " % de ese BiS.", "In \"" + bisTabShort(cur.ph) + "\" the BiS for " + (row.pair ? bisPairLabel(row.slot) : labels[row.slot] || row.slot) + " is " + row.list[0].it.n + ": your item is worth " + Math.round((mine / best) * 100) + "% of it.") + "</p>";
    }
  }
  if (rowSel) {
    const spec2 = currentSpec(), w2 = weightsFor(spec2, false, 80), c2 = rowCurrent(rowSel, spec2, w2);
    if (c2.hasAny && c2.score > 0) {
      const g = Math.round(((bisScore(spec2, w2, it) - c2.score) / c2.score) * 100), have = c2.items.map((x) => x.n).join(" · ");
      cmp += '<p class="bis-find-cmp">' + (g >= 3 ? L("Frente a lo que llevas (" + have + "): te mejora un +" + g + " %.", "Compared with what you wear (" + have + "): it upgrades you by +" + g + "%.") : g <= -3 ? L("Frente a lo que llevas (" + have + "): es peor (" + g + " %), no te conviene.", "Compared with what you wear (" + have + "): it is worse (" + g + "%), not worth it.") : L("Frente a lo que llevas (" + have + "): es prácticamente igual (" + (g >= 0 ? "+" : "") + g + " %).", "Compared with what you wear (" + have + "): practically the same (" + (g >= 0 ? "+" : "") + g + "%).")) + "</p>";
    }
  }
  out.innerHTML = '<div class="bis-find-card">' + iconBox(it, glyphFor(Object.keys(GLYPH_PATH).includes(it.s) ? it.s : "trinket"), { s: 56 }) + '<div class="fc-main"><div>' + itemLink(id, false, "bis-name") + ' <span class="bis-sub" style="display:inline">iLvl ' + it.ilvl + " · " + esc(it.sub || "") + " " + esc(labels[it.s] || it.s || "") + " · " + badgeHtml(obtainInfo(it)) + '</span></div><p class="bis-find-avail">' + esc(avail) + '</p><p class="verdict ' + cls + '">' + esc(msg) + "</p>" + cmp +
    '<ul class="bis-find-tabs">' + rows.map((x) => "<li><b>" + esc(bisTabShort(x.ph)) + "</b><span>" + bisStatusText(x.st) + "</span></li>").join("") + "</ul></div></div>";
  out.dataset.id = id;
}

let bisFindMatches = [];

function bisFindSearch(q) {
  const list = $("bisFindList"), t = String(q || "").trim();
  const num = /(?:item=)?(\d{4,6})\s*$/.exec(t);
  if (num && gearItem(num[1])) { list.hidden = true; bisFindShow(num[1]); return; }
  if (t.length < 3) { list.hidden = true; return; }
  const k = eqNorm(t);
  bisFindMatches = Object.keys(GEAR_ITEMS).filter((id) => { const it = GEAR_ITEMS[id]; return (it.ilvl >= 100 || it.req >= 60) && eqNorm(it.n).includes(k); })
    .sort((a, b) => eqNorm(GEAR_ITEMS[a].n).indexOf(k) - eqNorm(GEAR_ITEMS[b].n).indexOf(k) || GEAR_ITEMS[b].ilvl - GEAR_ITEMS[a].ilvl).slice(0, 8);
  list.innerHTML = bisFindMatches.map((id, i) => '<li role="option" data-id="' + id + '"' + (i === 0 ? ' aria-selected="true"' : "") + "><span>" + esc(GEAR_ITEMS[id].n) + "</span><small>iLvl " + GEAR_ITEMS[id].ilvl + " · " + esc(((SLOT_LABEL[state.lang] || SLOT_LABEL.es)[GEAR_ITEMS[id].s]) || GEAR_ITEMS[id].s || "") + "</small></li>").join("");
  list.hidden = !bisFindMatches.length;
}

function renderBisFind() {
  $("bisFindLabel").textContent = L("¿Te salió un objeto? ¿Te sirve?", "Got a drop? Does it suit you?");
  $("bisFind").placeholder = L("Escribe el nombre (por ejemplo Titanium Links of Lore) o pega el enlace", "Type the name (for example Titanium Links of Lore) or paste the link");
  const cur = $("bisFindOut").dataset.id;
  if (cur) bisFindShow(cur);
}
$("bisFind").addEventListener("input", (e) => bisFindSearch(e.target.value));
$("bisFind").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && bisFindMatches.length && !$("bisFindList").hidden) { e.preventDefault(); const id = bisFindMatches[0]; $("bisFindOut").dataset.id = id; $("bisFindList").hidden = true; bisFindShow(id); }
  if (e.key === "Escape") $("bisFindList").hidden = true;
});
$("bisFindList").addEventListener("click", (e) => {
  const li = e.target.closest("li[data-id]");
  if (!li) return;
  $("bisFindOut").dataset.id = li.dataset.id; $("bisFind").value = GEAR_ITEMS[li.dataset.id].n; $("bisFindList").hidden = true; bisFindShow(li.dataset.id);
});
document.addEventListener("click", (e) => { if (!e.target.closest(".bis-find")) $("bisFindList").hidden = true; });

function renderBis(spec) {
  const ph = BIS_TABS.find((p) => p.key === state.bisPhase) || BIS_TABS[0];
  renderSeg($("bisTabs"), BIS_TABS.map((p) => ({ value: p.key, label: bisTabLabel(p) })), ph.key, (v) => { state.bisPhase = v; persist(); renderBis(currentSpec()); scheduleRefresh(); });
  $("bisSpec").textContent = state.cls + " · " + state.spec;
  $("bisHeading").textContent = t("bisTitle");
  $("bisIntro").textContent = t("bisIntro");
  const hasGuide = !!bisGuideFor(ph);
  $("bisPhaseNote").textContent = ph[state.lang === "en" ? "en" : "es"] + " " + (hasGuide ? (state.bisGuide ? L("BiS según la guía de referencia; las alternativas se completan con el cálculo de la herramienta.", "BiS from the reference guide; alternatives are filled in by the tool's calculation.") : L("Calculado por el motor de la herramienta.", "Calculated by the tool's engine.")) : ph.key === "F80" ? "" : L("Calculado por el motor (no hay guía de referencia para esta fase).", "Calculated by the engine (no reference guide for this phase)."));
  if (ph.key === "F80" || ph.key === "PR") {
    const avg = averageItemLevel(spec);
    if (avg != null) $("bisPhaseNote").textContent += " " + L("Tu iLvl medio: ", "Your average item level: ") + fmtIlvl(avg) + ".";
  }
  $("bisGuideBox").hidden = !hasGuide;
  $("bisGuide").checked = state.bisGuide;
  $("bisGuideText").textContent = L("Usar la guía de referencia como BiS", "Use the reference guide as BiS");
  $("bisLegend").innerHTML = "<span>" + rankPill("BiS") + t("bisLegendBis") + "</span><span>" + rankPill("BiS²") + t("bisLegendBis2") + "</span><span>" + rankPill("ALT1") + "–" + rankPill("ALT" + BIS_ALTS) + t("bisLegendAlt") + "</span>";
  const data = bisData(ph);
  const box = $("bisCaps");
  if (data.totals && data.caps) {
    box.hidden = false;
    box.innerHTML = "<strong>" + t("capsTitle") + "</strong> " + Object.keys(data.caps).map((k) => {
      const have = data.totals[k], cap = data.caps[k];
      return '<span class="cap ' + (have >= cap ? "ok" : "low") + '">' + esc(partLabel(k)) + " " + have + " / " + cap + " · " + (have > cap ? t("capsOver") + " " + (have - cap) : have === cap ? t("capsEq") : t("capsMissing") + " " + (cap - have)) + "</span>";
    }).join("") + "<small>" + t("capsNote") + "</small>";
  } else box.hidden = true;
  $("bisGrid").innerHTML = data.rows.map((r) => bisCard(r, data, ph)).join("");
  renderBisFind();
  const mp = metaPlan(data);
  $("bisMeta").hidden = !mp;
  $("bisMeta").innerHTML = mp;
  renderGems();
  renderRoute(data, ph);
  const haveN = data.rows.filter((r) => bisOwned(r).size && r.list.some((e) => bisOwned(r).has(e.it.n))).length;
  $("bisOwnedNote").textContent = Object.keys(equippedMap()).length ? t("bisOwnedPre") + haveN + " / " + data.rows.length + t("bisOwnedPost") : t("bisOwnedNone");
}
/* ---------- Pesos de estadísticas editables ---------- */

export { uniqueFamily, conflictsWithEquipped, BIS_PHASES, BIS_F80, BIS_TABS, bisTabShort, bisTabLabel, bisOpts, BIS_ALTS, bisCache, bisCtx, bisRows, EMBLEM_CUR, isEmblemItem, bisGuideFor, applyRefBis, bisData, TANK_STATS, emblemFits, EMB_ORDER, emblemCtx, EMB_SHOW, emblemGain, emblemLine, PVP_NAME, PVP_SET, pvpSlotKey, pvpCostOf, pvpKind, PVP_KINDS, PVP_KIND_LABEL, pvpFmt, pvpCostHtml, pvpCtx, pvpLine, renderPvp, embAvailable, embFrom, renderEmblems, bisCompletes, bisPairLabel, bisOwned, GEM_COLORS, ES_MARK, NOTE_EN, noteText, gemColorName, gemLink, enchLink, refFor, extraSocketsFor, gemPlan, gemColorOf, ENCH_EXTRA, sameStatKeys, statTotal, enchChoices, enchHtml, bisFx, enchValueText, renderGems, bisScore, GLYPH_PATH, GLYPH_OF, glyphFor, iconBox, srcGlyph, srcLine, routeCtx, ROUTE_LEFT, ROUTE_RIGHT, ROUTE_WEAP, routeTile, routeDrawer, expandPairs, renderRouteBoard, gainTxt, ROUTE_MIN_GAIN, rowSlots, rowPool, equippedMark, rowCurrent, rowUpgrades, upLine, gameId, renderRoute, sourceGroup, renderPlan, bisLater, bisLaterHtml, bisCard, colorWord, colorNoun, GEM_BY_ID, GEM_COLOR_KEYS, gemRef, colorsOf, curGems, entriesFromRows, entriesFromEquipped, setGemPlan, metaText, swapSteps, metaPlan, GEM_COLOR_LABEL, gemEditor, gemColorLabelOf, ownGems, BIS_FIRST, bisItemStatus, bisStatusText, bisFindShow, bisFindMatches, bisFindSearch, renderBisFind, renderBis };
