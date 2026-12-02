-- migrate:up

CREATE TABLE logs (
  id INTEGER NOT NULL,
  user_id INTEGER,
  description VARCHAR(255),
  created TIMESTAMP,
  PRIMARY KEY (id),
  FOREIGN KEY (user_id) REFERENCES users (id)
);

-- migrate:down

DROP TABLE IF EXISTS logs;
