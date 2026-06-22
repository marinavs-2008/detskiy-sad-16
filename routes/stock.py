from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from auth import login_required, role_required
from models import Product, Stock, db
from utils.db_utils import log_audit, update_stock, get_stock_balance

stock_bp = Blueprint('stock', __name__, url_prefix='/stock')

@stock_bp.route('/')
@login_required
@role_required('medic')
def stock_list():
    """Просмотр остатков на складе"""
    stock_items = Stock.query.all()
    stock_data = []
    for item in stock_items:
        product = Product.query.get(item.product_id)
        if product:
            stock_data.append({
                'product': product,
                'quantity': item.quantity
            })
    return render_template('stock.html', stock_data=stock_data)

@stock_bp.route('/add', methods=['GET', 'POST'])
@login_required
@role_required('medic')
def add_stock():
    """Приход продуктов на склад"""
    products = Product.query.order_by(Product.name).all()
    
    if request.method == 'POST':
        product_id = int(request.form.get('product_id'))
        quantity = float(request.form.get('quantity', 0))
        price = float(request.form.get('price', 0))
        
        if quantity <= 0:
            flash('Количество должно быть больше нуля.', 'warning')
            return redirect(url_for('stock.add_stock'))
        
        product = Product.query.get(product_id)
        if not product:
            flash('Выбранный продукт не найден.', 'danger')
            return redirect(url_for('stock.add_stock'))
        
        # Обновляем остаток
        update_stock(product_id, quantity)
        
        log_audit('STOCK_ADD', 'stock', product_id, None, 
                  f'{product.name} +{quantity} {product.unit} по цене {price} руб.')
        flash(f'Поступление "{product.name}" {quantity} {product.unit} зарегистрировано.', 'success')
        return redirect(url_for('stock.stock_list'))
    
    return render_template('stock_add.html', products=products)

@stock_bp.route('/writeoff', methods=['POST'])
@login_required
@role_required('medic')
def write_off_product():
    """Ручное списание продуктов (для порчи и т.д.)"""
    product_id = int(request.form.get('product_id'))
    quantity = float(request.form.get('quantity', 0))
    reason = request.form.get('reason', 'Списание')
    
    if quantity <= 0:
        flash('Количество должно быть больше нуля.', 'warning')
        return redirect(url_for('stock.stock_list'))
    
    stock_item = Stock.query.filter_by(product_id=product_id).first()
    if not stock_item or stock_item.quantity < quantity:
        flash('Недостаточно продуктов на складе для списания.', 'danger')
        return redirect(url_for('stock.stock_list'))
    
    product = Product.query.get(product_id)
    update_stock(product_id, -quantity)
    
    log_audit('STOCK_WRITEOFF', 'stock', product_id, 
              f'{product.name} было {stock_item.quantity + quantity}', 
              f'Списано {quantity} по причине: {reason}')
    flash(f'Списание "{product.name}" {quantity} {product.unit} выполнено.', 'success')
    return redirect(url_for('stock.stock_list'))

@stock_bp.route('/api/balance/<int:product_id>')
@login_required
def get_balance(product_id):
    """API для получения остатка продукта"""
    stock_item = Stock.query.filter_by(product_id=product_id).first()
    balance = stock_item.quantity if stock_item else 0
    return jsonify({'balance': balance})