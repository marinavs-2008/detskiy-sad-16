from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from auth import login_required, role_required
from models import Dish, Recipe, Product, db
from utils.db_utils import log_audit, calculate_dish_calories

dishes_bp = Blueprint('dishes', __name__, url_prefix='/dishes')

@dishes_bp.route('/')
@login_required
@role_required('medic')
def dish_list():
    """Список всех блюд"""
    dishes = Dish.query.order_by(Dish.name).all()
    return render_template('dishes.html', dishes=dishes)

@dishes_bp.route('/add', methods=['GET', 'POST'])
@login_required
@role_required('medic')
def add_dish():
    """Добавление нового блюда"""
    products = Product.query.order_by(Product.name).all()
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        category = request.form.get('category')
        portion_weight = float(request.form.get('portion_weight', 0))

        if not name:
            flash('Название блюда обязательно для заполнения.', 'warning')
            return render_template('dish_form.html', dish=None, products=products)

        if Dish.query.filter_by(name=name).first():
            flash('Блюдо с таким названием уже существует.', 'warning')
            return render_template('dish_form.html', dish=None, products=products)

        dish = Dish(name=name, category=category, portion_weight=portion_weight)
        db.session.add(dish)
        db.session.commit()

        # Добавляем рецептуру
        product_ids = request.form.getlist('product_id[]')
        quantities = request.form.getlist('quantity[]')
        
        for pid, qty in zip(product_ids, quantities):
            if pid and qty:
                recipe = Recipe(
                    dish_id=dish.id, 
                    product_id=int(pid), 
                    quantity=float(qty)
                )
                db.session.add(recipe)
        
        db.session.commit()
        log_audit('ADD_DISH', 'dishes', dish.id, None, f'{name} ({category}) - {portion_weight}г')
        flash(f'Блюдо "{name}" успешно добавлено.', 'success')
        return redirect(url_for('dishes.dish_list'))
    
    return render_template('dish_form.html', dish=None, products=products)

@dishes_bp.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@role_required('medic')
def edit_dish(id):
    """Редактирование блюда"""
    dish = Dish.query.get_or_404(id)
    products = Product.query.order_by(Product.name).all()
    current_recipe = Recipe.query.filter_by(dish_id=dish.id).all()
    
    if request.method == 'POST':
        old_name = dish.name
        
        dish.name = request.form.get('name', '').strip()
        dish.category = request.form.get('category')
        dish.portion_weight = float(request.form.get('portion_weight', 0))

        if not dish.name:
            flash('Название блюда обязательно для заполнения.', 'warning')
            return render_template('dish_form.html', dish=dish, products=products, current_recipe=current_recipe)

        # Обновляем рецептуру (удаляем старую и создаем новую)
        Recipe.query.filter_by(dish_id=dish.id).delete()
        
        product_ids = request.form.getlist('product_id[]')
        quantities = request.form.getlist('quantity[]')
        
        for pid, qty in zip(product_ids, quantities):
            if pid and qty:
                recipe = Recipe(
                    dish_id=dish.id, 
                    product_id=int(pid), 
                    quantity=float(qty)
                )
                db.session.add(recipe)
        
        db.session.commit()
        log_audit('EDIT_DISH', 'dishes', dish.id, old_name, dish.name)
        flash(f'Блюдо "{dish.name}" обновлено.', 'success')
        return redirect(url_for('dishes.dish_list'))
    
    return render_template('dish_form.html', dish=dish, products=products, current_recipe=current_recipe)

@dishes_bp.route('/delete/<int:id>', methods=['POST'])
@login_required
@role_required('medic')
def delete_dish(id):
    """Удаление блюда"""
    dish = Dish.query.get_or_404(id)
    
    # Проверяем, используется ли блюдо в меню
    if dish.breakfast_menus or dish.lunch_menus or dish.dinner_menus:
        flash(f'Нельзя удалить блюдо "{dish.name}", так как оно используется в меню-требованиях.', 'danger')
        return redirect(url_for('dishes.dish_list'))
    
    dish_name = dish.name
    db.session.delete(dish)
    db.session.commit()
    log_audit('DELETE_DISH', 'dishes', dish.id, dish_name, None)
    flash(f'Блюдо "{dish_name}" удалено.', 'success')
    return redirect(url_for('dishes.dish_list'))

@dishes_bp.route('/api/recipe/<int:dish_id>')
@login_required
def get_recipe(dish_id):
    """API для получения рецептуры блюда"""
    recipes = Recipe.query.filter_by(dish_id=dish_id).all()
    result = []
    for r in recipes:
        product = Product.query.get(r.product_id)
        if product:
            result.append({
                'product_id': r.product_id,
                'product_name': product.name,
                'quantity': r.quantity
            })
    return jsonify(result)

@dishes_bp.route('/api/nutrition/<int:dish_id>')
@login_required
def get_nutrition(dish_id):
    """API для получения пищевой ценности блюда"""
    nutrition = calculate_dish_calories(dish_id, 1)
    return jsonify(nutrition['per_portion'])