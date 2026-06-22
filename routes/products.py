from flask import Blueprint, render_template, request, redirect, url_for, flash
from auth import login_required, role_required
from models import Product, db
from utils.db_utils import log_audit

products_bp = Blueprint('products', __name__, url_prefix='/products')

@products_bp.route('/')
@login_required
@role_required('medic')
def product_list():
    """Список всех продуктов"""
    products = Product.query.order_by(Product.name).all()
    return render_template('products.html', products=products)

@products_bp.route('/add', methods=['GET', 'POST'])
@login_required
@role_required('medic')
def add_product():
    """Добавление нового продукта"""
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        unit = request.form.get('unit', '').strip()
        calories = float(request.form.get('calories', 0))
        proteins = float(request.form.get('proteins', 0) or 0)
        fats = float(request.form.get('fats', 0) or 0)
        carbs = float(request.form.get('carbs', 0) or 0)

        if not name:
            flash('Название продукта обязательно для заполнения.', 'warning')
            return render_template('product_form.html', product=None)

        if Product.query.filter_by(name=name).first():
            flash('Продукт с таким названием уже существует.', 'warning')
            return render_template('product_form.html', product=None)

        product = Product(
            name=name, 
            unit=unit, 
            calories=calories, 
            proteins=proteins, 
            fats=fats, 
            carbs=carbs
        )
        db.session.add(product)
        db.session.commit()
        log_audit('ADD_PRODUCT', 'products', product.id, None, f'{name} ({unit}) - {calories} ккал')
        flash(f'Продукт "{name}" успешно добавлен.', 'success')
        return redirect(url_for('products.product_list'))
    
    return render_template('product_form.html', product=None)

@products_bp.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@role_required('medic')
def edit_product(id):
    """Редактирование продукта"""
    product = Product.query.get_or_404(id)
    
    if request.method == 'POST':
        old_name = product.name
        old_calories = product.calories
        
        product.name = request.form.get('name', '').strip()
        product.unit = request.form.get('unit', '').strip()
        product.calories = float(request.form.get('calories', 0))
        product.proteins = float(request.form.get('proteins', 0) or 0)
        product.fats = float(request.form.get('fats', 0) or 0)
        product.carbs = float(request.form.get('carbs', 0) or 0)

        if not product.name:
            flash('Название продукта обязательно для заполнения.', 'warning')
            return render_template('product_form.html', product=product)

        db.session.commit()
        log_audit('EDIT_PRODUCT', 'products', product.id, 
                  f'{old_name} ({old_calories} ккал)', 
                  f'{product.name} ({product.calories} ккал)')
        flash(f'Продукт "{product.name}" обновлен.', 'success')
        return redirect(url_for('products.product_list'))
    
    return render_template('product_form.html', product=product)

@products_bp.route('/delete/<int:id>', methods=['POST'])
@login_required
@role_required('medic')
def delete_product(id):
    """Удаление продукта"""
    product = Product.query.get_or_404(id)
    
    # Проверяем, используется ли продукт в рецептурах или списаниях
    if product.recipes or product.write_offs:
        flash(f'Нельзя удалить продукт "{product.name}", так как он используется в блюдах или списаниях.', 'danger')
        return redirect(url_for('products.product_list'))
    
    product_name = product.name
    db.session.delete(product)
    db.session.commit()
    log_audit('DELETE_PRODUCT', 'products', product.id, product_name, None)
    flash(f'Продукт "{product_name}" удален.', 'success')
    return redirect(url_for('products.product_list'))