# =========================================================
# ARQUIVO NOVO: App/validators.py
# =========================================================
#
# Validação de CPF de verdade (confere os dois dígitos
# verificadores), não só a contagem de 11 números.
# =========================================================


def validar_cpf(cpf):

    """
    Recebe uma string só com dígitos (11 caracteres)
    e devolve True se o CPF é matematicamente válido.
    """

    if len(cpf) != 11:
        return False

    # CPFs com todos os dígitos iguais passam na conta
    # mas não existem na vida real (111.111.111-11 etc.)

    if cpf == cpf[0] * 11:
        return False

    def calcular_digito(cpf_parcial):

        tamanho = len(cpf_parcial)

        soma = sum(
            int(digito) * peso
            for digito, peso in zip(
                cpf_parcial,
                range(tamanho + 1, 1, -1)
            )
        )

        resto = (soma * 10) % 11

        return resto if resto < 10 else 0


    digito1 = calcular_digito(cpf[:9])
    digito2 = calcular_digito(cpf[:9] + str(digito1))

    return cpf[-2:] == f"{digito1}{digito2}"