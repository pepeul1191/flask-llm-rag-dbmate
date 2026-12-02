-- migrate:up

CREATE TABLE roles (
  id INT NOT NULL,
  name VARCHAR(255),
  created TIMESTAMP,
  updated TIMESTAMP,
  system_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (system_id) REFERENCES systems (id)
);

-- migrate:down

DROP TABLE IF EXISTS roles;
