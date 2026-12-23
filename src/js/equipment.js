import { DATA } from "./data.js";
import { state, gearItem, itemHands, levelItem, specSlots, poolOfSlot, gearKey, equippedMap, currentSpec, titanGrip, equippedMainTwoHand, runtime, clearLootUndo, renderLootUndo, persist, SLOT_LABEL, esc, t, qColor } from "./core.js";
import { ENG, GEAR_ITEMS, ARMOR_KEYS, SHIELD_CLASSES, DW_CLASSES, canUseInSlot, itemFactions, availableLevel, armorFactor, softArmor, scoreParts, weightsFor, withSuffix } from "./engine.js";

const CLASS_RELIC = {}, CLASS_RANGED = {};
Object.values(DATA.specs).forEach((sp) => { if (sp.relic) CLASS_RELIC[sp.cls] = sp.relic; if (sp.ranged) CLASS_RANGED[sp.cls] = sp.ranged; });

function equipPools(it, spec, level) {
  const slot = it.s;
  if (ARMOR_KEYS.includes(slot) || slot === "neck" || slot === "ring" || slot === "trinket") {
    return canUseInSlot(it, slot, spec, level) ? [slot] : [];
  }
  if (slot === "offhand" && it.at === "Shield") return canUseInSlot(it, "offhand", spec, level) ? ["offhand"] : [];
  if (slot === "held") return canUseInSlot(it, "offhand", spec, level) ? ["offhand"] : [];
  if (["twohand", "onehand", "mainhand", "offhand"].includes(slot)) {
    return ["mainhand", "offhand"].filter((sl) => canUseInSlot(it, sl, spec, level));
  }
  if (slot === "ranged" || slot === "thrown") return canUseInSlot(it, "ranged", spec, level) ? ["ranged"] : [];
  if (slot === "relic") return canUseInSlot(it, "relic", spec, level) ? ["relic"] : [];
  return [];
}

function validateGearEntry(slot, id, spec, level, faction = state.faction) {
  const lv = Number(level);
  if (!spec || !(lv >= 1 && lv <= 80)) return false;
  const source = id != null && gearItem(String(id));
  if (!source) return false;
  if (!specSlots(spec).includes(slot)) return false;
  if (source.cl && !source.cl.includes(spec.cls)) return false;
  const fs = itemFactions(source);
  if (!(fs.has("both") || fs.has(faction || "both"))) return false;
  const it = levelItem(source, lv);
  if (!canUseInSlot(it, slot, spec, lv)) return false;
  const al = availableLevel(it, spec);
  return al !== null && lv >= al;
}

function evalEquip(it, spec, w, o) {
  if (it.re) it = withSuffix(it, w);
  if (it.cl && !it.cl.includes(spec.cls)) return null;
  const fs = itemFactions(it);
  if (!(fs.has("both") || fs.has(o.faction))) return null;
  const pk = equipPools(it, spec, o.level);
  if (!pk.length) return null;
  const al = availableLevel(it, spec);
  if (al === null) return null;
  const tiered = it.at && it.s !== "back" && ARMOR_KEYS.includes(it.s);
  const af = tiered ? softArmor(armorFactor(spec.cls, it.at, o.level, spec.role), spec.role) : 1;
  const sp = scoreParts(it, w);
  return { pk, al, parts: sp.parts, base: sp.base, af, score: Math.max(sp.base, 0) * af };
}

let candCache = { key: "", pools: null };

function candidates(spec) {
  const key = [spec.cls, spec.name, state.level, state.faction, JSON.stringify((state.wOverride || {})[spec.cls + "|" + spec.name] || 0)].join("|");
  if (candCache.key === key) return candCache.pools;
  const w = weightsFor(spec, false, state.level);
  const pools = {};
  for (const id in GEAR_ITEMS) {
    const it = levelItem(GEAR_ITEMS[id], state.level);
    const r = evalEquip(it, spec, w, { level: state.level, faction: state.faction });
    if (!r) continue;
    const e = { id, it, score: r.score, usable: r.al <= state.level };
    r.pk.forEach((p) => (pools[p] || (pools[p] = [])).push(e));
  }
  for (const p in pools) pools[p].sort((a, b) => (b.usable - a.usable) || b.score - a.score || b.it.ilvl - a.it.ilvl);
  candCache = { key, pools };
  return pools;
}

function equippedEntry(spec, slot) {
  const id = equippedMap()[slot], source = id && gearItem(id);
  if (!source) return null;
  const it = levelItem(source, state.level);
  const r = evalEquip(it, spec, weightsFor(spec, false, state.level), { level: state.level, faction: state.faction });
  return { id, it, score: r ? r.score : 0, parts: r ? r.parts : [], base: r ? r.base : 0, af: r ? r.af : 1 };
}

const lootFilterForSlot = (slot) => slot === "ring1" || slot === "ring2" ? "ring" : slot === "trinket1" || slot === "trinket2" ? "trinket" : slot;

function slotScore(spec, slot) {
  const e = equippedEntry(spec, slot);
  return e ? e.score : 0;
}

function targetEquipSlot(spec, pk) {
  const g = equippedMap(), empty = (s) => !g[s];
  if (pk.includes("mainhand") && pk.includes("offhand")) {
    if (empty("mainhand")) return "mainhand";
    if (empty("offhand") && !equippedMainTwoHand(spec)) return "offhand";
    if (equippedMainTwoHand(spec)) return "mainhand";
    return slotScore(spec, "mainhand") <= slotScore(spec, "offhand") ? "mainhand" : "offhand";
  }
  if (pk.includes("ring")) {
    if (empty("ring1")) return "ring1";
    if (empty("ring2")) return "ring2";
    return slotScore(spec, "ring1") <= slotScore(spec, "ring2") ? "ring1" : "ring2";
  }
  if (pk.includes("trinket")) {
    if (empty("trinket1")) return "trinket1";
    if (empty("trinket2")) return "trinket2";
    return slotScore(spec, "trinket1") <= slotScore(spec, "trinket2") ? "trinket1" : "trinket2";
  }
  return pk[0] || "";
}

export { SHIELD_CLASSES, DW_CLASSES, CLASS_RELIC, CLASS_RANGED, equipPools, validateGearEntry, evalEquip, candCache, candidates, equippedEntry, lootFilterForSlot, slotScore, targetEquipSlot };
