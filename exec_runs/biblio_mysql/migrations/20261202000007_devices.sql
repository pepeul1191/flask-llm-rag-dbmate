-- migrate:up

CREATE TABLE devices (
  id INT NOT NULL,
  brand VARCHAR(255),
  type VARCHAR(255),
  user_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (user_id) REFERENCES users (id)
);

-- migrate:down

DROP TABLE IF EXISTS devices;
