-- migrate:up

CREATE TABLE applications_skills (
  id INT NOT NULL,
  application_id INT,
  skill_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (skill_id) REFERENCES skills (id),
  FOREIGN KEY (application_id) REFERENCES applications (id)
);

-- migrate:down

DROP TABLE IF EXISTS applications_skills;
