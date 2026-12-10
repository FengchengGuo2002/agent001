import sqlite3


test = sqlite3.connect("D:/code/GFC_Agent_001/checkpoints.db")

for t in ("checkpoints", "writes"):
    print(t, test.execute(f'select count(*) from {t}').fetchone()[0])
    print(list(test.execute('select thread_id, count(*) from checkpoints group by thread_id')))

