# import sqlite3
#
#
# test = sqlite3.connect("D:/code/GFC_Agent_001/checkpoints.db")
#
# for t in ("checkpoints", "writes"):
#     print(t, test.execute(f'select count(*) from {t}').fetchone()[0])
#     print(list(test.execute('select thread_id, count(*) from checkpoints group by thread_id')))
cases = ["帮我查下 A1001 的订单状态", "我的快递到哪了？", "帮我查下 A9999"]
for i, q in enumerate(cases):
    print(enumerate(cases))
    print(i, q)