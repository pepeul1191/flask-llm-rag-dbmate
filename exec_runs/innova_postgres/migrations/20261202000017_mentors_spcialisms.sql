-- migrate:up

CREATE TABLE mentors_spcialisms (
  id INTEGER NOT NULL,
  mentor_id INTEGER,
  specialism_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (mentor_id) REFERENCES mentors (id),
  FOREIGN KEY (specialism_id) REFERENCES specialisms (id)
);

-- migrate:down

DROP TABLE IF EXISTS mentors_spcialisms;
