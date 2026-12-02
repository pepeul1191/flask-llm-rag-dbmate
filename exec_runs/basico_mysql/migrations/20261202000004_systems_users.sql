-- migrate:up

CREATE TABLE systems_users (
  id INT NOT NULL,
  system_id INT,
  user_id INT,
  created TIMESTAMP,
  PRIMARY KEY (id),
  FOREIGN KEY (user_id) REFERENCES users (id),
  FOREIGN KEY (system_id) REFERENCES systems (id),
  FOREIGN KEY (user_id) REFERENCES users (id)
);

-- migrate:down

DROP TABLE IF EXISTS systems_users;
