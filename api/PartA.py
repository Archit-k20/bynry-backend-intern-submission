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
                inv = Inventory(
                    product_id=product.id,
                    warehouse_id=warehouse_id,
                    quantity=initial_quantity
                )
                db.session.add(inv)

        return {"message": "Product created", "product_id": product.id}, 201

    except IntegrityError:
        db.session.rollback()
        return {"error": "Duplicate SKU or inventory conflict"}, 409
    except Exception:
        db.session.rollback()
        return {"error": "Internal server error"}, 500
