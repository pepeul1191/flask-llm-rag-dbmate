-- migrate:up

CREATE TABLE workers (
  id INTEGER NOT NULL,
  names VARCHAR(255),
  last_names VARCHAR(255),
  email VARCHAR(255),
  phone VARCHAR(255),
  created_at TIMESTAMP,
  updated_at TIMESTAMP,
  user_id INTEGER,
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS workers;
