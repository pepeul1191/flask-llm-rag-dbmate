# ai/services/puml2sql.py
"""Generador determinista PUML -> SQL (baseline sin LLM).

Produce DDL canonico por dialecto a partir del SchemaModel que
genera el parser PUML. Los tipos emitidos se eligen de modo que la
normalizacion del parser SQL (_normalize_sql_type) los devuelva a la
misma etiqueta interna, garantizando un round-trip exacto entre
generacion y validacion estructural.
"""
import argparse

from ai.models.schema import SchemaModel, TableSchema
from ai.services.puml_parser import parse_puml_schema

# Etiqueta interna -> tipo SQL por dialecto.
# Cada tipo canoniza de vuelta a su etiqueta en _normalize_sql_type.
SQL_TYPES = {
  'string':   {'mysql': 'VARCHAR(255)', 'postgres': 'VARCHAR(255)', 'sqlite': 'VARCHAR(255)'},
  'int':      {'mysql': 'INT',          'postgres': 'INTEGER',      'sqlite': 'INTEGER'},
  'float':    {'mysql': 'DECIMAL(10,2)','postgres': 'DECIMAL(10,2)','sqlite': 'DECIMAL(10,2)'},
  'boolean':  {'mysql': 'BOOLEAN',      'postgres': 'BOOLEAN',      'sqlite': 'BOOLEAN'},
  'date':     {'mysql': 'DATE',         'postgres': 'DATE',         'sqlite': 'DATE'},
  'datetime': {'mysql': 'TIMESTAMP',    'postgres': 'TIMESTAMP',    'sqlite': 'TIMESTAMP'},
  'time':     {'mysql': 'TIME',         'postgres': 'TIME',         'sqlite': 'TIME'},
  # NOTA: 'UUID' canoniza a 'uuid' en los tres dialectos; MySQL no lo
  # acepta en ejecucion (no tiene tipo nativo). Si algun schema usa
  # uuid y se requiere ejecucion en MySQL, mapear a CHAR(36) y agregar
  # el alias correspondiente en sql_parser.
  'uuid':     {'mysql': 'UUID',         'postgres': 'UUID',         'sqlite': 'UUID'},
  # NOTA: analogo para BYTEA en PostgreSQL si algun schema usa blob.
  'blob':     {'mysql': 'BLOB',         'postgres': 'BLOB',         'sqlite': 'BLOB'},
}

DEFAULT_TYPE = {'mysql': 'VARCHAR(255)', 'postgres': 'VARCHAR(255)', 'sqlite': 'VARCHAR(255)'}


def _topo_sort(schema: SchemaModel) -> list[TableSchema]:
  """Ordena las tablas por dependencias FK (Kahn). Ante ciclos,
  conserva el orden original para el resto."""
  tables = list(schema.tables.values())
  deps: dict[str, set[str]] = {t.name.lower(): set() for t in tables}
  for t in tables:
    for fk in t.foreign_keys:
      ref = fk.ref_table.lower()
      if ref in deps and ref != t.name.lower():
        deps[t.name.lower()].add(ref)
  ordered: list[TableSchema] = []
  done: set[str] = set()
  remaining = list(tables)
  while remaining:
    ready = [t for t in remaining if deps[t.name.lower()] <= done]
    if not ready:
      ready = [remaining[0]]
    for t in ready:
      ordered.append(t)
      done.add(t.name.lower())
      remaining.remove(t)
  return ordered


def _column_sql(col, db_type: str) -> str:
  sql_type = SQL_TYPES.get(col.type, DEFAULT_TYPE)[db_type]
  parts = [col.name, sql_type]
  if col.is_pk or not col.is_nullable:
    parts.append('NOT NULL')
  return '  ' + ' '.join(parts)


def generate_ddl(schema: SchemaModel, db_type: str = 'sqlite') -> str:
  """CREATE TABLE por tabla, en orden topologico, con PRIMARY KEY y
  FOREIGN KEY como constraints a nivel de tabla."""
  stmts = []
  for table in _topo_sort(schema):
    lines = [_column_sql(c, db_type) for c in table.columns.values()]
    pks = [c.name for c in table.columns.values() if c.is_pk]
    if pks:
      lines.append(f"  PRIMARY KEY ({', '.join(pks)})")
    for fk in table.foreign_keys:
      lines.append(
        f"  FOREIGN KEY ({fk.column}) "
        f"REFERENCES {fk.ref_table} ({fk.ref_column})"
      )
    stmts.append(f"CREATE TABLE {table.name} (\n" + ',\n'.join(lines) + "\n);")
  return '\n\n'.join(stmts) + '\n'


def generate_migration(puml_file: str, db_type: str = 'sqlite') -> tuple[str, SchemaModel]:
  """Bloque DBMate completo (-- migrate:up / -- migrate:down) a partir
  de un archivo .puml. Devuelve (bloque, schema esperado)."""
  schema = parse_puml_schema(puml_file)
  up = generate_ddl(schema, db_type)
  drops = '\n'.join(
    f"DROP TABLE IF EXISTS {t.name};" for t in reversed(_topo_sort(schema))
  )
  block = f"-- migrate:up\n\n{up}\n-- migrate:down\n\n{drops}\n"
  return block, schema


if __name__ == '__main__':
  parser = argparse.ArgumentParser(description='Generador determinista PUML -> SQL')
  parser.add_argument('puml_file')
  parser.add_argument('--db', choices=['mysql', 'postgres', 'sqlite'], default='sqlite')
  args = parser.parse_args()
  block, _ = generate_migration(args.puml_file, args.db)
  print(block)