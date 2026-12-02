-- migrate:up

CREATE TABLE programs (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  description VARCHAR(255),
  image_url VARCHAR(255),
  pdf_url VARCHAR(255),
  max_participant_team INTEGER,
  created_at TIMESTAMP,
  updated_at TIMESTAMP,
  program_type_id INTEGER,
  period_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (period_id) REFERENCES periods (id),
  FOREIGN KEY (program_type_id) REFERENCES program_types (id)
);

-- migrate:down

DROP TABLE IF EXISTS programs;
