from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from auth import login_required, role_required
from models import db, Dish, Recipe, Product, MenuRequest, WriteOff, Stock
from utils.db_utils import log_audit, update_stock, get_stock_balance, calculate_dish_calories
from datetime import datetime
from sqlalchemy import func

menu_bp = Blueprint('menu', __name__, url_prefix='/menu')

@menu_bp.route('/create', methods=['GET', 'POST'])
@login_required
@role_required('medic')
def create_menu():
    """Создание меню-требования"""
    breakfast_dishes = Dish.query.filter_by(category='breakfast').order_by(Dish.name).all()
    lunch_dishes = Dish.query.filter_by(category='lunch').order_by(Dish.name).all()
    dinner_dishes = Dish.query.filter_by(category='dinner').order_by(Dish.name).all()
    groups = ['1-3 года', '3-7 лет']
    today = datetime.now().date()
    
    if request.method == 'POST':
        date_str = request.form.get('date')
        group_name = request.form.get('group_name')
        children_count = int(request.form.get('children_count', 0))
        breakfast_id = request.form.get('breakfast_dish_id')
        lunch_id = request.form.get('lunch_dish_id')
        dinner_id = request.form.get('dinner_dish_id')
        
        # Проверка на пустые блюда
        if not breakfast_id or not lunch_id or not dinner_id:
            flash('Пожалуйста, выберите блюда на завтрак, обед и полдник.', 'warning')
            return render_template('menu_create.html', 
                                 breakfast_dishes=breakfast_dishes,
                                 lunch_dishes=lunch_dishes,
                                 dinner_dishes=dinner_dishes,
                                 groups=groups,
                                 today=today)
        
        if children_count <= 0:
            flash('Количество детей должно быть больше нуля.', 'warning')
            return render_template('menu_create.html', 
                                 breakfast_dishes=breakfast_dishes,
                                 lunch_dishes=lunch_dishes,
                                 dinner_dishes=dinner_dishes,
                                 groups=groups,
                                 today=today)

        # Создаем меню
        menu = MenuRequest(
            date=datetime.strptime(date_str, '%Y-%m-%d'),
            group_name=group_name,
            children_count=children_count,
            breakfast_dish_id=int(breakfast_id),
            lunch_dish_id=int(lunch_id),
            dinner_dish_id=int(dinner_id)
        )
        db.session.add(menu)
        db.session.commit()
        
        # --- Рассчитываем списание продуктов ---
        dish_ids = [int(breakfast_id), int(lunch_id), int(dinner_id)]
        product_totals = {}
        
        for dish_id in dish_ids:
            recipes = Recipe.query.filter_by(dish_id=dish_id).all()
            for recipe in recipes:
                if recipe.product_id in product_totals:
                    product_totals[recipe.product_id] += recipe.quantity * children_count
                else:
                    product_totals[recipe.product_id] = recipe.quantity * children_count
        
        # Проверяем остатки и списываем
        stock_balance = get_stock_balance()
        insufficient_products = []
        
        for product_id, quantity_needed in product_totals.items():
            current_stock = stock_balance.get(product_id, 0)
            if current_stock < quantity_needed:
                product = Product.query.get(product_id)
                insufficient_products.append({
                    'name': product.name,
                    'needed': quantity_needed,
                    'available': current_stock
                })
        
        if insufficient_products:
            db.session.rollback()
            error_msg = 'Недостаточно продуктов на складе:\n'
            for item in insufficient_products:
                error_msg += f'- {item["name"]}: необходимо {item["needed"]:.2f}г, в наличии {item["available"]:.2f}г\n'
            flash(error_msg, 'danger')
            return render_template('menu_create.html', 
                                 breakfast_dishes=breakfast_dishes,
                                 lunch_dishes=lunch_dishes,
                                 dinner_dishes=dinner_dishes,
                                 groups=groups,
                                 today=today)
        
        # Выполняем списание
        for product_id, quantity_needed in product_totals.items():
            write_off = WriteOff(
                menu_id=menu.id, 
                product_id=product_id, 
                quantity=quantity_needed
            )
            db.session.add(write_off)
            update_stock(product_id, -quantity_needed)
        
        db.session.commit()
        log_audit('CREATE_MENU', 'menu_requests', menu.id, None, 
                  f'{group_name} на {date_str}, детей: {children_count}')
        flash('Меню-требование успешно создано!', 'success')
        return redirect(url_for('menu.view_menu', menu_id=menu.id))
    
    return render_template('menu_create.html', 
                         breakfast_dishes=breakfast_dishes,
                         lunch_dishes=lunch_dishes,
                         dinner_dishes=dinner_dishes,
                         groups=groups,
                         today=today)

@menu_bp.route('/view/<int:menu_id>')
@login_required
def view_menu(menu_id):
    """Просмотр созданного меню-требования"""
    menu = MenuRequest.query.get_or_404(menu_id)
    breakfast = Dish.query.get(menu.breakfast_dish_id)
    lunch = Dish.query.get(menu.lunch_dish_id)
    dinner = Dish.query.get(menu.dinner_dish_id)
    
    # Получаем детали списания
    write_offs = WriteOff.query.filter_by(menu_id=menu_id).all()
    write_off_details = []
    for wo in write_offs:
        product = Product.query.get(wo.product_id)
        if product:
            write_off_details.append({
                'product': product,
                'quantity': wo.quantity
            })
    
    # Рассчитываем калорийность
    calories_data = {}
    if breakfast:
        calories_data['breakfast'] = calculate_dish_calories(breakfast.id, menu.children_count)
    if lunch:
        calories_data['lunch'] = calculate_dish_calories(lunch.id, menu.children_count)
    if dinner:
        calories_data['dinner'] = calculate_dish_calories(dinner.id, menu.children_count)
    
    return render_template('menu_view.html', 
                         menu=menu, 
                         breakfast=breakfast, 
                         lunch=lunch, 
                         dinner=dinner, 
                         write_offs=write_off_details,
                         calories=calories_data)

@menu_bp.route('/copy/<int:menu_id>', methods=['POST'])
@login_required
@role_required('medic')
def copy_menu(menu_id):
    """Копирование меню с предыдущего дня"""
    source_menu = MenuRequest.query.get_or_404(menu_id)
    date_str = request.form.get('date', source_menu.date.strftime('%Y-%m-%d'))
    
    # Создаем новое меню с теми же блюдами
    new_menu = MenuRequest(
        date=datetime.strptime(date_str, '%Y-%m-%d'),
        group_name=source_menu.group_name,
        children_count=source_menu.children_count,
        breakfast_dish_id=source_menu.breakfast_dish_id,
        lunch_dish_id=source_menu.lunch_dish_id,
        dinner_dish_id=source_menu.dinner_dish_id
    )
    db.session.add(new_menu)
    db.session.commit()
    
    log_audit('COPY_MENU', 'menu_requests', new_menu.id, source_menu.id, 
              f'Скопировано с {source_menu.date}')
    flash('Меню скопировано на выбранную дату.', 'success')
    return redirect(url_for('menu.view_menu', menu_id=new_menu.id))

@menu_bp.route('/list')
@login_required
def list_menus():
    """Список всех меню-требований"""
    date_filter = request.args.get('date')
    query = MenuRequest.query
    
    if date_filter:
        try:
            filter_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
            query = query.filter_by(date=filter_date)
        except ValueError:
            pass
    
    menus = query.order_by(MenuRequest.date.desc()).all()
    return render_template('menu_list.html', menus=menus)

@menu_bp.route('/teacher_menu')
@login_required
@role_required('teacher')
def teacher_menu():
    """Просмотр меню для воспитателя (скрыты медицинские данные)"""
    today = datetime.now().date()
    menus = MenuRequest.query.filter_by(date=today).all()
    
    menu_data = []
    for menu in menus:
        breakfast = Dish.query.get(menu.breakfast_dish_id)
        lunch = Dish.query.get(menu.lunch_dish_id)
        dinner = Dish.query.get(menu.dinner_dish_id)
        menu_data.append({
            'group': menu.group_name,
            'breakfast': breakfast.name if breakfast else 'Не указано',
            'lunch': lunch.name if lunch else 'Не указано',
            'dinner': dinner.name if dinner else 'Не указано'
        })
    
    return render_template('teacher_menu.html', menus=menu_data, today=today)