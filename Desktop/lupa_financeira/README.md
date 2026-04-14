# 🔍 Lupa Financeira

App de controle financeiro pessoal com dashboard visual, gráficos e gestão de transações.

## Instalação rápida

```bash
python -m venv venv
source venv/bin/activate        # Linux/Mac
venv\Scripts\activate           # Windows

pip install -r requirements.txt

cp .env.example .env
# Edite o .env com sua SECRET_KEY

python app.py
```

Acesse: http://localhost:5152

## Funcionalidades

- Login e cadastro seguros (senha com hash)
- Dashboard com KPIs: saldo, entradas, saídas
- Gráfico de barras mensal (últimos 6 meses)
- Gráfico de rosca por categoria de despesas
- Cadastro de transações com categorias
- Filtros por tipo e categoria
- Exclusão de transações
- Interface responsiva e moderna

## Próximos passos recomendados

- Adicionar banco de dados (SQLAlchemy + SQLite/PostgreSQL)
- Exportar relatório em PDF/Excel
- Metas financeiras mensais
- Alertas de gastos por categoria
