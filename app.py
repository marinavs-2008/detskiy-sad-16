from flask import Flask, render_template, request, redirect, url_for, session, flash
from models import db, User
from auth import hash_password, login_required
from routes.products import products_bp
from routes.dishes import dishes_bp
from routes.stock import stock_bp
from routes.menu import menu_bp
from routes.reports import reports_bp
from routes.audit import audit_bp
from routes.users import users_bp  # <-- ДОБАВЛЕНО
import os
from datetime import datetime
from utils.db_utils import log_audit

app = Flask(__name__)
app.secret_key = 'your-super-secret-key-change-this-12345'

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///nutrition.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

# Регистрация блюпринтов
app.register_blueprint(products_bp)
app.register_blueprint(dishes_bp)
app.register_blueprint(stock_bp)
app.register_blueprint(menu_bp)
app.register_blueprint(reports_bp)
app.register_blueprint(audit_bp)
app.register_blueprint(users_bp)  # <-- ДОБАВЛЕНО

# --- Создание таблиц и пользователей ---
with app.app_context():
    db.create_all()
    
    # Директор
    if not User.query.filter_by(login='director').first():
        user_director = User(
            login='director', 
            password_hash=hash_password('12345678'), 
            role='director', 
            full_name='Авилова Елена Игоревна',
            is_active=True
        )
        db.session.add(user_director)
        print("✅ Директор создан: Авилова Елена Игоревна")
    
    # Медсестра
    if not User.query.filter_by(login='nurse').first():
        user_nurse = User(
            login='nurse', 
            password_hash=hash_password('12345678'), 
            role='medic', 
            full_name='Ирина Владимировна',
            is_active=True
        )
        db.session.add(user_nurse)
        print("✅ Медсестра создана: Ирина Владимировна")
    
    # Воспитатель
    if not User.query.filter_by(login='teacher').first():
        user_teacher = User(
            login='teacher', 
            password_hash=hash_password('12345678'), 
            role='teacher', 
            full_name='Весова Полина Алексеевна',
            is_active=True
        )
        db.session.add(user_teacher)
        print("✅ Воспитатель создан: Весова Полина Алексеевна")
    
    db.session.commit()
    print("✅ Все пользователи созданы/проверены успешно!")

# --- Главные маршруты ---
@app.route('/')
def index():
    return redirect(url_for('login_page'))

@app.route('/login', methods=['GET', 'POST'])
def login_page():
    if request.method == 'POST':
        login = request.form['login']
        password = request.form['password']
        user = User.query.filter_by(login=login).first()
        
        if user and user.password_hash == hash_password(password) and user.is_active:
            session['user_id'] = user.id
            session['login'] = user.login
            session['role'] = user.role
            session['full_name'] = user.full_name
            log_audit('USER_LOGIN', 'users', user.id, None, f'{user.login} вошел в систему')
            flash(f'Добро пожаловать, {user.full_name}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Неверный логин или пароль.', 'danger')
            return redirect(url_for('login_page'))
    return render_template('login.html')

@app.route('/logout')
def logout():
    if 'user_id' in session:
        log_audit('USER_LOGOUT', 'users', session['user_id'], None, f'{session.get("login")} вышел из системы')
    session.clear()
    flash('Вы вышли из системы.', 'info')
    return redirect(url_for('login_page'))

@app.route('/dashboard')
@login_required
def dashboard():
    from models import MenuRequest, Stock, Product, Dish
    today = datetime.now().date()
    
    todays_menus = MenuRequest.query.filter_by(date=today).all()
    
    stock_items = Stock.query.all()
    low_stock = []
    for item in stock_items:
        product = Product.query.get(item.product_id)
        if product and item.quantity < 5:
            low_stock.append({'product': product, 'quantity': item.quantity})
    
    total_products = Product.query.count()
    total_dishes = Dish.query.count()
    total_menus_today = MenuRequest.query.filter_by(date=today).count()
    
    return render_template('dashboard.html', 
                         todays_menus=todays_menus, 
                         low_stock=low_stock,
                         total_products=total_products,
                         total_dishes=total_dishes,
                         total_menus_today=total_menus_today)

@app.context_processor
def inject_user():
    return {
        'user_role': session.get('role'),
        'user_name': session.get('full_name')
    }

if __name__ == '__main__':
    print("=" * 60)
    print("🚀 ЗАПУСК СИСТЕМЫ УЧЁТА ПИТАНИЯ В ДОУ")
    print("=" * 60)
    print("🌐 Откройте в браузере: http://127.0.0.1:5000")
    print("=" * 60)
    print("👤 ДОСТУПНЫЕ ПОЛЬЗОВАТЕЛИ:")
    print("   Директор:    director / 12345678")
    print("   Медсестра:   nurse / 12345678")
    print("   Воспитатель: teacher / 12345678")
    print("=" * 60)
    app.run(host='127.0.0.1', port=5000, debug=True)