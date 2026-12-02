-- migrate:up

CREATE TABLE shippers (
  id INT NOT NULL,
  company_name VARCHAR(255),
  phone VARCHAR(255),
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS shippers;
