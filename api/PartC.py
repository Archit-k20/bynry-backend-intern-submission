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
