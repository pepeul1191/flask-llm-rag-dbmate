# Deterministic PUML-to-SQL baseline

Baseline valid: 15/15; FP suite rejected: 0/60

| Schema | Engine | Tables | Valid | Composite TA | Full schema |
|---|---|---|---|---|---|
| basico | mysql | 6 | yes | 1.000 | 1.000 |
| basico | postgres | 6 | yes | 1.000 | 1.000 |
| basico | sqlite | 6 | yes | 1.000 | 1.000 |
| biblio | mysql | 10 | yes | 1.000 | 1.000 |
| biblio | postgres | 10 | yes | 1.000 | 1.000 |
| biblio | sqlite | 10 | yes | 1.000 | 1.000 |
| northwind | mysql | 8 | yes | 1.000 | 1.000 |
| northwind | postgres | 8 | yes | 1.000 | 1.000 |
| northwind | sqlite | 8 | yes | 1.000 | 1.000 |
| innova | mysql | 19 | yes | 1.000 | 1.000 |
| innova | postgres | 19 | yes | 1.000 | 1.000 |
| innova | sqlite | 19 | yes | 1.000 | 1.000 |
| postulaciones | mysql | 22 | yes | 1.000 | 1.000 |
| postulaciones | postgres | 22 | yes | 1.000 | 1.000 |
| postulaciones | sqlite | 22 | yes | 1.000 | 1.000 |

| Schema | Engine | Variant | Accepted |
|---|---|---|---|
| basico | mysql | alias_types | yes |
| basico | mysql | inline_pk | yes |
| basico | mysql | reorder_columns | yes |
| basico | mysql | reorder_tables | yes |
| basico | postgres | alias_types | yes |
| basico | postgres | inline_pk | yes |
| basico | postgres | reorder_columns | yes |
| basico | postgres | reorder_tables | yes |
| basico | sqlite | alias_types | yes |
| basico | sqlite | inline_pk | yes |
| basico | sqlite | reorder_columns | yes |
| basico | sqlite | reorder_tables | yes |
| biblio | mysql | alias_types | yes |
| biblio | mysql | inline_pk | yes |
| biblio | mysql | reorder_columns | yes |
| biblio | mysql | reorder_tables | yes |
| biblio | postgres | alias_types | yes |
| biblio | postgres | inline_pk | yes |
| biblio | postgres | reorder_columns | yes |
| biblio | postgres | reorder_tables | yes |
| biblio | sqlite | alias_types | yes |
| biblio | sqlite | inline_pk | yes |
| biblio | sqlite | reorder_columns | yes |
| biblio | sqlite | reorder_tables | yes |
| northwind | mysql | alias_types | yes |
| northwind | mysql | inline_pk | yes |
| northwind | mysql | reorder_columns | yes |
| northwind | mysql | reorder_tables | yes |
| northwind | postgres | alias_types | yes |
| northwind | postgres | inline_pk | yes |
| northwind | postgres | reorder_columns | yes |
| northwind | postgres | reorder_tables | yes |
| northwind | sqlite | alias_types | yes |
| northwind | sqlite | inline_pk | yes |
| northwind | sqlite | reorder_columns | yes |
| northwind | sqlite | reorder_tables | yes |
| innova | mysql | alias_types | yes |
| innova | mysql | inline_pk | yes |
| innova | mysql | reorder_columns | yes |
| innova | mysql | reorder_tables | yes |
| innova | postgres | alias_types | yes |
| innova | postgres | inline_pk | yes |
| innova | postgres | reorder_columns | yes |
| innova | postgres | reorder_tables | yes |
| innova | sqlite | alias_types | yes |
| innova | sqlite | inline_pk | yes |
| innova | sqlite | reorder_columns | yes |
| innova | sqlite | reorder_tables | yes |
| postulaciones | mysql | alias_types | yes |
| postulaciones | mysql | inline_pk | yes |
| postulaciones | mysql | reorder_columns | yes |
| postulaciones | mysql | reorder_tables | yes |
| postulaciones | postgres | alias_types | yes |
| postulaciones | postgres | inline_pk | yes |
| postulaciones | postgres | reorder_columns | yes |
| postulaciones | postgres | reorder_tables | yes |
| postulaciones | sqlite | alias_types | yes |
| postulaciones | sqlite | inline_pk | yes |
| postulaciones | sqlite | reorder_columns | yes |
| postulaciones | sqlite | reorder_tables | yes |
