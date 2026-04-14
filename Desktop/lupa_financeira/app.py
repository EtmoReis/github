import os
import re
7
import random
import string
from datetime import datetime, timedelta
from functools import wraps
from collections import defaultdict
import requests

import time
# Carrega .env ANTES de qualquer import do Flask
try:
    from dotenv import load_dotenv
    # Procura o .env na mesma pasta do app.py
    _env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
    load_dotenv(_env_path, override=True)
except ModuleNotFoundError:
    pass

from flask import (Flask, render_template, request, redirect,
                   url_for, flash, session, jsonify)
from flask_wtf import FlaskForm
from flask_wtf.csrf import CSRFProtect
from wtforms import StringField, PasswordField, SubmitField, FloatField, SelectField, TextAreaField
from wtforms.validators import DataRequired, Email, EqualTo, Length, ValidationError, NumberRange
from werkzeug.security import generate_password_hash, check_password_hash
from email.message import EmailMessage
import smtplib

# Simple in‑memory rate limiting storage (IP → [timestamp, count])
RATE_LIMIT = {}

from models import db, User, Transaction, ResetCode, Challenge, UserChallenge, ChallengeProgress, UserHabitScore
from smart_recommendations import get_economy_mode_recommendations
from savings_simulator import simulate_monthly_savings, simulate_from_current_data, compare_scenarios, print_simulation_report, print_comparison_report

app = Flask(__name__)

def rate_limit(max_requests: int, per_seconds: int):
    """Simple in‑memory rate limiter.
    Stores a list [first_timestamp, count] per IP. Resets after the window expires.
    """
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            ip = request.remote_addr or '127.0.0.1'
            now = datetime.utcnow().timestamp()
            entry = RATE_LIMIT.get(ip)
            if entry:
                start, count = entry
                if now - start < per_seconds:
                    if count >= max_requests:
                        flash('Muitas requisições. Tente novamente mais tarde.', 'warning')
                        return redirect(request.path)
                    else:
                        RATE_LIMIT[ip][1] += 1
                else:
                    RATE_LIMIT[ip] = [now, 1]
            else:
                RATE_LIMIT[ip] = [now, 1]
            return fn(*args, **kwargs)
        return wrapper
    return decorator

# SECRET_KEY: usa variável de ambiente, ou gera uma fixa baseada no caminho do projeto
# (garante que NÃO muda entre restarts quando não há .env)
# Enforce a SECRET_KEY defined in .env – aborta se ausente
_secret = os.environ.get('SECRET_KEY')
if not _secret:
    raise RuntimeError('Variável de ambiente SECRET_KEY não encontrada. Defina-a no .env antes de iniciar a aplicação.')

app.config['SECRET_KEY'] = _secret
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=8)

# ──────────────────────────────────────────────
# Database Configuration
# ──────────────────────────────────────────────
database_url = os.environ.get('DATABASE_URL')
if database_url and database_url.startswith('postgresql://'):
    database_url = database_url.replace('postgresql://', 'postgresql+psycopg2://', 1)
elif not database_url:
    print("AVISO: DATABASE_URL não configurada. Usando SQLite local.")
    database_url = 'sqlite:///lupa_financeira.db'

app.config['SQLALCHEMY_DATABASE_URI'] = database_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

csrf = CSRFProtect(app)

CURRENCY_MAP = {
    'BRL': ('R$', 1.0),
    'USD': ('US$', 0.20),
    'EUR': ('€', 0.18),
}

MARKET_BASE_CURRENCY = {
    'brazil': 'BRL',
    'usa': 'USD',
    'europe': 'EUR',
}

# ──────────────────────────────────────────────
# Database initialization
# ──────────────────────────────────────────────
def init_default_challenges():
    """Cria desafios pré-definidos se não existirem"""
    default_challenges = [
        {
            'title': 'Sem Lazer por 7 Dias',
            'description': 'Não gaste nada na categoria Lazer durante 7 dias consecutivos.',
            'challenge_type': 'no_spend',
            'target_days': 7,
            'target_category': 'Lazer',
            'difficulty': 'easy',
            'points': 50
        },
        {
            'title': 'Sem Delivery por 14 Dias',
            'description': 'Cozinhe em casa! Evite gastos com delivery e restaurantes por 2 semanas.',
            'challenge_type': 'no_spend',
            'target_days': 14,
            'target_category': 'Alimentação',
            'difficulty': 'medium',
            'points': 100
        },
        {
            'title': 'Poupança de R$ 500',
            'description': 'Acumule R$ 500 em poupança ao longo do desafio.',
            'challenge_type': 'save_amount',
            'target_days': 30,
            'target_amount': 500,
            'difficulty': 'medium',
            'points': 150
        },
        {
            'title': 'Super Economia - 30 Dias',
            'description': 'Desafio máximo: reduza seus gastos em 30% durante um mês.',
            'challenge_type': 'reduce_category',
            'target_days': 30,
            'difficulty': 'hard',
            'points': 300
        },
        {
            'title': 'Streak de 21 Dias',
            'description': 'Registre todas as suas transações por 21 dias consecutivos.',
            'challenge_type': 'streak',
            'target_days': 21,
            'difficulty': 'easy',
            'points': 75
        },
        {
            'title': 'Sem Transporte App por 5 Dias',
            'description': 'Use transporte público, bicicleta ou caminhe. Sem Uber/99.',
            'challenge_type': 'no_spend',
            'target_days': 5,
            'target_category': 'Transporte',
            'difficulty': 'easy',
            'points': 50
        }
    ]

    for challenge_data in default_challenges:
        existing = Challenge.query.filter_by(title=challenge_data['title']).first()
        if not existing:
            challenge = Challenge(**challenge_data)
            db.session.add(challenge)
            print(f"Desafio criado: {challenge_data['title']}")

    db.session.commit()


with app.app_context():
    db.create_all()
    init_default_challenges()

INCOME_CATEGORIES = ['Salário', 'Freelance', 'Investimentos', 'Aluguel', 'Presente', 'Outros']
EXPENSE_CATEGORIES = ['Alimentação', 'Moradia', 'Transporte', 'Saúde', 'Educação',
                      'Lazer', 'Vestuário', 'Assinaturas', 'Contas', 'Outros']

# ──────────────────────────────────────────────
# Validators
# ──────────────────────────────────────────────
def strong_password(form, field):
    pw = field.data
    if not re.search(r'[A-Z]', pw):
        raise ValidationError('Inclua pelo menos uma letra maiúscula.')
    if not re.search(r'[a-z]', pw):
        raise ValidationError('Inclua pelo menos uma letra minúscula.')
    if not re.search(r'\d', pw):
        raise ValidationError('Inclua pelo menos um número.')
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', pw):
        raise ValidationError('Inclua pelo menos um caractere especial.')

# ──────────────────────────────────────────────
# Forms
# ──────────────────────────────────────────────
class RegisterForm(FlaskForm):
    first_name = StringField('Nome', validators=[DataRequired(), Length(2, 50)])
    last_name  = StringField('Sobrenome', validators=[DataRequired(), Length(2, 50)])
    email      = StringField('Email', validators=[DataRequired(), Email(), Length(max=120)])
    password   = PasswordField('Senha', validators=[DataRequired(), Length(min=8), strong_password])
    confirm    = PasswordField('Confirmar Senha', validators=[DataRequired(), EqualTo('password', message='Senhas não coincidem.')])
    submit     = SubmitField('Criar Conta')

class LoginForm(FlaskForm):
    email    = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Senha', validators=[DataRequired()])
    submit   = SubmitField('Entrar')

class TransactionForm(FlaskForm):
    type_       = SelectField('Tipo', choices=[('income', 'Entrada'), ('expense', 'Saída')], validators=[DataRequired()])
    category    = SelectField('Categoria', choices=[], validators=[DataRequired()])
    amount      = FloatField('Valor (R$)', validators=[DataRequired(), NumberRange(min=0.01, message='Valor deve ser positivo.')])
    description = StringField('Descrição', validators=[DataRequired(), Length(2, 100)])
    date        = StringField('Data', validators=[DataRequired()])
    submit      = SubmitField('Adicionar')

class ReportRequestForm(FlaskForm):
    email  = StringField('Email', validators=[DataRequired(), Email(), Length(max=120)])
    submit = SubmitField('Enviar relatório')

class ForgotPasswordForm(FlaskForm):
    email  = StringField('Email', validators=[DataRequired(), Email(), Length(max=120)])
    submit = SubmitField('Enviar código')

class ResetPasswordForm(FlaskForm):
    code    = StringField('Código de verificação', validators=[DataRequired(), Length(6, 6)])
    password = PasswordField('Nova Senha', validators=[DataRequired(), Length(min=8), strong_password])
    confirm  = PasswordField('Confirmar Senha', validators=[DataRequired(), EqualTo('password', message='Senhas não coincidem.')])
    submit   = SubmitField('Resetar Senha')

# ──────────────────────────────────────────────
# Auth helpers
# ──────────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_email' not in session:
            flash('Faça login para continuar.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def current_user():
    email = session.get('user_email')
    if email:
        user = User.query.filter_by(email=email).first()
        if user:
            return user.to_dict()
    return None

# ──────────────────────────────────────────────
# Routes — Auth
# ──────────────────────────────────────────────
@app.route('/')
def index():
    if 'user_email' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
@rate_limit(5, 60)
def login():
    if 'user_email' in session:
        return redirect(url_for('dashboard'))
    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.lower().strip()
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(form.password.data):
            session.permanent = True
            session['user_email'] = email
            flash(f'Bem-vindo de volta, {user.first_name}!', 'success')
            return redirect(url_for('dashboard'))
        flash('Email ou senha inválidos.', 'danger')
    return render_template('login.html', form=form)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_email' in session:
        return redirect(url_for('dashboard'))
    form = RegisterForm()
    if form.validate_on_submit():
        email = form.email.data.lower().strip()
        if User.query.filter_by(email=email).first():
            flash('Este email já está cadastrado.', 'danger')
            return render_template('register.html', form=form)
        
        user = User(
            email=email,
            first_name=form.first_name.data,
            last_name=form.last_name.data,
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        
        flash('Conta criada com sucesso! Faça login.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', form=form)

@app.route('/logout')
@login_required
def logout():
    session.clear()
    flash('Sessão encerrada com sucesso.', 'info')
    return redirect(url_for('login'))

@app.route('/forgot-password', methods=['GET', 'POST'])
@rate_limit(5, 60)
def forgot_password():
    if 'user_email' in session:
        return redirect(url_for('dashboard'))
    form = ForgotPasswordForm()
    if form.validate_on_submit():
        email = form.email.data.lower().strip()
        user = User.query.filter_by(email=email).first()
        if not user:
            flash('Email não encontrado. Crie uma conta.', 'info')
            return redirect(url_for('register'))
        
        code = ''.join(random.choices(string.digits, k=6))
        reset_code = ResetCode(
            user_id=user.id,
            code=code,
            expiry=datetime.utcnow() + timedelta(minutes=10)
        )
        db.session.add(reset_code)
        db.session.commit()
        
        body = f"""Olá {user.first_name},

Você solicitou a recuperação de senha para sua conta Lupa Financeira.

Código de verificação: {code}

Este código é válido por 10 minutos.
Não compartilhe com ninguém!

Se você não solicitou isso, ignore este email.

Atenciosamente,
Equipe Lupa Financeira"""
        
        sent, error = _try_send_email(email, body)
        if sent:
            flash('Código de verificação enviado para seu email. Válido por 10 minutos.', 'success')
            return redirect(url_for('verify_reset_code'))
        else:
            flash(f'Erro ao enviar email: {error or "SMTP não configurado"}', 'danger')
    
    return render_template('forgot_password.html', form=form)

@app.route('/verify-reset-code', methods=['GET', 'POST'])
def verify_reset_code():
    if 'user_email' in session:
        return redirect(url_for('dashboard'))
    form = ResetPasswordForm()
    if form.validate_on_submit():
        code = form.code.data.strip()
        reset_code_obj = ResetCode.query.filter_by(code=code).first()
        
        if not reset_code_obj:
            flash('Código inválido.', 'danger')
            return render_template('verify_reset_code.html', form=form)
        
        if not reset_code_obj.is_valid():
            reset_code_obj.used = True
            db.session.commit()
            flash('Código expirado. Solicite um novo.', 'danger')
            return redirect(url_for('forgot_password'))
        
        user = User.query.get(reset_code_obj.user_id)
        if not user:
            flash('Email não encontrado.', 'danger')
            return redirect(url_for('register'))
        
        user.set_password(form.password.data)
        reset_code_obj.used = True
        db.session.commit()
        
        flash('Senha alterada com sucesso! Faça login com sua nova senha.', 'success')
        return redirect(url_for('login'))
    
    return render_template('verify_reset_code.html', form=form)

# ──────────────────────────────────────────────
# Routes — Dashboard
# ──────────────────────────────────────────────
@app.route('/dashboard')
@login_required
def dashboard():
    email = session['user_email']
    user = User.query.filter_by(email=email).first()
    if not user:
        flash('Usuário não encontrado.', 'danger')
        return redirect(url_for('login'))
    
    user_dict = current_user()
    
    # Get transactions
    txs_query = Transaction.query.filter_by(user_id=user.id)
    
    # Filter by month/year if provided
    selected_month = request.args.get('month')
    selected_year = request.args.get('year')
    if selected_month and selected_year:
        try:
            month = int(selected_month)
            year = int(selected_year)
            from sqlalchemy import func, extract
            txs_query = txs_query.filter(
                extract('month', Transaction.date) == month,
                extract('year', Transaction.date) == year
            )
        except (ValueError, Exception):
            pass
    
    txs = txs_query.all()

    # Currency selection
    selected_currency = request.args.get('currency', 'BRL')
    if selected_currency not in CURRENCY_MAP:
        selected_currency = 'BRL'
    currency_symbol, currency_rate = CURRENCY_MAP[selected_currency]

    show_diagnostic = request.args.get('diagnostic') == '1'

    # Convert to list of dicts for easier manipulation
    txs_dicts = [
        {
            'id': t.id,
            'type': t.type,
            'category': t.category,
            'amount': t.amount,
            'description': t.description,
            'date': t.date.isoformat() if hasattr(t.date, 'isoformat') else t.date,
        }
        for t in txs
    ]
    
    total_income  = round(sum(t['amount'] for t in txs_dicts if t['type'] == 'income') * currency_rate, 2)
    total_expense = round(sum(t['amount'] for t in txs_dicts if t['type'] == 'expense') * currency_rate, 2)
    balance       = round(total_income - total_expense, 2)
    effort_rate   = (total_expense / total_income * 100) if total_income > 0 else 0

    report_form = ReportRequestForm()
    report_summary = _build_report_summary(txs_dicts, currency_rate, currency_symbol)

    # Últimas 5
    recent = sorted(txs_dicts, key=lambda x: x['date'], reverse=True)[:5]
    recent = [{**t, 'display_amount': round(t['amount'] * currency_rate, 2)} for t in recent]

    # Gráfico mensal (últimos 6 meses)
    monthly = _monthly_summary(txs_dicts, currency_rate)

    # Gráfico por categoria (despesas)
    cat_data = _category_summary(txs_dicts, currency_rate)

    # Dicas de economia
    saving_tips = _generate_saving_tips(txs_dicts)

    # Sugestões de investimento aparecem apenas com diagnóstico
    investment_suggestions = _get_investment_suggestions() if show_diagnostic else []

    return render_template('dashboard.html',
        user=user,
        total_income=total_income,
        total_expense=total_expense,
        balance=balance,
        effort_rate=effort_rate,
        recent=recent,
        monthly=monthly,
        cat_data=cat_data,
        total_tx=len(txs_dicts),
        saving_tips=saving_tips,
        investment_suggestions=investment_suggestions,
        report_summary=report_summary,
        report_form=report_form,
        selected_month=selected_month,
        selected_year=selected_year,
        selected_currency=selected_currency,
        currency_symbol=currency_symbol,
        show_diagnostic=show_diagnostic
    )

# ──────────────────────────────────────────────
# Routes — Transactions
# ──────────────────────────────────────────────
@app.route('/transactions', methods=['GET', 'POST'])
@login_required
def transaction_list():
    email = session['user_email']
    form  = TransactionForm()

    # Categorias dinâmicas via JS, mas precisamos das duas listas
    all_cats = [('', 'Selecione...')] + \
               [(c, c) for c in INCOME_CATEGORIES] + \
               [(c, c) for c in EXPENSE_CATEGORIES]
    form.category.choices = all_cats

    user_obj = User.query.filter_by(email=email).first()

    if form.validate_on_submit():
        tx_type = form.type_.data
        cat = form.category.data

        # Debug: log dos dados recebidos
        app.logger.info(f"Nova transação - Tipo: {tx_type}, Categoria: {cat}, Valor: {form.amount.data}")

        valid_cats = INCOME_CATEGORIES if tx_type == 'income' else EXPENSE_CATEGORIES
        if cat not in valid_cats:
            flash(f'Categoria "{cat}" inválida para o tipo {tx_type}.', 'danger')
            app.logger.warning(f"Categoria inválida: {cat} para tipo {tx_type}")
        else:
            try:
                tx_date = datetime.strptime(form.date.data, '%Y-%m-%d').date()
            except ValueError:
                flash('Data inválida. Use o formato YYYY-MM-DD.', 'danger')
                return redirect(url_for('transaction_list'))

            tx = Transaction(
                user_id=user_obj.id,
                type=tx_type,
                category=cat,
                amount=round(form.amount.data, 2),
                description=form.description.data.strip(),
                date=tx_date,
            )
            db.session.add(tx)
            db.session.commit()
            app.logger.info(f"Transação {tx.id} adicionada com sucesso para usuário {user_obj.id}")
            flash('Transação adicionada com sucesso!', 'success')

            # Se for AJAX, retorna JSON
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({'success': True, 'message': 'Transação adicionada!', 'id': tx.id})

            return redirect(url_for('transaction_list'))

    # Se houver erros de validação e for AJAX, retorna os erros em JSON
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' and form.errors:
        return jsonify({'success': False, 'errors': form.errors}), 400

    # Filtros GET
    filter_type = request.args.get('filter_type', 'all')
    filter_cat  = request.args.get('filter_cat', 'all')
    txs_query = Transaction.query.filter_by(user_id=user_obj.id)
    if filter_type != 'all':
        txs_query = txs_query.filter_by(type=filter_type)
    if filter_cat != 'all':
        txs_query = txs_query.filter_by(category=filter_cat)

    txs = sorted(txs_query.all(), key=lambda x: x.date, reverse=True)

    return render_template('transactions.html',
        form=form,
        transactions=txs,
        filter_type=filter_type,
        filter_cat=filter_cat,
        income_categories=INCOME_CATEGORIES,
        expense_categories=EXPENSE_CATEGORIES,
        user=current_user()
    )

@app.route('/transactions/delete/<int:tx_id>', methods=['POST'])
@login_required
def delete_transaction(tx_id):
    email = session['user_email']
    user_obj = User.query.filter_by(email=email).first()
    tx = Transaction.query.filter_by(id=tx_id, user_id=user_obj.id).first()
    if tx:
        db.session.delete(tx)
        db.session.commit()
        flash('Transação removida.', 'info')
    else:
        flash('Transação não encontrada.', 'danger')
    return redirect(url_for('transaction_list'))

# ──────────────────────────────────────────────
# API — categorias por tipo (para JS dinâmico)
# ──────────────────────────────────────────────
@app.route('/api/categories/<tx_type>')
@login_required
def api_categories(tx_type):
    if tx_type == 'income':
        return jsonify(INCOME_CATEGORIES)
    elif tx_type == 'expense':
        return jsonify(EXPENSE_CATEGORIES)
    return jsonify([])

@app.route('/api/currency-markets')
@login_required
def api_currency_markets():
    base = request.args.get('base', 'USD')
    if base not in CURRENCY_MAP:
        base = 'USD'
    return jsonify(_get_currency_market_snapshot(base))

# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────
def _monthly_summary(txs, rate=1.0):
    data = {}
    for t in txs:
        try:
            d = datetime.strptime(t['date'], '%Y-%m-%d')
            key = d.strftime('%b/%y')
            if key not in data:
                data[key] = {'income': 0, 'expense': 0, 'sort': d.strftime('%Y%m')}
            data[key][t['type']] += t['amount']
        except ValueError:
            pass
    sorted_keys = sorted(data.keys(), key=lambda k: data[k]['sort'])[-6:]
    return {
        'labels':   sorted_keys,
        'income':   [round(data[k]['income'] * rate, 2)  for k in sorted_keys],
        'expense':  [round(data[k]['expense'] * rate, 2) for k in sorted_keys],
    }

def _category_summary(txs, rate=1.0):
    data = defaultdict(float)
    for t in txs:
        if t['type'] == 'expense':
            data[t['category']] += t['amount']
    items = sorted(data.items(), key=lambda x: x[1], reverse=True)
    return {
        'labels': [i[0] for i in items],
        'values': [round(i[1] * rate, 2) for i in items],
    }

def _get_currency_market_snapshot(base_currency):
    symbols = ['USD', 'EUR', 'GBP', 'JPY', 'BRL']
    if base_currency in symbols:
        symbols = [s for s in symbols if s != base_currency]
    else:
        base_currency = 'USD'

    today = datetime.utcnow().date()
    business_days = []
    check_date = today
    while len(business_days) < 2:
        if check_date.weekday() < 5:
            business_days.append(check_date)
        check_date -= timedelta(days=1)

    latest_day = business_days[0]
    previous_day = business_days[1]

    try:
        timeseries_url = f'https://api.frankfurter.app/{previous_day.isoformat()}..{latest_day.isoformat()}'
        response = requests.get(
            timeseries_url,
            params={'from': base_currency, 'to': ','.join(symbols)},
            timeout=10
        )
        response.raise_for_status()
        payload = response.json()

        rates_by_date = payload.get('rates', {})
        dates = sorted(rates_by_date.keys())
        if len(dates) < 1:
            raise ValueError('Dados insuficientes')

        latest = dates[-1]
        previous = dates[-2] if len(dates) > 1 else dates[-1]
        latest_rates = rates_by_date.get(latest, {})
        previous_rates = rates_by_date.get(previous, {})

        snapshot = []
        for currency in symbols:
            rate = latest_rates.get(currency, 0.0)
            prev_rate = previous_rates.get(currency, 0.0)
            change = round(((rate - prev_rate) / prev_rate * 100) if prev_rate else 0.0, 2)
            snapshot.append({'currency': currency, 'rate': round(rate, 6), 'change': change})

        return {
            'base': base_currency,
            'date': latest,
            'prev_date': previous,
            'rates': snapshot,
        }
    except Exception:
        try:
            fallback_response = requests.get(
                'https://api.frankfurter.app/latest',
                params={'from': base_currency, 'to': ','.join(symbols)},
                timeout=10
            )
            fallback_response.raise_for_status()
            payload = fallback_response.json()
            rates = payload.get('rates', {})
            snapshot = []
            for currency in symbols:
                rate = rates.get(currency, 0.0)
                snapshot.append({'currency': currency, 'rate': round(rate, 6), 'change': 0.0})

            return {
                'base': base_currency,
                'date': payload.get('date', latest_day.isoformat()),
                'prev_date': previous_day.isoformat(),
                'rates': snapshot,
            }
        except Exception:
            pass

        return {
            'base': base_currency,
            'date': latest_day.isoformat(),
            'prev_date': previous_day.isoformat(),
            'rates': [{'currency': currency, 'rate': 0.0, 'change': 0.0} for currency in symbols],
        }


def _generate_saving_tips(txs):
    expenses = defaultdict(float)
    for t in txs:
        if t['type'] == 'expense':
            expenses[t['category']] += t['amount']
    top_categories = sorted(expenses.items(), key=lambda x: x[1], reverse=True)[:3]
    tips = []
    for cat, amt in top_categories:
        if cat == 'Alimentação':
            tips.append(f"Reduza gastos com alimentação: considere cozinhar em casa e evitar delivery.")
        elif cat == 'Transporte':
            tips.append(f"Economize no transporte: use transporte público ou bicicleta quando possível.")
        elif cat == 'Lazer':
            tips.append(f"Corte despesas com lazer: busque atividades gratuitas ou mais baratas.")
        else:
            tips.append(f"Revise gastos com {cat}: procure alternativas mais econômicas.")
    return tips


def _assess_financial_health(total_income, total_expense, balance):
    if total_income == 0:
        return "⚠️  SEM RECEITAS REGISTRADAS\n   Adicione suas fontes de renda para uma análise completa."

    expense_ratio = (total_expense / total_income) * 100

    if balance < 0:
        return f"🚨 CRÍTICO - SALDO NEGATIVO\n   Suas despesas ({expense_ratio:.1f}%) superam as receitas.\n   Prioridade: corte gastos essenciais e aumente renda."
    elif expense_ratio > 80:
        return f"⚠️  ALERTA - DESPESAS ALTAS\n   Você gasta {expense_ratio:.1f}% da sua renda.\n   Meta: manter despesas abaixo de 70% da renda."
    elif expense_ratio > 50:
        return f"✅ SAUDÁVEL - BEM GERENCIADO\n   Você gasta {expense_ratio:.1f}% da sua renda.\n   Continue controlando os gastos maiores."
    else:
        return f"🏆 EXCELENTE - SUPERAVIT\n   Você gasta apenas {expense_ratio:.1f}% da sua renda.\n   Parabéns! Considere investir o excedente."


def _generate_financial_analysis(txs, total_income, total_expense, balance, rate, symbol):
    analysis = []

    if not txs:
        return ["Adicione transações para receber uma análise personalizada."]

    # Análise de categorias
    expenses = defaultdict(float)
    incomes = defaultdict(float)
    for t in txs:
        if t['type'] == 'expense':
            expenses[t['category']] += t['amount'] * rate
        else:
            incomes[t['category']] += t['amount'] * rate

    # Top categorias de despesa
    if expenses:
        top_expense_cat = max(expenses, key=expenses.get)
        top_expense_amt = expenses[top_expense_cat]
        expense_pct = (top_expense_amt / total_expense * 100) if total_expense > 0 else 0
        analysis.append(f"📊 Maior gasto: {top_expense_cat} ({symbol} {top_expense_amt:.2f} - {expense_pct:.1f}%)")

    # Top categorias de receita
    if incomes:
        top_income_cat = max(incomes, key=incomes.get)
        top_income_amt = incomes[top_income_cat]
        income_pct = (top_income_amt / total_income * 100) if total_income > 0 else 0
        analysis.append(f"💰 Maior receita: {top_income_cat} ({symbol} {top_income_amt:.2f} - {income_pct:.1f}%)")

    # Análise temporal
    monthly = _monthly_summary(txs, rate)
    if monthly['income']:
        avg_income = sum(monthly['income']) / len(monthly['income'])
        avg_expense = sum(monthly['expense']) / len(monthly['expense'])
        analysis.append(f"📅 Média mensal: Receitas {symbol} {avg_income:.2f} | Despesas {symbol} {avg_expense:.2f}")

    # Taxa de esforço
    effort_rate = (total_expense / total_income * 100) if total_income > 0 else 0
    if effort_rate > 0:
        analysis.append(f"⚖️  Taxa de esforço: {effort_rate:.1f}% (ideal: <70%)")

    # Recomendações baseadas nos dados
    if balance > 0:
        analysis.append("💡 Recomendação: Considere investir 20-30% do saldo positivo mensalmente.")
    elif balance < 0:
        analysis.append("🚨 Recomendação: Corte gastos não essenciais e busque renda extra.")

    return analysis


def _build_report_summary(txs, rate, symbol):
    total_income = round(sum(t['amount'] for t in txs if t['type'] == 'income') * rate, 2)
    total_expense = round(sum(t['amount'] for t in txs if t['type'] == 'expense') * rate, 2)
    balance = round(total_income - total_expense, 2)
    expenses = defaultdict(float)
    for t in txs:
        if t['type'] == 'expense':
            expenses[t['category']] += t['amount']
    top_category = max(expenses, key=expenses.get) if expenses else None

    monthly = _monthly_summary(txs, rate)
    best_month = None
    if monthly['income']:
        best_index = max(range(len(monthly['income'])), key=lambda i: monthly['income'][i])
        best_month = monthly['labels'][best_index]

    lines = []
    if not txs:
        lines.append('Ainda não há transações. Adicione entradas e saídas para obter um relatório completo.')
    else:
        lines.append(f'Saldo atual: {symbol} {balance:.2f}')
        lines.append(f'Total de receitas: {symbol} {total_income:.2f}')
        lines.append(f'Total de despesas: {symbol} {total_expense:.2f}')
        if top_category:
            lines.append(f'Maior gasto em: {top_category}')
        if best_month:
            lines.append(f'Melhor mês de receita: {best_month}')
        if balance < 0:
            lines.append('Atenção: suas despesas superam as receitas. Veja o relatório completo para detalhar cortes.')
        else:
            lines.append('Você está com saldo positivo. Mantenha o foco nas despesas maiores.')
    return {
        'lines': lines,
        'balance': balance,
        'currency_symbol': symbol,
    }


def _get_investment_suggestions():
    return [
        "Invista em fundos de investimento de baixo risco para começar.",
        "Considere ações de empresas brasileiras sólidas como Petrobras ou Vale.",
        "Diversifique com ETFs internacionais para exposição global.",
        "Aproveite a previdência privada para longo prazo."
    ]

@app.route('/api/stock-markets')
@login_required
def api_stock_markets():
    currency = request.args.get('currency', 'BRL')
    if currency not in CURRENCY_MAP:
        currency = 'BRL'
    target_rate = CURRENCY_MAP[currency][1]
    try:
        import yfinance as yf
        # IBOV (Brazil)
        ibov = yf.Ticker('^BVSP')
        ibov_hist = ibov.history(period='1d')
        ibov_value = ibov_hist['Close'].iloc[-1] if not ibov_hist.empty else 0
        ibov_change = ((ibov_hist['Close'].iloc[-1] - ibov_hist['Open'].iloc[-1]) / ibov_hist['Open'].iloc[-1] * 100) if not ibov_hist.empty else 0

        # S&P 500 (USA)
        sp500 = yf.Ticker('^GSPC')
        sp500_hist = sp500.history(period='1d')
        sp500_value = sp500_hist['Close'].iloc[-1] if not sp500_hist.empty else 0
        sp500_change = ((sp500_hist['Close'].iloc[-1] - sp500_hist['Open'].iloc[-1]) / sp500_hist['Open'].iloc[-1] * 100) if not sp500_hist.empty else 0

        # Euro Stoxx 50 (Europe)
        euro = yf.Ticker('^STOXX50E')
        euro_hist = euro.history(period='1d')
        euro_value = euro_hist['Close'].iloc[-1] if not euro_hist.empty else 0
        euro_change = ((euro_hist['Close'].iloc[-1] - euro_hist['Open'].iloc[-1]) / euro_hist['Open'].iloc[-1] * 100) if not euro_hist.empty else 0

        data = {
            'brazil': {'index': 'IBOV', 'value': _convert_market_value(ibov_value, 'BRL', currency), 'change': round(ibov_change, 2)},
            'usa': {'index': 'S&P 500', 'value': _convert_market_value(sp500_value, 'USD', currency), 'change': round(sp500_change, 2)},
            'europe': {'index': 'Euro Stoxx 50', 'value': _convert_market_value(euro_value, 'EUR', currency), 'change': round(euro_change, 2)}
        }
    except Exception:
        data = {
            'brazil': {'index': 'IBOV', 'value': _convert_market_value(120000, 'BRL', currency), 'change': 1.5},
            'usa': {'index': 'S&P 500', 'value': _convert_market_value(4500, 'USD', currency), 'change': -0.8},
            'europe': {'index': 'Euro Stoxx 50', 'value': _convert_market_value(4200, 'EUR', currency), 'change': 0.3}
        }
    return jsonify(data)

@app.route('/report/complete', methods=['POST'])
@login_required
def send_complete_report():
    form = ReportRequestForm()
    currency = request.form.get('currency', 'BRL')
    if currency not in CURRENCY_MAP:
        currency = 'BRL'
    if form.validate_on_submit():
        email = form.email.data.lower().strip()
        currency_symbol, currency_rate = CURRENCY_MAP[currency]
        user_obj = User.query.filter_by(email=session['user_email']).first()
        txs = [t.to_dict() for t in Transaction.query.filter_by(user_id=user_obj.id).all()]
        report = _format_full_report(txs, currency_rate, currency_symbol)
        sent, error = _try_send_email(email, report)
        if sent:
            flash(f'Relatório completo enviado para {email}.', 'success')
            return redirect(url_for('dashboard', currency=currency))
        if error and 'SMTP' in error:
            flash(f'Configuração SMTP em falta: {error}', 'danger')
        elif error and ('535' in error or 'Username' in error or 'Password' in error):
            flash('Autenticação Gmail falhou. Use uma App Password em vez da senha normal da conta Google.', 'danger')
        elif error:
            flash(f'Erro ao enviar email: {error}', 'danger')
        else:
            flash('Não foi possível enviar o email. Verifique as configurações SMTP no .env.', 'warning')
        flash('O relatório completo está disponível abaixo.', 'info')
        return redirect(url_for('view_complete_report', currency=currency))
    flash('Informe um email válido para receber o relatório completo.', 'danger')
    return redirect(url_for('dashboard', currency=currency))


@app.route('/report/view')
@login_required
def view_complete_report():
    currency = request.args.get('currency', 'BRL')
    if currency not in CURRENCY_MAP:
        currency = 'BRL'
    currency_symbol, currency_rate = CURRENCY_MAP[currency]
    user_obj = User.query.filter_by(email=session['user_email']).first()
    txs = [t.to_dict() for t in Transaction.query.filter_by(user_id=user_obj.id).all()]
    report = _format_full_report(txs, currency_rate, currency_symbol)
    return render_template('report.html',
        report_lines=report.split('\n'),
        currency_symbol=currency_symbol,
        selected_currency=currency,
        user=current_user()
    )


def _convert_market_value(value, base_currency, target_currency):
    base_rate = CURRENCY_MAP.get(base_currency, ('', 1.0))[1]
    target_rate = CURRENCY_MAP.get(target_currency, ('', 1.0))[1]
    if base_rate == 0:
        return 0
    return round(value * (target_rate / base_rate), 2)


def _format_full_report(txs, rate, symbol):
    total_income = round(sum(t['amount'] for t in txs if t['type'] == 'income') * rate, 2)
    total_expense = round(sum(t['amount'] for t in txs if t['type'] == 'expense') * rate, 2)
    balance = round(total_income - total_expense, 2)

    # Análise personalizada
    analysis = _generate_financial_analysis(txs, total_income, total_expense, balance, rate, symbol)

    # Status da saúde financeira
    health_status = _assess_financial_health(total_income, total_expense, balance)

    # Dicas de poupança
    saving_tips = _generate_saving_tips(txs)

    header = [
        f'📊 RELATÓRIO FINANCEIRO COMPLETO — {symbol}',
        '=' * 50,
        f'Total de receitas: {symbol} {total_income:.2f}',
        f'Total de despesas: {symbol} {total_expense:.2f}',
        f'Saldo final: {symbol} {balance:.2f}',
        '',
        '🏥 STATUS DA SAÚDE FINANCEIRA',
        '-' * 30,
        health_status,
        '',
        '📈 ANÁLISE PERSONALIZADA',
        '-' * 25,
    ] + analysis + [
        '',
        '💡 DICAS PARA POUPAR',
        '-' * 18,
    ] + saving_tips + [
        '',
        '📝 DETALHAMENTO DE TRANSAÇÕES',
        '-' * 30,
    ]

    lines = header
    if not txs:
        lines.append('Ainda não há transações registradas.')
    else:
        for t in sorted(txs, key=lambda x: x['date']):
            amt = round(t['amount'] * rate, 2)
            sign = '+' if t['type'] == 'income' else '-'
            lines.append(f"{t['date']} | {t['description']} | {t['category']} | {sign} {symbol} {amt:.2f}")
    return '\n'.join(lines)


def _try_send_email(to_address, body):
    smtp_host = os.environ.get('SMTP_HOST')
    smtp_port = int(os.environ.get('SMTP_PORT', 587))
    smtp_user = os.environ.get('SMTP_USER')
    smtp_password = os.environ.get('SMTP_PASSWORD')
    smtp_from = os.environ.get('SMTP_FROM', smtp_user)
    use_ssl = os.environ.get('SMTP_USE_SSL', 'False').lower() in ('1', 'true', 'yes')
    use_tls = os.environ.get('SMTP_USE_TLS', 'True').lower() in ('1', 'true', 'yes')

    missing = [name for name, value in [
        ('SMTP_HOST', smtp_host),
        ('SMTP_USER', smtp_user),
        ('SMTP_PASSWORD', smtp_password),
        ('SMTP_FROM', smtp_from)
    ] if not value]
    if missing:
        app.logger.info('Email SMTP não configurado. Faltam variáveis: %s. Report content:\n%s', ', '.join(missing), body)
        return False, f'Faltam variáveis SMTP: {", ".join(missing)}'

    try:
        msg = EmailMessage()
        msg['Subject'] = 'Seu relatório financeiro completo'
        msg['From'] = smtp_from
        msg['To'] = to_address
        msg.set_content(body)

        if use_ssl:
            server = smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=20)
        else:
            server = smtplib.SMTP(smtp_host, smtp_port, timeout=20)

        with server:
            if not use_ssl and use_tls:
                server.starttls()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)
        return True, None
    except smtplib.SMTPAuthenticationError as e:
        msg = ("Autenticação falhou. Para Gmail, gere uma App Password em myaccount.google.com → Segurança → Senhas de app. Detalhe: " + str(e))
        app.logger.error("Falha SMTP auth: %s", e)
        return False, msg
    except smtplib.SMTPException as e:
        app.logger.error("Falha SMTP: %s", e)
        return False, f"Erro SMTP: {e}"
    except Exception as e:
        app.logger.error("Falha ao enviar email: %s", e)
        return False, str(e)


# ═══════════════════════════════════════════════════════════
# NOVAS FUNÇÕES - Classificação de Hábitos Financeiros
# ═══════════════════════════════════════════════════════════

def _calculate_habit_score(user_id, txs_dicts):
    """
    Calcula a classificação de hábitos financeiros do utilizador
    Retorna score (0-100) e classificação
    """
    if not txs_dicts:
        return {
            'score': 0,
            'classification': 'unknown',
            'message': 'Sem dados suficientes',
            'breakdown': {
                'expense_ratio': 0,
                'ratio_score': 0,
                'consistency_score': 0,
                'regularity_score': 0,
                'diversity_score': 0,
                'months_tracked': 0,
                'transaction_count': 0
            }
        }

    from collections import defaultdict
    from datetime import datetime
    import statistics

    expenses = [t for t in txs_dicts if t['type'] == 'expense']
    incomes = [t for t in txs_dicts if t['type'] == 'income']

    if not expenses or not incomes:
        return {
            'score': 50,
            'classification': 'average',
            'message': 'Dados limitados para análise completa',
            'breakdown': {
                'expense_ratio': 0,
                'ratio_score': 50,
                'consistency_score': 50,
                'regularity_score': 20,
                'diversity_score': 40,
                'months_tracked': 0,
                'transaction_count': len(txs_dicts)
            }
        }

    # Métrica 1: Rácio Despesa/Receita (peso 40%)
    total_income = sum(t['amount'] for t in incomes)
    total_expense = sum(t['amount'] for t in expenses)
    expense_ratio = (total_expense / total_income) if total_income > 0 else 1.0

    if expense_ratio < 0.5:
        ratio_score = 100
    elif expense_ratio < 0.7:
        ratio_score = 80
    elif expense_ratio < 0.9:
        ratio_score = 60
    elif expense_ratio <= 1.0:
        ratio_score = 40
    else:
        ratio_score = 20

    # Métrica 2: Consistência mensal (peso 30%)
    monthly_income = defaultdict(float)
    monthly_expense = defaultdict(float)

    for t in txs_dicts:
        try:
            date = datetime.strptime(t['date'], '%Y-%m-%d')
            month_key = date.strftime('%Y-%m')
            if t['type'] == 'income':
                monthly_income[month_key] += t['amount']
            else:
                monthly_expense[month_key] += t['amount']
        except ValueError:
            continue

    months = sorted(set(monthly_income.keys()) | set(monthly_expense.keys()))
    savings_by_month = []

    for month in months:
        income = monthly_income.get(month, 0)
        expense = monthly_expense.get(month, 0)
        savings = income - expense
        savings_by_month.append(savings)

    if len(savings_by_month) >= 2:
        try:
            variance = statistics.variance(savings_by_month) if len(savings_by_month) > 1 else 0
            mean_savings = statistics.mean(savings_by_month)
            cv = (abs(variance) ** 0.5 / abs(mean_savings)) if mean_savings != 0 else 1.0
            consistency_score = max(0, 100 - (cv * 50))
        except statistics.StatisticsError:
            consistency_score = 50
    else:
        consistency_score = 50

    # Métrica 3: Registro regular de transações (peso 15%)
    if len(months) >= 3:
        regularity_score = 100
    elif len(months) >= 2:
        regularity_score = 70
    elif len(months) >= 1:
        regularity_score = 40
    else:
        regularity_score = 20

    # Métrica 4: Diversidade de categorias (peso 15%)
    expense_categories = set(t['category'] for t in expenses)
    income_categories = set(t['category'] for t in incomes)
    total_categories = len(expense_categories) + len(income_categories)

    if total_categories >= 8:
        diversity_score = 100
    elif total_categories >= 5:
        diversity_score = 80
    elif total_categories >= 3:
        diversity_score = 60
    else:
        diversity_score = 40

    # Calcular score final
    final_score = (
        ratio_score * 0.40 +
        consistency_score * 0.30 +
        regularity_score * 0.15 +
        diversity_score * 0.15
    )

    # Classificação
    if final_score >= 80:
        classification = 'good'
        message = 'Excelente! Você mantém hábitos financeiros saudáveis.'
    elif final_score >= 60:
        classification = 'average'
        message = 'Bom, mas há espaço para melhorias nos seus hábitos.'
    else:
        classification = 'bad'
        message = 'Atenção! Seus hábitos financeiros precisam de ajustes.'

    return {
        'score': round(final_score),
        'classification': classification,
        'message': message,
        'breakdown': {
            'expense_ratio': round(expense_ratio * 100, 1),
            'ratio_score': round(ratio_score),
            'consistency_score': round(consistency_score),
            'regularity_score': regularity_score,
            'diversity_score': diversity_score,
            'months_tracked': len(months),
            'transaction_count': len(txs_dicts)
        }
    }


def _classify_habits(user_id, txs_dicts):
    """Função legada para compatibilidade - usa _calculate_habit_score"""
    return _calculate_habit_score(user_id, txs_dicts)


# ═══════════════════════════════════════════════════════════
# NOVAS ROTAS - API de Desafios de Poupança
# ═══════════════════════════════════════════════════════════

@app.route('/api/challenges')
@login_required
def api_get_challenges():
    """Lista todos os desafios disponíveis"""
    challenges = Challenge.query.filter_by(is_active=True).all()
    return jsonify([c.to_dict() for c in challenges])


@app.route('/api/challenges/my')
@login_required
def api_get_my_challenges():
    """Lista os desafios do utilizador atual"""
    user = User.query.filter_by(email=session['user_email']).first()
    user_challenges = UserChallenge.query.filter_by(user_id=user.id).all()
    return jsonify([uc.to_dict() for uc in user_challenges])


@app.route('/api/challenges/join', methods=['POST'])
@login_required
def api_join_challenge():
    """Adere a um desafio existente ou cria um desafio personalizado"""
    user = User.query.filter_by(email=session['user_email']).first()
    data = request.get_json()

    challenge_id = data.get('challenge_id')
    custom_title = data.get('custom_title')
    target_days = data.get('target_days', 30)

    if challenge_id:
        challenge = Challenge.query.get(challenge_id)
        if not challenge:
            return jsonify({'success': False, 'error': 'Desafio não encontrado'}), 404
        target_days = challenge.target_days
        title = challenge.title
    else:
        if not custom_title:
            return jsonify({'success': False, 'error': 'Título é obrigatório para desafios personalizados'}), 400
        title = custom_title

    target_date = datetime.utcnow() + timedelta(days=target_days)

    user_challenge = UserChallenge(
        user_id=user.id,
        challenge_id=challenge_id,
        custom_title=custom_title if not challenge_id else None,
        target_date=target_date.date(),
        status='active'
    )
    db.session.add(user_challenge)
    db.session.commit()

    return jsonify({
        'success': True,
        'message': f'Adicionado ao desafio: {title}',
        'user_challenge': user_challenge.to_dict()
    })


@app.route('/api/challenges/progress', methods=['POST'])
@login_required
def api_log_challenge_progress():
    """Registra progresso diário de um desafio"""
    user = User.query.filter_by(email=session['user_email']).first()
    data = request.get_json()

    user_challenge_id = data.get('user_challenge_id')
    success = data.get('success', False)
    amount_saved = data.get('amount_saved', 0.0)
    notes = data.get('notes', '')

    user_challenge = UserChallenge.query.filter_by(
        id=user_challenge_id, user_id=user.id
    ).first()

    if not user_challenge:
        return jsonify({'success': False, 'error': 'Desafio não encontrado'}), 404

    if user_challenge.status != 'active':
        return jsonify({'success': False, 'error': 'Desafio não está ativo'}), 400

    today = datetime.utcnow().date()

    # Verificar se já existe registro para hoje
    existing = ChallengeProgress.query.filter_by(
        user_challenge_id=user_challenge_id, date=today
    ).first()

    if existing:
        existing.success = success
        existing.amount_saved = amount_saved
        existing.notes = notes
    else:
        progress = ChallengeProgress(
            user_challenge_id=user_challenge_id,
            date=today,
            success=success,
            amount_saved=amount_saved,
            notes=notes
        )
        db.session.add(progress)

    # Atualizar estatísticas do desafio
    if success:
        user_challenge.current_streak += 1
        user_challenge.best_streak = max(user_challenge.best_streak, user_challenge.current_streak)
    else:
        user_challenge.current_streak = 0

    user_challenge.total_saved += amount_saved

    # Verificar se completou
    if today >= user_challenge.target_date:
        user_challenge.status = 'completed'
        user_challenge.completed_at = datetime.utcnow()

    db.session.commit()

    return jsonify({
        'success': True,
        'current_streak': user_challenge.current_streak,
        'best_streak': user_challenge.best_streak,
        'total_saved': user_challenge.total_saved
    })


@app.route('/api/challenges/check', methods=['POST'])
@login_required
def api_check_challenge_eligibility():
    """
    Verifica automaticamente se o utilizador cumpriu desafios baseado nas transações
    Ex: desafio 'não gastar em Lazer' verifica se houve gastos nessa categoria
    """
    user = User.query.filter_by(email=session['user_email']).first()
    data = request.get_json()

    user_challenge_id = data.get('user_challenge_id')
    user_challenge = UserChallenge.query.filter_by(
        id=user_challenge_id, user_id=user.id
    ).first()

    if not user_challenge or not user_challenge.challenge_id:
        return jsonify({'success': False, 'error': 'Desafio inválido'}), 400

    challenge = user_challenge.challenge
    today = datetime.utcnow().date()

    # Verificar transações de hoje
    from sqlalchemy import func
    today_expenses = Transaction.query.filter(
        Transaction.user_id == user.id,
        Transaction.type == 'expense',
        func.date(Transaction.date) == today
    ).all()

    success = True
    amount_saved = 0.0

    if challenge.challenge_type == 'no_spend':
        # Desafio de não gastar em nada ou categoria específica
        if challenge.target_category:
            category_expenses = [e for e in today_expenses if e.category == challenge.target_category]
            success = len(category_expenses) == 0
            amount_saved = sum(e.amount for e in category_expenses) if not success else challenge.target_amount or 0
        else:
            success = len(today_expenses) == 0

    elif challenge.challenge_type == 'reduce_category':
        # Comparar com média de gastos na categoria
        # Implementação simplificada
        pass

    return jsonify({
        'success': True,
        'eligible': success,
        'amount_saved': amount_saved,
        'expenses_today': len(today_expenses)
    })


# ═══════════════════════════════════════════════════════════
# NOVAS ROTAS - Modo Economia e Classificação
# ═══════════════════════════════════════════════════════════

@app.route('/api/economy-mode')
@login_required
def api_economy_mode():
    """
    Modo Economia - Retorna recomendações inteligentes baseadas nos dados reais
    """
    user = User.query.filter_by(email=session['user_email']).first()
    txs = [t.to_dict() for t in Transaction.query.filter_by(user_id=user.id).all()]

    recommendations = get_economy_mode_recommendations(txs)

    return jsonify({
        'success': True,
        'data': recommendations
    })


@app.route('/api/habits/score')
@login_required
def api_habit_score():
    """
    Retorna a classificação de hábitos financeiros do utilizador
    """
    user = User.query.filter_by(email=session['user_email']).first()
    txs = [t.to_dict() for t in Transaction.query.filter_by(user_id=user.id).all()]

    score_data = _calculate_habit_score(user.id, txs)

    # Guardar/atualizar cache
    existing = UserHabitScore.query.filter_by(user_id=user.id).first()
    if existing:
        existing.score = score_data['score']
        existing.classification = score_data['classification']
        existing.calculated_at = datetime.utcnow()
    else:
        new_score = UserHabitScore(
            user_id=user.id,
            score=score_data['score'],
            classification=score_data['classification']
        )
        db.session.add(new_score)
    db.session.commit()

    # Adicionar ícones baseados na classificação
    icons = {
        'good': '🟢',
        'average': '🟡',
        'bad': '🔴',
        'unknown': '⚪'
    }
    score_data['icon'] = icons.get(score_data['classification'], '⚪')

    return jsonify({
        'success': True,
        'data': score_data
    })


@app.route('/api/habits/compare')
@login_required
def api_compare_habits():
    """
    Compara hábitos do utilizador com benchmarks
    """
    user = User.query.filter_by(email=session['user_email']).first()
    txs = [t.to_dict() for t in Transaction.query.filter_by(user_id=user.id).all()]

    score_data = _calculate_habit_score(user.id, txs)

    benchmarks = {
        'ideal': {'expense_ratio': 50, 'savings_rate': 20, 'score': 85},
        'good': {'expense_ratio': 70, 'savings_rate': 10, 'score': 70},
        'average': {'expense_ratio': 85, 'savings_rate': 5, 'score': 55},
        'poor': {'expense_ratio': 100, 'savings_rate': 0, 'score': 40}
    }

    user_ratio = score_data['breakdown']['expense_ratio']
    user_savings = 100 - user_ratio if user_ratio < 100 else 0

    comparison = {
        'user': {
            'expense_ratio': user_ratio,
            'savings_rate': user_savings,
            'score': score_data['score'],
            'classification': score_data['classification']
        },
        'benchmarks': benchmarks,
        'position': 'above_average' if score_data['score'] > 65 else 'below_average'
    }

    return jsonify({
        'success': True,
        'data': comparison
    })


# ═══════════════════════════════════════════════════════════
# NOVAS ROTAS - Páginas Web das Funcionalidades
# ═══════════════════════════════════════════════════════════

@app.route('/challenges')
@login_required
def challenges_page():
    """Página de desafios de poupança"""
    user = User.query.filter_by(email=session['user_email']).first()

    # Buscar desafios disponíveis
    available_challenges = Challenge.query.filter_by(is_active=True).all()

    # Buscar desafios do utilizador
    my_challenges = UserChallenge.query.filter_by(
        user_id=user.id
    ).order_by(UserChallenge.started_at.desc()).all()

    # Enriquecer com dados do challenge
    my_challenges_enriched = []
    for uc in my_challenges:
        data = uc.to_dict()
        if uc.challenge:
            data['title'] = uc.challenge.title
            data['description'] = uc.challenge.description
            data['difficulty'] = uc.challenge.difficulty
            data['points'] = uc.challenge.points
        else:
            data['title'] = uc.custom_title or 'Desafio Personalizado'
            data['description'] = 'Desafio criado por você'
            data['difficulty'] = 'custom'
            data['points'] = 50
        my_challenges_enriched.append(data)

    return render_template('challenges.html',
        user=current_user(),
        available_challenges=[c.to_dict() for c in available_challenges],
        my_challenges=my_challenges_enriched
    )


@app.route('/economy-mode')
@login_required
def economy_mode_page():
    """Página do Modo Economia - Recomendações Inteligentes"""
    user = User.query.filter_by(email=session['user_email']).first()
    txs = [t.to_dict() for t in Transaction.query.filter_by(user_id=user.id).all()]

    recommendations = get_economy_mode_recommendations(txs)

    return render_template('economy_mode.html',
        user=current_user(),
        tips=recommendations['tips'],
        summary=recommendations['summary'],
        patterns=recommendations['patterns']
    )


@app.route('/habits')
@login_required
def habits_page():
    """Página de Classificação de Hábitos"""
    user = User.query.filter_by(email=session['user_email']).first()
    txs = [t.to_dict() for t in Transaction.query.filter_by(user_id=user.id).all()]

    score_data = _calculate_habit_score(user.id, txs)

    # Guardar cache
    existing = UserHabitScore.query.filter_by(user_id=user.id).first()
    if existing:
        existing.score = score_data['score']
        existing.classification = score_data['classification']
        existing.expense_ratio = score_data['breakdown']['expense_ratio'] / 100
        existing.calculated_at = datetime.utcnow()
    else:
        new_score = UserHabitScore(
            user_id=user.id,
            score=score_data['score'],
            classification=score_data['classification'],
            expense_ratio=score_data['breakdown']['expense_ratio'] / 100
        )
        db.session.add(new_score)
    db.session.commit()

    # Classificações com emojis
    classifications = {
        'good': {'emoji': '🏆', 'label': 'Excelente', 'color': 'success'},
        'average': {'emoji': '📊', 'label': 'Bom', 'color': 'warning'},
        'bad': {'emoji': '⚠️', 'label': 'Precisa Melhorar', 'color': 'danger'},
        'unknown': {'emoji': '❓', 'label': 'Sem Dados', 'color': 'secondary'}
    }

    return render_template('habits.html',
        user=current_user(),
        score=score_data,
        classification=classifications.get(score_data['classification'], classifications['unknown']),
        min=min
    )


@app.route('/simulator')
@login_required
def simulator_page():
    """Página do Simulador de Poupança"""
    return render_template('simulator.html', user=current_user())


# ═══════════════════════════════════════════════════════════
# NOVAS ROTAS - Simulador de Poupança (API)
# ═══════════════════════════════════════════════════════════

@app.route('/api/simulator/simple', methods=['POST'])
@login_required
def api_simulator_simple():
    """
    Simulação simples de poupança
    Body: {monthly_contribution, months, annual_rate, initial_amount, goal_amount}
    """
    data = request.get_json()

    result = simulate_monthly_savings(
        monthly_contribution=float(data.get('monthly_contribution', 500)),
        months=int(data.get('months', 24)),
        annual_interest_rate=float(data.get('annual_rate', 0.10)),
        initial_amount=float(data.get('initial_amount', 0)),
        goal_amount=float(data.get('goal_amount')) if data.get('goal_amount') else None,
        show_monthly_breakdown=data.get('show_breakdown', True)
    )

    return jsonify({'success': True, 'simulation': result})


@app.route('/api/simulator/personalized', methods=['POST'])
@login_required
def api_simulator_personalized():
    """
    Simulação baseada nos dados atuais do utilizador + valor adicional
    """
    user = User.query.filter_by(email=session['user_email']).first()
    data = request.get_json()

    txs = [t.to_dict() for t in Transaction.query.filter_by(user_id=user.id).all()]

    result = simulate_from_current_data(
        transactions=txs,
        additional_monthly=float(data.get('additional_monthly', 0)),
        months=int(data.get('months', 24))
    )

    return jsonify({'success': True, 'simulation': result})


@app.route('/api/simulator/compare', methods=['POST'])
@login_required
def api_simulator_compare():
    """
    Compara múltiplos cenários de investimento
    """
    data = request.get_json()

    result = compare_scenarios(
        monthly_contribution=float(data.get('monthly_contribution', 500))
    )

    return jsonify({'success': True, 'comparison': result})

# Segurança: cabeçalhos HTTP e cookie seguro
@app.after_request
def set_security_headers(response):
    # Content Security Policy mínima (permitir apenas recursos locais)
    response.headers['Content-Security-Policy'] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdnjs.cloudflare.com; "
        "font-src 'self' https://fonts.gstatic.com https://cdnjs.cloudflare.com; "
        "img-src 'self' data: blob:; "
        "connect-src 'self'"
    )
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['X-Frame-Options'] = 'DENY'
    # Habilitar cookie Secure quando a aplicação está em HTTPS
    if request.is_secure:
        response.set_cookie('session', secure=True, httponly=True, samesite='Lax')
    return response

if __name__ == '__main__':
    debug_mode = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'
    app.run(debug=debug_mode, port=5152)
