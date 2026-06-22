from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from auth import login_required, role_required, hash_password
from models import User, db
from utils.db_utils import log_audit

users_bp = Blueprint('users', __name__, url_prefix='/users')

@users_bp.route('/')
@login_required
@role_required('director')
def user_list():
    """Список всех сотрудников"""
    users = User.query.order_by(User.full_name).all()
    return render_template('users.html', users=users)

@users_bp.route('/add', methods=['GET', 'POST'])
@login_required
@role_required('director')
def add_user():
    """Добавление нового сотрудника"""
    if request.method == 'POST':
        login = request.form.get('login', '').strip()
        password = request.form.get('password', '').strip()
        full_name = request.form.get('full_name', '').strip()
        role = request.form.get('role')
        is_active = request.form.get('is_active') == 'on'

        if not login or not password or not full_name:
            flash('Все поля обязательны для заполнения.', 'warning')
            return render_template('user_form.html', user=None)

        if User.query.filter_by(login=login).first():
            flash(f'Пользователь с логином "{login}" уже существует.', 'danger')
            return render_template('user_form.html', user=None)

        user = User(
            login=login,
            password_hash=hash_password(password),
            full_name=full_name,
            role=role,
            is_active=is_active
        )
        db.session.add(user)
        db.session.commit()

        log_audit('ADD_USER', 'users', user.id, None, f'{full_name} ({login}) - {role}')
        flash(f'Сотрудник "{full_name}" успешно добавлен!', 'success')
        return redirect(url_for('users.user_list'))

    return render_template('user_form.html', user=None)

@users_bp.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@role_required('director')
def edit_user(id):
    """Редактирование сотрудника"""
    user = User.query.get_or_404(id)

    if user.id == session.get('user_id'):
        flash('Вы не можете редактировать свою учетную запись.', 'warning')
        return redirect(url_for('users.user_list'))

    if request.method == 'POST':
        old_login = user.login
        old_role = user.role

        login = request.form.get('login', '').strip()
        full_name = request.form.get('full_name', '').strip()
        role = request.form.get('role')
        is_active = request.form.get('is_active') == 'on'
        new_password = request.form.get('new_password', '').strip()

        if not login or not full_name:
            flash('Логин и ФИО обязательны для заполнения.', 'warning')
            return render_template('user_form.html', user=user)

        existing = User.query.filter_by(login=login).first()
        if existing and existing.id != user.id:
            flash(f'Пользователь с логином "{login}" уже существует.', 'danger')
            return render_template('user_form.html', user=user)

        user.login = login
        user.full_name = full_name
        user.role = role
        user.is_active = is_active

        if new_password:
            user.password_hash = hash_password(new_password)

        db.session.commit()

        log_audit('EDIT_USER', 'users', user.id, f'{old_login} ({old_role})', f'{login} ({role})')
        flash(f'Сотрудник "{full_name}" успешно обновлен!', 'success')
        return redirect(url_for('users.user_list'))

    return render_template('user_form.html', user=user)

@users_bp.route('/delete/<int:id>', methods=['POST'])
@login_required
@role_required('director')
def delete_user(id):
    """Удаление сотрудника"""
    user = User.query.get_or_404(id)

    if user.id == session.get('user_id'):
        flash('Вы не можете удалить свою учетную запись.', 'warning')
        return redirect(url_for('users.user_list'))

    if user.audit_logs:
        flash(f'Нельзя удалить сотрудника "{user.full_name}", так как у него есть записи в журнале аудита.', 'danger')
        return redirect(url_for('users.user_list'))

    user_name = user.full_name
    user_login = user.login
    db.session.delete(user)
    db.session.commit()

    log_audit('DELETE_USER', 'users', user.id, f'{user_name} ({user_login})', None)
    flash(f'Сотрудник "{user_name}" удален.', 'success')
    return redirect(url_for('users.user_list'))

@users_bp.route('/toggle/<int:id>', methods=['POST'])
@login_required
@role_required('director')
def toggle_user(id):
    """Включить/отключить пользователя"""
    user = User.query.get_or_404(id)

    if user.id == session.get('user_id'):
        flash('Вы не можете отключить свою учетную запись.', 'warning')
        return redirect(url_for('users.user_list'))

    user.is_active = not user.is_active
    db.session.commit()

    status = 'активирован' if user.is_active else 'деактивирован'
    log_audit('TOGGLE_USER', 'users', user.id, None, f'{user.full_name} {status}')
    flash(f'Сотрудник "{user.full_name}" {status}.', 'success')
    return redirect(url_for('users.user_list'))