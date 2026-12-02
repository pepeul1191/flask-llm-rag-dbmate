-- migrate:up

CREATE TABLE enterprises (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  ruc VARCHAR(255),
  email VARCHAR(255),
  phone VARCHAR(255),
  website_url VARCHAR(255),
  description VARCHAR(255),
  address VARCHAR(255),
  picture_url VARCHAR(255),
  district_id INTEGER,
  sector_id INTEGER,
  size_id INTEGER,
  user_id INTEGER,
  created TIMESTAMP,
  updated TIMESTAMP,
  PRIMARY KEY (id),
  FOREIGN KEY (user_id) REFERENCES users (id),
  FOREIGN KEY (district_id) REFERENCES districts (id)
);

-- migrate:down

DROP TABLE IF EXISTS enterprises;
