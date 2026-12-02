-- migrate:up

CREATE TABLE permissions (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  created TIMESTAMP,
  updated TIMESTAMP,
  role_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (role_id) REFERENCES roles (id),
  FOREIGN KEY (role_id) REFERENCES roles (id)
);

-- migrate:down

DROP TABLE IF EXISTS permissions;
