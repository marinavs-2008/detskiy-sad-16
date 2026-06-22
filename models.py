from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    login = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    full_name = db.Column(db.String(100))
    is_active = db.Column(db.Boolean, default=True)
    
    audit_logs = db.relationship('AuditLog', backref='user', lazy=True)

class Product(db.Model):
    __tablename__ = 'products'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    unit = db.Column(db.String(10), nullable=False)
    calories = db.Column(db.Float, nullable=False)
    proteins = db.Column(db.Float, default=0)
    fats = db.Column(db.Float, default=0)
    carbs = db.Column(db.Float, default=0)
    
    recipes = db.relationship('Recipe', backref='product', lazy=True, cascade='all, delete-orphan')
    stock_items = db.relationship('Stock', backref='product', lazy=True, uselist=False)
    write_offs = db.relationship('WriteOff', backref='product', lazy=True)

class Dish(db.Model):
    __tablename__ = 'dishes'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    category = db.Column(db.String(20), nullable=False)
    portion_weight = db.Column(db.Float, nullable=False)
    
    recipes = db.relationship('Recipe', backref='dish', lazy=True, cascade='all, delete-orphan')
    breakfast_menus = db.relationship('MenuRequest', foreign_keys='MenuRequest.breakfast_dish_id', backref='breakfast_dish', lazy=True)
    lunch_menus = db.relationship('MenuRequest', foreign_keys='MenuRequest.lunch_dish_id', backref='lunch_dish', lazy=True)
    dinner_menus = db.relationship('MenuRequest', foreign_keys='MenuRequest.dinner_dish_id', backref='dinner_dish', lazy=True)

class Recipe(db.Model):
    __tablename__ = 'recipes'
    id = db.Column(db.Integer, primary_key=True)
    dish_id = db.Column(db.Integer, db.ForeignKey('dishes.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    quantity = db.Column(db.Float, nullable=False)

class Stock(db.Model):
    __tablename__ = 'stock'
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), unique=True, nullable=False)
    quantity = db.Column(db.Float, default=0)

class MenuRequest(db.Model):
    __tablename__ = 'menu_requests'
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, default=datetime.now().date)
    group_name = db.Column(db.String(20), nullable=False)
    children_count = db.Column(db.Integer, nullable=False)
    breakfast_dish_id = db.Column(db.Integer, db.ForeignKey('dishes.id'))
    lunch_dish_id = db.Column(db.Integer, db.ForeignKey('dishes.id'))
    dinner_dish_id = db.Column(db.Integer, db.ForeignKey('dishes.id'))
    created_at = db.Column(db.DateTime, default=datetime.now)
    
    write_offs = db.relationship('WriteOff', backref='menu', lazy=True, cascade='all, delete-orphan')

class WriteOff(db.Model):
    __tablename__ = 'write_offs'
    id = db.Column(db.Integer, primary_key=True)
    menu_id = db.Column(db.Integer, db.ForeignKey('menu_requests.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    quantity = db.Column(db.Float, nullable=False)

class AuditLog(db.Model):
    __tablename__ = 'audit_log'
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.now)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    action = db.Column(db.String(100), nullable=False)
    table_name = db.Column(db.String(50))
    record_id = db.Column(db.Integer)
    old_value = db.Column(db.Text)
    new_value = db.Column(db.Text)