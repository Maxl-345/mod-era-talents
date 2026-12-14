#!/usr/bin/env python3
"""
Anade a mod-era-talents las VARIANTES PvP de las builds de bots de era.

Una variante PvP es una build autorada igual que las de kAuthoredOrders, con specTab = 10 + pestana
(10, 11, 12; 13 = druida gato). El nucleo del modulo no cambia de comportamiento: solo las usa quien
llame a EraTalentBots_FactoryReconcile(bot, 10 + pestana) (el parche de mod-playerbots, opcion
Playerbots.PvpSpecSwitchEraTalents). Si no hay build PvP para esa clase/pestana, la llamada devuelve
false sin tocar al bot.

Que hace este script (todo o nada, con copia .pvpbak de cada archivo):
  1. Crea tools/pvp_builds.py con las variantes PvP (si ya existe, solo le ANADE las que falten).
  2. Parchea tools/gen_bot_builds.py: carga pvp_builds.py y acepta specTab >= 10.
  3. Parchea src/EraTalentBots.cpp: guarda en FactoryReconcile y pestana principal = specTab % 10.
  4. Ejecuta el generador sobre una COPIA temporal, comprueba que reproduce tu tabla kAuthoredOrders
     actual (nada de lo existente cambia) y la sustituye por la tabla con las variantes PvP.

Uso:
    python3 apply_pvp_era_talents_patch.py --root /mnt/d/WOW/Github/azerothcore-wotlk/modules/mod-era-talents
    ... --dry-run   # prueba completa sin escribir
    ... --restore   # deshace con las copias .pvpbak
Requiere python3-yaml (el generador lo usa).
"""

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MARK = "pvp-era-builds"
BAK = ".pvpbak"
TABLE_MARK = "----- C++ table -----"


class PatchError(Exception):
    pass


PVP_HEADER = '''"""Variantes PvP de las builds de bots de era (las usa tools/gen_bot_builds.py).

Clave: (eraName, CLASE, specTab) con specTab = 10 + pestana de la build PvE (10, 11, 12; 13 = druida gato).
Valor: ids de nodo; CADA nodo se sube al MAXIMO rango, en orden (igual que kAuthoredOrders).

Reglas (las valida gen_bot_builds.py y aborta si no se cumplen):
  * Cada nodo debe poder aprenderse en ese punto (puntos en su pestana >= prereqPoints, prerrequisito al maximo).
  * Debe cubrir el presupuesto de la era: 51 puntos Vanilla, 61 TBC.
  * La pestana principal (specTab % 10 + 1) debe ser la que mas puntos tiene: la IA lee asi la spec.
Recomendado: que la suma de rangos sea EXACTAMENTE el presupuesto (61 en TBC), para que lo que se gasta
coincida con lo validado. Como cada nodo va a rango maximo, hay que combinar nodos completos.
Si una clase/pestana no tiene variante PvP aqui, los bots de esa pestana solo cambian el equipo.
Puedes editar cualquier entrada: este script solo anade las que falten y no toca las existentes.

PROPUESTA INICIAL para revisar: son legales segun las reglas del generador, no estan optimizadas.
"""

PVP_BUILDS = {
'''

# (clase, specTab, descripcion, ids de nodo en orden de aprendizaje, nombres de los nodos)
DEFAULT_BUILDS = [
    ("WARRIOR", 10, "TBC Guerrero, Arms PvP (pestana 0 -> specTab 10): 41 Arms / 20 Fury",
     [20301, 20302, 20303, 20304, 20306, 20307, 20308, 20309, 20310, 20312, 20316, 20315, 20319, 20321, 20322, 20324, 20326, 20329, 20323, 20332],
     ["Deflection", "Improved Rend", "Improved Charge", "Iron Will", "Improved Overpower", "Anger Management", "Deep Wounds", "Two-Handed Weapon Specialization", "Impale", "Death Wish", "Improved Hamstring", "Improved Intercept", "Mortal Strike", "Improved Mortal Strike", "Endless Rage", "Cruelty", "Unbridled Wrath", "Blood Craze", "Booming Voice", "Improved Execute"]),
    ("WARRIOR", 11, "TBC Guerrero, Fury PvP (pestana 1 -> specTab 11): 36 Fury / 25 Arms",
     [20324, 20326, 20329, 20328, 20330, 20331, 20333, 20335, 20338, 20340, 20301, 20302, 20303, 20304, 20307, 20308, 20309, 20312],
     ["Cruelty", "Unbridled Wrath", "Blood Craze", "Piercing Howl", "Commanding Presence", "Dual Wield Specialization", "Enrage", "Sweeping Strikes", "Flurry", "Bloodthirst", "Deflection", "Improved Rend", "Improved Charge", "Iron Will", "Anger Management", "Deep Wounds", "Two-Handed Weapon Specialization", "Death Wish"]),
    ("PALADIN", 10, "TBC Paladin, Holy PvP (pestana 0 -> specTab 10): 41 Holy / 20 Protection",
     [20001, 20002, 20004, 20005, 20007, 20008, 20010, 20011, 20012, 20014, 20015, 20016, 20017, 20019, 20020, 20022, 20023, 20024, 20030, 20029],
     ["Divine Intellect", "Spiritual Focus", "Healing Light", "Aura Mastery", "Unyielding Faith", "Illumination", "Pure of Heart", "Divine Favor", "Sanctified Light", "Holy Power", "Light's Grace", "Holy Shock", "Blessed Life", "Divine Illumination", "Improved Devotion Aura", "Precision", "Guardian's Favor", "Toughness", "Improved Hammer of Justice", "Stoicism"]),
    ("PALADIN", 12, "TBC Paladin, Retribution PvP (pestana 2 -> specTab 12): 41 Retribution / 20 Holy",
     [20043, 20044, 20046, 20047, 20048, 20049, 20050, 20051, 20053, 20052, 20054, 20057, 20060, 20063, 20000, 20001, 20002, 20007, 20006, 20005],
     ["Benediction", "Improved Judgement", "Deflection", "Vindication", "Conviction", "Seal of Command", "Pursuit of Justice", "Eye for an Eye", "Crusade", "Improved Retribution Aura", "Two-Handed Weapon Specialization", "Vengeance", "Repentance", "Crusader Strike", "Divine Strength", "Divine Intellect", "Spiritual Focus", "Unyielding Faith", "Improved Lay on Hands", "Aura Mastery"]),
    ("DRUID", 10, "TBC Druida, Balance PvP (pestana 0 -> specTab 10): 41 Balance / 20 Restoration",
     [20100, 20101, 20102, 20104, 20105, 20107, 20108, 20109, 20110, 20111, 20112, 20114, 20117, 20119, 20120, 20143, 20145, 20146, 20147, 20149, 20151],
     ["Starlight Wrath", "Nature's Grasp", "Improved Nature's Grasp", "Focused Starlight", "Improved Moonfire", "Insect Swarm", "Nature's Reach", "Vengeance", "Celestial Focus", "Lunar Guidance", "Nature's Grace", "Moonfury", "Moonkin Form", "Wrath of Cenarius", "Force of Nature", "Furor", "Nature's Focus", "Natural Shapeshifter", "Intensity", "Omen of Clarity", "Improved Rejuvenation"]),
    ("DRUID", 11, "TBC Druida, Feral Combat PvP (pestana 1 -> specTab 11): 41 Feral Combat / 20 Restoration",
     [20121, 20123, 20124, 20126, 20127, 20128, 20129, 20130, 20131, 20132, 20133, 20135, 20136, 20138, 20140, 20141, 20143, 20144, 20146, 20147, 20149, 20151],
     ["Ferocity", "Feral Instinct", "Brutal Impact", "Feral Swiftness", "Feral Charge", "Sharpened Claws", "Shredding Attacks", "Predatory Strikes", "Primal Fury", "Savage Fury", "Faerie Fire (Feral)", "Heart of the Wild", "Survival of the Fittest", "Leader of the Pack", "Predatory Instincts", "Mangle", "Furor", "Naturalist", "Natural Shapeshifter", "Intensity", "Omen of Clarity", "Improved Rejuvenation"]),
    ("DRUID", 12, "TBC Druida, Restoration PvP (pestana 2 -> specTab 12): 41 Restoration / 20 Balance",
     [20143, 20145, 20146, 20147, 20149, 20151, 20152, 20153, 20156, 20157, 20158, 20160, 20161, 20100, 20101, 20102, 20103, 20104, 20106, 20108],
     ["Furor", "Nature's Focus", "Natural Shapeshifter", "Intensity", "Omen of Clarity", "Improved Rejuvenation", "Nature's Swiftness", "Gift of Nature", "Improved Regrowth", "Living Spirit", "Swiftmend", "Empowered Rejuvenation", "Tree of Life", "Starlight Wrath", "Nature's Grasp", "Improved Nature's Grasp", "Control of Nature", "Focused Starlight", "Brambles", "Nature's Reach"]),
    ("HUNTER", 10, "TBC Cazador, Beast Mastery PvP (pestana 0 -> specTab 10): 41 Beast Mastery / 20 Survival",
     [20601, 20602, 20604, 20606, 20607, 20608, 20610, 20612, 20613, 20615, 20616, 20617, 20619, 20620, 20642, 20643, 20644, 20645, 20647, 20648, 20650, 20652],
     ["Endurance Training", "Focused Fire", "Thick Hide", "Pathfinding", "Bestial Swiftness", "Unleashed Fury", "Ferocity", "Intimidation", "Bestial Discipline", "Frenzy", "Ferocious Inspiration", "Bestial Wrath", "Serpent's Swiftness", "The Beast Within", "Humanoid Slaying", "Hawk Eye", "Savage Strikes", "Entrapment", "Improved Wing Clip", "Clever Traps", "Deterrence", "Surefooted"]),
    ("HUNTER", 11, "TBC Cazador, Marksmanship PvP (pestana 1 -> specTab 11): 41 Marksmanship / 20 Survival",
     [20621, 20622, 20624, 20627, 20629, 20630, 20632, 20634, 20635, 20637, 20639, 20640, 20642, 20643, 20644, 20645, 20647, 20648, 20650, 20652],
     ["Improved Concussive Shot", "Lethal Shots", "Efficiency", "Aimed Shot", "Improved Stings", "Mortal Shots", "Scatter Shot", "Combat Experience", "Ranged Weapon Specialization", "Trueshot Aura", "Master Marksman", "Silencing Shot", "Humanoid Slaying", "Hawk Eye", "Savage Strikes", "Entrapment", "Improved Wing Clip", "Clever Traps", "Deterrence", "Surefooted"]),
    ("HUNTER", 12, "TBC Cazador, Survival PvP (pestana 2 -> specTab 12): 41 Survival / 20 Marksmanship",
     [20643, 20644, 20645, 20647, 20648, 20649, 20650, 20652, 20655, 20656, 20658, 20660, 20661, 20662, 20663, 20621, 20622, 20624, 20625, 20627, 20628],
     ["Hawk Eye", "Savage Strikes", "Entrapment", "Improved Wing Clip", "Clever Traps", "Survivalist", "Deterrence", "Surefooted", "Killer Instinct", "Counterattack", "Lightning Reflexes", "Wyvern Sting", "Expose Weakness", "Master Tactician", "Readiness", "Improved Concussive Shot", "Lethal Shots", "Efficiency", "Go for the Throat", "Aimed Shot", "Rapid Killing"]),
    ("MAGE", 10, "TBC Mago, Arcane PvP (pestana 0 -> specTab 10): 41 Arcane / 20 Frost",
     [20800, 20801, 20805, 20806, 20807, 20809, 20810, 20812, 20813, 20814, 20816, 20819, 20820, 20821, 20822, 20845, 20847, 20848, 20849, 20851, 20852, 20853],
     ["Arcane Subtlety", "Arcane Focus", "Arcane Concentration", "Magic Attunement", "Arcane Impact", "Improved Mana Shield", "Improved Counterspell", "Improved Blink", "Presence of Mind", "Arcane Mind", "Arcane Instability", "Arcane Power", "Spell Power", "Mind Mastery", "Slow", "Frost Warding", "Elemental Precision", "Ice Shards", "Frostbite", "Permafrost", "Piercing Ice", "Icy Veins"]),
    ("MAGE", 11, "TBC Mago, Fire PvP (pestana 1 -> specTab 11): 41 Fire / 20 Arcane",
     [20823, 20824, 20825, 20830, 20832, 20834, 20836, 20837, 20839, 20840, 20841, 20843, 20844, 20801, 20804, 20805, 20807, 20810],
     ["Improved Fireball", "Impact", "Ignite", "Pyroblast", "Improved Scorch", "Master of Elements", "Critical Mass", "Blast Wave", "Fire Power", "Pyromaniac", "Combustion", "Empowered Fireball", "Dragon's Breath", "Arcane Focus", "Magic Absorption", "Arcane Concentration", "Arcane Impact", "Improved Counterspell"]),
    ("MAGE", 12, "TBC Mago, Frost PvP (pestana 2 -> specTab 12): 41 Frost / 20 Arcane",
     [20846, 20847, 20848, 20849, 20850, 20851, 20852, 20853, 20856, 20857, 20859, 20863, 20865, 20866, 20801, 20804, 20805, 20807, 20810],
     ["Improved Frostbolt", "Elemental Precision", "Ice Shards", "Frostbite", "Improved Frost Nova", "Permafrost", "Piercing Ice", "Icy Veins", "Frost Channeling", "Shatter", "Cold Snap", "Ice Barrier", "Empowered Frostbolt", "Summon Water Elemental", "Arcane Focus", "Magic Absorption", "Arcane Concentration", "Arcane Impact", "Improved Counterspell"]),
    ("PRIEST", 10, "TBC Sacerdote, Discipline PvP (pestana 0 -> specTab 10): 41 Discipline / 20 Holy",
     [20500, 20503, 20504, 20505, 20507, 20508, 20510, 20512, 20513, 20514, 20516, 20518, 20520, 20521, 20522, 20523, 20524, 20525, 20526],
     ["Unbreakable Will", "Improved Power Word: Fortitude", "Improved Power Word: Shield", "Martyrdom", "Inner Focus", "Meditation", "Mental Agility", "Mental Strength", "Divine Spirit", "Improved Divine Spirit", "Force of Will", "Power Infusion", "Enlightenment", "Pain Suppression", "Healing Focus", "Improved Renew", "Holy Specialization", "Spell Warding", "Divine Fury"]),
    ("PRIEST", 11, "TBC Sacerdote, Holy PvP (pestana 1 -> specTab 11): 41 Holy / 20 Discipline",
     [20522, 20523, 20524, 20526, 20529, 20531, 20533, 20535, 20536, 20537, 20541, 20542, 20500, 20504, 20505, 20506, 20507, 20508, 20509],
     ["Healing Focus", "Improved Renew", "Holy Specialization", "Divine Fury", "Inspiration", "Improved Healing", "Healing Prayers", "Spiritual Guidance", "Surge of Light", "Spiritual Healing", "Empowered Healing", "Circle of Healing", "Unbreakable Will", "Improved Power Word: Shield", "Martyrdom", "Absolution", "Inner Focus", "Meditation", "Improved Inner Fire"]),
    ("PRIEST", 12, "TBC Sacerdote, Shadow PvP (pestana 2 -> specTab 12): 41 Shadow / 20 Discipline",
     [20543, 20545, 20546, 20547, 20548, 20550, 20551, 20552, 20553, 20554, 20555, 20556, 20557, 20560, 20561, 20563, 20500, 20504, 20505, 20506, 20507, 20508, 20509],
     ["Spirit Tap", "Shadow Affinity", "Improved Shadow Word: Pain", "Shadow Focus", "Improved Psychic Scream", "Mind Flay", "Improved Fade", "Shadow Reach", "Shadow Weaving", "Silence", "Vampiric Embrace", "Improved Vampiric Embrace", "Focused Mind", "Shadowform", "Shadow Power", "Vampiric Touch", "Unbreakable Will", "Improved Power Word: Shield", "Martyrdom", "Absolution", "Inner Focus", "Meditation", "Improved Inner Fire"]),
    ("ROGUE", 10, "TBC Picaro, Assassination PvP (pestana 0 -> specTab 10): 41 Assassination / 20 Subtlety",
     [20401, 20402, 20403, 20404, 20406, 20408, 20409, 20411, 20412, 20413, 20415, 20417, 20419, 20420, 20445, 20448, 20449, 20450, 20452, 20454],
     ["Remorseless Attacks", "Malice", "Ruthlessness", "Murder", "Relentless Strikes", "Lethality", "Vile Poisons", "Fleet Footed", "Cold Blood", "Improved Kidney Shot", "Seal Fate", "Vigor", "Find Weakness", "Mutilate", "Master of Deception", "Dirty Tricks", "Camouflage", "Initiative", "Improved Ambush", "Elusiveness"]),
    ("ROGUE", 11, "TBC Picaro, Combat PvP (pestana 1 -> specTab 11): 41 Combat / 20 Subtlety",
     [20422, 20423, 20426, 20427, 20429, 20432, 20433, 20434, 20438, 20439, 20441, 20442, 20443, 20444, 20445, 20446, 20448, 20449, 20450],
     ["Improved Sinister Strike", "Lightning Reflexes", "Precision", "Endurance", "Improved Sprint", "Dual Wield Specialization", "Mace Specialization", "Blade Flurry", "Weapon Expertise", "Aggression", "Adrenaline Rush", "Nerves of Steel", "Combat Potency", "Surprise Attacks", "Master of Deception", "Opportunity", "Dirty Tricks", "Camouflage", "Initiative"]),
    ("ROGUE", 12, "TBC Picaro, Subtlety PvP (pestana 2 -> specTab 12): 41 Subtlety / 20 Combat",
     [20445, 20446, 20450, 20451, 20452, 20454, 20455, 20457, 20458, 20459, 20460, 20461, 20463, 20465, 20466, 20422, 20423, 20424, 20425, 20426],
     ["Master of Deception", "Opportunity", "Initiative", "Ghostly Strike", "Improved Ambush", "Elusiveness", "Serrated Blades", "Preparation", "Dirty Deeds", "Hemorrhage", "Master of Subtlety", "Deadliness", "Premeditation", "Sinister Calling", "Shadowstep", "Improved Sinister Strike", "Lightning Reflexes", "Improved Slice and Dice", "Deflection", "Precision"]),
    ("SHAMAN", 10, "TBC Chaman, Elemental PvP (pestana 0 -> specTab 10): 41 Elemental / 20 Restoration",
     [20200, 20201, 20202, 20205, 20206, 20207, 20211, 20212, 20214, 20215, 20216, 20218, 20219, 20242, 20244, 20245, 20246, 20248, 20249],
     ["Convection", "Concussion", "Earth's Grasp", "Elemental Focus", "Reverberation", "Call of Thunder", "Storm Reach", "Elemental Fury", "Elemental Precision", "Lightning Mastery", "Elemental Mastery", "Lightning Overload", "Totem of Wrath", "Tidal Focus", "Ancestral Healing", "Totemic Focus", "Nature's Guidance", "Totemic Mastery", "Healing Grace"]),
    ("SHAMAN", 11, "TBC Chaman, Enhancement PvP (pestana 1 -> specTab 11): 41 Enhancement / 20 Restoration",
     [20220, 20223, 20224, 20225, 20227, 20229, 20232, 20233, 20235, 20237, 20236, 20238, 20239, 20240, 20242, 20244, 20245, 20246, 20248, 20249],
     ["Ancestral Knowledge", "Thundering Strikes", "Improved Ghost Wolf", "Improved Lightning Shield", "Shamanistic Focus", "Flurry", "Spirit Weapons", "Elemental Weapons", "Weapon Mastery", "Dual Wield", "Dual Wield Specialization", "Stormstrike", "Unleashed Rage", "Shamanistic Rage", "Tidal Focus", "Ancestral Healing", "Totemic Focus", "Nature's Guidance", "Totemic Mastery", "Healing Grace"]),
    ("SHAMAN", 12, "TBC Chaman, Restoration PvP (pestana 2 -> specTab 12): 41 Restoration / 20 Elemental",
     [20241, 20242, 20243, 20247, 20248, 20250, 20251, 20253, 20255, 20256, 20258, 20259, 20260, 20200, 20201, 20203, 20204, 20205, 20209],
     ["Improved Healing Wave", "Tidal Focus", "Improved Reincarnation", "Healing Focus", "Totemic Mastery", "Restorative Totems", "Tidal Mastery", "Nature's Swiftness", "Purification", "Mana Tide Totem", "Nature's Blessing", "Improved Chain Heal", "Earth Shield", "Convection", "Concussion", "Elemental Warding", "Call of Flame", "Elemental Focus", "Eye of the Storm"]),
    ("WARLOCK", 10, "TBC Brujo, Affliction PvP (pestana 0 -> specTab 10): 41 Affliction / 20 Demonology",
     [20700, 20701, 20704, 20705, 20706, 20707, 20708, 20710, 20713, 20714, 20715, 20716, 20717, 20719, 20720, 20723, 20724, 20725, 20726, 20727, 20728, 20729],
     ["Suppression", "Improved Corruption", "Improved Life Tap", "Soul Siphon", "Improved Curse of Agony", "Fel Concentration", "Amplify Curse", "Nightfall", "Siphon Life", "Curse of Exhaustion", "Shadow Mastery", "Contagion", "Dark Pact", "Malediction", "Unstable Affliction", "Demonic Embrace", "Improved Health Funnel", "Improved Voidwalker", "Fel Intellect", "Improved Succubus", "Fel Domination", "Fel Stamina"]),
    ("WARLOCK", 11, "TBC Brujo, Demonology PvP (pestana 1 -> specTab 11): 41 Demonology / 20 Destruction",
     [20723, 20725, 20726, 20727, 20728, 20729, 20731, 20732, 20735, 20737, 20740, 20741, 20742, 20743, 20744, 20745, 20749],
     ["Demonic Embrace", "Improved Voidwalker", "Fel Intellect", "Improved Succubus", "Fel Domination", "Fel Stamina", "Master Summoner", "Unholy Power", "Master Conjuror", "Master Demonologist", "Demonic Knowledge", "Demonic Tactics", "Summon Felguard", "Improved Shadow Bolt", "Cataclysm", "Bane", "Devastation"]),
    ("WARLOCK", 12, "TBC Brujo, Destruction PvP (pestana 2 -> specTab 12): 41 Destruction / 20 Affliction",
     [20743, 20744, 20745, 20749, 20750, 20751, 20755, 20756, 20758, 20760, 20762, 20763, 20700, 20701, 20704, 20705, 20707, 20708],
     ["Improved Shadow Bolt", "Cataclysm", "Bane", "Devastation", "Shadowburn", "Intensity", "Improved Immolate", "Ruin", "Emberstorm", "Conflagrate", "Shadow and Flame", "Shadowfury", "Suppression", "Improved Corruption", "Improved Life Tap", "Soul Siphon", "Fel Concentration", "Amplify Curse"]),
]


def render_entry(c, t, descr, ids, names):
    out = [f"    # ---- {descr} ----", f'    ("TBC", "{c}", {t}): [']
    for k in range(0, len(ids), 5):
        chunk_ids = ", ".join(str(x) for x in ids[k:k + 5])
        out.append(f"        {chunk_ids + ',':<36} # " + ", ".join(names[k:k + 5]))
    out.append("    ],")
    return "\n".join(out) + "\n"


def key_present(text, c, t):
    return re.search(r'\(\s*"TBC"\s*,\s*"' + c + r'"\s*,\s*' + str(t) + r'\s*\)', text) is not None


def render_new_file():
    return PVP_HEADER + "".join(render_entry(*e) for e in DEFAULT_BUILDS) + "}\n"


def append_missing(text):
    missing = [e for e in DEFAULT_BUILDS if not key_present(text, e[0], e[1])]
    if not missing:
        return text, []
    if not text.endswith("\n"):
        text += "\n"
    block = (f"\n# [{MARK}] variantes anadidas por apply_pvp_era_talents_patch.py (las existentes no se tocan)\n"
             "PVP_BUILDS.update({\n" + "".join(render_entry(*e) for e in missing) + "})\n")
    return text + block, [f"{e[0]} {e[1]}" for e in missing]


def read_file(path: Path):
    raw = path.read_bytes().decode("latin-1")
    crlf = "\r\n" in raw
    return raw.replace("\r\n", "\n"), crlf


def write_file(path: Path, text: str, crlf: bool):
    if crlf:
        text = text.replace("\n", "\r\n")
    path.write_bytes(text.encode("latin-1"))


def unique_match(pattern, text, what, flags=re.M):
    ms = list(re.compile(pattern, flags).finditer(text))
    if len(ms) != 1:
        raise PatchError(f"ancla {'ausente' if not ms else 'ambigua'}: {what}")
    return ms[0]


def insert_at(text, idx, ins):
    return text[:idx] + ins + text[idx:]


# ------------------------------------------------------------------------------------------------
# Parches de texto
# ------------------------------------------------------------------------------------------------

def patch_generator(text):
    msgs = []
    if "base_tab = tab % 10" in text:
        msgs.append("gen_bot_builds.py: pestana principal ya parcheada")
    else:
        m = unique_match(r'^([ \t]*)prim = tab \+ 1 if tab != 3 else 2\n', text,
                         "'prim = tab + 1 if tab != 3 else 2' en gen_bot_builds.py")
        ind = m.group(1)
        new = (f"{ind}base_tab = tab % 10   # [{MARK}] variantes PvP: specTab = 10 + pestana\n"
               f"{ind}prim = base_tab + 1 if base_tab != 3 else 2\n")
        text = text[:m.start()] + new + text[m.end():]
        msgs.append("gen_bot_builds.py: pestana principal = specTab % 10")
    if "from pvp_builds import" in text:
        msgs.append("gen_bot_builds.py: carga de pvp_builds ya presente")
    else:
        m = unique_match(r'^for \(en, cn, tab\), order in sorted\(BUILDS\.items\(\)\):\n', text,
                         "bucle principal 'for (en, cn, tab), order in sorted(BUILDS.items()):'")
        ins = (f"# [{MARK}] variantes PvP (specTab 10..13) definidas en tools/pvp_builds.py\n"
               "sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))\n"
               "from pvp_builds import PVP_BUILDS\n"
               "BUILDS.update(PVP_BUILDS)\n\n")
        text = insert_at(text, m.start(), ins)
        msgs.append("gen_bot_builds.py: anadida la carga de pvp_builds.py")
    return text, msgs


TABLE_RE = re.compile(
    r'^    const std::map<std::tuple<uint8, uint8, int>, std::vector<uint32>> kAuthoredOrders = \{\n.*?^    \};\n',
    re.M | re.S)
ENTRY_RE = re.compile(r'\{ \{ (ERA_\w+), (CLASS_\w+), (\d+) \}, \{ ([0-9, ]*) \} \}')


def parse_table(block):
    out = {}
    for m in ENTRY_RE.finditer(block):
        ids = tuple(int(x) for x in m.group(4).replace(" ", "").split(",") if x)
        out[(m.group(1), m.group(2), int(m.group(3)))] = ids
    return out


def patch_cpp(text, new_table, force):
    msgs = []

    # 1) guarda en FactoryReconcile
    if f"[{MARK}] guarda" in text:
        msgs.append("EraTalentBots.cpp: guarda de FactoryReconcile ya presente")
    else:
        m = unique_match(
            r'^    bool FactoryReconcile\(Player\* bot, int specTab\)\n    \{\n        if \(Gated\(bot\)\)\n            return false;\n',
            text, "inicio de EraTalentBots::FactoryReconcile")
        ins = (f"\n        // [{MARK}] guarda: una variante PvP (specTab >= 10) solo se aplica si hay build autorada;\n"
               "        // si no, se devuelve false SIN tocar nada (el llamador mantiene al bot como estaba).\n"
               "        if (specTab >= 10 && kAuthoredOrders.find(std::make_tuple(uint8(BotEra(bot)), bot->getClass(), specTab)) == kAuthoredOrders.end())\n"
               "            return false;\n")
        text = insert_at(text, m.end(), ins)
        msgs.append("EraTalentBots.cpp: anadida la guarda de variantes PvP en FactoryReconcile")

    # 2) pestana principal del relleno automatico
    if "specTab % 10 + 1" in text:
        msgs.append("EraTalentBots.cpp: pestana principal del relleno ya parcheada")
    else:
        old = "bool aPrim = a->tab == uint8(specTab + 1), bPrim = b->tab == uint8(specTab + 1);"
        if text.count(old) != 1:
            raise PatchError("EraTalentBots.cpp: no encuentro la linea 'bool aPrim = ...' del relleno automatico")
        text = text.replace(old, "bool aPrim = a->tab == uint8(specTab % 10 + 1), bPrim = b->tab == uint8(specTab % 10 + 1);"
                                 f"  // [{MARK}]")
        msgs.append("EraTalentBots.cpp: relleno automatico usa specTab % 10")

    # 3) tabla kAuthoredOrders regenerada
    m = unique_match(TABLE_RE.pattern, text, "tabla kAuthoredOrders", flags=TABLE_RE.flags)
    old_block = m.group(0)
    old_e, new_e = parse_table(old_block), parse_table(new_table)
    if not old_e:
        raise PatchError("EraTalentBots.cpp: no he podido leer las entradas de la tabla actual")
    diff = [k for k, v in old_e.items() if k[2] < 10 and new_e.get(k) != v]   # las variantes PvP (>= 10) pueden cambiar
    extra = [k for k in new_e if k not in old_e and k[2] < 10]
    if (diff or extra) and not force:
        raise PatchError(
            "el generador NO reproduce tu tabla kAuthoredOrders actual (entradas distintas: "
            f"{diff[:3]}, nuevas no PvP: {extra[:3]}). Alguien la edito a mano o el generador esta desfasado; "
            "regenera primero con tu flujo normal o usa --force si sabes lo que haces")
    pvp_new = sorted(k for k in new_e if k[2] >= 10)
    if new_table == old_block:
        msgs.append("EraTalentBots.cpp: la tabla ya contiene las variantes PvP")
    else:
        text = text[:m.start()] + new_table + text[m.end():]
        msgs.append(f"EraTalentBots.cpp: tabla regenerada ({len(old_e)} entradas existentes intactas, "
                    f"{len(pvp_new)} variantes PvP: " + ", ".join(f"{k[0][4:]} {k[1][6:]} tab{k[2]}" for k in pvp_new) + ")")
    return text, msgs


def run_generator(root: Path, gen_text: str, pvp_text: str):
    """Ejecuta el generador sobre una copia temporal (no toca el repositorio)."""
    tmp = Path(tempfile.mkdtemp(prefix="era-gen-"))
    try:
        shutil.copytree(root / "era-data", tmp / "era-data", ignore=shutil.ignore_patterns("_ref", "_skeletons"))
        (tmp / "tools").mkdir()
        (tmp / "tools" / "gen_bot_builds.py").write_bytes(gen_text.encode("latin-1"))
        (tmp / "tools" / "pvp_builds.py").write_bytes(pvp_text.encode("latin-1"))
        r = subprocess.run([sys.executable, str(tmp / "tools" / "gen_bot_builds.py")],
                           capture_output=True, text=True, cwd=str(tmp))
        if r.returncode != 0:
            tail = "\n".join((r.stdout + "\n" + r.stderr).strip().splitlines()[-25:])
            raise PatchError("el generador ha fallado (las builds PvP no pasan la validacion o falta python3-yaml):\n" + tail)
        if TABLE_MARK not in r.stdout:
            raise PatchError("el generador no ha emitido la tabla C++ (formato inesperado)")
        block = r.stdout.split(TABLE_MARK, 1)[1].strip("\n") + "\n"
        if not block.startswith("    const std::map<std::tuple<uint8, uint8, int>") or not block.endswith("    };\n"):
            raise PatchError("la tabla emitida por el generador tiene un formato inesperado")
        return block, r.stdout.split(TABLE_MARK, 1)[0]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def restore(root: Path):
    files = [p for p in root.rglob("*" + BAK) if "tools" in p.parts or "src" in p.parts]
    if not files:
        print("No hay copias .pvpbak que restaurar.")
        return 0
    for b in files:
        original = Path(str(b)[:-len(BAK)])
        shutil.copy2(b, original)
        b.unlink()
        print(f"restaurado: {original}")
    return 0


def main():
    ap = argparse.ArgumentParser(description="Variantes PvP de las builds de bots de era (mod-era-talents)")
    ap.add_argument("--root", default=".", help="carpeta raiz de mod-era-talents")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--restore", action="store_true")
    ap.add_argument("--force", action="store_true", help="regenerar la tabla aunque no coincida con la actual")
    args = ap.parse_args()
    root = Path(args.root).resolve()

    if args.restore:
        rc = restore(root)
        created = root / "tools" / "pvp_builds.py"
        marker = root / "tools" / ".pvp_builds_created_by_patch"
        if marker.exists() and created.exists():
            created.unlink()
            marker.unlink()
            print(f"eliminado: {created}")
        return rc

    gen_path = root / "tools" / "gen_bot_builds.py"
    cpp_path = root / "src" / "EraTalentBots.cpp"
    pvp_path = root / "tools" / "pvp_builds.py"
    for p in (gen_path, cpp_path):
        if not p.exists():
            print(f"ERROR: no existe {p}. Usa --root con la carpeta de mod-era-talents.")
            return 1

    try:
        gen_text, gen_crlf = read_file(gen_path)
        cpp_text, cpp_crlf = read_file(cpp_path)

        msgs = []
        pvp_old = None
        if pvp_path.exists():
            pvp_old, pvp_crlf = read_file(pvp_path)
            pvp_text, added = append_missing(pvp_old)
            pvp_is_new = False
            if added:
                msgs.append(f"pvp_builds.py: anadidas {len(added)} variantes que faltaban (" + ", ".join(added) + "); las existentes no se tocan")
            else:
                msgs.append("pvp_builds.py: ya contiene todas las variantes")
        else:
            pvp_text, pvp_is_new, pvp_crlf = render_new_file(), True, False
            msgs.append(f"pvp_builds.py: creado con {len(DEFAULT_BUILDS)} variantes PvP (guerrero, paladin, druida, cazador, mago, sacerdote, picaro, chaman, brujo)")

        new_gen, m1 = patch_generator(gen_text)
        table, gen_log = run_generator(root, new_gen, pvp_text)
        new_cpp, m2 = patch_cpp(cpp_text, table, args.force)
        msgs += m1 + m2
    except PatchError as e:
        print("ERROR (no se ha modificado ningun archivo):\n  " + str(e).replace("\n", "\n  "))
        return 1

    for m in msgs:
        print("  " + m)
    print("\nResumen de validacion del generador (variantes PvP):")
    for l in gen_log.splitlines():
        if re.search(r'tab1[0-3]\b', l):
            print("  " + l.split("|")[0].strip())

    if args.dry_run:
        print("\nDry-run OK: todo valida, nada escrito.")
        return 0

    wrote = False
    for path, text, crlf in ((gen_path, new_gen, gen_crlf), (cpp_path, new_cpp, cpp_crlf)):
        old, _ = read_file(path)
        if text == old:
            continue
        wrote = True
        bak = Path(str(path) + BAK)
        if not bak.exists():
            shutil.copy2(path, bak)
        write_file(path, text, crlf)
        print(f"modificado: {path}")
    if not pvp_is_new and pvp_old is not None and pvp_text != pvp_old:
        wrote = True
        bak = Path(str(pvp_path) + BAK)
        if not bak.exists():
            shutil.copy2(pvp_path, bak)
        write_file(pvp_path, pvp_text, pvp_crlf)
        print(f"modificado: {pvp_path}")
    if pvp_is_new:
        wrote = True
        write_file(pvp_path, pvp_text, False)
        (root / "tools" / ".pvp_builds_created_by_patch").write_text("creado por apply_pvp_era_talents_patch.py\n")
        print(f"creado: {pvp_path}")

    if not wrote:
        print("\nNada que hacer: ya estaba aplicado.")
        return 0
    print("\nListo. Siguiente paso: compilar TODO el proyecto (el modulo cambia). Despues, con el parche de")
    print("mod-playerbots v6, activa Playerbots.PvpSpecSwitchEraTalents = 1 en playerbots.conf.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
