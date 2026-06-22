from models import Product, Stock, AuditLog, db
from flask import session
from datetime import datetime
import json

def get_current_user_id():
    """Получить ID текущего пользователя из сессии"""
    return session.get('user_id')

def log_audit(action, table_name=None, record_id=None, old_value=None, new_value=None):
    """Запись события в журнал аудита"""
    log_entry = AuditLog(
        user_id=get_current_user_id(),
        action=action,
        table_name=table_name,
        record_id=record_id,
        old_value=json.dumps(old_value) if old_value and not isinstance(old_value, str) else old_value,
        new_value=json.dumps(new_value) if new_value and not isinstance(new_value, str) else new_value,
        timestamp=datetime.now()
    )
    db.session.add(log_entry)
    db.session.commit()

def get_stock_balance():
    """Получить текущие остатки продуктов на складе"""
    stock = Stock.query.all()
    balance = {item.product_id: item.quantity for item in stock}
    return balance

def update_stock(product_id, quantity_change):
    """Обновить остаток продукта на складе"""
    stock_item = Stock.query.filter_by(product_id=product_id).first()
    if stock_item:
        stock_item.quantity += quantity_change
    else:
        stock_item = Stock(product_id=product_id, quantity=quantity_change)
        db.session.add(stock_item)
    db.session.commit()
    return stock_item

def check_stock_sufficient(product_id, needed_quantity):
    """Проверить, достаточно ли продукта на складе"""
    stock_item = Stock.query.filter_by(product_id=product_id).first()
    if not stock_item:
        return False
    return stock_item.quantity >= needed_quantity

def get_product_name(product_id):
    """Получить название продукта по его ID"""
    product = Product.query.get(product_id)
    return product.name if product else 'Неизвестный продукт'

def calculate_dish_calories(dish_id, portions=1):
    """Рассчитать калорийность блюда на указанное количество порций"""
    from models import Recipe, Product
    recipes = Recipe.query.filter_by(dish_id=dish_id).all()
    total_calories = 0
    total_proteins = 0
    total_fats = 0
    total_carbs = 0
    
    for recipe in recipes:
        product = Product.query.get(recipe.product_id)
        if product:
            # Расчет на 100г продукта * количество в граммах / 100
            factor = recipe.quantity / 100
            total_calories += product.calories * factor
            total_proteins += (product.proteins or 0) * factor
            total_fats += (product.fats or 0) * factor
            total_carbs += (product.carbs or 0) * factor
    
    return {
        'calories': total_calories * portions,
        'proteins': total_proteins * portions,
        'fats': total_fats * portions,
        'carbs': total_carbs * portions,
        'per_portion': {
            'calories': total_calories,
            'proteins': total_proteins,
            'fats': total_fats,
            'carbs': total_carbs
        }
    }