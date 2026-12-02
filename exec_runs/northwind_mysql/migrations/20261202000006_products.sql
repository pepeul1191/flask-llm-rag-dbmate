-- migrate:up

CREATE TABLE products (
  id INT NOT NULL,
  product_name VARCHAR(255),
  supplier_id INT,
  category_id INT,
  quantity_per_unit VARCHAR(255),
  unit_price DECIMAL(10,2),
  units_in_stock INT,
  units_on_order INT,
  reorder_level INT,
  discontinued BOOLEAN,
  PRIMARY KEY (id),
  FOREIGN KEY (supplier_id) REFERENCES suppliers (id),
  FOREIGN KEY (category_id) REFERENCES categories (id)
);

-- migrate:down

DROP TABLE IF EXISTS products;
