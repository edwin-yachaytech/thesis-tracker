"""Compara el esquema creado con el SQL contra el creado por los modelos SQLAlchemy."""
import sys

import pymysql

from db_conn import connect_args

A, B = (sys.argv[1], sys.argv[2]) if len(sys.argv) > 2 else ('thesis_tracker', 'thesis_tracker_orm')


def load(db):
    c = pymysql.connect(**connect_args(db)).cursor()
    out = {}
    c.execute("SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COALESCE(COLUMN_DEFAULT,''), EXTRA, "
              "COALESCE(GENERATION_EXPRESSION,'') FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=%s "
              "ORDER BY TABLE_NAME, ORDINAL_POSITION", (db,))
    out['columnas'] = {(r[0], r[1]): r[2:] for r in c.fetchall() if r[0] != 'alembic_version'}
    c.execute("SELECT TABLE_NAME, INDEX_NAME, NON_UNIQUE, GROUP_CONCAT(COLUMN_NAME ORDER BY SEQ_IN_INDEX) "
              "FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=%s GROUP BY TABLE_NAME, INDEX_NAME, NON_UNIQUE", (db,))
    out['índices'] = {(r[0], r[1]): r[2:] for r in c.fetchall() if r[0] != 'alembic_version'}
    c.execute("SELECT TABLE_NAME, CONSTRAINT_NAME, REFERENCED_TABLE_NAME, GROUP_CONCAT(COLUMN_NAME) "
              "FROM information_schema.KEY_COLUMN_USAGE WHERE TABLE_SCHEMA=%s AND REFERENCED_TABLE_NAME IS NOT NULL "
              "GROUP BY TABLE_NAME, CONSTRAINT_NAME, REFERENCED_TABLE_NAME", (db,))
    out['llaves foráneas'] = {(r[0], r[1]): r[2:] for r in c.fetchall()}
    c.execute("SELECT CONSTRAINT_NAME, DELETE_RULE FROM information_schema.REFERENTIAL_CONSTRAINTS "
              "WHERE CONSTRAINT_SCHEMA=%s", (db,))
    out['reglas ON DELETE'] = dict(c.fetchall())
    c.execute("SELECT CONSTRAINT_NAME FROM information_schema.CHECK_CONSTRAINTS WHERE CONSTRAINT_SCHEMA=%s", (db,))
    out['restricciones CHECK'] = sorted(r[0] for r in c.fetchall())
    return out


a, b = load(A), load(B)
ok = True
for key in a:
    if a[key] == b[key]:
        print(f'[IGUAL] {key}: {len(a[key])}')
    else:
        ok = False
        print(f'[DIFERENTE] {key}')
        if isinstance(a[key], dict):
            for k in sorted(set(a[key]) | set(b[key])):
                if a[key].get(k) != b[key].get(k):
                    print('   SQL   :', k, a[key].get(k))
                    print('   MODELO:', k, b[key].get(k))
print('\nESQUEMAS EQUIVALENTES' if ok else '\nHAY DIFERENCIAS')
sys.exit(0 if ok else 1)
