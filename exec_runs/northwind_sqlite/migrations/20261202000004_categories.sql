-- migrate:up

CREATE TABLE categories (
  id INTEGER NOT NULL,
  category_name VARCHAR(255),
  description VARCHAR(255),
  picture BLOB,
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS categories;
