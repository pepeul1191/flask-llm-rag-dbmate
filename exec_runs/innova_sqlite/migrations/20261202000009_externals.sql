-- migrate:up

CREATE TABLE externals (
  id INTEGER NOT NULL,
  participant_id INTEGER,
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS externals;
