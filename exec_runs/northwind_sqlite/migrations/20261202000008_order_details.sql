-- migrate:up

CREATE TABLE order_details (
  id INTEGER NOT NULL,
  order_id INTEGER,
  product_id INTEGER,
  unit_price DECIMAL(10,2),
  quantity INTEGER,
  discount DECIMAL(10,2),
  PRIMARY KEY (id),
  FOREIGN KEY (order_id) REFERENCES orders (id),
  FOREIGN KEY (product_id) REFERENCES products (id)
);

-- migrate:down

DROP TABLE IF EXISTS order_details;
