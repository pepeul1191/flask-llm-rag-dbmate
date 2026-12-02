-- migrate:up

CREATE TABLE products (
  id INTEGER NOT NULL,
  product_name VARCHAR(255),
  supplier_id INTEGER,
  category_id INTEGER,
  quantity_per_unit VARCHAR(255),
  unit_price DECIMAL(10,2),
  units_in_stock INTEGER,
  units_on_order INTEGER,
  reorder_level INTEGER,
  discontinued BOOLEAN,
  PRIMARY KEY (id),
  FOREIGN KEY (supplier_id) REFERENCES suppliers (id),
  FOREIGN KEY (category_id) REFERENCES categories (id)
);

-- migrate:down

DROP TABLE IF EXISTS products;
