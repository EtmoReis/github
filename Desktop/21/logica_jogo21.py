import random # Vamos precisar disso para embaralhar depois!

# --- 1. Definição das Estruturas Base ---

# Lista de naipes (4 no total)
naipes = ['Copas', 'Ouros', 'Paus', 'Espadas']

# Lista de faces das cartas (13 no total)
faces = ['Ás', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'Valete', 'Dama', 'Rei']

# Dicionário para mapear as faces para seus valores de Blackjack
# O 'Ás' é definido como 11 aqui, e a lógica de mudar para 1 será feita
# em uma função de cálculo de pontuação (Passo 1C).
valores_calculo = {
    '2': 2, '3': 3, '4': 4, '5': 5, '6': 6, '7': 7, '8': 8, '9': 9, '10': 10,
    'Valete': 10, 'Dama': 10, 'Rei': 10,
    'Ás': 11
}


# --- 2. Geração do Baralho (Lista de Tuplas) ---

def criar_baralho():
    """Gera um baralho completo de 52 cartas."""
    baralho = []
    
    # Loop aninhado: para cada naipe, percorre todas as faces
    for naipe in naipes:
        for face in faces:
            # Uma carta é representada como uma tupla: (face, naipe)
            carta = (face, naipe)
            baralho.append(carta)
            
    return baralho

# --- 3. Teste do Código (Passo 1A concluído) ---

baralho_do_jogo = criar_baralho()

print("--- Baralho Criado ---")
print(f"Total de cartas: {len(baralho_do_jogo)}")
# Exibe apenas as 5 primeiras e as 5 últimas para não poluir o terminal
print(f"Primeiras cartas: {baralho_do_jogo[:5]}")
print(f"Últimas cartas: {baralho_do_jogo[-5:]}")