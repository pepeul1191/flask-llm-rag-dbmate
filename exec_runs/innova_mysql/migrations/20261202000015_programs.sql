-- migrate:up

CREATE TABLE programs (
  id INT NOT NULL,
  name VARCHAR(255),
  description VARCHAR(255),
  image_url VARCHAR(255),
  pdf_url VARCHAR(255),
  max_participant_team INT,
  created_at TIMESTAMP,
  updated_at TIMESTAMP,
  program_type_id INT,
  period_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (period_id) REFERENCES periods (id),
  FOREIGN KEY (program_type_id) REFERENCES program_types (id)
);

-- migrate:down

DROP TABLE IF EXISTS programs;
