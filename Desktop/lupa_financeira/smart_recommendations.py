"""
Módulo de Recomendações Inteligentes de Poupança
Analisa os dados reais do utilizador e gera dicas personalizadas
"""

from datetime import datetime, timedelta
from collections import defaultdict
import statistics


class SmartRecommender:
    """Gera recomendações personalizadas baseadas nos dados reais do utilizador"""

    def __init__(self, transactions):
        """
        Args:
            transactions: Lista de dicionários com transações (formato da app atual)
        """
        self.transactions = transactions
        self.expenses = [t for t in transactions if t['type'] == 'expense']
        self.incomes = [t for t in transactions if t['type'] == 'income']

    def analyze_spending_patterns(self):
        """Analisa padrões de gasto do utilizador"""
        analysis = {
            'category_trends': {},
            'weekly_pattern': {},
            'unusual_spending': [],
            'recurring_expenses': []
        }

        # Análise por categoria
        category_amounts = defaultdict(list)
        for t in self.expenses:
            try:
                date = datetime.strptime(t['date'], '%Y-%m-%d')
                month_key = date.strftime('%Y-%m')
                category_amounts[t['category']].append({
                    'amount': t['amount'],
                    'month': month_key,
                    'date': date
                })
            except ValueError:
                continue

        # Calcular tendências por categoria
        for cat, items in category_amounts.items():
            if len(items) >= 2:
                amounts = [i['amount'] for i in items]
                avg = statistics.mean(amounts)
                try:
                    stdev = statistics.stdev(amounts)
                except statistics.StatisticsError:
                    stdev = 0

                # Agrupar por mês
                monthly_totals = defaultdict(float)
                for item in items:
                    monthly_totals[item['month']] += item['amount']

                months = sorted(monthly_totals.keys())
                if len(months) >= 2:
                    trend = 'increasing' if monthly_totals[months[-1]] > monthly_totals[months[-2]] else 'decreasing'
                else:
                    trend = 'stable'

                analysis['category_trends'][cat] = {
                    'average': round(avg, 2),
                    'trend': trend,
                    'volatility': round(stdev / avg if avg > 0 else 0, 2),
                    'months_tracked': len(months)
                }

        # Detectar gastos recorrentes (mesma categoria, valor similar, mesma data)
        recurring = self._detect_recurring_expenses()
        analysis['recurring_expenses'] = recurring

        # Detectar gastos incomuns (acima da média)
        for cat, data in analysis['category_trends'].items():
            recent_expenses = [t for t in self.expenses if t['category'] == cat]
            for t in recent_expenses[-5:]:  # últimos 5 gastos
                try:
                    if t['amount'] > data['average'] * 1.5:
                        analysis['unusual_spending'].append({
                            'category': cat,
                            'amount': t['amount'],
                            'average': data['average'],
                            'date': t['date'],
                            'description': t.get('description', '')
                        })
                except (KeyError, TypeError):
                    continue

        return analysis

    def _detect_recurring_expenses(self):
        """Detecta despesas recorrentes baseadas em padrões"""
        recurring = []
        category_groups = defaultdict(list)

        for t in self.expenses:
            category_groups[t['category']].append(t)

        for cat, items in category_groups.items():
            if len(items) < 3:
                continue

            # Agrupar por valor aproximado
            amount_groups = defaultdict(list)
            for item in items:
                # Agrupar valores similares (±10%)
                key = round(item['amount'] / 10) * 10
                amount_groups[key].append(item)

            for amount_key, similar_items in amount_groups.items():
                if len(similar_items) >= 3:
                    # Verificar se ocorrem em intervalos regulares
                    dates = sorted([datetime.strptime(i['date'], '%Y-%m-%d') for i in similar_items])
                    intervals = [(dates[i+1] - dates[i]).days for i in range(len(dates)-1)]

                    if len(intervals) >= 2:
                        avg_interval = statistics.mean(intervals)
                        if avg_interval <= 35:  # aproximadamente mensal
                            recurring.append({
                                'category': cat,
                                'estimated_amount': amount_key,
                                'frequency': 'monthly' if 25 <= avg_interval <= 35 else f'every {int(avg_interval)} days',
                                'occurrences': len(similar_items)
                            })

        return recurring

    def generate_smart_tips(self):
        """Gera dicas personalizadas baseadas na análise"""
        tips = []
        analysis = self.analyze_spending_patterns()

        if not self.transactions:
            return ["Adicione transações para receber recomendações personalizadas."]

        # 1. Análise de categorias problemáticas
        for cat, data in analysis['category_trends'].items():
            if data['trend'] == 'increasing':
                tips.append({
                    'type': 'warning',
                    'category': cat,
                    'message': f"Gastos com {cat} estão em aumento. Média: R$ {data['average']:.2f}. Considere estabelecer um limite.",
                    'potential_savings': round(data['average'] * 0.2, 2),
                    'priority': 'high' if data['volatility'] > 0.5 else 'medium'
                })

            if data['volatility'] > 0.7:
                tips.append({
                    'type': 'info',
                    'category': cat,
                    'message': f"Gastos com {cat} são muito irregulares. Torná-los mais previsíveis ajuda no planejamento.",
                    'potential_savings': round(data['average'] * 0.15, 2),
                    'priority': 'medium'
                })

        # 2. Detecção de gastos recorrentes
        if analysis['recurring_expenses']:
            total_recurring = sum(r['estimated_amount'] for r in analysis['recurring_expenses'])
            tips.append({
                'type': 'insight',
                'message': f"Detectados {len(analysis['recurring_expenses'])} gastos recorrentes (R$ {total_recurring:.2f}/mês). Revise se todos são necessários.",
                'potential_savings': round(total_recurring * 0.1, 2),
                'priority': 'high'
            })

        # 3. Análise de gastos incomuns
        for unusual in analysis['unusual_spending'][-3:]:  # top 3
            excess = unusual['amount'] - unusual['average']
            tips.append({
                'type': 'alert',
                'category': unusual['category'],
                'message': f"Gasto incomum em {unusual['category']}: R$ {unusual['amount']:.2f} (média: R$ {unusual['average']:.2f})",
                'potential_savings': round(excess, 2),
                'priority': 'high'
            })

        # 4. Recomendações baseadas em percentuais ideais
        total_income = sum(t['amount'] for t in self.incomes)
        total_expense = sum(t['amount'] for t in self.expenses)

        if total_income > 0:
            expense_ratio = (total_expense / total_income) * 100

            # Regra 50/30/20
            needs_categories = ['Moradia', 'Alimentação', 'Transporte', 'Saúde', 'Contas']
            wants_categories = ['Lazer', 'Vestuário', 'Assinaturas']
            needs = sum(t['amount'] for t in self.expenses if t['category'] in needs_categories)
            wants = sum(t['amount'] for t in self.expenses if t['category'] in wants_categories)

            needs_pct = (needs / total_income) * 100
            wants_pct = (wants / total_income) * 100

            if needs_pct > 50:
                tips.append({
                    'type': 'critical',
                    'message': f"Necessidades consomem {needs_pct:.1f}% da renda (ideal: 50%). Procure reduzir custos fixos.",
                    'potential_savings': round((needs_pct - 50) / 100 * total_income, 2),
                    'priority': 'critical'
                })

            if wants_pct > 30:
                tips.append({
                    'type': 'suggestion',
                    'message': f"Desejos consomem {wants_pct:.1f}% da renda (ideal: 30%). Oportunidade de poupar mais.",
                    'potential_savings': round((wants_pct - 30) / 100 * total_income, 2),
                    'priority': 'medium'
                })

            # Sugestão de poupança ideal
            savings_potential = total_income * 0.2 - (total_income - total_expense) if total_income > total_expense else total_income * 0.2
            if savings_potential > 0:
                tips.append({
                    'type': 'goal',
                    'message': f"Baseado na sua renda, objetivo de poupança ideal: R$ {total_income * 0.2:.2f}/mês ({savings_potential:.2f} a ajustar).",
                    'potential_savings': round(savings_potential, 2),
                    'priority': 'high'
                })

        # Ordenar por prioridade e potencial de economia
        priority_order = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}
        tips.sort(key=lambda x: (priority_order.get(x['priority'], 4), -x.get('potential_savings', 0)))

        return tips[:8]  # top 8 dicas

    def get_summary(self):
        """Retorna um resumo da situação financeira"""
        total_income = sum(t['amount'] for t in self.incomes)
        total_expense = sum(t['amount'] for t in self.expenses)
        balance = total_income - total_expense

        category_expenses = defaultdict(float)
        for t in self.expenses:
            category_expenses[t['category']] += t['amount']

        top_expenses = sorted(category_expenses.items(), key=lambda x: x[1], reverse=True)[:3]

        return {
            'total_income': round(total_income, 2),
            'total_expense': round(total_expense, 2),
            'balance': round(balance, 2),
            'savings_rate': round((balance / total_income * 100) if total_income > 0 else 0, 1),
            'top_expense_categories': top_expenses,
            'transaction_count': len(self.transactions)
        }


def get_economy_mode_recommendations(transactions):
    """
    Função principal para o Modo Economia
    Args:
        transactions: Lista de transações do utilizador
    Returns:
        Dicionário com dicas e análise completa
    """
    recommender = SmartRecommender(transactions)

    return {
        'tips': recommender.generate_smart_tips(),
        'summary': recommender.get_summary(),
        'patterns': recommender.analyze_spending_patterns()
    }
