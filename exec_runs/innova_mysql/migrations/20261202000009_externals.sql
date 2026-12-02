-- migrate:up

CREATE TABLE externals (
  id INT NOT NULL,
  participant_id INT,
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS externals;
