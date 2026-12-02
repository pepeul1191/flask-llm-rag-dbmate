-- migrate:up

CREATE TABLE applications_skills (
  id INTEGER NOT NULL,
  application_id INTEGER,
  skill_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (skill_id) REFERENCES skills (id),
  FOREIGN KEY (application_id) REFERENCES applications (id)
);

-- migrate:down

DROP TABLE IF EXISTS applications_skills;
