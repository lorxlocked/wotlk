import os
import re
import json
import sys
import subprocess

mode = sys.argv[1] if len(sys.argv) > 1 else "pre_build"

CUSTOM_GLYPHS = [
    {
        "enum": "PriestMajorGlyph",
        "name": "GlyphOfQuickPain",
        "id": 900001,
        "label": "Glyph of Quick Pain",
        "desc": "[Frostmourne] Your Shadow Word: Pain periodic damage ticks now scale with your Spell Haste.",
        "icon": "spell_shadow_shadowwordpain",
        "clone_from": "GlyphOfShadowWordPain",
        "old_label": "Glyph of Shadow Word: Pain",
    },
    {
        "enum": "WarriorMinorGlyph",
        "name": "GlyphOfShatteringThrow",
        "id": 900002,
        "label": "Glyph of Shattering Throw",
        "desc": "[Frostmourne] Reduces the cast time of Shattering Throw to instant and allows it to be used in any stance.",
        "icon": "ability_warrior_shatteringthrow",
        "clone_from": "GlyphOfBattle",
        "old_label": "Glyph of Battle",
    },
    {
        "enum": "PaladinMajorGlyph",
        "name": "GlyphOfReckoning",
        "id": 900003,
        "label": "Glyph of Reckoning",
        "desc": "[Frostmourne] Your Hand of Reckoning spell no longer taunts the target and can deal damage to targets immune to taunt.",
        "icon": "spell_holy_unyieldingfaith",
        "clone_from": "GlyphOfTurnEvil",
        "old_label": "Glyph of Turn Evil",
    },
    {
        "enum": "DeathknightMinorGlyph",
        "name": "GlyphOfArmyOfTheDead",
        "id": 900004,
        "label": "Glyph of Army of the Dead",
        "desc": "[Frostmourne] The ghouls summoned by your Army of the Dead no longer taunt their target.",
        "icon": "spell_deathknight_armyofthedead",
        "clone_from": "GlyphOfPestilence",
        "old_label": "Glyph of Pestilence",
    },
    {
        "enum": "DruidMinorGlyph",
        "name": "GlyphOfTheStars",
        "id": 900005,
        "label": "Glyph of the Stars",
        "desc": "[Frostmourne] Your Moonkin Form appears as a celestial Astral Form instead of a Moonkin.",
        "icon": "spell_nature_starfall",
        "clone_from": "GlyphOfAquaticForm",
        "old_label": "Glyph of Aquatic Form",
    },
]

def get_mod_path():
    if os.path.exists("go.mod"):
        with open("go.mod", encoding="utf-8", errors="ignore") as f:
            for line in f:
                if line.startswith("module "):
                    return line.split()[1].strip()
    return "/".join(["github.com", "wowsims", "wotlk"])

def norm_name(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())

def glyph_icon_url(icon_name):
    return "/".join(["https:", "", "zamimg.com", "images", "wow", "icons", "large", icon_name + ".jpg"])

def append_to_enum_block(txt, enum_keyword, enum_name, new_line):
    m = re.search(r"\b" + enum_keyword + r"\s+" + re.escape(enum_name) + r"\s*\{", txt)
    if not m:
        return txt
    start = m.end()
    depth = 1
    i = start
    while i < len(txt) and depth > 0:
        if txt[i] == "{":
            depth += 1
        elif txt[i] == "}":
            depth -= 1
            if depth == 0:
                return txt[:i] + new_line + "\n" + txt[i:]
        i += 1
    return txt

def patch_ts_glyphs():
    confirmed_ts_glyphs = set()

    for root, _, files in os.walk("ui"):
        for fn in files:
            if not fn.endswith(".ts"):
                continue
            p = os.path.join(root, fn)
            with open(p, encoding="utf-8", errors="ignore") as f:
                raw = f.read()
            lines = raw.splitlines()
            out_lines = []
            changed = False
            for ln in lines:
                out_lines.append(ln)
                for g in CUSTOM_GLYPHS:
                    if g["name"] in raw:
                        confirmed_ts_glyphs.add(g["name"])
                        continue
                    m_eq = re.match(r"^(\s*)" + re.escape(g["clone_from"]) + r"\s*=\s*\d+\s*,?", ln)
                    m_col = re.match(r"^(\s*)" + re.escape(g["clone_from"]) + r"\s*:\s*\d+\s*,?", ln)
                    if m_eq:
                        sep = "," if ln.rstrip().endswith(",") else ""
                        out_lines.append(f"{m_eq.group(1)}{g['name']} = {g['id']}{sep}")
                        confirmed_ts_glyphs.add(g["name"])
                        changed = True
                    elif m_col:
                        sep = "," if ln.rstrip().endswith(",") else ""
                        out_lines.append(f"{m_col.group(1)}{g['name']}: {g['id']}{sep}")
                        confirmed_ts_glyphs.add(g["name"])
                        changed = True
            if changed:
                with open(p, "w", encoding="utf-8") as f:
                    f.write("\n".join(out_lines) + "\n")
                print(f"[fm_data] Patched TS proto enum in {p}")

    for root, _, files in os.walk("ui"):
        for fn in files:
            if not fn.endswith(".ts"):
                continue
            p = os.path.join(root, fn)
            with open(p, encoding="utf-8", errors="ignore") as f:
                txt = f.read()
            orig = txt
            for g in CUSTOM_GLYPHS:
                key_old = f"[{g['enum']}.{g['clone_from']}]"
                key_new = f"[{g['enum']}.{g['name']}]"
                pat = r"\n?\s*\[" + re.escape(g["enum"]) + r"\." + re.escape(g["name"]) + r"\]\s*:\s*\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\},"
                if g["name"] not in confirmed_ts_glyphs:
                    txt = re.sub(pat, "", txt, flags=re.S)
                elif key_old in txt and key_new not in txt:
                    clone_pat = r"(\[" + re.escape(g["enum"]) + r"\." + re.escape(g["clone_from"]) + r"\]\s*:\s*\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\},)"
                    def clone_entry(m):
                        blk = m.group(1)
                        cloned = blk.replace(key_old, key_new)
                        cloned = cloned.replace(g["old_label"], g["label"])
                        cloned = re.sub(
                            r"(description\s*:\s*)(['\"`]).*?\2",
                            lambda dm: dm.group(1) + json.dumps(g["desc"]),
                            cloned,
                            count=1,
                            flags=re.S,
                        )
                        return blk + "\n\t" + cloned
                    txt = re.sub(clone_pat, clone_entry, txt, count=1, flags=re.S)
            if txt != orig:
                with open(p, "w", encoding="utf-8") as f:
                    f.write(txt)
                print(f"[fm_data] Updated UI talent glyph map in {p}")

def inject_proto_and_ui_glyphs():
    for root, _, files in os.walk("proto"):
        for fn in files:
            if not fn.endswith(".proto"):
                continue
            p = os.path.join(root, fn)
            with open(p, encoding="utf-8", errors="ignore") as f:
                txt = f.read()
            orig = txt
            for g in CUSTOM_GLYPHS:
                if g["name"] not in txt and re.search(r"\benum\s+" + re.escape(g["enum"]) + r"\s*\{", txt):
                    txt = append_to_enum_block(txt, "enum", g["enum"], f"\t{g['name']} = {g['id']};")
                    print(f"[fm_data] Added {g['name']} to {p}")
            if txt != orig:
                with open(p, "w", encoding="utf-8") as f:
                    f.write(txt)
                os.utime(p, None)

    subprocess.run(["make", "proto"], check=True)
    patch_ts_glyphs()

if mode == "patch_ts":
    patch_ts_glyphs()
    sys.exit(0)

if mode == "pre_proto":
    sys.exit(0)

if mode == "pre_items":
    for root, _, files in os.walk("tools/database"):
        for fn in files:
            if fn.endswith(".go"):
                p = os.path.join(root, fn)
                with open(p, encoding="utf-8", errors="ignore") as f:
                    txt = f.read()
                orig = txt
                txt = txt.replace("proto.ItemQuality_ItemQualityEpic", "proto.ItemQuality_ItemQualityRare")
                txt = re.sub(r"(\bIlvl\s*<\s*)(200|205|210|213)\b", r"\g<1>187", txt)
                if txt != orig:
                    with open(p, "w", encoding="utf-8") as f:
                        f.write(txt)
    sys.exit(0)

if mode == "write_enum_dumper":
    inject_proto_and_ui_glyphs()
    mod = get_mod_path()
    code = (
        'package main\nimport (\n\t"encoding/json"\n\t"os"\n\t"' + mod + '/sim/core/proto"\n)\n'
        'func main() {\n\tout := map[string]interface{}{\n'
        '\t\t"stats": proto.Stat_value,\n\t\t"statNames": proto.Stat_name,\n'
        '\t\t"gems": proto.GemColor_value,\n\t\t"gemNames": proto.GemColor_name,\n'
        '\t}\n'
        '\tb, _ := json.Marshal(out)\n\tos.WriteFile("/tmp/fm_enums.json", b, 0644)\n}\n'
    )
    with open("dump_enums.go", "w", encoding="utf-8") as f:
        f.write(code)
    sys.exit(0)

for root, _, files in os.walk("."):
    if ".git" in root or "node_modules" in root:
        continue
    for fn in files:
        if fn.startswith("Makefile") or fn.endswith(".mk"):
            p = os.path.join(root, fn)
            with open(p, encoding="utf-8", errors="ignore") as f:
                mf = f.read()
            if "fm_data.py patch_ts" not in mf and "npx tsc" in mf:
                mf = mf.replace("npx tsc", "python3 scripts/fm_data.py patch_ts && npx tsc")
                with open(p, "w", encoding="utf-8") as f:
                    f.write(mf)
                print(f"[fm_data] Hooked {p} before npx tsc")

patch_ts_glyphs()

# 1. Shadow Priest (Major): Glyph of Quick Pain (SW:P periodic ticks scale with Spell Haste)
swp = "sim/priest/shadow_word_pain.go"
if os.path.exists(swp):
    c = open(swp, encoding="utf-8", errors="ignore").read()
    if "GlyphOfQuickPain" not in c:
        c = re.sub(
            r"(TickLength:\s*time\.Second\s*\*\s*3,)",
            r"\1\n\t\t\tAffectedByCastSpeed: priest.HasMajorGlyph(proto.PriestMajorGlyph_GlyphOfQuickPain),",
            c,
        )
        open(swp, "w", encoding="utf-8").write(c)

# 2. Balance Druid: +12% Base Damage & SP Coefficient on Starfire and Wrath
for sp_file in ["sim/druid/starfire.go", "sim/druid/wrath.go"]:
    if os.path.exists(sp_file):
        c = open(sp_file, encoding="utf-8", errors="ignore").read()
        c = re.sub(r"(BonusCoefficient:\s*)([0-9.]+)", lambda m: f"{m.group(1)}{float(m.group(2))*1.12:.4f}", c)
        open(sp_file, "w", encoding="utf-8").write(c)

# 3. Retribution Paladin (Major): 20% Fanaticism Divine Storm reset + Glyph of Reckoning
ret_ds = "sim/paladin/divine_storm.go"
if os.path.exists(ret_ds):
    c = open(ret_ds, encoding="utf-8", errors="ignore").read()
    hook = '\n\t\tif paladin.Talents.Fanaticism > 0 && sim.RandomFloat("Fanaticism DS Reset") < 0.20 {\n\t\t\tpaladin.DivineStorm.CD.Reset()\n\t\t}\n'
    if "Fanaticism DS Reset" not in c:
        c = c.replace("paladin.DivineStorm.CD.Use(sim)", "paladin.DivineStorm.CD.Use(sim)" + hook)
    open(ret_ds, "w", encoding="utf-8").write(c)

hor_file = "sim/paladin/hand_of_reckoning.go"
if os.path.exists(hor_file):
    c = open(hor_file, encoding="utf-8", errors="ignore").read()
    if "GlyphOfReckoning" not in c:
        if "GlyphOfHandOfReckoning" in c:
            c = c.replace(
                "paladin.HasMajorGlyph(proto.PaladinMajorGlyph_GlyphOfHandOfReckoning)",
                "(paladin.HasMajorGlyph(proto.PaladinMajorGlyph_GlyphOfHandOfReckoning) || paladin.HasMajorGlyph(proto.PaladinMajorGlyph_GlyphOfReckoning))",
            )
        else:
            c = re.sub(
                r"(func\s*\(paladin\s*\*Paladin\)\s*registerHandOfReckoningSpell\(\)\s*\{)",
                r"\1\n\t_ = paladin.HasMajorGlyph(proto.PaladinMajorGlyph_GlyphOfReckoning)",
                c,
            )
        open(hor_file, "w", encoding="utf-8").write(c)

# 4. Warrior (Minor): Glyph of Shattering Throw (instant cast & usable in any stance)
st_file = "sim/warrior/shattering_throw.go"
if os.path.exists(st_file):
    c = open(st_file, encoding="utf-8", errors="ignore").read()
    if "GlyphOfShatteringThrow" not in c:
        c = re.sub(
            r"CastTime:\s*time\.Millisecond\s*\*\s*1500\s*,",
            "CastTime: core.TernaryDuration(warrior.HasMinorGlyph(proto.WarriorMinorGlyph_GlyphOfShatteringThrow), 0, time.Millisecond*1500),",
            c,
        )
        c = re.sub(
            r"StanceMask:\s*BattleStance\s*,",
            "StanceMask: core.Ternary(warrior.HasMinorGlyph(proto.WarriorMinorGlyph_GlyphOfShatteringThrow), AnyStance, BattleStance),",
            c,
        )
        open(st_file, "w", encoding="utf-8").write(c)

# 5. Death Knight (Minor): Glyph of Army of the Dead (suppresses ghoul taunt)
aotd_file = "sim/deathknight/army_of_the_dead.go"
if os.path.exists(aotd_file):
    c = open(aotd_file, encoding="utf-8", errors="ignore").read()
    if "GlyphOfArmyOfTheDead" not in c:
        if "HasMinorGlyph" in c:
            c = re.sub(
                r"(dk\.HasMinorGlyph\(proto\.DeathknightMinorGlyph_GlyphOf[A-Za-z]+\))",
                r"(\1 || dk.HasMinorGlyph(proto.DeathknightMinorGlyph_GlyphOfArmyOfTheDead))",
                c,
                count=1,
            )
        else:
            c = re.sub(
                r"(func\s*\(dk\s*\*Deathknight\)\s*registerArmyOfTheDeadSpell\(\)\s*\{)",
                r"\1\n\t_ = dk.HasMinorGlyph(proto.DeathknightMinorGlyph_GlyphOfArmyOfTheDead)",
                c,
            )
        open(aotd_file, "w", encoding="utf-8").write(c)

enums = json.load(open("/tmp/fm_enums.json"))
stat_enum = enums["stats"]
gem_enum = enums["gems"]

def put_stat(m, k, v):
    if v and k in stat_enum:
        m[int(stat_enum[k])] = v

def build_stats(str_v=0, agi=0, sta=0, intel=0, spi=0, sp=0, ap=0, hit=0, crit=0, haste=0, arp=0, exp=0):
    m = {}
    for k, v in [
        ("StatStrength", str_v), ("StatAgility", agi), ("StatStamina", sta), ("StatIntellect", intel),
        ("StatSpirit", spi), ("StatSpellPower", sp), ("StatAttackPower", ap), ("StatRangedAttackPower", ap),
        ("StatMeleeHit", hit), ("StatSpellHit", hit), ("StatMeleeCrit", crit), ("StatSpellCrit", crit),
        ("StatMeleeHaste", haste), ("StatSpellHaste", haste), ("StatArmorPenetration", arp), ("StatExpertise", exp),
    ]:
        put_stat(m, k, v)
    return m

LUA_MOD_MAP = {
    "ITEM_MOD_STRENGTH_SHORT": ["StatStrength"], "ITEM_MOD_AGILITY_SHORT": ["StatAgility"],
    "ITEM_MOD_STAMINA_SHORT": ["StatStamina"], "ITEM_MOD_INTELLECT_SHORT": ["StatIntellect"],
    "ITEM_MOD_SPIRIT_SHORT": ["StatSpirit"], "ITEM_MOD_SPELL_POWER_SHORT": ["StatSpellPower"],
    "ITEM_MOD_ATTACK_POWER_SHORT": ["StatAttackPower", "StatRangedAttackPower"],
    "ITEM_MOD_HIT_RATING_SHORT": ["StatMeleeHit", "StatSpellHit"],
    "ITEM_MOD_CRIT_RATING_SHORT": ["StatMeleeCrit", "StatSpellCrit"],
    "ITEM_MOD_HASTE_RATING_SHORT": ["StatMeleeHaste", "StatSpellHaste"],
    "ITEM_MOD_ARMOR_PENETRATION_RATING_SHORT": ["StatArmorPenetration"],
    "ITEM_MOD_EXPERTISE_RATING_SHORT": ["StatExpertise"],
    "ITEM_MOD_DEFENSE_SKILL_RATING_SHORT": ["StatDefense"],
    "ITEM_MOD_DODGE_RATING_SHORT": ["StatDodge"], "ITEM_MOD_PARRY_RATING_SHORT": ["StatParry"],
    "ITEM_MOD_BLOCK_RATING_SHORT": ["StatBlock"], "ITEM_MOD_BLOCK_VALUE_SHORT": ["StatBlockValue"],
    "ITEM_MOD_RESILIENCE_RATING_SHORT": ["StatResilience"], "ITEM_MOD_POWER_REGEN0_SHORT": ["StatMP5"],
    "RESISTANCE0_NAME": ["StatArmor"],
}
GEM_MAP = {
    "EMPTY_SOCKET_META": int(gem_enum.get("GemColorMeta", 1)),
    "EMPTY_SOCKET_RED": int(gem_enum.get("GemColorRed", 2)),
    "EMPTY_SOCKET_YELLOW": int(gem_enum.get("GemColorYellow", 4)),
    "EMPTY_SOCKET_BLUE": int(gem_enum.get("GemColorBlue", 8)),
}
red_sock = GEM_MAP["EMPTY_SOCKET_RED"]
yellow_sock = GEM_MAP["EMPTY_SOCKET_YELLOW"]
armor_idx = int(stat_enum.get("StatArmor", 18))

def parse_lua_table(text):
    idx = text.find("{")
    if idx == -1:
        return {}
    n = len(text)
    def skip_ws(i):
        while i < n:
            if text[i].isspace() or text[i] in ",;":
                i += 1
            elif text[i:i+2] == "--":
                nl = text.find("\n", i)
                i = n if nl == -1 else nl + 1
            else:
                break
        return i
    def parse_val(i):
        i = skip_ws(i)
        if i >= n:
            return None, i
        ch = text[i]
        if ch == "{":
            i += 1
            d, arr_idx = {}, 1
            while True:
                i = skip_ws(i)
                if i >= n or text[i] == "}":
                    return d, i + 1
                if text[i] == "[":
                    i += 1
                    k, i = parse_val(i)
                    i = skip_ws(i)
                    if i < n and text[i] == "]": i += 1
                    i = skip_ws(i)
                    if i < n and text[i] == "=": i += 1
                    v, i = parse_val(i)
                    d[k] = v
                else:
                    v, i = parse_val(i)
                    d[arr_idx] = v
                    arr_idx += 1
        elif ch in ('"', "'"):
            q = ch
            i += 1
            out = []
            while i < n and text[i] != q:
                if text[i] == "\\" and i + 1 < n:
                    out.append(text[i + 1])
                    i += 2
                else:
                    out.append(text[i])
                    i += 1
            return "".join(out), i + 1
        else:
            m = re.match(r"[-0-9.]+|true|false|nil", text[i:])
            if m:
                tok = m.group(0)
                i += len(tok)
                if tok == "true": return True, i
                if tok == "false": return False, i
                if tok == "nil": return None, i
                return (float(tok) if "." in tok else int(tok)), i
            return None, i + 1
    res, _ = parse_val(idx)
    return res if isinstance(res, dict) else {}

dump_items = {}
for cand in ["FMItemDumper.lua", "assets/database/FMItemDumper.lua", "scripts/FMItemDumper.lua"]:
    if os.path.exists(cand):
        main_tbl = parse_lua_table(open(cand, encoding="utf-8", errors="ignore").read())
        for k_id, entry in main_tbl.items():
            if isinstance(entry, dict):
                cid = entry.get("id") or (int(k_id) if isinstance(k_id, int) else None)
                if cid:
                    dump_items[cid] = entry
        print(f"[fm_data] Loaded {len(dump_items)} items from {cand}")
        break

ui_proto_txt = open("proto/ui.proto", encoding="utf-8", errors="ignore").read() if os.path.exists("proto/ui.proto") else ""
has_scaling = "scalingOptions" in ui_proto_txt or "scaling_options" in ui_proto_txt

db_path = "assets/database/db.json"
go_init_lines, custom_tooltips, upgrade_groups = [], {}, {}
proc_overrides = {}

def add_variant(g_key, item_id, ilvl, quality, label):
    grp = upgrade_groups.setdefault(g_key, [])
    if not any(x["id"] == item_id for x in grp):
        grp.append({"id": item_id, "ilvl": ilvl, "quality": quality, "label": label})

db = json.load(open(db_path, encoding="utf-8"))
db["items"] = [it for it in db["items"] if "Atiesh" not in it.get("name", "")]

if "glyphs" in db and isinstance(db["glyphs"], list):
    custom_glyph_ids = {g["id"] for g in CUSTOM_GLYPHS}
    db["glyphs"] = [gl for gl in db["glyphs"] if gl.get("id") not in custom_glyph_ids]
    sample_gl = db["glyphs"][0] if db["glyphs"] else {}
    for g in CUSTOM_GLYPHS:
        gl_entry = {"id": g["id"], "name": g["label"], "description": g["desc"]}
        if "iconUrl" in sample_gl:
            gl_entry["iconUrl"] = glyph_icon_url(g["icon"])
        else:
            gl_entry["icon"] = g["icon"]
        db["glyphs"].append(gl_entry)

base_by_id, base_by_name, base_by_norm = {}, {}, {}
for it in db["items"]:
    if it.get("id"):
        base_by_id[it["id"]] = it
    if it.get("name"):
        base_by_name.setdefault(it["name"], it)
        base_by_norm.setdefault(norm_name(it["name"]), it)

custom_items = []
dumped_base_ids = set()
arr_len = max(len(base_by_name.get("Val'anyr, Hammer of Ancient Kings", {}).get("stats", [])), max(stat_enum.values(), default=35) + 1)

def extract_proc_lines(lines):
    out = []
    for ln in lines:
        lt = ln.get("left", "") if isinstance(ln, dict) else str(ln)
        if re.match(r"^(Equip|Use|Chance on hit):", lt):
            if re.match(r"^Equip:\s*(Increases|Improves|Restores)\s+(your\s+)?(strength|agility|stamina|intellect|spirit|spell power|attack power|critical strike|haste|hit|armor penetration|expertise|defense|dodge|parry|shield block|block value|resilience|spell penetration|\d+\s+mana|\d+\s+health)", lt, re.I):
                continue
            out.append(lt)
    return out

def register_item(base_it, new_id, new_name, ilvl, quality, stats_map, icon=None, min_dmg=None, max_dmg=None, speed=None, sockets=None, socket_bonus=None, tip_lines=None, proc_text=None):
    is_base_override = (new_id == base_it["id"])
    is_upgrade_copy = (not is_base_override) and (norm_name(new_name) == norm_name(base_it.get("name")))

    old_ilvl = base_it.get("ilvl", 0)
    old_stats = list(base_it.get("stats", []))
    old_min = base_it.get("weaponDamageMin")
    old_max = base_it.get("weaponDamageMax")
    old_spd = base_it.get("weaponSpeed")

    clone = base_it if is_base_override else json.loads(json.dumps(base_it))
    clone.update({"id": new_id, "name": new_name, "ilvl": ilvl})
    if not is_base_override:
        clone["phase"] = 99 if is_upgrade_copy else 1
    if quality is not None: clone["quality"] = quality
    if icon and "icon" in clone: clone["icon"] = icon
    if min_dmg is not None and "weaponDamageMin" in clone: clone["weaponDamageMin"] = min_dmg
    if max_dmg is not None and "weaponDamageMax" in clone: clone["weaponDamageMax"] = max_dmg
    if speed is not None and "weaponSpeed" in clone: clone["weaponSpeed"] = speed

    st = [0] * arr_len
    for idx, val in stats_map.items():
        if idx < len(st): st[idx] = val
    clone["stats"] = st

    if sockets is not None: clone["gemSockets"] = sockets
    if socket_bonus is not None:
        sb = [0] * arr_len
        for idx, val in socket_bonus.items():
            if idx < len(sb): sb[idx] = val
        clone["socketBonus"] = sb

    if tip_lines:
        custom_tooltips[str(new_id)] = {"lines": tip_lines, "quality": quality or 4}
        p_lines = extract_proc_lines(tip_lines)
        if p_lines and not is_base_override:
            proc_overrides[new_id] = {
                "base_id": base_it["id"],
                "proc_lines": p_lines,
                "ilvl": ilvl,
                "base_ilvl": old_ilvl,
            }
    elif proc_text:
        custom_tooltips[str(new_id)] = {"proc": proc_text, "quality": quality or 4}

    if is_upgrade_copy:
        g_key = f"{norm_name(new_name)}::{base_it.get('type', '')}::{base_it.get('armorType', '')}::{base_it.get('weaponType', '')}"
        b_ilvl, b_qual = base_it.get("ilvl", 200), base_it.get("quality", 4)
        b_lbl = f"{b_ilvl} Blue" if (b_qual == 3 and ilvl == b_ilvl) else f"Base ({b_ilvl})"
        n_lbl = f"{ilvl} Epic" if (b_qual == 3 and quality == 4 and ilvl == b_ilvl) else f"ilvl {ilvl}"
        add_variant(g_key, base_it["id"], b_ilvl, b_qual, b_lbl)
        add_variant(g_key, new_id, ilvl, quality or 4, n_lbl)

    if not is_base_override:
        custom_items[:] = [ci for ci in custom_items if ci.get("id") != new_id]
        custom_items.append(clone)
    else:
        dumped_base_ids.add(new_id)

    stats_changed = (not is_base_override) or (ilvl != old_ilvl) or (st[:len(old_stats)] != old_stats) or (min_dmg is not None and min_dmg != old_min) or (max_dmg is not None and max_dmg != old_max) or (speed is not None and speed != old_spd)
    if stats_changed:
        s_lines = "\n".join(f"\t\tit.Stats[{idx}] = {float(val)}" for idx, val in stats_map.items() if val)
        d_lines = ""
        if min_dmg is not None: d_lines += f"\n\t\tit.WeaponDamageMin = {float(min_dmg)}"
        if max_dmg is not None: d_lines += f"\n\t\tit.WeaponDamageMax = {float(max_dmg)}"
        if speed is not None: d_lines += f"\n\t\tit.SwingSpeed = {float(speed)}"
        if sockets is not None:
            d_lines += f"\n\t\tit.GemSockets = []proto.GemColor{{{', '.join(f'proto.GemColor({s})' for s in sockets)}}}"
        if socket_bonus is not None:
            sb_l = "\n".join(f"\t\tit.SocketBonus[{idx}] = {float(val)}" for idx, val in socket_bonus.items() if val)
            d_lines += f"\n\t\tit.SocketBonus = stats.Stats{{}}\n{sb_l}"

        go_init_lines.append(f'\tif base, ok := ByID[{base_it["id"]}]; ok {{\n\t\tit := base\n\t\tit.ID = {new_id}\n\t\tit.Name = "{new_name}"\n\t\tit.Ilvl = {ilvl}\n\t\tit.Stats = stats.Stats{{}}{d_lines}\n{s_lines}\n\t\tByID[{new_id}] = it\n\t}}')

sorted_dump = sorted(
    dump_items.items(),
    key=lambda kv: 0 if (isinstance(kv[1], dict) and (kv[1].get("id") or kv[0]) in base_by_id) else 1,
)

for k_id, entry in sorted_dump:
    if not isinstance(entry, dict): continue
    cid = entry.get("id") or (int(k_id) if isinstance(k_id, int) else None)
    cname, cclass = entry.get("name", ""), entry.get("class", "")
    cilvl, cqual = entry.get("ilvl", 0), entry.get("quality", 4)
    if not cid or not cname or cclass not in {"Armor", "Weapon"} or cilvl < 187: continue
    base_it = base_by_id.get(cid) or base_by_name.get(cname) or base_by_norm.get(norm_name(cname))
    if not base_it: continue

    s_map, sockets, sb_map, clean_lines = {}, [], {}, []
    raw_stats = entry.get("stats") or {}
    if isinstance(raw_stats, dict):
        for mk, mv in raw_stats.items():
            if mk in LUA_MOD_MAP and isinstance(mv, (int, float)) and mv > 0:
                for pn in LUA_MOD_MAP[mk]: put_stat(s_map, pn, int(round(mv)))
        for sk, sev in GEM_MAP.items():
            for _ in range(int(raw_stats.get(sk, 0) or 0)): sockets.append(sev)

    min_dmg = max_dmg = speed = None
    raw_tip = entry.get("tooltip") or {}
    if isinstance(raw_tip, dict):
        for _, lo in sorted(raw_tip.items(), key=lambda x: int(x[0]) if str(x[0]).isdigit() else 999):
            if not isinstance(lo, dict): continue
            lt = re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", lo.get("left", "")).strip()
            rt = re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", lo.get("right", "")).strip()
            if not lt or "haven't collected this appearance" in lt: continue
            clean_lines.append({"left": lt, "right": rt})
            dm = re.match(r"^(\d+)\s*-\s*(\d+)\s+Damage$", lt)
            if dm: min_dmg, max_dmg = int(dm.group(1)), int(dm.group(2))
            sm = re.match(r"^Speed\s+([0-9.]+)$", rt)
            if sm: speed = float(sm.group(1))
            sbm = re.match(r"^Socket Bonus:\s*\+(\d+)\s+(.+)$", lt)
            if sbm:
                sv, sl = int(sbm.group(1)), sbm.group(2).strip().lower()
                for kw, pns in [
                    ("strength", ["StatStrength"]), ("agility", ["StatAgility"]), ("stamina", ["StatStamina"]),
                    ("intellect", ["StatIntellect"]), ("spirit", ["StatSpirit"]), ("spell power", ["StatSpellPower"]),
                    ("attack power", ["StatAttackPower", "StatRangedAttackPower"]),
                    ("hit", ["StatMeleeHit", "StatSpellHit"]), ("crit", ["StatMeleeCrit", "StatSpellCrit"]),
                    ("haste", ["StatMeleeHaste", "StatSpellHaste"]), ("armor penetration", ["StatArmorPenetration"]),
                    ("expertise", ["StatExpertise"]), ("defense", ["StatDefense"]), ("dodge", ["StatDodge"]),
                    ("parry", ["StatParry"]), ("mana per 5", ["StatMP5"]),
                ]:
                    if kw in sl:
                        for pn in pns: put_stat(sb_map, pn, sv)

    icon_name = entry.get("icon", "").split("\\")[-1].lower() or None
    register_item(base_it, cid, base_it["name"], cilvl, cqual, s_map, icon=icon_name, min_dmg=min_dmg, max_dmg=max_dmg, speed=speed, sockets=sockets or None, socket_bonus=sb_map or None, tip_lines=clean_lines or None)

if "Betrayer of Humanity" in base_by_name:
    register_item(base_by_name["Betrayer of Humanity"], 230031, "Armata Strigoi", 232, 5, build_stats(str_v=131, sta=139, crit=81, arp=64), icon="inv_axe_2h_artifactmaw_d_05", min_dmg=673, max_dmg=1008, speed=3.6, sockets=[red_sock, yellow_sock], socket_bonus=build_stats(str_v=6), proc_text="Chance on hit: A forgotten soul is bound to your will. When 4 Forgotten Souls are accumulated, they will release, triggering an instant weapon attack.")
if "Envoy of Mortality" in base_by_name:
    register_item(base_by_name["Envoy of Mortality"], 250005, "Stormcoil", 232, 5, build_stats(agi=38, sta=38, ap=50, crit=26, haste=23), icon="inv_firearm_2h_artifactlegion_d_01", min_dmg=449, max_dmg=637, speed=2.9, sockets=[])
if "Val'anyr, Hammer of Ancient Kings" in base_by_name:
    register_item(base_by_name["Val'anyr, Hammer of Ancient Kings"], 46017, "Val'anyr, Hammer of Ancient Kings", 245, 5, build_stats(sta=55, intel=57, sp=621, crit=50, haste=49), min_dmg=97, max_dmg=310, speed=1.8, sockets=[], proc_text="Your healing spells have a chance to cause Blessing of Ancient Kings for 15 sec allowing your heals to shield the target absorbing damage equal to 15% of the amount healed.")
    register_item(base_by_name["Val'anyr, Hammer of Ancient Kings"], 231004, "Doomhammer", 245, 5, build_stats(sta=58, intel=58, haste=58, crit=39, sp=621), icon="inv_mace_1h_doomhammer", min_dmg=357, max_dmg=666, speed=2.6, sockets=[yellow_sock], socket_bonus=build_stats(crit=4), proc_text="Gives your Flame Shock periodic damage tick a 20% chance to reset the cooldown of your Lava Burst spell and making it an instant cast.")
if "Journey's End" in base_by_name:
    register_item(base_by_name["Journey's End"], 228858, "Embersoul, Scythe of the Cat God", 245, 5, build_stats(agi=130, sta=142, ap=177, crit=98, arp=92), icon="inv_staff_2h_artifactelune_d_04", min_dmg=761, max_dmg=1080, speed=3.6, sockets=[red_sock], socket_bonus=build_stats(agi=8), proc_text="Your finishing moves restore 4 energy per combo point spent.")

custom_ids = {ci["id"] for ci in custom_items}
db["items"] = [it for it in db["items"] if it.get("id") not in custom_ids] + custom_items

if has_scaling:
    id_map = {it["id"]: it for it in db["items"]}
    for variants in upgrade_groups.values():
        s_opts = {str(i): {"id": v["id"], "ilvl": v["ilvl"]} for i, v in enumerate(sorted(variants, key=lambda x: (x["ilvl"], x["quality"])))}
        for v in variants:
            if v["id"] in id_map: id_map[v["id"]]["scalingOptions"] = s_opts

json.dump(db, open(db_path, "w", encoding="utf-8"))
json.dump(custom_tooltips, open("/tmp/fm_custom_tips.json", "w", encoding="utf-8"))
json.dump(upgrade_groups, open("/tmp/fm_upgrade_groups.json", "w", encoding="utf-8"))

mod_path = get_mod_path()
if os.path.isdir("sim/core/items") and go_init_lines:
    open("sim/core/items/zz_frostmourne_items.go", "w", encoding="utf-8").write(f'package items\n\nimport (\n\t"{mod_path}/sim/core/proto"\n\t"{mod_path}/sim/core/stats"\n)\n\nfunc init() {{\n' + "\n".join(go_init_lines) + "\n}\n")

def extract_call_block(go_txt, match_start, open_paren_idx):
    depth = 1
    i = open_paren_idx + 1
    in_str = None
    while i < len(go_txt) and depth > 0:
        ch = go_txt[i]
        if in_str:
            if ch == "\\" and in_str != "`":
                i += 2
                continue
            if ch == in_str:
                in_str = None
        else:
            if ch in ('"', "'", "`"):
                in_str = ch
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
        i += 1
    return go_txt[match_start:i] if depth == 0 else None

def find_init_span(go_txt):
    m_init = re.search(r"\bfunc\s+init\s*\(\s*\)\s*\{", go_txt)
    if not m_init:
        return None
    i = m_init.end()
    brace_depth = 1
    in_str = None
    while i < len(go_txt) and brace_depth > 0:
        ch = go_txt[i]
        if in_str:
            if ch == "\\" and in_str != "`":
                i += 2
                continue
            if ch == in_str:
                in_str = None
        else:
            if ch in ('"', "'", "`"):
                in_str = ch
            elif ch == "{":
                brace_depth += 1
            elif ch == "}":
                brace_depth -= 1
                if brace_depth == 0:
                    return (m_init.end(), i)
        i += 1
    return None

def find_item_effect_block_in_span(go_txt, span, target_id):
    id_pat = re.compile(r"(?<![A-Za-z0-9_])" + str(target_id) + r"(?![A-Za-z0-9_])")
    i, end_i = span
    brace_depth = 1
    in_str = None
    while i < end_i and brace_depth > 0:
        ch = go_txt[i]
        if in_str:
            if ch == "\\" and in_str != "`":
                i += 2
                continue
            if ch == in_str:
                in_str = None
        else:
            if ch in ('"', "'", "`"):
                in_str = ch
            elif ch == "{":
                brace_depth += 1
            elif ch == "}":
                brace_depth -= 1
            elif brace_depth == 1 and (ch.isalpha() or ch == "_"):
                m_call = re.match(r"([A-Za-z0-9_.]+)\s*\(", go_txt[i:end_i])
                if m_call:
                    open_p = i + m_call.end() - 1
                    blk = extract_call_block(go_txt, i, open_p)
                    if blk:
                        if id_pat.search(blk):
                            return blk
                        i += len(blk)
                        continue
        i += 1
    return None

def parse_proc_numbers(proc_lines):
    nums = []
    for pl in proc_lines:
        cleaned = re.sub(r"\b(?:for|every|within)\s+\d+(?:\.\d+)?\s*sec(?:onds?)?\b", "", pl, flags=re.I)
        cleaned = re.sub(r"\bup to\s+\d+\s*times?\b", "", cleaned, flags=re.I)
        for m in re.finditer(
            r"(?:by|for|grant|gain|deal|dealing|absorbing|restores|spell power by|attack power by|rating by)\s+(?:up to\s+)?(\d+(?:\.\d+)?)(?:\s+to\s+(\d+(?:\.\d+)?))?",
            cleaned,
            re.I,
        ):
            v1 = int(float(m.group(1)))
            if v1 >= 5:
                nums.append(v1)
            if m.group(2):
                v2 = int(float(m.group(2)))
                if v2 >= 5:
                    nums.append(v2)
    return nums

total_cloned = 0
seen_effect_ids = set()
if os.path.isdir("sim/common/wotlk") and proc_overrides:
    wotlk_files = []
    for fn in sorted(os.listdir("sim/common/wotlk")):
        if fn.endswith(".go") and not fn.startswith("zz_frostmourne"):
            fp = os.path.join("sim/common/wotlk", fn)
            raw_txt = open(fp, encoding="utf-8", errors="ignore").read()
            raw_txt = re.sub(r"\n?\t// FM_CLONED_START.*?// FM_CLONED_END\n?", "", raw_txt, flags=re.S)
            wotlk_files.append((fp, raw_txt))

    all_wotlk_combined = "\n".join(txt for _, txt in wotlk_files)

    for fp, go_txt in wotlk_files:
        span = find_init_span(go_txt)
        if not span:
            continue
        file_cloned_blocks = []

        for new_id, info in sorted(proc_overrides.items()):
            base_id = info["base_id"]
            if new_id == base_id or new_id in {230031, 231004, 131004, 228858, 46017} or new_id in seen_effect_ids:
                continue
            if re.search(r"(?<![A-Za-z0-9_])" + str(new_id) + r"(?![A-Za-z0-9_])", all_wotlk_combined):
                continue
            blk = find_item_effect_block_in_span(go_txt, span, base_id)
            if not blk:
                continue

            dump_nums = parse_proc_numbers(info["proc_lines"])
            blk_no_dur = re.sub(
                r"time\.(?:Second|Millisecond)\s*\*\s*\d+|\b(?:MaxStacks|PPM|ProcChance|AuraID|SpellID|ItemID)\s*:\s*\d+",
                "",
                blk,
            )
            go_nums = [
                int(x)
                for x in re.findall(r"(?<![A-Za-z0-9_])(\d{1,4})(?![A-Za-z0-9_])", blk_no_dur)
                if int(x) != base_id and 5 <= int(x) <= 2500
            ]

            patched_blk = re.sub(
                r"(?<![A-Za-z0-9_])" + str(base_id) + r"(?![A-Za-z0-9_])",
                str(new_id),
                blk,
                count=1,
            )
            patched_blk = re.sub(
                r'("[^"\\]{2,}")',
                lambda m: f'{m.group(1)[:-1]} ({new_id})"',
                patched_blk,
                count=1,
            )
            patched_blk = re.sub(
                r'(ActionID\s*:\s*core\.ActionID\s*\{\s*ItemID\s*:\s*)' + str(base_id) + r'\b',
                f'ActionID: core.ActionID{{ItemID: {new_id}',
                patched_blk,
            )
            for g_val, d_val in zip(go_nums, dump_nums):
                if g_val != d_val and abs(d_val - g_val) <= max(15, int(g_val * 0.60)):
                    patched_blk = re.sub(
                        r"(?<![A-Za-z0-9_])" + str(g_val) + r"(?![A-Za-z0-9_])",
                        str(d_val),
                        patched_blk,
                    )
            seen_effect_ids.add(new_id)
            file_cloned_blocks.append(patched_blk)

        if file_cloned_blocks:
            total_cloned += len(file_cloned_blocks)
            inject_str = (
                "\n\t// FM_CLONED_START\n\t"
                + "\n\n\t".join(file_cloned_blocks)
                + "\n\t// FM_CLONED_END\n"
            )
            updated_go = go_txt[:span[1]] + inject_str + go_txt[span[1]:]
            open(fp, "w", encoding="utf-8").write(updated_go)
            print(f"[fm_data] Injected {len(file_cloned_blocks)} scaled proc effects into {fp}")

if os.path.isdir("sim/common/wotlk"):
    proc_go = f'''package wotlk

import (
\t"time"

\t"{mod_path}/sim/core"
)

func init() {{
\tcore.NewItemEffect(230031, func(agent core.Agent) {{
\t\tcharacter := agent.GetCharacter()
\t\tprocSpell := character.RegisterSpell(core.SpellConfig{{
\t\t\tActionID:    core.ActionID{{ItemID: 230031}},
\t\t\tSpellSchool: core.SpellSchoolPhysical,
\t\t\tProcMask:    core.ProcMaskMeleeMHSpecial,
\t\t\tFlags:       core.SpellFlagMeleeMetrics | core.SpellFlagIncludeTargetBonusDamage | core.SpellFlagNoOnCastComplete,
\t\t\tDamageMultiplier: 1,
\t\t\tCritMultiplier:   character.DefaultMeleeCritMultiplier(),
\t\t\tThreatMultiplier: 1,
\t\t\tApplyEffects: func(sim *core.Simulation, target *core.Unit, spell *core.Spell) {{
\t\t\t\tbaseDamage := character.MHWeaponDamage(sim, spell.MeleeAttackPower()) + spell.BonusWeaponDamage()
\t\t\t\tspell.CalcAndDealDamage(sim, target, baseDamage, spell.OutcomeMeleeWeaponSpecialHitAndCrit)
\t\t\t}},
\t\t}})
\t\tsoulAura := character.RegisterAura(core.Aura{{
\t\t\tLabel:     "Forgotten Soul",
\t\t\tActionID:  core.ActionID{{SpellID: 230032}},
\t\t\tDuration:  time.Second * 30,
\t\t\tMaxStacks: 4,
\t\t}})
\t\tcharacter.RegisterAura(core.Aura{{
\t\t\tLabel:    "Armata Strigoi Trigger",
\t\t\tDuration: core.NeverExpires,
\t\t\tOnReset: func(aura *core.Aura, sim *core.Simulation) {{ aura.Activate(sim) }},
\t\t\tOnSpellHitDealt: func(aura *core.Aura, sim *core.Simulation, spell *core.Spell, result *core.SpellResult) {{
\t\t\t\tif !result.Landed() || !spell.ProcMask.Matches(core.ProcMaskMelee) || spell.ActionID.ItemID == 230031 {{ return }}
\t\t\t\tif sim.RandomFloat("Armata Strigoi") < 0.10 {{
\t\t\t\t\tsoulAura.Activate(sim)
\t\t\t\t\tsoulAura.AddStack(sim)
\t\t\t\t\tif soulAura.GetStacks() >= 4 {{
\t\t\t\t\t\tsoulAura.Deactivate(sim)
\t\t\t\t\t\tprocSpell.Cast(sim, result.Target)
\t\t\t\t\t}}
\t\t\t\t}}
\t\t\t}},
\t\t}})
\t}})

\tfor _, dhID := range []int32{{131004, 231004}} {{
\t\titemID := dhID
\t\tcore.NewItemEffect(itemID, func(agent core.Agent) {{
\t\t\tcharacter := agent.GetCharacter()
\t\t\tinstantLvB := character.RegisterAura(core.Aura{{
\t\t\t\tLabel:    "Doomhammer Instant Lava Burst",
\t\t\t\tActionID: core.ActionID{{ItemID: itemID}},
\t\t\t\tDuration: time.Second * 15,
\t\t\t\tOnGain: func(aura *core.Aura, sim *core.Simulation) {{
\t\t\t\t\tfor _, sp := range character.Spellbook {{
\t\t\t\t\t\tif sp.ActionID.SpellID == 60043 || sp.ActionID.SpellID == 51505 {{ sp.CastTimeMultiplier -= 1 }}
\t\t\t\t\t}}
\t\t\t\t}},
\t\t\t\tOnExpire: func(aura *core.Aura, sim *core.Simulation) {{
\t\t\t\t\tfor _, sp := range character.Spellbook {{
\t\t\t\t\t\tif sp.ActionID.SpellID == 60043 || sp.ActionID.SpellID == 51505 {{ sp.CastTimeMultiplier += 1 }}
\t\t\t\t\t}}
\t\t\t\t}},
\t\t\t\tOnCastComplete: func(aura *core.Aura, sim *core.Simulation, spell *core.Spell) {{
\t\t\t\t\tif spell.ActionID.SpellID == 60043 || spell.ActionID.SpellID == 51505 {{ aura.Deactivate(sim) }}
\t\t\t\t}},
\t\t\t}})
\t\t\tcharacter.RegisterAura(core.Aura{{
\t\t\t\tLabel:    "Doomhammer Trigger",
\t\t\t\tDuration: core.NeverExpires,
\t\t\t\tOnReset: func(aura *core.Aura, sim *core.Simulation) {{ aura.Activate(sim) }},
\t\t\t\tOnPeriodicDamageDealt: func(aura *core.Aura, sim *core.Simulation, spell *core.Spell, result *core.SpellResult) {{
\t\t\t\t\tif spell.ActionID.SpellID == 49233 || spell.ActionID.SpellID == 49232 {{
\t\t\t\t\t\tif sim.RandomFloat("Doomhammer Lava Surge") < 0.20 {{
\t\t\t\t\t\t\tfor _, sp := range character.Spellbook {{
\t\t\t\t\t\t\t\tif (sp.ActionID.SpellID == 60043 || sp.ActionID.SpellID == 51505) && sp.CD.Timer != nil {{ sp.CD.Reset() }}
\t\t\t\t\t\t\t}}
\t\t\t\t\t\t\tinstantLvB.Activate(sim)
\t\t\t\t\t\t}}
\t\t\t\t\t}}
\t\t\t\t}},
\t\t\t}})
\t\t}})
\t}}

\tcore.NewItemEffect(228858, func(agent core.Agent) {{
\t\tcharacter := agent.GetCharacter()
\t\tif !character.HasEnergyBar() {{ return }}
\t\tenergyMetrics := character.NewEnergyMetrics(core.ActionID{{ItemID: 228858}})
\t\tlastCP := int32(0)
\t\tcharacter.RegisterAura(core.Aura{{
\t\t\tLabel:    "Embersoul Trigger",
\t\t\tDuration: core.NeverExpires,
\t\t\tOnReset: func(aura *core.Aura, sim *core.Simulation) {{ aura.Activate(sim) }},
\t\t\tOnCastComplete: func(aura *core.Aura, sim *core.Simulation, spell *core.Spell) {{
\t\t\t\tswitch spell.ActionID.SpellID {{
\t\t\t\tcase 49800, 48577, 52610, 49802:
\t\t\t\t\tif lastCP > 0 {{
\t\t\t\t\t\tcharacter.AddEnergy(sim, float64(lastCP)*4.0, energyMetrics)
\t\t\t\t\t\tlastCP = 0
\t\t\t\t\t}}
\t\t\t\t}}
\t\t\t}},
\t\t}})
\t\tfor _, sp := range character.Spellbook {{
\t\t\tswitch sp.ActionID.SpellID {{
\t\t\tcase 49800, 48577, 52610, 49802:
\t\t\t\torigExtra := sp.ExtraCastCondition
\t\t\t\tsp.ExtraCastCondition = func(sim *core.Simulation, target *core.Unit) bool {{
\t\t\t\t\tif origExtra != nil && !origExtra(sim, target) {{ return false }}
\t\t\t\t\tlastCP = character.ComboPoints()
\t\t\t\t\treturn true
\t\t\t\t}}
\t\t\t}}
\t\t}}
\t}})
}}
'''
    open("sim/common/wotlk/zz_frostmourne_effects.go", "w", encoding="utf-8").write(proc_go)
    if total_cloned:
        print(f"[fm_data] Total cloned/scaled Frostmourne item proc effects across wotlk files: {total_cloned}")
