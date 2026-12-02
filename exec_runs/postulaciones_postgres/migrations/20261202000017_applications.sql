-- migrate:up

CREATE TABLE applications (
  id INTEGER NOT NULL,
  title VARCHAR(255),
  description VARCHAR(255),
  benefits VARCHAR(255),
  functions VARCHAR(255),
  vacancies INTEGER,
  created TIMESTAMP,
  published TIMESTAMP,
  email_notification BOOLEAN,
  closed TIMESTAMP,
  salarry DECIMAL(10,2),
  is_draft BOOLEAN,
  modalities_id INTEGER,
  semester_id INTEGER,
  district_id INTEGER,
  workday_id INTEGER,
  enterprise_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (semester_id) REFERENCES semesters (id),
  FOREIGN KEY (enterprise_id) REFERENCES enterprises (id),
  FOREIGN KEY (modalities_id) REFERENCES modalities (id),
  FOREIGN KEY (district_id) REFERENCES districts (id),
  FOREIGN KEY (workday_id) REFERENCES workdays (id)
);

-- migrate:down

DROP TABLE IF EXISTS applications;
