# sql-placeholder-translator

A small Python scanner for migrating qmark-style query templates to psycopg. It skips SQL strings, quoted identifiers, dollar-quoted bodies, line comments and nested block comments. No runtime dependencies.

```sh
python -m pip install .
python -m unittest -v
```

```python
from sql_placeholders import translate_placeholders

sql = translate_placeholders("SELECT 'Why?', ? /* keep ? */")
assert sql == "SELECT 'Why?', %s /* keep ? */"
# Bind values separately with cursor.execute(sql, (value,)).
```

Use only for templates where every unquoted `?` denotes a parameter. PostgreSQL operators containing `?` (including JSONB existence operators) will be translated too. The scanner does not validate SQL or handle psycopg percent escaping. Use `%%` for literal percent signs where your driver requires it. This is not a dialect converter.

MIT licensed. See LICENSE.
