-- migrate:up

CREATE TABLE internals (
  id INT NOT NULL,
  code INT,
  participant_id INT,
  period_id INT,
  carrere_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (carrere_id) REFERENCES carreres (id),
  FOREIGN KEY (period_id) REFERENCES periods (id)
);

-- migrate:down

DROP TABLE IF EXISTS internals;
