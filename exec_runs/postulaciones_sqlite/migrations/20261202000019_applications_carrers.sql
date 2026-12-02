-- migrate:up

CREATE TABLE applications_carrers (
  id INTEGER NOT NULL,
  application_id INTEGER,
  carrer_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (carrer_id) REFERENCES carrers (id),
  FOREIGN KEY (application_id) REFERENCES applications (id)
);

-- migrate:down

DROP TABLE IF EXISTS applications_carrers;
