# Setup - PostgreSQL & SQLAlchemy

## 1️⃣ Instalar Dependências

```bash
pip install -r requirements.txt
```

Dependências adicionadas:
- `flask-sqlalchemy` - ORM para Flask
- `sqlalchemy` - Biblioteca de acesso a BD
- `psycopg2-binary` - Driver PostgreSQL para Python

---

## 2️⃣ Configurar Variável de Ambiente

Edite `.env`:

```env
DATABASE_URL=postgresql://user:password@localhost:5432/lupa_financeira
```

Exemplo para desenvolvimento local com PostgreSQL padrão:

```env
DATABASE_URL=postgresql://postgres:senha_aqui@localhost:5432/lupa_financeira
```

---

## 3️⃣ Criar Banco de Dados (PostgreSQL)

```sql
CREATE DATABASE lupa_financeira
  ENCODING 'UTF8'
  OWNER postgres;
```

Ou via psql:

```bash
psql -U postgres -c "CREATE DATABASE lupa_financeira;"
```

---

## 4️⃣ Rodar a Aplicação

```bash
python app.py
```

As tabelas serão criadas automaticamente na primeira conexão:

- `users` - Usuários do sistema
- `transactions` - Transações financeiras
- `reset_codes` - Códigos de reset de senha

---

## 5️⃣ Testar Conexão

```bash
python -c "from app import app, db; print('✓ Banco conectado'); print(db.engine.url)"
```

---

## ⚠️ Alternativa: SQLite (Desenvolvimento)

Se não tiver PostgreSQL instalado, configure para usar SQLite:

```env
DATABASE_URL=sqlite:///lupa_financeira.db
```

(Padrão se DATABASE_URL não estiver definida)

---

## 🔄 Migração de Dados (em-memória → PostgreSQL)

Dados anteriores (em memória) serão perdidos.

Para transferir, use um script de exportação antes:

```python
# Backup em-memória
import json
with open('backup.json', 'w') as f:
    json.dump({'users': users, 'transactions': dict(transactions)}, f)
```

E importe depois na aplicação.
