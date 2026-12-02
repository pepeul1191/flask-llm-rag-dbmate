-- migrate:up

CREATE TABLE orders (
  id INTEGER NOT NULL,
  customer_id INTEGER,
  employee_id INTEGER,
  shipper_id INTEGER,
  order_date TIMESTAMP,
  required_date TIMESTAMP,
  shipped_date TIMESTAMP,
  freight DECIMAL(10,2),
  ship_name VARCHAR(255),
  ship_address VARCHAR(255),
  ship_city VARCHAR(255),
  ship_region VARCHAR(255),
  ship_postal_code VARCHAR(255),
  ship_country VARCHAR(255),
  PRIMARY KEY (id),
  FOREIGN KEY (customer_id) REFERENCES customers (id),
  FOREIGN KEY (employee_id) REFERENCES employees (id),
  FOREIGN KEY (shipper_id) REFERENCES shippers (id)
);

-- migrate:down

DROP TABLE IF EXISTS orders;
