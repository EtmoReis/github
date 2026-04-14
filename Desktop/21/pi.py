def parse_positive_numbers(input_string: str) -> list[float]:
    """Converte tokens em float e retorna apenas números positivos."""
    positives = []
    for token in input_string.split():
        try:
            value = float(token)
            if value > 0:
                positives.append(value)
        except ValueError:
            print(f"'{token}' não é um número válido e será ignorado.")
    return positives


def main() -> None:
    """Executa o fluxo de entrada, validação de quantidade e exibição de resultados."""
    while True:
        entrada = input("Digite exatamente 10 números separados por espaço: ")
        tokens = entrada.split()
        if len(tokens) != 10:
            print(f"Você digitou {len(tokens)} valores. Por favor, insira exatamente 10 números.")
            continue

        positivos = parse_positive_numbers(entrada)
        print(f"Números positivos: {positivos}")
        print(f"Soma dos números positivos: {sum(positivos)}")
        break


if __name__ == "__main__":
    main()