-- migrate:up

CREATE TABLE customers (
  id INTEGER NOT NULL,
  company_name VARCHAR(255),
  contact_name VARCHAR(255),
  contact_title VARCHAR(255),
  address VARCHAR(255),
  city VARCHAR(255),
  region VARCHAR(255),
  postal_code VARCHAR(255),
  country VARCHAR(255),
  phone VARCHAR(255),
  fax VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE employees (
  id INTEGER NOT NULL,
  last_name VARCHAR(255),
  first_name VARCHAR(255),
  title VARCHAR(255),
  title_of_courtesy VARCHAR(255),
  birth_date DATE,
  hire_date DATE,
  address VARCHAR(255),
  city VARCHAR(255),
  region VARCHAR(255),
  postal_code VARCHAR(255),
  country VARCHAR(255),
  home_phone VARCHAR(255),
  extension VARCHAR(255),
  notes VARCHAR(255),
  reports_to_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (reports_to_id) REFERENCES employees (id)
);

CREATE TABLE suppliers (
  id INTEGER NOT NULL,
  company_name VARCHAR(255),
  contact_name VARCHAR(255),
  contact_title VARCHAR(255),
  address VARCHAR(255),
  city VARCHAR(255),
  region VARCHAR(255),
  postal_code VARCHAR(255),
  country VARCHAR(255),
  phone VARCHAR(255),
  fax VARCHAR(255),
  homepage VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE categories (
  id INTEGER NOT NULL,
  category_name VARCHAR(255),
  description VARCHAR(255),
  picture BLOB,
  PRIMARY KEY (id)
);

CREATE TABLE shippers (
  id INTEGER NOT NULL,
  company_name VARCHAR(255),
  phone VARCHAR(255),
  PRIMARY KEY (id)
);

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
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS shippers;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS suppliers;
DROP TABLE IF EXISTS employees;
DROP TABLE IF EXISTS customers;
