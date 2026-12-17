import quiz, json

db = quiz.Store(":memory:", "http://192.168.1.1:8765/")


def host(**kw):
    return db.request(dict(key=quiz.HOST_KEY, **kw), True)


deck = host()["deck"]
deck["questions"].insert(3, quiz.game.question("slide", "Time for trivia"))
deck["questions"].insert(
    4,
    quiz.game.question(
        "multi", "Select the even numbers", choices=["1", "2", "3", "4"], correct=[1, 3]
    ),
)
deck["questions"].extend(
    [
        quiz.game.question("choice", "Private prediction target", before="predict"),
        quiz.game.question("exact", "Private betting target", before="bet", correct=24),
        quiz.game.question("choice", "Last bet", before="bet", comeback=True),
    ]
)
deck["questions"].append(
    quiz.game.question("measure", "How tall?", correct=1.8, unit="m", comeback=True)
)
host(op="save", deck=deck, revision=0)
book = host(op="create", practice=True, revision=1)
room = book["games"][0]["room"]
token = db.request(dict(room=room, op="join", nickname="Elf", seat="0"))["token"]
db.request(dict(room=room, op="join", nickname="Star", seat="1"))
frames = []
v = host(room=room)
while True:
    frames.append(
        [v, db.request(dict(room=room, token=token)), db.request(dict(room=room))]
    )
    if v["phase"] == "final":
        break
    if v["pending"]:
        op = dict(op="mark", i=v["mark"]["i"], grades=[1] * 5)
    elif v["phase"] == "open":
        op = dict(op="simulate")
    elif v["i"] == v["total"] - 1 and v["phase"] == "review":
        op = dict(op="reveal")
    else:
        op = dict(op="start")
    v = host(room=room, turn=v["turn"], **op)
print(json.dumps(dict(book=book, frames=frames)))
