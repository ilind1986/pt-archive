"""Known historical facts the legality engine must reproduce.  python3 -I scripts/test_legality.py"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from legality import Legality

L = Legality()
STD, EXT = {"type": "standard"}, {"type": "extended"}
fails = 0


def check(desc, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + desc)
    fails += not ok


def legal(spec, date, name):
    p = L.pool(spec, date)
    oid = L.r(name)
    return oid in p["legal"] and oid not in p["banned"]


# Combo Winter: Tolarian Academy was legal in Extended at PT Rome (Nov 1998), banned from 1 Jan 1999
check("Academy legal in Extended at PT Rome 1998-11-13", legal(EXT, "1998-11-13", "Tolarian Academy"))
check("Academy banned in Extended 1999-01-15", not legal(EXT, "1999-01-15", "Tolarian Academy"))
check("Academy banned in Standard 1999-01-15", not legal(STD, "1999-01-15", "Tolarian Academy"))
# Memory Jar: banned in Standard by Worlds 1999
check("Memory Jar banned in Standard at Worlds 1999", not legal(STD, "1999-08-04", "Memory Jar"))
# Necropotence was the core of 'Lauer-Potence' at PT Chicago 1997 (Extended)
check("Necropotence legal in Extended 1997-10-10", legal(EXT, "1997-10-10", "Necropotence"))
# Hypnotic Specter banned in Extended Oct 1997
check("Hypnotic Specter banned in Extended 1997-10-10", not legal(EXT, "1997-10-10", "Hypnotic Specter"))
# Mind Twist banned in Standard from Feb 1996
check("Mind Twist banned in Standard 1996-11-22", not legal(STD, "1996-11-22", "Mind Twist"))
# Land Tax restricted in Standard Jul 1996, then all restricted cards banned from Jan 1997
b, r = L.bans_at("standard", "1996-11-22")
check("Land Tax restricted (not banned) in Standard at PT Dallas 1996", "Land Tax" in r and "Land Tax" not in b)
b, r = L.bans_at("standard", "1997-02-01")
check("Standard restricted list folded into banned list, Jan 1997", "Land Tax" in b and not r)
# Extended rotation of Oct 1999 removed Revised/The Dark/Fallen Empires/4th, kept dual lands
check("Hymn to Tourach (Fallen Empires) not legal in Extended 1999-12-03", not legal(EXT, "1999-12-03", "Hymn to Tourach"))
check("Underground Sea still legal in Extended 1999-12-03", legal(EXT, "1999-12-03", "Underground Sea"))
check("Dark Ritual (Revised/4th + Mirage reprint) legal in Extended 1999-12-03", legal(EXT, "1999-12-03", "Dark Ritual"))
# Set windows
check("Urza's Saga not Standard-legal 1998-10-01", not legal(STD, "1998-10-01", "Gaea's Cradle"))
check("Urza's Saga Standard-legal 1998-11-13", legal(STD, "1998-11-13", "Gaea's Cradle"))
# Ante cards are never legal in sanctioned constructed
check("Contract from Below banned in Extended", not legal(EXT, "1998-11-13", "Contract from Below"))

print(f"\n{fails} failure(s)")
sys.exit(1 if fails else 0)
