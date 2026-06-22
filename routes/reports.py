from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file
from auth import login_required, role_required
from models import db, Product, Dish, MenuRequest, WriteOff, Recipe
from utils.db_utils import log_audit, calculate_dish_calories
from datetime import datetime, timedelta
import io
import os
import tempfile
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.enums import TA_CENTER, TA_LEFT
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

reports_bp = Blueprint('reports', __name__, url_prefix='/reports')

@reports_bp.route('/')
@login_required
@role_required('medic')
def reports_page():
    """Страница формирования отчетов"""
    return render_template('reports.html')

@reports_bp.route('/menu_pdf/<int:menu_id>')
@login_required
def menu_pdf(menu_id):
    """Генерация меню-требования в PDF"""
    menu = MenuRequest.query.get_or_404(menu_id)
    breakfast = Dish.query.get(menu.breakfast_dish_id)
    lunch = Dish.query.get(menu.lunch_dish_id)
    dinner = Dish.query.get(menu.dinner_dish_id)
    
    # Создаем PDF
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    
    # Стили
    title_style = ParagraphStyle(
        'TitleStyle',
        parent=styles['Title'],
        fontSize=16,
        alignment=TA_CENTER,
        spaceAfter=20
    )
    
    header_style = ParagraphStyle(
        'HeaderStyle',
        parent=styles['Heading2'],
        fontSize=12,
        alignment=TA_LEFT,
        spaceAfter=10
    )
    
    normal_style = ParagraphStyle(
        'NormalStyle',
        parent=styles['Normal'],
        fontSize=10,
        alignment=TA_LEFT
    )
    
    elements = []
    
    # Заголовок
    elements.append(Paragraph('МЕНЮ-ТРЕБОВАНИЕ № 299/У', title_style))
    elements.append(Paragraph(f'Дата: {menu.date.strftime("%d.%m.%Y")}', header_style))
    elements.append(Paragraph(f'Группа: {menu.group_name}', header_style))
    elements.append(Paragraph(f'Количество детей: {menu.children_count}', header_style))
    elements.append(Spacer(1, 0.5*cm))
    
    # Таблица с блюдами
    dishes_data = [['Прием пищи', 'Блюдо', 'Выход порции, г']]
    
    if breakfast:
        dishes_data.append(['Завтрак', breakfast.name, f'{breakfast.portion_weight:.0f}'])
    if lunch:
        dishes_data.append(['Обед', lunch.name, f'{lunch.portion_weight:.0f}'])
    if dinner:
        dishes_data.append(['Полдник', dinner.name, f'{dinner.portion_weight:.0f}'])
    
    t = Table(dishes_data, colWidths=[4*cm, 8*cm, 4*cm])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    elements.append(t)
    
    # Списание продуктов
    elements.append(Spacer(1, 0.5*cm))
    elements.append(Paragraph('Списание продуктов:', header_style))
    
    write_offs = WriteOff.query.filter_by(menu_id=menu_id).all()
    if write_offs:
        wo_data = [['Продукт', 'Количество, г']]
        for wo in write_offs:
            product = Product.query.get(wo.product_id)
            if product:
                wo_data.append([product.name, f'{wo.quantity:.2f}'])
        
        wo_table = Table(wo_data, colWidths=[8*cm, 4*cm])
        wo_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ]))
        elements.append(wo_table)
    
    # Подписи
    elements.append(Spacer(1, 1*cm))
    elements.append(Paragraph('____________________ /Медсестра/', normal_style))
    elements.append(Spacer(1, 0.5*cm))
    elements.append(Paragraph('____________________ /Завхоз/', normal_style))
    
    # Построение документа
    doc.build(elements)
    buffer.seek(0)
    
    log_audit('REPORT_MENU_PDF', 'menu_requests', menu_id, None, f'PDF меню #{menu_id}')
    return send_file(buffer, as_attachment=True, download_name=f'menu_{menu.date}.pdf', mimetype='application/pdf')

@reports_bp.route('/cumulative_excel', methods=['GET', 'POST'])
@login_required
@role_required('medic')
def cumulative_excel():
    """Экспорт накопительной ведомости в Excel"""
    if request.method == 'POST':
        start_date = request.form.get('start_date')
        end_date = request.form.get('end_date')
        
        if not start_date or not end_date:
            flash('Пожалуйста, выберите период.', 'warning')
            return render_template('reports.html')
        
        start = datetime.strptime(start_date, '%Y-%m-%d').date()
        end = datetime.strptime(end_date, '%Y-%m-%d').date()
        
        # Получаем все меню за период
        menus = MenuRequest.query.filter(MenuRequest.date >= start, MenuRequest.date <= end).all()
        
        # Собираем данные по списаниям
        product_totals = {}
        
        for menu in menus:
            write_offs = WriteOff.query.filter_by(menu_id=menu.id).all()
            for wo in write_offs:
                if wo.product_id in product_totals:
                    product_totals[wo.product_id] += wo.quantity
                else:
                    product_totals[wo.product_id] = wo.quantity
        
        # Создаем Excel файл
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'Накопительная ведомость'
        
        # Заголовки
        headers = ['№ п/п', 'Продукт', 'Количество, г']
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True, size=12)
            cell.alignment = Alignment(horizontal='center', vertical='center')
            cell.fill = PatternFill(start_color='CCCCCC', end_color='CCCCCC', fill_type='solid')
        
        # Данные
        row = 2
        for idx, (product_id, quantity) in enumerate(product_totals.items(), 1):
            product = Product.query.get(product_id)
            if product:
                ws.cell(row=row, column=1, value=idx)
                ws.cell(row=row, column=2, value=product.name)
                ws.cell(row=row, column=3, value=round(quantity, 2))
                row += 1
        
        # Настройка ширины столбцов
        ws.column_dimensions['A'].width = 10
        ws.column_dimensions['B'].width = 40
        ws.column_dimensions['C'].width = 20
        
        # Сохраняем во временный файл
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx')
        wb.save(temp_file.name)
        temp_file.close()
        
        log_audit('REPORT_CUMULATIVE_EXCEL', None, None, None, f'Период: {start_date} - {end_date}')
        
        return send_file(temp_file.name, as_attachment=True, download_name=f'cumulative_{start_date}_{end_date}.xlsx', mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    
    return redirect(url_for('reports.reports_page'))