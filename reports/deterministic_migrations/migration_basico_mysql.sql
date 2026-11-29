-- migrate:up

CREATE TABLE users (
  id INT NOT NULL,
  username VARCHAR(255),
  password VARCHAR(255),
  activation_key VARCHAR(255),
  reset_key VARCHAR(255),
  email VARCHAR(255),
  activated BOOLEAN,
  created TIMESTAMP,
  updated TIMESTAMP,
  PRIMARY KEY (id)
);

CREATE TABLE systems (
  id INT NOT NULL,
  name VARCHAR(255),
  description VARCHAR(255),
  repository VARCHAR(255),
  created TIMESTAMP,
  updated TIMESTAMP,
  PRIMARY KEY (id)
);

CREATE TABLE roles (
  id INT NOT NULL,
  name VARCHAR(255),
  created TIMESTAMP,
  updated TIMESTAMP,
  system_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (system_id) REFERENCES systems (id)
);

CREATE TABLE systems_users (
  id INT NOT NULL,
  system_id INT,
  user_id INT,
  created TIMESTAMP,
  PRIMARY KEY (id),
  FOREIGN KEY (user_id) REFERENCES users (id),
  FOREIGN KEY (system_id) REFERENCES systems (id),
  FOREIGN KEY (user_id) REFERENCES users (id)
);

CREATE TABLE permissions (
  id INT NOT NULL,
  name VARCHAR(255),
  created TIMESTAMP,
  updated TIMESTAMP,
  role_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (role_id) REFERENCES roles (id),
  FOREIGN KEY (role_id) REFERENCES roles (id)
);

CREATE TABLE systems_users_permissions (
  id INT NOT NULL,
  system_id INT,
  user_id INT,
  permission_id INT,
  created TIMESTAMP,
  PRIMARY KEY (id),
  FOREIGN KEY (system_id) REFERENCES systems (id),
  FOREIGN KEY (user_id) REFERENCES users (id),
  FOREIGN KEY (permission_id) REFERENCES permissions (id)
);

-- migrate:down

DROP TABLE IF EXISTS systems_users_permissions;
DROP TABLE IF EXISTS permissions;
DROP TABLE IF EXISTS systems_users;
DROP TABLE IF EXISTS roles;
DROP TABLE IF EXISTS systems;
DROP TABLE IF EXISTS users;
