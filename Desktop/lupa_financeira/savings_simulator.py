"""
Simulador de Poupança - Calcula projeções de poupança no terminal
"""

from datetime import datetime, timedelta
from collections import defaultdict


def simulate_monthly_savings(
    monthly_contribution,
    months=12,
    annual_interest_rate=0.10,
    initial_amount=0.0,
    goal_amount=None,
    show_monthly_breakdown=True
):
    """
    Simula poupança mensal com juros compostos

    Args:
        monthly_contribution: Valor mensal a poupar
        months: Número de meses para simular (padrão: 12)
        annual_interest_rate: Taxa de juros anual (padrão: 10% CDI)
        initial_amount: Valor inicial já existente
        goal_amount: Meta de poupança (opcional)
        show_monthly_breakdown: Mostrar detalhes de cada mês

    Returns:
        Dicionário com resultados da simulação
    """
    monthly_rate = annual_interest_rate / 12
    balance = initial_amount
    total_contributed = initial_amount
    monthly_details = []

    for month in range(1, months + 1):
        interest = balance * monthly_rate
        balance += monthly_contribution + interest
        total_contributed += monthly_contribution

        if show_monthly_breakdown:
            monthly_details.append({
                'month': month,
                'contribution': monthly_contribution,
                'interest': round(interest, 2),
                'balance': round(balance, 2),
                'total_contributed': round(total_contributed, 2)
            })

    total_interest = balance - total_contributed
    goal_reached = False
    months_to_goal = None

    # Calcular meses até atingir a meta (se fornecida)
    if goal_amount and goal_amount > 0:
        test_balance = initial_amount
        test_months = 0
        while test_balance < goal_amount and test_months < 600:  # max 50 anos
            test_balance = test_balance * (1 + monthly_rate) + monthly_contribution
            test_months += 1

        if test_balance >= goal_amount:
            months_to_goal = test_months
            goal_reached = True

    return {
        'final_balance': round(balance, 2),
        'total_contributed': round(total_contributed, 2),
        'total_interest': round(total_interest, 2),
        'months': months,
        'monthly_contribution': monthly_contribution,
        'annual_rate': annual_interest_rate * 100,
        'interest_percentage': round((total_interest / balance * 100) if balance > 0 else 0, 1),
        'monthly_details': monthly_details,
        'goal': {
            'target': goal_amount,
            'months_to_reach': months_to_goal,
            'will_reach': goal_reached
        } if goal_amount else None
    }


def simulate_from_current_data(transactions, additional_monthly=0, months=12):
    """
    Simula baseado nos dados atuais do utilizador + contribuição adicional

    Args:
        transactions: Lista de transações do utilizador
        additional_monthly: Valor adicional a poupar por mês
        months: Meses para simular

    Returns:
        Resultado da simulação personalizada
    """
    # Calcular poupança média mensal atual
    incomes = [t for t in transactions if t['type'] == 'income']
    expenses = [t for t in transactions if t['type'] == 'expense']

    monthly_income = defaultdict(float)
    monthly_expense = defaultdict(float)

    for t in incomes:
        try:
            date = datetime.strptime(t['date'], '%Y-%m-%d')
            monthly_income[date.strftime('%Y-%m')] += t['amount']
        except ValueError:
            continue

    for t in expenses:
        try:
            date = datetime.strptime(t['date'], '%Y-%m-%d')
            monthly_expense[date.strftime('%Y-%m')] += t['amount']
        except ValueError:
            continue

    # Calcular média de poupança mensal
    months_with_data = set(monthly_income.keys()) | set(monthly_expense.keys())
    if months_with_data:
        avg_monthly_income = sum(monthly_income.values()) / len(months_with_data)
        avg_monthly_expense = sum(monthly_expense.values()) / len(months_with_data)
        current_savings = avg_monthly_income - avg_monthly_expense
    else:
        avg_monthly_income = 0
        avg_monthly_expense = 0
        current_savings = 0

    total_monthly = current_savings + additional_monthly

    if total_monthly <= 0:
        return {
            'error': 'Poupança mensal é zero ou negativa. Revise suas finanças antes de simular.',
            'current_savings_rate': round(current_savings, 2)
        }

    # Simular com os dados atuais + adicional
    result = simulate_monthly_savings(
        monthly_contribution=total_monthly,
        months=months,
        show_monthly_breakdown=True
    )

    result['based_on'] = {
        'avg_monthly_income': round(avg_monthly_income, 2),
        'avg_monthly_expense': round(avg_monthly_expense, 2),
        'current_savings': round(current_savings, 2),
        'additional_monthly': additional_monthly,
        'total_monthly_savings': round(total_monthly, 2)
    }

    return result


def compare_scenarios(monthly_contribution, scenarios=None):
    """
    Compara múltiplos cenários de poupança

    Args:
        monthly_contribution: Contribuição base mensal
        scenarios: Lista de cenários para comparar (taxas de juros)

    Returns:
        Comparação entre cenários
    """
    if scenarios is None:
        scenarios = [
            {'name': 'Poupança (6% a.a.)', 'rate': 0.06},
            {'name': 'CDB 100% CDI (10% a.a.)', 'rate': 0.10},
            {'name': 'CDB 120% CDI (12% a.a.)', 'rate': 0.12},
            {'name': 'Tesouro IPCA+ ( IPCA + 6%)', 'rate': 0.13},
        ]

    results = []
    for scenario in scenarios:
        sim = simulate_monthly_savings(
            monthly_contribution=monthly_contribution,
            months=60,  # 5 anos
            annual_interest_rate=scenario['rate'],
            show_monthly_breakdown=False
        )
        sim['scenario_name'] = scenario['name']
        results.append(sim)

    return {
        'monthly_contribution': monthly_contribution,
        'period_years': 5,
        'scenarios': results
    }


def print_simulation_report(result):
    """Imprime o relatório da simulação no terminal"""
    if 'error' in result:
        print("\n" + "="*60)
        print("ERRO NA SIMULAÇÃO")
        print("="*60)
        print(f"{result['error']}")
        print("="*60 + "\n")
        return

    print("\n" + "="*60)
    print("SIMULADOR DE POUPANÇA - RESULTADO")
    print("="*60)

    if 'based_on' in result:
        print("\n📊 BASEADO NOS SEUS DADOS:")
        print(f"   Renda mensal média:    R$ {result['based_on']['avg_monthly_income']:,.2f}")
        print(f"   Despesas mensais:      R$ {result['based_on']['avg_monthly_expense']:,.2f}")
        print(f"   Poupança atual:        R$ {result['based_on']['current_savings']:,.2f}")
        print(f"   + Adicional planejado: R$ {result['based_on']['additional_monthly']:,.2f}")
        print(f"   = Total mensal:        R$ {result['based_on']['total_monthly_savings']:,.2f}")

    print(f"\n💰 PARÂMETROS DA SIMULAÇÃO:")
    print(f"   Contribuição mensal:   R$ {result['monthly_contribution']:,.2f}")
    print(f"   Período:               {result['months']} meses ({result['months']/12:.1f} anos)")
    print(f"   Taxa de juros:         {result['annual_rate']:.1f}% ao ano")

    print(f"\n📈 RESULTADO FINAL:")
    print(f"   Saldo acumulado:       R$ {result['final_balance']:,.2f}")
    print(f"   Total contribuído:     R$ {result['total_contributed']:,.2f}")
    print(f"   Juros ganhos:          R$ {result['total_interest']:,.2f} ({result['interest_percentage']}% do total)")

    if result.get('goal') and result['goal']['target']:
        goal = result['goal']
        print(f"\n🎯 META DE R$ {goal['target']:,.2f}:")
        if goal['will_reach']:
            years = goal['months_to_reach'] / 12
            print(f"   Meta atingida em:      {goal['months_to_reach']} meses ({years:.1f} anos)")
        else:
            print(f"   Meta não será atingida no período simulado")

    if 'monthly_details' in result and len(result['monthly_details']) <= 24:
        print(f"\n📅 DETALHAMENTO MENSAL:")
        print("-" * 60)
        print(f"{'Mês':<6} {'Contribuição':<15} {'Juros':<15} {'Saldo':<15}")
        print("-" * 60)
        for detail in result['monthly_details']:
            print(f"{detail['month']:<6} R$ {detail['contribution']:<13,.2f} R$ {detail['interest']:<13,.2f} R$ {detail['balance']:<13,.2f}")

    print("="*60 + "\n")


def print_comparison_report(result):
    """Imprime comparação de cenários no terminal"""
    print("\n" + "="*70)
    print("COMPARAÇÃO DE CENÁRIOS DE INVESTIMENTO")
    print("="*70)
    print(f"\nContribuição mensal: R$ {result['monthly_contribution']:,.2f}")
    print(f"Período: {result['period_years']} anos")
    print("\n" + "-"*70)
    print(f"{'Cenário':<30} {'Saldo Final':<15} {'Juros':<15} {'Rentabilidade'}")
    print("-"*70)

    for scenario in result['scenarios']:
        rent = scenario['interest_percentage']
        print(f"{scenario['scenario_name']:<30} R$ {scenario['final_balance']:<13,.2f} "
              f"R$ {scenario['total_interest']:<13,.2f} {rent}%")

    print("="*70)
    print("\n💡 Nota: Projeções são estimativas. Rentabilidade passada")
    print("   não garante rentabilidade futura. Consulte um assessor.")
    print("="*70 + "\n")


# ═══════════════════════════════════════════════════════════
# FUNÇÕES DE CLI PARA TESTE
# ═══════════════════════════════════════════════════════════

if __name__ == '__main__':
    import sys

    print("\n" + "="*60)
    print("SIMULADOR DE POUPANÇA - CLI")
    print("="*60)

    if len(sys.argv) > 1:
        command = sys.argv[1]

        if command == 'simple':
            # Simulação simples: python savings_simulator.py simple 500 24
            contrib = float(sys.argv[2]) if len(sys.argv) > 2 else 500
            months = int(sys.argv[3]) if len(sys.argv) > 3 else 24
            result = simulate_monthly_savings(contrib, months)
            print_simulation_report(result)

        elif command == 'goal':
            # Com meta: python savings_simulator.py goal 500 120 10000
            contrib = float(sys.argv[2]) if len(sys.argv) > 2 else 500
            months = int(sys.argv[3]) if len(sys.argv) > 3 else 60
            goal = float(sys.argv[4]) if len(sys.argv) > 4 else 50000
            result = simulate_monthly_savings(contrib, months, goal_amount=goal)
            print_simulation_report(result)

        elif command == 'compare':
            # Comparar cenários: python savings_simulator.py compare 1000
            contrib = float(sys.argv[2]) if len(sys.argv) > 2 else 1000
            result = compare_scenarios(contrib)
            print_comparison_report(result)

        else:
            print("Comandos disponíveis:")
            print("  simple [valor] [meses]     - Simulação simples")
            print("  goal [valor] [meses] [meta] - Simulação com meta")
            print("  compare [valor]            - Comparar cenários de investimento")
    else:
        # Demonstração padrão
        print("\nDemonstração com valores padrão...")
        print("Use: python savings_simulator.py [comando] [args...]\n")

        result = simulate_monthly_savings(500, 24, goal_amount=12000)
        print_simulation_report(result)

        print("\n" + "-"*60)
        print("COMPARAÇÃO DE CENÁRIOS (R$ 500/mês por 5 anos):")
        print("-"*60)

        result = compare_scenarios(500)
        print_comparison_report(result)
