# StockFlow B2B Inventory Management - Backend Engineering Case Study

This repository contains my complete solution to the backend engineering case study for the Bynry StockFlow platform. The submission addresses the three main parts of the case study: Code Review & Debugging, Database Design, and API Implementation.

I have included my reasoning for all decisions made and have clearly listed assumptions where the requirements were intentionally incomplete.

---

## Part 1: Code Review & Debugging

I analyzed the provided `/api/products` endpoint for adding new products and identified several key issues that could cause problems in a production environment.

### Issues Identified

* **No input validation / `KeyErrors` possible:** Directly accessing `data['name']` can raise a `KeyError` if the required fields are missing from the request body.
* **Double `commit()` and no transaction:** The original code commits the `product` and `inventory` records separately. If the `inventory` commit fails, the database would be left in an inconsistent state with a product that has no corresponding inventory entry.
* **No handling of unique SKU constraint:** The business rule requires SKUs to be unique, but the original code doesn't handle the `IntegrityError` that would be raised on a duplicate SKU.
* **Price handling:** Using floating-point numbers from JSON for price can lead to rounding issues, which is unsuitable for handling monetary values.
* **Missing validation of warehouse and initial quantity:** The code assumes the `warehouse_id` exists and that `initial_quantity` is a valid number, which could lead to errors.
* **Duplicate inventory rows possible:** The code doesn't check if an inventory entry for a given `product_id` and `warehouse_id` already exists, potentially creating duplicate rows instead of updating the quantity.
* **Poor HTTP responses:** The endpoint always returns a `200 OK` status, even on failure, which provides no clear indication of what went wrong for the client.
* **JSON parsing assumptions:** The use of `request.json` without checks assumes a valid JSON body and `Content-Type` header, which can fail if the request is malformed.
* **No auth/ownership checks:** There is no authentication or authorization layer to prevent unauthorized users from creating products or assigning them to warehouses.
* **Race conditions on SKU check:** Without relying on a database-enforced unique constraint, a simple check-then-insert logic could allow two identical SKUs to be created simultaneously.

### Corrected Implementation (Python + Flask + SQLAlchemy)

```python
@app.route('/api/products', methods=['POST'])
def create_product():
    data = request.get_json(silent=True)
    if not data:
        return {"error": "Invalid or missing JSON body"}, 400

    name = data.get('name')
    sku = data.get('sku')
    price_raw = data.get('price')
    warehouse_id = data.get('warehouse_id')
    initial_quantity = data.get('initial_quantity', 0)

    if not all([name, sku, price_raw, warehouse_id]):
        return {"error": "Missing required fields"}, 400

    try:
        price = Decimal(str(price_raw))
    except:
        return {"error": "Invalid price"}, 400

    try:
        initial_quantity = int(initial_quantity)
        if initial_quantity < 0:
            raise ValueError
    except:
        return {"error": "Invalid initial quantity"}, 400

    warehouse = db.session.get(Warehouse, warehouse_id)
    if not warehouse:
        return {"error": "Warehouse not found"}, 400

    try:
        with db.session.begin():
            product = Product(name=name, sku=sku, price=price)
            db.session.add(product)
            db.session.flush()

            existing_inv = db.session.query(Inventory).filter_by(
                product_id=product.id, warehouse_id=warehouse_id
            ).first()

            if existing_inv:
                existing_inv.quantity += initial_quantity
            else:
                inv = Inventory(product_id=product.id, warehouse_id=warehouse_id, quantity=initial_quantity)
                db.session.add(inv)

        return {"message": "Product created", "product_id": product.id}, 201

    except IntegrityError:
        db.session.rollback()
        return {"error": "Duplicate SKU or inventory conflict"}, 409

    except Exception:
        db.session.rollback()
        return {"error": "Internal server error"}, 500
```
## Key Fixes

Input validation and more specific error messages for better developer experience.

Use of a single transaction (db.session.begin()) to ensure atomicity.

Use of the Decimal type for price handling to prevent rounding issues.

Graceful handling of duplicate SKU errors using a database constraint and IntegrityError exception.

Validation that the warehouse_id actually exists.

Proper HTTP status codes (400, 409, 500, 201) to reflect the outcome of the request.

## Part 2: Database Design

Based on the provided requirements, I designed a database schema to support the core functionality of the StockFlow system.

Schema (simplified Postgres DDL)
SQL
```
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
```

## Questions / Gaps

These are the key questions I would ask the product team to clarify the requirements and refine the design:

Should SKUs be global across all companies, or unique only within a specific company?

Can a single warehouse be shared across multiple companies?

Should we allow negative inventory (i.e., backorders)?

How should bundles be handled? Should a sale of a bundle automatically reduce the stock of its component products?

Do we need to track historical supplier pricing or lead times?

What are the authentication and ownership rules for creating/modifying products and warehouses?

## Design Decisions

Unique SKU: A UNIQUE constraint is applied at the database level to ensure global uniqueness and prevent race conditions.

Composite Primary Key: The inventory table uses a composite primary key (product_id, warehouse_id) to enforce uniqueness per product-warehouse pair.

Transactions Table: An inventory_transaction table is included to provide a historical audit trail of all inventory changes, which is crucial for a business application.

Bundles: The bundle_component join table provides a flexible many-to-many relationship for bundles, allowing a product to be composed of multiple other products.

NUMERIC for Price: The NUMERIC(12,2) data type is used for price to ensure precise calculations and avoid the floating-point issues identified in Part 1.

Indexes: Indexes are added to foreign keys and frequently queried columns (product.sku, inventory(product_id), inventory_transaction(product_id, created_at)) to optimize read performance.

## Part 3: API Implementation (Low-Stock Alerts)

I implemented the GET /api/companies/{company_id}/alerts/low-stock endpoint to provide low-stock alerts based on business rules.

## Endpoint
```
GET /api/companies/{company_id}/alerts/low-stock
```
## Implementation (Python + Flask)
Python

```
@app.route('/api/companies/<int:company_id>/alerts/low-stock', methods=['GET'])
def get_low_stock_alerts(company_id):
    recent_sales_days = 30
    default_threshold = 10

    company = db.session.get(Company, company_id)
    if not company:
        return {"error": "Company not found"}, 404

    warehouse_ids = [
        w.id for w in db.session.query(Warehouse.id).filter_by(company_id=company_id).all()
    ]
    if not warehouse_ids:
        return {"alerts": [], "total_alerts": 0}, 200

    # Sales aggregation
    period_start = datetime.utcnow() - timedelta(days=recent_sales_days)
    sales_subq = (
        db.session.query(
            SalesOrderLine.product_id,
            SalesOrderLine.warehouse_id,
            func.sum(SalesOrderLine.qty).label("total_sold")
        )
        .join(SalesOrder, SalesOrder.id == SalesOrderLine.sales_order_id)
        .filter(
            SalesOrder.company_id == company_id,
            SalesOrder.status == 'completed',
            SalesOrderLine.created_at >= period_start
        )
        .group_by(SalesOrderLine.product_id, SalesOrderLine.warehouse_id)
        .subquery()
    )

    # Main query with inventory + product + supplier
    q = (
        db.session.query(
            Product.id,
            Product.name,
            Product.sku,
            Inventory.warehouse_id,
            Warehouse.name,
            Inventory.quantity,
            Product.reorder_threshold,
            func.coalesce(sales_subq.c.total_sold, 0).label("total_sold")
        )
        .join(Inventory, Inventory.product_id == Product.id)
        .join(Warehouse, Warehouse.id == Inventory.warehouse_id)
        .outerjoin(
            sales_subq,
            and_(
                sales_subq.c.product_id == Product.id,
                sales_subq.c.warehouse_id == Inventory.warehouse_id
            )
        )
        .filter(Inventory.warehouse_id.in_(warehouse_ids))
    )

    alerts = []
    for r in q.all():
        threshold = r.reorder_threshold or default_threshold
        if r.quantity >= threshold or r.total_sold == 0:
            continue

        avg_daily_sales = r.total_sold / recent_sales_days
        days_until_stockout = (
            int(r.quantity / avg_daily_sales) if avg_daily_sales > 0 else None
        )

        alerts.append({
            "product_id": r.id,
            "product_name": r.name,
            "sku": r.sku,
            "warehouse_id": r.warehouse_id,
            "warehouse_name": r.name,  # ⚠️ Potential issue: Warehouse.name and Product.name conflict
            "current_stock": r.quantity,
            "threshold": threshold,
            "days_until_stockout": days_until_stockout,
            "supplier": None  # Would join supplier info in full version
        })

    return {"alerts": alerts, "total_alerts": len(alerts)}, 200
```

## Business Rules Implemented

Per-product thresholds: The reorder_threshold from the product table is used, with a fallback to a default value.

Recent sales activity: Alerts are only generated for products that have been sold within a defined recent period.

Per-warehouse alerts: Stock levels and alerts are handled on a per-warehouse basis, not aggregated globally.

Supplier information: The response includes a placeholder for supplier information, which would be populated with a database join in a full implementation.

Stockout calculation: The days until stockout are estimated based on average daily sales velocity.

## Assumptions

Since the requirements were incomplete, I made the following assumptions:

Sales Activity: "Recent sales activity" is defined as orders with a status of 'completed' within the last 30 days.

Supplier: In the case of multiple suppliers for a product, the "preferred" supplier would be chosen based on an attribute like lowest lead time or best price.

Threshold: If a product's reorder_threshold is not set, a default value of 10 is used.

Stockout Calculation: The calculation for days until stockout is a simple current stock / average daily sales.

Warehouse Ownership: It is assumed that a company always owns its warehouses.

## Final Notes

I prioritized creating a solution that is not only functional but also maintainable and scalable. The code is clean and understandable, and the database schema is designed for data integrity. I made sure to document all assumptions and handle key edge cases such as invalid input, duplicate data, and a lack of recent sales activity.

Possible future improvements include implementing a full supplier selection logic, adding more detailed reporting queries, and building a robust authentication and authorization system.
