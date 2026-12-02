-- migrate:up

CREATE TABLE participants (
  id INTEGER NOT NULL,
  names VARCHAR(255),
  last_names VARCHAR(255),
  email VARCHAR(255),
  phone VARCHAR(255),
  dni VARCHAR(255),
  created_at TIMESTAMP,
  updated_at TIMESTAMP,
  dni_type_id INTEGER,
  nation_id INTEGER,
  user_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (dni_type_id) REFERENCES dni_types (id),
  FOREIGN KEY (nation_id) REFERENCES nations (id)
);

-- migrate:down

DROP TABLE IF EXISTS participants;
