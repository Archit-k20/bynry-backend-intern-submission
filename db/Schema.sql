CREATE TABLE company (
id BIGSERIAL PRIMARY KEY,
name TEXT NOT NULL
);


CREATE TABLE warehouse (
id BIGSERIAL PRIMARY KEY,
company_id BIGINT NOT NULL REFERENCES company(id) ON DELETE CASCADE,
name TEXT NOT NULL
);


CREATE TABLE product (
id BIGSERIAL PRIMARY KEY,
sku TEXT UNIQUE NOT NULL,
name TEXT NOT NULL,
price NUMERIC(12,2) NOT NULL,
is_bundle BOOLEAN DEFAULT FALSE,
reorder_threshold INT
);


CREATE TABLE inventory (
product_id BIGINT REFERENCES product(id),
warehouse_id BIGINT REFERENCES warehouse(id),
quantity BIGINT NOT NULL DEFAULT 0,
PRIMARY KEY (product_id, warehouse_id)
);


CREATE TABLE inventory_transaction (
id BIGSERIAL PRIMARY KEY,
product_id BIGINT REFERENCES product(id),
warehouse_id BIGINT REFERENCES warehouse(id),
change BIGINT NOT NULL,
resulting_quantity BIGINT NOT NULL,
transaction_type TEXT NOT NULL,
created_at TIMESTAMP DEFAULT now()
);


CREATE TABLE supplier (
id BIGSERIAL PRIMARY KEY,
name TEXT NOT NULL,
contact_email TEXT
);


CREATE TABLE supplier_product (
supplier_id BIGINT REFERENCES supplier(id),
product_id BIGINT REFERENCES product(id),
PRIMARY KEY (supplier_id, product_id)
);


CREATE TABLE bundle_component (
bundle_product_id BIGINT REFERENCES product(id),
component_product_id BIGINT REFERENCES product(id),
qty INT NOT NULL CHECK (qty > 0),
PRIMARY KEY (bundle_product_id, component_product_id)
);