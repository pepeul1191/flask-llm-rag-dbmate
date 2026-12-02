-- migrate:up

CREATE TABLE systems_users (
  id INTEGER NOT NULL,
  system_id INTEGER,
  user_id INTEGER,
  created TIMESTAMP,
  PRIMARY KEY (id),
  FOREIGN KEY (user_id) REFERENCES users (id),
  FOREIGN KEY (system_id) REFERENCES systems (id),
  FOREIGN KEY (user_id) REFERENCES users (id)
);

-- migrate:down

DROP TABLE IF EXISTS systems_users;
