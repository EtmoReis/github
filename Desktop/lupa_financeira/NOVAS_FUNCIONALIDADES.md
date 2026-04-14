# Novas Funcionalidades - Lupa Financeira

## Resumo das Alterações

Este documento descreve as 4 novas funcionalidades adicionadas à aplicação Lupa Financeira.

---

## 1. Sistema de Desafios de Poupança

### Ficheiros Alterados
- `models.py` - Novos modelos: `Challenge`, `UserChallenge`, `ChallengeProgress`
- `app.py` - Rotas API e páginas
- `templates/challenges.html` - Interface web

### Funcionalidades
- **Desafios Pré-definidos**: 6 desafios criados automaticamente
  - Sem Lazer por 7 Dias (Fácil)
  - Sem Delivery por 14 Dias (Médio)
  - Poupança de R$ 500 (Médio)
  - Super Economia - 30 Dias (Difícil)
  - Streak de 21 Dias (Fácil)
  - Sem Transporte App por 5 Dias (Fácil)

- **Desafios Personalizados**: Utilizador pode criar seus próprios desafios
- **Progresso Diário**: Registro de sucesso/falha por dia
- **Streaks**: Acompanhamento de sequência de dias
- **Integração com Transações**: Verificação automática de elegibilidade

### Endpoints API
```
GET  /api/challenges              - Lista desafios disponíveis
GET  /api/challenges/my           - Lista desafios do utilizador
POST /api/challenges/join         - Participar em desafio
POST /api/challenges/progress     - Registrar progresso
POST /api/challenges/check        - Verificar elegibilidade
```

### Página Web
Aceder em: `/challenges`

---

## 2. Modo Economia (Recomendações Inteligentes)

### Ficheiros Criados
- `smart_recommendations.py` - Motor de análise e recomendações

### Ficheiros Alterados
- `app.py` - Rota API e página
- `templates/economy_mode.html` - Interface web

### Funcionalidades
- **Análise de Padrões de Gasto**: Detecta tendências por categoria
- **Gastos Recorrentes**: Identifica despesas recorrentes automaticamente
- **Gastos Incomuns**: Alerta sobre gastos acima da média
- **Dicas Personalizadas**: Baseadas nos dados reais do utilizador
- **Análise 50/30/20**: Comparação com a regra financeira clássica
- **Priorização**: Dicas classificadas por prioridade (crítica, alta, média, baixa)
- **Potencial de Economia**: Calcula quanto pode ser economizado

### Tipos de Recomendações
1. `critical` - Problemas graves que precisam atenção imediata
2. `warning` - Alertas sobre aumento de gastos
3. `alert` - Notificações de gastos incomuns
4. `insight` - Informações sobre padrões detectados
5. `suggestion` - Sugestões de melhoria
6. `goal` - Recomendações de metas

### Endpoint API
```
GET /api/economy-mode
```

### Página Web
Aceder em: `/economy-mode`

---

## 3. Classificação de Hábitos Financeiros

### Ficheiros Alterados
- `models.py` - Novo modelo: `UserHabitScore`
- `app.py` - Funções de classificação e rotas
- `templates/habits.html` - Interface web

### Funcionalidades
- **Score 0-100**: Classificação numérica do comportamento financeiro
- **Classificações**:
  - 🏆 **Excelente** (80-100): Hábitos financeiros saudáveis
  - 📊 **Bom** (60-79): Bom, mas há espaço para melhorias
  - ⚠️ **Precisa Melhorar** (0-59): Hábitos precisam de ajustes

- **Métricas Analisadas**:
  1. **Rácio Despesa/Receita** (40% do score)
     - < 50%: Excelente
     - 50-70%: Saudável
     - 70-85%: Alerta
     - > 85%: Crítico

  2. **Consistência Mensal** (30% do score)
     - Variação dos saldos mensais
     - Regularidade dos registros

  3. **Regularidade de Dados** (15% do score)
     - Número de meses com dados

  4. **Diversidade de Categorias** (15% do score)
     - Variedade de categorias usadas

- **Comparação com Benchmarks**:
  - Ideal (Regra 50/30/20): 85/100
  - Bom (Economia 10%+): 70/100
  - Médio (Quebra a zero): 55/100

- **Cache de Resultados**: Score guardado para consultas rápidas

### Endpoints API
```
GET /api/habits/score     - Score atual do utilizador
GET /api/habits/compare   - Comparação com benchmarks
```

### Página Web
Aceder em: `/habits`

---

## 4. Simulador de Poupança

### Ficheiros Criados
- `savings_simulator.py` - Motor de simulação

### Ficheiros Alterados
- `app.py` - Rotas API e página
- `templates/simulator.html` - Interface web

### Funcionalidades
- **Simulação Simples**: Contribuição mensal fixa com juros compostos
- **Simulação Personalizada**: Baseada nos dados reais do utilizador
- **Comparação de Cenários**: Compara diferentes investimentos
- **Meta de Poupança**: Calcula tempo para atingir objetivo
- **Detalhamento Mensal**: Evolução mês a mês

### Tipos de Simulação

#### 1. Simulação Simples
Parâmetros:
- Contribuição mensal
- Período (meses)
- Taxa de juros anual
- Valor inicial
- Meta (opcional)

#### 2. Simulação Baseada nos Dados
Usa automaticamente:
- Renda mensal média
- Despesas mensais médias
- Poupança atual
+ Valor adicional que o utilizador quer poupar

#### 3. Comparação de Cenários
Compara 4 cenários em 5 anos:
- Poupança (6% a.a.)
- CDB 100% CDI (10% a.a.)
- CDB 120% CDI (12% a.a.)
- Tesouro IPCA+ (13% a.a.)

### Fórmula Utilizada
```
M = P × [(1 + i)^n - 1] / i × (1 + i) + V0 × (1 + i)^n

Onde:
M = Montante final
P = Contribuição mensal
i = Taxa de juros mensal
n = Número de meses
V0 = Valor inicial
```

### Endpoints API
```
POST /api/simulator/simple       - Simulação simples
POST /api/simulator/personalized - Simulação baseada nos dados
POST /api/simulator/compare      - Comparar cenários
```

### Página Web
Aceder em: `/simulator`

### Uso via Terminal
```bash
# Simulação simples
python savings_simulator.py simple 500 24

# Com meta
python savings_simulator.py goal 500 60 10000

# Comparar cenários
python savings_simulator.py compare 1000
```

---

## Integração no Menu

As novas funcionalidades foram adicionadas ao menu lateral em **Ferramentas**:
- 🏆 Desafios
- 💡 Modo Economia
- 📊 Hábitos
- 🧮 Simulador

---

## Base de Dados

### Novas Tabelas
1. `challenges` - Desafios disponíveis
2. `user_challenges` - Desafios do utilizador
3. `challenge_progress` - Progresso diário
4. `user_habit_scores` - Cache de classificações

As tabelas são criadas automaticamente ao iniciar a aplicação.

---

## Como Usar

### Primeira Execução
1. Iniciar a aplicação normalmente
2. Os desafios pré-definidos serão criados automaticamente
3. Aceder ao menu "Ferramentas" para explorar

### Recomendação de Fluxo
1. **Desafios** - Comece por um desafio fácil (7 dias)
2. **Modo Economia** - Veja as recomendações personalizadas
3. **Hábitos** - Verifique sua classificação atual
4. **Simulador** - Planeje suas economias futuras

---

## Compatibilidade

✅ Todos os dados existentes são preservados
✅ Nenhuma funcionalidade anterior foi alterada
✅ Novos módulos são independentes
✅ Base de dados SQLite/PostgreSQL compatível
