import { DATA } from "./data.js";
import { state, esc, SLOT_LABEL, STAT_LABEL, STAT_ORDER, qColor, iconSrc, levelItem } from "./core.js";
import { obtainInfo } from "./format.js";

const TIP_LABEL = {
  es: { ilvl: "Nivel de objeto", req: "Nivel", stats: "Estadísticas", source: "Fuente", none: "Sin estadísticas", armor: "Armadura", dps: "DPS" },
  en: { ilvl: "Item level", req: "Level", stats: "Stats", source: "Source", none: "No stats", armor: "Armor", dps: "DPS" }
};
const QUALITY_NAME = {
  es: ["Pobre", "Común", "Poco común", "Raro", "Épico", "Legendario", "Artefacto", "Reliquia"],
  en: ["Poor", "Common", "Uncommon", "Rare", "Epic", "Legendary", "Artifact", "Heirloom"]
};
const ARMOR_NAME = { Cloth: ["Tela", "Cloth"], Leather: ["Cuero", "Leather"], Mail: ["Malla", "Mail"], Plate: ["Placa", "Plate"] };
const WEAPON_NAME = {
  Sword: ["Espada", "Sword"], Mace: ["Maza", "Mace"], Axe: ["Hacha", "Axe"], Dagger: ["Daga", "Dagger"],
  "Two-Handed Sword": ["Espada de dos manos", "Two-Handed Sword"], "Two-Handed Mace": ["Maza de dos manos", "Two-Handed Mace"],
  "Two-Handed Axe": ["Hacha de dos manos", "Two-Handed Axe"], Polearm: ["Arma de asta", "Polearm"], Staff: ["Bastón", "Staff"],
  Fist: ["Arma de puño", "Fist Weapon"], Bow: ["Arco", "Bow"], Gun: ["Arma de fuego", "Gun"], Crossbow: ["Ballesta", "Crossbow"],
  Wand: ["Varita", "Wand"], Shield: ["Escudo", "Shield"], Holdable: ["Mano izquierda", "Held in Off-hand"]
};

function armorLabel(v) {
  const l = ARMOR_NAME[v];
  return l ? l[state.lang === "en" ? 1 : 0] : v;
}

function weaponLabel(v) {
  const l = WEAPON_NAME[v];
  return l ? l[state.lang === "en" ? 1 : 0] : v;
}

export function itemTooltipHtml(id, level) {
  const base = DATA.items[id] || DATA.heirlooms[id];
  if (!base) return "";
  const it = level > 0 ? levelItem(base, Number(level)) : base;
  const en = state.lang === "en";
  const lab = TIP_LABEL[en ? "en" : "es"];
  const statLab = STAT_LABEL[en ? "en" : "es"];
  const slot = (SLOT_LABEL[en ? "en" : "es"] || SLOT_LABEL.es)[it.s] || it.s || "";
  const qname = (QUALITY_NAME[en ? "en" : "es"] || QUALITY_NAME.es)[Number(it.q) || 0] || "";
  const meta = [];
  if (it.ilvl != null) meta.push(lab.ilvl + " " + esc(it.ilvl));
  if (slot) meta.push(esc(slot));
  if (qname) meta.push(esc(qname));
  if (it.req != null) meta.push(lab.req + " " + esc(it.req));
  const stats = it.st || {}, px = it.px || {}, rows = [];
  STAT_ORDER.forEach((k) => {
    if (stats[k] != null) rows.push('<div class="item-tip-row"><b>+' + esc(stats[k]) + "</b> " + esc(statLab[k] || k) + "</div>");
  });
  Object.keys(px).forEach((k) => {
    if (px[k] != null) rows.push('<div class="item-tip-row"><b>≈+' + esc(px[k]) + "</b> " + esc(statLab[k] || k) + "</div>");
  });
  if (it.ar != null && it.ar > 0) rows.push('<div class="item-tip-row"><b>' + esc(it.ar) + "</b> " + esc(lab.armor) + (it.at ? " · " + esc(armorLabel(it.at)) : "") + "</div>");
  if (it.dps != null && it.dps > 0) rows.push('<div class="item-tip-row"><b>' + esc(it.dps) + "</b> " + esc(lab.dps) + (it.sub ? " · " + esc(weaponLabel(it.sub)) : "") + "</div>");
  else if (it.sub && !it.ar) rows.push('<div class="item-tip-row">' + esc(weaponLabel(it.sub)) + "</div>");
  const src = obtainInfo(it);
  return '<div class="item-tip-head"><img class="item-tip-icon" src="' + esc(iconSrc(it.i)) + '" alt=""><div class="item-tip-name" style="color:' + qColor(it.q) + '">' + esc(it.n) + '</div><div class="item-tip-meta">' + meta.join(" · ") + '</div></div>' +
    '<div class="item-tip-stats"><div class="item-tip-label">' + esc(lab.stats) + "</div>" + (rows.length ? rows.join("") : '<div class="item-tip-none">' + esc(lab.none) + "</div>") + "</div>" +
    '<div class="item-tip-source"><b>' + esc(lab.source) + ':</b> ' + esc(src.kind) + " — " + esc(src.detail) + "</div>";
}

let tip = null, tipLink = null, hideTimer = 0;

export function hideItemTip() {
  clearTimeout(hideTimer);
  if (tip) { tip.remove(); tip = null; }
  if (tipLink) { tipLink.removeAttribute("aria-describedby"); tipLink = null; }
}

function positionTip(link, card) {
  const rect = link.getBoundingClientRect(), margin = 10;
  const width = card.offsetWidth, height = card.offsetHeight;
  let left = Math.min(Math.max(8, rect.left), window.innerWidth - width - 8);
  let top = rect.bottom + margin;
  if (top + height > window.innerHeight - 8) top = Math.max(8, rect.top - height - margin);
  card.style.left = left + "px";
  card.style.top = top + "px";
}

export function showItemTip(link) {
  if (!link || !link.dataset || !link.dataset.item) return;
  clearTimeout(hideTimer);
  if (tipLink === link && tip) { positionTip(link, tip); return; }
  hideItemTip();
  const html = itemTooltipHtml(link.dataset.item, link.dataset.tipLevel || 0);
  if (!html) return;
  const card = document.createElement("div");
  card.id = "itemTip";
  card.className = "item-tip";
  card.setAttribute("role", "tooltip");
  card.innerHTML = html;
  document.body.appendChild(card);
  link.setAttribute("aria-describedby", "itemTip");
  tip = card;
  tipLink = link;
  positionTip(link, card);
}

function scheduleHide() {
  clearTimeout(hideTimer);
  hideTimer = setTimeout(hideItemTip, 80);
}

function linkFrom(e) {
  return e.target && e.target.closest ? e.target.closest("a[data-item]") : null;
}

export function bindItemTooltips() {
  document.addEventListener("mouseover", (e) => {
    const link = linkFrom(e);
    if (link) showItemTip(link);
    else if (tip && !(e.target && e.target.closest && e.target.closest("#itemTip"))) scheduleHide();
  });
  document.addEventListener("mouseout", (e) => {
    const link = linkFrom(e);
    if (link && !link.contains(e.relatedTarget)) scheduleHide();
  });
  document.addEventListener("focusin", (e) => {
    const link = linkFrom(e);
    if (link) showItemTip(link);
  });
  document.addEventListener("focusout", (e) => {
    const link = linkFrom(e);
    if (link && !link.contains(e.relatedTarget)) scheduleHide();
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") hideItemTip(); });
  const reposition = () => {
    if (!tip || !tipLink) return;
    const rect = tipLink.getBoundingClientRect();
    if (rect.bottom < 0 || rect.top > window.innerHeight) { hideItemTip(); return; }
    positionTip(tipLink, tip);
  };
  window.addEventListener("scroll", reposition, { passive: true });
  window.addEventListener("resize", reposition);
  document.addEventListener("wotlk:render", hideItemTip);
}
