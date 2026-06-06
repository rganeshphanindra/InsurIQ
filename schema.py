import sqlite3
conn = sqlite3.connect(r'C:\Users\rgane\OneDrive\Desktop\Projects\InsurIQ\insuriq.db')
tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
for t in tables:
    cols = [r[1] for r in conn.execute(f'PRAGMA table_info({t})').fetchall()]
    print(f'{t}: {cols}')