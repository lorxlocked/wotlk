import os
import json
import re

enums = json.load(open("/tmp/fm_enums.json"))
custom_tips = json.load(open("/tmp/fm_custom_tips.json"))
upgrade_groups = json.load(open("/tmp/fm_upgrade_groups.json"))

pretty_names = {
    "StatStrength": "Strength",
    "StatAgility": "Agility",
    "StatStamina": "Stamina",
    "StatIntellect": "Intellect",
    "StatSpirit": "Spirit",
    "StatSpellPower": "Spell Power",
    "StatAttackPower": "Attack Power",
    "StatMeleeHit": "Hit Rating",
    "StatMeleeCrit": "Critical Strike Rating",
    "StatMeleeHaste": "Haste Rating",
    "StatExpertise": "Expertise Rating",
    "StatArmorPenetration": "Armor Penetration Rating",
    "StatDefense": "Defense Rating",
    "StatDodge": "Dodge Rating",
    "StatParry": "Parry Rating",
    "StatBlock": "Block Rating",
    "StatBlockValue": "Block Value",
    "StatResilience": "Resilience Rating",
    "StatArmor": "Armor",
    "StatBonusArmor": "Bonus Armor",
    "StatMP5": "MP5",
}

stat_names_js = {
    str(i): pretty_names[k]
    for i, k in enums.get("statNames", {}).items()
    if k in pretty_names
}
gem_names_js = {
    str(i): k.replace("GemColor", "")
    for i, k in enums.get("gemNames", {}).items()
    if int(i) > 0
}

id_to_variants = {}
id_to_group_key = {}
for g_key, variants in upgrade_groups.items():
    sorted_v = sorted(variants, key=lambda x: (x["ilvl"], x["quality"]))
    for v in sorted_v:
        id_to_variants[str(v["id"])] = sorted_v
        id_to_group_key[str(v["id"])] = g_key

with open("dist/wotlk/tooltips.js", "w", encoding="utf-8") as f:
    f.write("window.whTooltips = { colorLinks: false, iconizeLinks: false, renameLinks: false };\n")

for root, _, files in os.walk("dist/wotlk"):
    for fn in files:
        if fn.endswith(".js"):
            p = os.path.join(root, fn)
            txt = open(p, encoding="utf-8", errors="ignore").read()
            orig = txt
            txt = txt.replace("Glyph of Shadow Word: Pain", "Glyph of Quick Pain")
            txt = txt.replace(
                "The periodic damage ticks of your Shadow Word: Pain spell restore 1% of your base mana.",
                "[Frostmourne] Your Shadow Word: Pain periodic damage ticks now scale with your Spell Haste.",
            )
            txt = re.sub(r"(minIlvl\s*:\s*)(200|213)\b", r"\g<1>187", txt)
            if txt != orig:
                open(p, "w", encoding="utf-8").write(txt)

tooltip_script = f"""
<style>
  .wowhead-tooltip {{ display: none !important; }}
  .fm-ilvl-select {{
    background: #182032;
    color: #ffd100;
    border: 1px solid #4c5b7a;
    border-radius: 3px;
    font-weight: bold;
    cursor: pointer;
    height: auto !important;
    width: auto !important;
  }}
  .fm-ilvl-select:hover {{ border-color: #ffd100; }}
  .fm-ilvl-select.fm-modal-sel {{
    display: inline-block;
    font-size: 11px;
    padding: 1px 4px;
    margin-left: 6px;
    vertical-align: middle;
    max-width: 96px;
  }}
  .fm-ilvl-select.fm-slot-sel {{
    display: inline-block;
    font-size: 10px;
    line-height: 1.2;
    padding: 0px 4px;
    margin-top: 2px;
    margin-bottom: 1px;
    max-width: 96px;
  }}
</style>
<script>
(function() {{
  let DB_MAP = null;
  const PROC_CACHE = {{}};
  let activeHoverId = null;
  let cloakStyle = null;

  function setModalCloak(hide) {{
    if (hide) {{
      if (!cloakStyle) {{
        cloakStyle = document.createElement('style');
        cloakStyle.id = 'fm-modal-cloak';
        cloakStyle.textContent = (
          '.modal, .modal.show, .modal-backdrop, .base-modal, [role="dialog"] {{' +
          '  opacity: 0 !important; visibility: hidden !important; transition: none !important;' +
          '}}'
        );
        document.head.appendChild(cloakStyle);
      }}
    }} else if (cloakStyle) {{
      cloakStyle.remove();
      cloakStyle = null;
    }}
  }}

  fetch('/wotlk/assets/database/db.json')
    .then(r => r.json())
    .then(db => {{
      DB_MAP = {{}};
      if (db && db.items) {{
        for (const it of db.items) {{
          DB_MAP[String(it.id)] = it;
        }}
      }}
      updateUI();
    }})
    .catch(() => {{}});

  const STAT_NAMES = {json.dumps(stat_names_js)};
  const SOCKET_COLORS = {json.dumps(gem_names_js)};
  const CUSTOM_TIPS = {json.dumps(custom_tips)};
  const UPGRADE_VARIANTS = {json.dumps(id_to_variants)};
  const ID_TO_GROUP = {json.dumps(id_to_group_key)};
  const QUALITY_COLORS = {{ 2: "#1eff00", 3: "#0070dd", 4: "#a335ee", 5: "#ff8000" }};
  const PRIMARY_STATS = new Set(["Strength", "Agility", "Stamina", "Intellect", "Spirit", "Armor"]);

  let tip = null;
  function ensureTip() {{
    if (!tip) {{
      tip = document.createElement('div');
      tip.id = 'fm-unified-tip';
      tip.style.cssText = (
        'position:fixed;z-index:999999;pointer-events:none;' +
        'background:rgba(12,16,28,0.97);border:1px solid #5c6b8a;' +
        'border-radius:4px;padding:8px 10px;color:#fff;' +
        'font:12px/1.4 Arial,sans-serif;max-width:330px;' +
        'box-shadow:0 4px 14px rgba(0,0,0,0.8);display:none;'
      );
      document.body.appendChild(tip);
    }}
    return tip;
  }}

  function renderDumpTip(id) {{
    const entry = CUSTOM_TIPS[id];
    if (!entry || !entry.lines || !entry.lines.length) return '';
    const color = QUALITY_COLORS[entry.quality || 4] || '#a335ee';
    let html = '';
    entry.lines.forEach((ln, idx) => {{
      const l = ln.left || '';
      const r = ln.right || '';
      if (idx === 0) {{
        html += '<div style="font-weight:bold;font-size:13px;color:' + color + '">' + l + '</div>';
      }} else if (l.startsWith('Item Level ') || l.startsWith('Upgrade Level:')) {{
        html += '<div style="color:#ffd100">' + l + '</div>';
      }} else if (l === 'Heroic') {{
        html += '<div style="color:#1eff00">' + l + '</div>';
      }} else if (l.endsWith(' Socket') || l.startsWith('Socket Bonus:')) {{
        html += '<div style="color:#9d9d9d">' + l + '</div>';
      }} else if (/^(Equip:|Use:|Chance on hit:)/i.test(l)) {{
        html += '<div style="color:#1eff00;margin-top:2px">' + l + '</div>';
      }} else if (r) {{
        html += '<div style="display:flex;justify-content:space-between;gap:16px"><span>' + l + '</span><span>' + r + '</span></div>';
      }} else {{
        html += '<div>' + l + '</div>';
      }}
    }});
    return html;
  }}

  function buildTipHtml(id, extraProcs) {{
    if (CUSTOM_TIPS[id] && CUSTOM_TIPS[id].lines) return renderDumpTip(id);
    if (!DB_MAP || !DB_MAP[id]) return '';
    const it = DB_MAP[id];
    const color = QUALITY_COLORS[it.quality || 4] || '#a335ee';
    let html = '<div style="font-weight:bold;font-size:13px;color:' + color + '">' + it.name + '</div>';
    if (it.ilvl) {{
      html += '<div style="color:#ffd100">Item Level ' + it.ilvl + '</div>';
    }}
    if (it.weaponDamageMin && it.weaponDamageMax) {{
      html += (
        '<div style="display:flex;justify-content:space-between;gap:16px">' +
        '<span>' + it.weaponDamageMin + ' - ' + it.weaponDamageMax + ' Damage</span>' +
        '<span>Speed ' + Number(it.weaponSpeed || 0).toFixed(2) + '</span></div>'
      );
    }}
    if (it.stats) {{
      for (let idx = 0; idx < it.stats.length; idx++) {{
        const val = it.stats[idx];
        const label = STAT_NAMES[String(idx)];
        if (val && val > 0 && label) {{
          if (PRIMARY_STATS.has(label)) {{
            html += '<div>+' + val + ' ' + label + '</div>';
          }} else {{
            html += '<div style="color:#1eff00">Equip: Increases ' + label.toLowerCase() + ' by ' + val + '.</div>';
          }}
        }}
      }}
    }}
    if (it.gemSockets && it.gemSockets.length) {{
      for (const s of it.gemSockets) {{
        if (SOCKET_COLORS[String(s)]) {{
          html += '<div style="color:#9d9d9d">' + SOCKET_COLORS[String(s)] + ' Socket</div>';
        }}
      }}
    }}
    if (CUSTOM_TIPS[id] && CUSTOM_TIPS[id].proc) {{
      html += '<div style="color:#1eff00;margin-top:2px">Equip: ' + CUSTOM_TIPS[id].proc + '</div>';
    }}
    if (extraProcs && extraProcs.length) {{
      for (const pLine of extraProcs) {{
        html += '<div style="color:#1eff00;margin-top:2px">' + pLine + '</div>';
      }}
    }}
    return html;
  }}

  function showHtmlTip(html) {{
    if (!html) return;
    const el = ensureTip();
    el.innerHTML = html;
    el.style.display = 'block';
  }}

  function extractProcLines(whHtml) {{
    const tmp = document.createElement('div');
    tmp.innerHTML = whHtml;
    const lines = [];
    const statRe = /^Equip:\\s*(Increases|Improves|Restores)\\s+(strength|agility|stamina|intellect|spirit|hit|critical|haste|spell power|attack power|expertise|armor penetration|defense|dodge|parry|block|resilience|armor|spell penetration|\\d+\\s+mana)/i;
    tmp.querySelectorAll('span.q2, td.q2').forEach(el => {{
      const t = (el.textContent || '').trim();
      if (t && (/^(Use:|Chance on hit:)/i.test(t) || (/^Equip:/i.test(t) && !statRe.test(t))) && !lines.includes(t)) {{
        lines.push(t);
      }}
    }});
    return lines;
  }}

  function showItemTip(id) {{
    if (Number(id) >= 100000 || id === '46017') {{
      showHtmlTip(buildTipHtml(id, null));
      return;
    }}
    if (PROC_CACHE[id]) {{
      showHtmlTip(buildTipHtml(id, PROC_CACHE[id]));
      return;
    }}
    showHtmlTip(buildTipHtml(id, null));
    const whHost = atob('bmV0aGVyLndvd2hlYWQuY29t');
    fetch('https://' + whHost + '/wotlk/tooltip/item/' + id)
      .then(r => r.json())
      .then(data => {{
        if (data && data.tooltip) {{
          const procs = extractProcLines(data.tooltip);
          PROC_CACHE[id] = procs;
          if (activeHoverId === id && procs.length) {{
            showHtmlTip(buildTipHtml(id, procs));
          }}
        }}
      }})
      .catch(() => {{}});
  }}

  function getItemId(el) {{
    if (!el) return null;
    const src = (el.dataset && el.dataset.fmItemId ? ('item=' + el.dataset.fmItemId + ' ') : '') +
      (el.getAttribute('data-wowhead') || '') + ' ' + (el.getAttribute('href') || '');
    const m = src.match(/item=(\\d+)/);
    if (m && el.dataset) el.dataset.fmItemId = m[1];
    return m ? m[1] : null;
  }}

  function makeDropdown(variants, selectedId, extraClass) {{
    const sel = document.createElement('select');
    sel.className = 'fm-ilvl-select ' + extraClass;
    sel.title = 'Select Item Level / Tier';
    variants.forEach(v => {{
      const opt = document.createElement('option');
      opt.value = String(v.id);
      opt.textContent = v.label;
      if (String(v.id) === String(selectedId)) opt.selected = true;
      sel.appendChild(opt);
    }});
    sel.addEventListener('click', ev => ev.stopPropagation());
    sel.addEventListener('mousedown', ev => ev.stopPropagation());
    return sel;
  }}

  function getActiveModal() {{
    return document.querySelector('.modal.show, .base-modal, [role="dialog"]');
  }}

  function findPhaseSelect(modalRoot) {{
    if (!modalRoot) return null;
    return Array.from(modalRoot.querySelectorAll('select')).find(s =>
      !s.classList.contains('fm-ilvl-select') &&
      Array.from(s.options).some(o => /phase/i.test(o.textContent || ''))
    ) || null;
  }}

  function finishSilentSwap() {{
    const modalRoot = getActiveModal();
    if (modalRoot) {{
      const closeBtn = modalRoot.querySelector(
        'button.btn-close, button.close, [aria-label="Close"], .modal-header button, .close-button'
      );
      if (closeBtn) closeBtn.click();
      modalRoot.dispatchEvent(new MouseEvent('mousedown', {{ bubbles: true }}));
      modalRoot.dispatchEvent(new MouseEvent('click', {{ bubbles: true }}));
    }}
    document.dispatchEvent(new KeyboardEvent('keydown', {{ key: 'Escape', code: 'Escape', keyCode: 27, bubbles: true }}));
    let checks = 0;
    const waitClosed = setInterval(() => {{
      checks++;
      const stillOpen = getActiveModal();
      if (!stillOpen || checks > 20) {{
        clearInterval(waitClosed);
        setModalCloak(false);
      }} else if (checks % 4 === 0) {{
        const btn = stillOpen.querySelector('button.btn-close, button.close, [aria-label="Close"], .modal-header button');
        if (btn) btn.click();
      }}
    }}, 25);
  }}

  function equipVariantInOpenModal(cid, itemName, silentClose) {{
    const modalRoot = getActiveModal();
    if (!modalRoot) {{
      if (silentClose) finishSilentSwap();
      return;
    }}

    const phaseSel = findPhaseSelect(modalRoot);
    let prevPhase = null;
    if (phaseSel) {{
      prevPhase = phaseSel.value;
      if (!Array.from(phaseSel.options).some(o => o.value === '99')) {{
        const opt = document.createElement('option');
        opt.value = '99';
        opt.textContent = 'All';
        opt.hidden = true;
        phaseSel.appendChild(opt);
      }}
      phaseSel.value = '99';
      phaseSel.dispatchEvent(new Event('change', {{ bubbles: true }}));
    }}

    const searchInput = modalRoot.querySelector('input[type="text"], input[placeholder*="Search"]');
    const prevSearch = searchInput ? searchInput.value : '';
    const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
    if (searchInput && itemName) {{
      nativeSetter.call(searchInput, itemName);
      searchInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
      searchInput.dispatchEvent(new Event('change', {{ bubbles: true }}));
    }}

    const restoreFilters = () => {{
      if (phaseSel && prevPhase !== null) {{
        phaseSel.value = prevPhase;
        phaseSel.dispatchEvent(new Event('change', {{ bubbles: true }}));
      }}
      if (searchInput) {{
        nativeSetter.call(searchInput, prevSearch);
        searchInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
      }}
    }};

    let tries = 0;
    const pollRow = setInterval(() => {{
      tries++;
      const curModal = getActiveModal();
      const mounted = curModal && Array.from(curModal.querySelectorAll('a, [data-wowhead], [data-fm-item-id]')).find(
        el => getItemId(el) === String(cid)
      );
      if (mounted) {{
        clearInterval(pollRow);
        const row = mounted.closest('li');
        if (row) row.click();
        mounted.click();
        setTimeout(() => {{
          restoreFilters();
          if (silentClose) {{
            finishSilentSwap();
          }} else {{
            setTimeout(updateUI, 80);
          }}
        }}, 35);
      }} else if (tries > 40) {{
        clearInterval(pollRow);
        restoreFilters();
        if (silentClose) finishSilentSwap();
      }}
    }}, 25);
  }}

  function findSlotContainer(linkEl) {{
    const pickerRoot = linkEl.closest('.item-picker-root, .gear-picker-item, [class*="item-picker"]');
    if (pickerRoot && !pickerRoot.closest('.modal, .base-modal, [role="dialog"], .selector-modal-list, .item-picker-dialog')) {{
      return pickerRoot;
    }}
    let cur = linkEl.parentElement;
    for (let i = 0; i < 6 && cur && cur !== document.body; i++) {{
      const links = cur.querySelectorAll('a[href*="item="], [data-wowhead*="item="], [data-fm-item-id]');
      const ids = new Set(Array.from(links).map(getItemId).filter(Boolean));
      if (ids.size === 1 && (cur.textContent || '').trim().length > 0 && cur.offsetHeight < 120) {{
        return cur;
      }}
      cur = cur.parentElement;
    }}
    return null;
  }}

  function findNameEl(slotEl, expectedName) {{
    const named = slotEl.querySelector('.item-picker-name, [class*="item-picker-name"], [class*="name"]');
    if (named && (named.textContent || '').trim().length > 0) return named;
    const candidates = Array.from(slotEl.querySelectorAll('a, span, div')).filter(el => {{
      if (el.querySelector('select, input, img')) return false;
      const t = (el.textContent || '').trim();
      return t.length > 0 && (!expectedName || t === expectedName);
    }});
    return candidates[0] || null;
  }}

  function updateUI() {{
    const modalRoot = getActiveModal();
    if (modalRoot) {{
      modalRoot.querySelectorAll('input[type="checkbox"]').forEach(cb => {{
        if (cb.dataset.fmAutoChecked) return;
        const lbl = (cb.parentElement && cb.parentElement.textContent || '').trim().toLowerCase();
        if (lbl === 'rare' && !cb.checked) {{
          cb.dataset.fmAutoChecked = '1';
          cb.click();
        }}
      }});
    }}

    const itemNodes = Array.from(document.querySelectorAll('a[href*="item="], [data-wowhead*="item="], [data-fm-item-id]'));

    const equippedGroupToId = {{}};
    itemNodes.forEach(a => {{
      if (a.closest('.modal, .base-modal, [role="dialog"], .selector-modal-list, .item-picker-dialog')) return;
      const id = getItemId(a);
      if (id && ID_TO_GROUP[id]) {{
        equippedGroupToId[ID_TO_GROUP[id]] = id;
      }}
    }});

    document.querySelectorAll('.selector-modal-list li, .item-picker-dialog li, .modal li').forEach(row => {{
      const link = Array.from(row.querySelectorAll('a[href*="item="], [data-wowhead*="item="], [data-fm-item-id]')).find(
        el => (el.textContent || '').trim().length > 0 && !el.closest('[class*="icon"]')
      );
      if (!link) return;
      const id = getItemId(link);
      const variants = id ? UPGRADE_VARIANTS[id] : null;
      if (!variants || variants.length < 2) return;

      const gKey = ID_TO_GROUP[id];
      const activeId = (gKey && equippedGroupToId[gKey]) ? equippedGroupToId[gKey] : id;

      const itemInfo = DB_MAP && DB_MAP[activeId];
      if (itemInfo && QUALITY_COLORS[itemInfo.quality]) {{
        link.style.color = QUALITY_COLORS[itemInfo.quality];
      }}

      const host = link.parentElement;
      if (!host) return;
      const existingSel = host.querySelector('.fm-ilvl-select');
      if (existingSel) {{
        if (existingSel.value !== String(activeId)) existingSel.value = String(activeId);
        return;
      }}

      const itemName = (link.textContent || '').trim();
      const sel = makeDropdown(variants, activeId, 'fm-modal-sel');
      sel.addEventListener('change', ev => {{
        ev.stopPropagation();
        equipVariantInOpenModal(sel.value, itemName, false);
      }});
      host.appendChild(sel);
    }});

    const processedSlots = new Set();
    itemNodes.forEach(a => {{
      if (a.closest('.modal, .base-modal, [role="dialog"], .selector-modal-list, .item-picker-dialog')) return;
      const slotEl = findSlotContainer(a);
      if (!slotEl || processedSlots.has(slotEl)) return;
      processedSlots.add(slotEl);

      const id = getItemId(a);
      const variants = id ? UPGRADE_VARIANTS[id] : null;
      const existing = slotEl.querySelector('.fm-slot-sel');

      if (!variants || variants.length < 2) {{
        if (existing) existing.remove();
        return;
      }}

      const itemInfo = DB_MAP && DB_MAP[id];
      const expectedName = itemInfo ? itemInfo.name : '';
      const nameEl = findNameEl(slotEl, expectedName);
      if (!nameEl) return;

      if (itemInfo && QUALITY_COLORS[itemInfo.quality]) {{
        nameEl.style.color = QUALITY_COLORS[itemInfo.quality];
      }}

      if (existing) {{
        if (existing.dataset.itemId !== String(id)) {{
          existing.remove();
        }} else {{
          return;
        }}
      }}

      const itemName = (nameEl.textContent || '').trim() || expectedName;
      const sel = makeDropdown(variants, id, 'fm-slot-sel');
      sel.dataset.itemId = String(id);
      sel.addEventListener('change', ev => {{
        ev.stopPropagation();
        const cid = sel.value;
        setModalCloak(true);
        const clickTarget = slotEl.querySelector('a[href*="item="], [data-wowhead*="item="], [data-fm-item-id]') || a;
        clickTarget.click();
        let tries = 0;
        const poll = setInterval(() => {{
          tries++;
          if (getActiveModal()) {{
            clearInterval(poll);
            equipVariantInOpenModal(cid, itemName, true);
          }} else if (tries > 30) {{
            clearInterval(poll);
            finishSilentSwap();
          }}
        }}, 25);
      }});

      const wrap = document.createElement('div');
      wrap.style.cssText = 'display:flex;flex-direction:column;align-items:inherit;';
      nameEl.parentNode.insertBefore(wrap, nameEl);
      wrap.appendChild(nameEl);
      wrap.appendChild(sel);
    }});
  }}

  const obs = new MutationObserver(() => updateUI());
  function initObserver() {{
    updateUI();
    if (document.body) {{
      obs.observe(document.body, {{ childList: true, subtree: true }});
    }}
  }}
  if (document.readyState === 'loading') {{
    window.addEventListener('DOMContentLoaded', initObserver);
  }} else {{
    initObserver();
  }}

  document.addEventListener('mouseover', function(e) {{
    const a = e.target.closest('a[href*="item="], [data-wowhead*="item="], [data-fm-item-id]');
    if (!a) return;
    const id = getItemId(a);
    if (!id) return;
    activeHoverId = id;
    a.removeAttribute('data-wowhead');
    showItemTip(id);
  }}, true);

  document.addEventListener('mousemove', function(e) {{
    if (tip && tip.style.display === 'block') {{
      tip.style.left = Math.min(window.innerWidth - 335, e.clientX + 14) + 'px';
      tip.style.top = Math.min(window.innerHeight - 260, e.clientY + 14) + 'px';
    }}
  }});

  document.addEventListener('mouseout', function(e) {{
    if (e.target.closest('a[href*="item="], [data-wowhead*="item="], [data-fm-item-id]')) {{
      activeHoverId = null;
      if (tip) tip.style.display = 'none';
    }}
  }});
}})();
</script>
"""

for root, _, files in os.walk("dist/wotlk"):
    for fn in files:
        if fn.endswith(".html"):
            hp = os.path.join(root, fn)
            html = open(hp, encoding="utf-8", errors="ignore").read()
            if "fm-unified-tip" not in html and "</body>" in html:
                open(hp, "w", encoding="utf-8").write(html.replace("</body>", tooltip_script + "\n</body>"))
