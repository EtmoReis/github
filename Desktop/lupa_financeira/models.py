from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    transactions = db.relationship('Transaction', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    reset_codes = db.relationship('ResetCode', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'first_name': self.first_name,
            'last_name': self.last_name,
        }

class Transaction(db.Model):
    __tablename__ = 'transactions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    type = db.Column(db.String(20), nullable=False)  # 'income' ou 'expense'
    category = db.Column(db.String(50), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    description = db.Column(db.String(100), nullable=False)
    date = db.Column(db.Date, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'type': self.type,
            'category': self.category,
            'amount': self.amount,
            'description': self.description,
            'date': self.date.isoformat() if isinstance(self.date, str) is False else self.date,
        }

class ResetCode(db.Model):
    __tablename__ = 'reset_codes'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    code = db.Column(db.String(6), unique=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expiry = db.Column(db.DateTime, nullable=False)
    used = db.Column(db.Boolean, default=False)

    def is_valid(self):
        return not self.used and datetime.utcnow() < self.expiry


# ═══════════════════════════════════════════════════════════
# NOVOS MODELOS - Sistema de Desafios de Poupança
# ═══════════════════════════════════════════════════════════

class Challenge(db.Model):
    """Desafios pré-definidos disponíveis para todos os utilizadores"""
    __tablename__ = 'challenges'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    challenge_type = db.Column(db.String(50), nullable=False)  # 'no_spend', 'save_amount', 'reduce_category', 'streak'
    target_days = db.Column(db.Integer, nullable=False)  # duração do desafio
    target_amount = db.Column(db.Float, nullable=True)  # valor alvo (para desafios de poupança)
    target_category = db.Column(db.String(50), nullable=True)  # categoria alvo (ex: 'Lazer')
    difficulty = db.Column(db.String(20), default='medium')  # 'easy', 'medium', 'hard'
    points = db.Column(db.Integer, default=100)  # pontos ao completar
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)

    user_challenges = db.relationship('UserChallenge', backref='challenge', lazy='dynamic', cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'challenge_type': self.challenge_type,
            'target_days': self.target_days,
            'target_amount': self.target_amount,
            'target_category': self.target_category,
            'difficulty': self.difficulty,
            'points': self.points,
            'is_active': self.is_active
        }


class UserChallenge(db.Model):
    """Desafios aceites/criados por um utilizador específico"""
    __tablename__ = 'user_challenges'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    challenge_id = db.Column(db.Integer, db.ForeignKey('challenges.id'), nullable=True)  # null = desafio personalizado
    custom_title = db.Column(db.String(100), nullable=True)  # para desafios personalizados
    status = db.Column(db.String(20), default='active')  # 'active', 'completed', 'failed', 'cancelled'
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime, nullable=True)
    target_date = db.Column(db.Date, nullable=False)  # data limite para completar
    current_streak = db.Column(db.Integer, default=0)
    best_streak = db.Column(db.Integer, default=0)
    total_saved = db.Column(db.Float, default=0.0)  # valor poupado neste desafio

    # Relações
    progress_logs = db.relationship('ChallengeProgress', backref='user_challenge', lazy='dynamic', cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'challenge_id': self.challenge_id,
            'custom_title': self.custom_title,
            'status': self.status,
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'target_date': self.target_date.isoformat() if self.target_date else None,
            'current_streak': self.current_streak,
            'best_streak': self.best_streak,
            'total_saved': self.total_saved,
            'days_remaining': (self.target_date - datetime.utcnow().date()).days if self.target_date else 0
        }


class ChallengeProgress(db.Model):
    """Log diário do progresso de cada desafio"""
    __tablename__ = 'challenge_progress'

    id = db.Column(db.Integer, primary_key=True)
    user_challenge_id = db.Column(db.Integer, db.ForeignKey('user_challenges.id'), nullable=False, index=True)
    date = db.Column(db.Date, nullable=False, index=True)
    success = db.Column(db.Boolean, default=False)  # True = cumpriu o desafio nesse dia
    amount_saved = db.Column(db.Float, default=0.0)  # valor poupado nesse dia
    notes = db.Column(db.String(255), nullable=True)  # notas opcionais
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (db.UniqueConstraint('user_challenge_id', 'date', name='unique_daily_progress'),)

    def to_dict(self):
        return {
            'id': self.id,
            'date': self.date.isoformat() if self.date else None,
            'success': self.success,
            'amount_saved': self.amount_saved,
            'notes': self.notes
        }


class UserHabitScore(db.Model):
    """Cache da classificação de hábitos financeiros do utilizador (atualizado periodicamente)"""
    __tablename__ = 'user_habit_scores'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True, unique=True)
    score = db.Column(db.Integer, nullable=False)  # 0-100
    classification = db.Column(db.String(20), nullable=False)  # 'good', 'average', 'bad'
    consistency_rate = db.Column(db.Float, default=0.0)  # taxa de consistência (0-1)
    expense_ratio = db.Column(db.Float, default=0.0)  # rácio despesa/receita
    monthly_variance = db.Column(db.Float, default=0.0)  # variação mensal das despesas
    calculated_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'score': self.score,
            'classification': self.classification,
            'consistency_rate': round(self.consistency_rate, 2),
            'expense_ratio': round(self.expense_ratio, 2),
            'monthly_variance': round(self.monthly_variance, 2),
            'calculated_at': self.calculated_at.isoformat() if self.calculated_at else None
        }
