"""Prueba del importador de listas BiS por fase y de su uso en la página (guía de referencia, plan de meta-gema, enlaces de encantamientos)."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import import_bis_list as importer  # noqa: E402
from _serve import page_url
URL = page_url()
errors = []


def main():
    data = json.loads((ROOT / "data" / "gear_data.json").read_text(encoding="utf-8"))
    items = data["items"]
    by_name = {}
    for iid, it in items.items():
        by_name.setdefault(importer.norm(it["n"]), []).append(iid)
    ref = data["engine"]["refBis"]["Paladin|Protection"]
    name = lambda i: items[i]["n"]
    entry = lambda i: f"{name(i)} ({i})" if len(by_name[importer.norm(name(i))]) > 1 else name(i)

    # Los 72 IDs de refBis que el importador antiguo resolvía mal: nombre solo -> duplicado; ID explícito -> exacto.
    refs = json.loads((ROOT / "tests" / "reference_bis_ids.json").read_text(encoding="utf-8"))
    unique = {}
    for spec, ref_data in refs.items():
        for slot, values in ref_data["slots"].items():
            for value in values:
                unique.setdefault(str(value["id"]), (slot, value["name"]))
    mismatches = []
    for iid, (slot, ref_name) in unique.items():
        it = items.get(iid)
        if not it:
            continue
        candidates = by_name[importer.norm(it["n"])]
        pick = max(candidates, key=lambda x: (items[x]["ilvl"], -int(x)))
        if pick != iid:
            mismatches.append((iid, slot, ref_name))
    assert len(mismatches) == 72, len(mismatches)
    assert sum(1 for v in by_name.values() if len(v) > 1) == 1306
    for iid, slot, ref_name in mismatches:
        ids, missing, ambiguous, collisions = importer.resolve({slot: [ref_name]}, items)
        assert not ids and not missing and not collisions, (iid, ref_name, ids, missing, collisions)
        assert len(ambiguous) == 1 and iid in ambiguous[0][2], (iid, ref_name, ambiguous)
        ids, missing, ambiguous, collisions = importer.resolve({slot: [f"{ref_name} ({iid})"]}, items)
        assert ids == {slot: [iid]} and not (missing or ambiguous or collisions), (iid, ref_name, ids, missing, ambiguous, collisions)
    sample_id, sample_slot, sample_name = mismatches[0]
    for explicit in (f"{sample_name} [{sample_id}]", f"{sample_name} #{sample_id}", str(sample_id)):
        ids, missing, ambiguous, collisions = importer.resolve({sample_slot: [explicit]}, items)
        assert ids == {sample_slot: [sample_id]} and not (missing or ambiguous or collisions), explicit
    ids, missing, ambiguous, collisions = importer.resolve({sample_slot: [f"Nombre equivocado ({sample_id})"]}, items)
    assert not ids and not missing and collisions, (ids, missing, collisions)
    ids, missing, ambiguous, collisions = importer.resolve({sample_slot: ["999999999"]}, items)
    assert not ids and missing and not collisions, (ids, missing)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        lista = tmp / "lista.txt"
        lista.write_text(f"# comentario\nCabeza: {entry(ref['head'][0])}; {entry(ref['head'][1])}\nAnillos: {entry(ref['ring'][0])}; {entry(ref['ring'][1])}\nPecho: {entry(ref['chest'][0])}\n", encoding="utf-8")
        out = tmp / "fases.json"
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "import_bis_list.py"), "Paladin|Protection", "PR", str(lista), "--out", str(out)], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        saved = json.loads(out.read_text(encoding="utf-8"))["Paladin|Protection"]["PR"]
        assert saved["head"][:2] == ref["head"][:2] and saved["chest"][0] == ref["chest"][0] and len(saved["ring"]) == 2, saved
        # fusiona otra fase sin perder la anterior
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "import_bis_list.py"), "Paladin|Protection", "T8", str(lista), "--out", str(out)], capture_output=True, text=True)
        assert r.returncode == 0 and set(json.loads(out.read_text(encoding="utf-8"))["Paladin|Protection"]) == {"PR", "T8"}
        # nombres desconocidos: error salvo --allow-missing
        lista.write_text("Cabeza: Objeto que no existe\n", encoding="utf-8")
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "import_bis_list.py"), "Paladin|Protection", "PR", str(lista), "--out", str(out)], capture_output=True, text=True)
        assert r.returncode != 0 and "No encontrado" in r.stdout
        # nombre duplicado: sin ID falla y muestra candidatos; con ID explícito resuelve el objeto exacto
        dup_out = tmp / "dup.json"
        lista.write_text(f"{sample_slot}: {sample_name}\n", encoding="utf-8")
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "import_bis_list.py"), "Paladin|Protection", "PR", str(lista), "--out", str(dup_out)], capture_output=True, text=True)
        assert r.returncode != 0 and "duplicado" in r.stdout.lower() and sample_id in r.stdout, r.stdout + r.stderr
        lista.write_text(f"{sample_slot}: {sample_name} ({sample_id})\n", encoding="utf-8")
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "import_bis_list.py"), "Paladin|Protection", "PR", str(lista), "--out", str(dup_out)], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        saved_dup = json.loads(dup_out.read_text(encoding="utf-8"))["Paladin|Protection"]["PR"]
        assert saved_dup == {sample_slot: [sample_id]}, saved_dup

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1360, "height": 1000})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(URL, wait_until="load")
        page.wait_for_timeout(1500)
        page.evaluate("document.getElementById('rankDetails').open = true")
        page.get_by_role("button", name="Paladin", exact=True).click()
        page.get_by_role("button", name="Protection", exact=True).click()

        # La página usa una guía de fase cuando existe (se simula inyectándola) y la casilla aparece solo entonces
        res = page.evaluate("""(ref) => {
          const pr = BIS_PHASES[0];
          const before = bisData(pr).rows.some((r) => r.list.some((e) => e.curated));
          ENG.refBisPhases = { 'Paladin|Protection': { PR: { chest: ref.chest, head: ref.head } } };
          bisCache.clear(); state.bisPhase = 'PR'; renderBis(currentSpec());
          const d = bisData(pr);
          return { before, chest: d.rows.find((r) => r.slot === 'chest').list[0].id, head: d.rows.find((r) => r.slot === 'head').list[0].id,
                   boxHidden: document.getElementById('bisGuideBox').hidden, t8: bisData(BIS_PHASES[2]).rows.some((r) => r.list.some((e) => e.curated)) };
        }""", ref)
        assert not res["before"] and res["chest"] == ref["chest"][0] and res["head"] == ref["head"][0] and not res["boxHidden"] and not res["t8"], res
        page.evaluate("ENG.refBisPhases = {}; bisCache.clear(); state.bisPhase = 'F80'; renderBis(currentSpec());")
        assert page.locator("#bisGuideBox").is_hidden()

        # Encantamientos: enlaces por nombre (los IDs de las guías mezclan hechizos y objetos); el kit de armadura va por ID de objeto
        res = page.evaluate("""() => ({ byName: enchLink({ id: 25080, name: "Enchant Gloves - Major Agility" }), kit: enchLink({ id: 38376, name: 'Heavy Borean Armor Kit', kind: 'item' }) })""")
        assert "?search=Enchant%20Gloves%20-%20Major%20Agility" in res["byName"] and "?item=38376" in res["kit"], res

        # Botas de tanque: gana la que más Aguante da (Greater Fortitude +22 > kit +18 > Tuskarr's +15), tal como pide la guía; DPS y sanadores siguen la guía
        res = page.evaluate("""() => {
          const out = {};
          for (const key of ['Paladin|Protection', 'Warrior|Protection', 'Death Knight|Blood Tank']) {
            const spec = DATA.specs[key], ref = ENG.refGems[key], c = enchChoices('feet', ref, spec);
            out[key] = { best: c.best.name, others: c.others.map((x) => x.name) };
          }
          const rg = ENG.refGems['Rogue|Combat'], rc = enchChoices('feet', rg, DATA.specs['Rogue|Combat']);
          out.rogue = { best: rc.best.name, guide: rc.prim.name };
          return out;
        }""")
        for key in ("Paladin|Protection", "Warrior|Protection", "Death Knight|Blood Tank"):
            assert res[key]["best"] == "Greater Fortitude", res
            assert res[key]["others"][0] == "Heavy Borean Armor Kit" and "Enchant Boots - Tuskarr's Vitality" in res[key]["others"], res
        assert res["rogue"]["best"] == res["rogue"]["guide"], res
        page.evaluate("state.cls = 'Paladin'; state.spec = 'Protection'; bisCache.clear(); state.bisPhase = 'T8'; render();")
        txt = page.locator("#bisGrid").inner_text()
        assert "Greater Fortitude" in txt and "La guía de Icy Veins recomienda" in txt, txt[:300]

        # Plan de meta-gema para todas las especialidades y pestañas: siempre hay plan y siempre cubre el requisito
        res = page.evaluate("""() => {
          const bad = [];
          for (const key of Object.keys(DATA.specs)) {
            const [c, s] = key.split('|'); state.cls = c; state.spec = s;
            for (const ph of BIS_TABS) {
              const m = metaPlan(bisData(ph));
              if (!m) bad.push(key + ' ' + ph.key + ' sin plan');
              else if (/no llega|cannot cover/.test(m)) bad.push(key + ' ' + ph.key + ' incompleto');
            }
          }
          return bad;
        }""")
        assert not res, res[:6]
        page.evaluate("state.cls = 'Paladin'; state.spec = 'Protection';")
        plan = page.evaluate("metaPlan(bisData(BIS_PHASES[3]))")
        assert "Austere Earthsiege Diamond" in plan and ("Dreadstone" in plan or "Nightmare Tear" in plan or "ya se activa" in plan), plan
        plan = page.evaluate("state.cls = 'Rogue'; state.spec = 'Combat'; metaPlan(bisData(BIS_PHASES[3]))")
        assert "Nightmare Tear" in plan, plan
        browser.close()
    assert not errors, errors
    print("import_bis OK")


if __name__ == "__main__":
    main()
