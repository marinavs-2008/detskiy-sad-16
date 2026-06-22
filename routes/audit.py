from flask import Blueprint, render_template, request
from auth import login_required, role_required
from models import AuditLog, User, db
from sqlalchemy import desc

audit_bp = Blueprint('audit', __name__, url_prefix='/audit')

@audit_bp.route('/')
@login_required
@role_required('director')
def audit_log():
    """Просмотр журнала аудита (только для заведующей)"""
    page = request.args.get('page', 1, type=int)
    per_page = 50
    
    # Фильтры
    user_filter = request.args.get('user_id', type=int)
    action_filter = request.args.get('action', '')
    
    query = AuditLog.query
    
    if user_filter:
        query = query.filter_by(user_id=user_filter)
    if action_filter:
        query = query.filter(AuditLog.action.contains(action_filter))
    
    total = query.count()
    logs = query.order_by(desc(AuditLog.timestamp)).offset((page - 1) * per_page).limit(per_page).all()
    
    # Получаем список пользователей для фильтра
    users = User.query.all()
    
    # Получаем список уникальных действий для фильтра
    actions = db.session.query(AuditLog.action).distinct().all()
    actions = [a[0] for a in actions]
    
    return render_template('audit.html', 
                         logs=logs, 
                         users=users, 
                         actions=actions,
                         page=page,
                         per_page=per_page,
                         total=total,
                         user_filter=user_filter,
                         action_filter=action_filter)