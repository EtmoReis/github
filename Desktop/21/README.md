# Jogo 21 (Blackjack)

Um jogo de Blackjack (21) completo com frontend web e backend em Python/Flask, containerizado com Docker.

## 🎮 Funcionalidades

- **Jogo completo de Blackjack**: Distribuição de cartas, pontuação, dealer automático.
- **Frontend visual**: Interface web com imagens reais de cartas.
- **Backend API**: Endpoints REST para gerenciar o jogo.
- **Docker**: Containerização completa com Nginx como proxy reverso.
- **API adicional**: Processamento de números positivos (herdado do projeto original).

## 🏗️ Estrutura do Projeto

```
.
├── app.py                 # Backend Flask com lógica do jogo
├── pi.py                  # Função de processamento de números positivos
├── logica_jogo21.py       # Lógica inicial do baralho (não usada no app final)
├── requirements.txt       # Dependências Python
├── Dockerfile             # Configuração do container
├── docker-compose.yml     # Orquestração Docker
├── nginx.conf             # Configuração Nginx
├── templates/
│   └── index.html         # Frontend HTML/JS
└── static/                # Pasta para assets estáticos (vazia)
```

## 🚀 Como Executar

### Opção 1: Localmente (desenvolvimento)

1. **Instale dependências**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Execute o app**:
   ```bash
   python app.py
   ```

3. **Acesse**:
   - `http://localhost:5000`

### Opção 2: Com Docker (produção)

1. **Certifique-se de que Docker Desktop está rodando**.

2. **Build e execute**:
   ```bash
   docker compose up --build
   ```

3. **Acesse**:
   - `http://localhost:8080`

## 🎯 Como Jogar

1. Clique em **"Novo Jogo"** para começar.
2. Você recebe 2 cartas visíveis.
3. Dealer mostra 1 carta + 1 oculta.
4. **"Pedir Carta"**: Receba mais uma carta.
5. **"Parar"**: Dealer joga e resolve o jogo.
6. Objetivo: Chegar o mais próximo de 21 sem estourar.

## 🃏 Regras do Jogo

- **Pontuação**: Ás = 11 (ou 1 se necessário), figuras = 10, números = valor nominal.
- **Dealer**: Joga até 17 ou mais.
- **Vitória**: Maior pontuação ≤ 21, ou dealer estoura.
- **Empate**: Mesma pontuação.

## 📡 API Endpoints

- `GET /`: Página inicial
- `GET /api/new_game`: Inicia novo jogo
- `POST /api/hit`: Pede carta (body: `{"game_id": "id"}`)
- `POST /api/stand`: Para e resolve (body: `{"game_id": "id"}`)
- `POST /api/process`: Processa números positivos (herdado)
- `GET /health`: Status da aplicação

## 🛠️ Tecnologias

- **Backend**: Python 3.12, Flask
- **Frontend**: HTML5, CSS3, JavaScript (vanilla)
- **Containerização**: Docker, Docker Compose, Nginx
- **Imagens de cartas**: [Deck of Cards API](https://deckofcardsapi.com/)

## 📝 Desenvolvimento

Para modificar:
- **Backend**: Edite `app.py`
- **Frontend**: Edite `templates/index.html`
- **Configuração**: `docker-compose.yml`, `nginx.conf`

## 🤝 Contribuição

Sinta-se à vontade para abrir issues ou PRs!

## 📄 Licença

Este projeto é para fins educacionais. Imagens de cartas são de domínio público.