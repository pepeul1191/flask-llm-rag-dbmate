-- migrate:up

CREATE TABLE devices (
  id INTEGER NOT NULL,
  brand VARCHAR(255),
  type VARCHAR(255),
  user_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (user_id) REFERENCES users (id)
);

-- migrate:down

DROP TABLE IF EXISTS devices;
