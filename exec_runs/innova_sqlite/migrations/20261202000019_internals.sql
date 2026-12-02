-- migrate:up

CREATE TABLE internals (
  id INTEGER NOT NULL,
  code INTEGER,
  participant_id INTEGER,
  period_id INTEGER,
  carrere_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (carrere_id) REFERENCES carreres (id),
  FOREIGN KEY (period_id) REFERENCES periods (id)
);

-- migrate:down

DROP TABLE IF EXISTS internals;
