-- migrate:up

CREATE TABLE permissions (
  id INT NOT NULL,
  name VARCHAR(255),
  created TIMESTAMP,
  updated TIMESTAMP,
  role_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (role_id) REFERENCES roles (id),
  FOREIGN KEY (role_id) REFERENCES roles (id)
);

-- migrate:down

DROP TABLE IF EXISTS permissions;
