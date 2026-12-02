-- migrate:up

CREATE TABLE participants (
  id INT NOT NULL,
  names VARCHAR(255),
  last_names VARCHAR(255),
  email VARCHAR(255),
  phone VARCHAR(255),
  dni VARCHAR(255),
  created_at TIMESTAMP,
  updated_at TIMESTAMP,
  dni_type_id INT,
  nation_id INT,
  user_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (dni_type_id) REFERENCES dni_types (id),
  FOREIGN KEY (nation_id) REFERENCES nations (id)
);

-- migrate:down

DROP TABLE IF EXISTS participants;
