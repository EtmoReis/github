from flask import Flask, request, jsonify, render_template
from pi import parse_positive_numbers
import random
import uuid

app = Flask(__name__, template_folder='templates', static_folder='static')

# Lógica do Jogo 21
naipes = ['Copas', 'Ouros', 'Paus', 'Espadas']
faces = ['Ás', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'Valete', 'Dama', 'Rei']
valores = {'2': 2, '3': 3, '4': 4, '5': 5, '6': 6, '7': 7, '8': 8, '9': 9, '10': 10, 'Valete': 10, 'Dama': 10, 'Rei': 10, 'Ás': 11}

games = {}  # Armazenar estados dos jogos

def criar_baralho():
    baralho = []
    for naipe in naipes:
        for face in faces:
            baralho.append((face, naipe))
    random.shuffle(baralho)
    return baralho

def calcular_pontuacao(cartas):
    total = 0
    ases = 0
    for face, _ in cartas:
        total += valores[face]
        if face == 'Ás':
            ases += 1
    while total > 21 and ases:
        total -= 10
        ases -= 1
    return total

def carta_para_string(carta):
    face, naipe = carta
    face_map = {'Ás': 'A', '2': '2', '3': '3', '4': '4', '5': '5', '6': '6', '7': '7', '8': '8', '9': '9', '10': '10', 'Valete': 'J', 'Dama': 'Q', 'Rei': 'K'}
    naipe_map = {'Copas': 'H', 'Ouros': 'D', 'Paus': 'C', 'Espadas': 'S'}
    code = face_map[face] + naipe_map[naipe]
    return f"https://deckofcardsapi.com/static/img/{code}.png"

def carta_tras():
    return "https://deckofcardsapi.com/static/img/back.png"

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/process", methods=["POST"])
def process_numbers():
    data = request.get_json(force=True, silent=True)
    if not data or "numbers" not in data:
        return jsonify(error="Informe um JSON com campo 'numbers'"), 400

    numbers = data["numbers"]
    if not isinstance(numbers, list):
        return jsonify(error="'numbers' deve ser uma lista"), 400

    if len(numbers) != 10:
        return jsonify(error="Deve fornecer exatamente 10 valores"), 400

    text = " ".join(str(x) for x in numbers)
    positives = parse_positive_numbers(text)
    return jsonify(
        numbers_positive=positives,
        sum_positive=sum(positives),
        total_count=len(numbers),
        positive_count=len(positives),
    )

@app.route("/api/new_game", methods=["GET"])
def new_game():
    game_id = str(uuid.uuid4())
    baralho = criar_baralho()
    player_cards = [baralho.pop(), baralho.pop()]
    dealer_cards = [baralho.pop(), baralho.pop()]
    player_score = calcular_pontuacao(player_cards)
    dealer_score = calcular_pontuacao(dealer_cards)

    games[game_id] = {
        'baralho': baralho,
        'player_cards': player_cards,
        'dealer_cards': dealer_cards,
        'player_score': player_score,
        'dealer_score': dealer_score,
        'game_over': False,
        'message': 'Boa sorte!'
    }

    return jsonify(
        game_id=game_id,
        player_cards=[carta_para_string(c) for c in player_cards],
        dealer_cards=[carta_para_string(dealer_cards[0]), carta_tras()],
        player_score=player_score,
        message='Boa sorte!',
        game_over=False
    )

@app.route("/api/hit", methods=["POST"])
def hit():
    data = request.get_json()
    game_id = data.get('game_id')
    if game_id not in games:
        return jsonify(error="Jogo não encontrado"), 404

    game = games[game_id]
    if game['game_over']:
        return jsonify(error="Jogo já acabou"), 400

    game['player_cards'].append(game['baralho'].pop())
    game['player_score'] = calcular_pontuacao(game['player_cards'])

    if game['player_score'] > 21:
        game['game_over'] = True
        game['message'] = 'Você estourou! Dealer venceu.'
    else:
        game['message'] = 'Carta pedida.'

    return jsonify(
        game_id=game_id,
        player_cards=[carta_para_string(c) for c in game['player_cards']],
        dealer_cards=[carta_para_string(game['dealer_cards'][0]), carta_tras()],
        player_score=game['player_score'],
        message=game['message'],
        game_over=game['game_over']
    )

@app.route("/api/stand", methods=["POST"])
def stand():
    data = request.get_json()
    game_id = data.get('game_id')
    if game_id not in games:
        return jsonify(error="Jogo não encontrado"), 404

    game = games[game_id]
    if game['game_over']:
        return jsonify(error="Jogo já acabou"), 400

    game['game_over'] = True

    # Dealer joga
    while game['dealer_score'] < 17:
        game['dealer_cards'].append(game['baralho'].pop())
        game['dealer_score'] = calcular_pontuacao(game['dealer_cards'])

    if game['dealer_score'] > 21:
        game['message'] = 'Dealer estourou! Você venceu!'
    elif game['dealer_score'] > game['player_score']:
        game['message'] = 'Dealer venceu!'
    elif game['dealer_score'] < game['player_score']:
        game['message'] = 'Você venceu!'
    else:
        game['message'] = 'Empate!'

    return jsonify(
        game_id=game_id,
        player_cards=[carta_para_string(c) for c in game['player_cards']],
        dealer_cards=[carta_para_string(c) for c in game['dealer_cards']],
        player_score=game['player_score'],
        dealer_score=game['dealer_score'],
        message=game['message'],
        game_over=True
    )

@app.route("/health", methods=["GET"])
def health():
    return jsonify(status="ok", service="blackjack-flask"), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
