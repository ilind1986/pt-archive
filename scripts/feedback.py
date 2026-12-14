"""Review notes left in the local preview (feedback/notes.json).

  python3 -I scripts/feedback.py                 list open notes
  python3 -I scripts/feedback.py done 3 "reply"  mark note 3 done, with a short reply shown in the panel
  python3 -I scripts/feedback.py skip 3 "why"    mark note 3 as not done, with the reason
"""
import json, os, sys

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "feedback", "notes.json")


def load():
    try:
        return json.load(open(FILE))
    except FileNotFoundError:
        return []


def main(argv):
    notes = load()
    if not argv:
        open_ = [n for n in notes if n["status"] == "open"]
        for n in open_:
            print(f"#{n['id']}  {n['route'] or '#/'}  {n['label']}\n     {n['text']}\n     selector: {n['selector']}  ({n['viewport']})")
        print(f"{len(open_)} open, {len(notes) - len(open_)} closed")
        return
    action, nid, reply = argv[0], int(argv[1]), " ".join(argv[2:])
    status = {"done": "done", "skip": "not done"}[action]
    for n in notes:
        if n["id"] == nid:
            n["status"], n["reply"] = status, reply
    tmp = FILE + ".tmp"
    json.dump(notes, open(tmp, "w"), indent=2, ensure_ascii=False)
    open(tmp, "a").write("\n")
    os.replace(tmp, FILE)
    print(f"#{nid} -> {status}")


main(sys.argv[1:])
