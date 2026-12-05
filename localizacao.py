
import requests
import time

from geopy.geocoders import Nominatim
from geopy.distance import geodesic
from geopy.exc import GeocoderTimedOut, GeocoderServiceError

geolocator = Nominatim(
    user_agent="vacina_matao_projeto_academico"
)


# Consulta o endereço pelo CEP
def consultar_cep(cep):
    cep = "".join(c for c in cep if c.isdigit())

    if len(cep) != 8:
        raise ValueError("Digite um CEP válido com 8 números.")

    try:
        resposta = requests.get(
            f"https://viacep.com.br/ws/{cep}/json/",
            timeout=10
        )

        resposta.raise_for_status()
        dados = resposta.json()

    except (requests.RequestException, ValueError):
        raise ValueError(
            "Não foi possível consultar o CEP. Tente novamente."
        )

    if dados.get("erro"):
        raise ValueError("CEP não encontrado.")

    if (
        dados.get("localidade", "").strip().casefold()
        != "matão"
        or dados.get("uf", "").upper() != "SP"
    ):
        raise ValueError(
            "Por enquanto, o VacinaMatão aceita apenas CEPs de Matão-SP."
        )

    return dados


# Verifica se as coordenadas ficam na região de Matão
def coordenadas_validas(local):
    return (
        -21.9 <= local.latitude <= -21.4
        and -48.6 <= local.longitude <= -48.0
    )


# Transforma endereço em coordenadas geográficas
def obter_coordenadas(endereco):
    try:
        local = geolocator.geocode(
            endereco,
            exactly_one=True,
            timeout=15,
            country_codes="br"
        )

        if local and coordenadas_validas(local):
            return (local.latitude, local.longitude)

        # Segunda tentativa: endereço sem número
        endereco_sem_numero = endereco.split(",")[0]

        time.sleep(1.1)

        local = geolocator.geocode(
            f"{endereco_sem_numero}, Matão, São Paulo, Brasil",
            exactly_one=True,
            timeout=15,
            country_codes="br"
        )

        if local and coordenadas_validas(local):
            return (local.latitude, local.longitude)

        # Terceira tentativa: bairro Nova Matão
        # Localização aproximada, não da rua exata.
        if "Nova Matão" in endereco:
            time.sleep(1.1)

            local = geolocator.geocode(
                "Nova Matão, Matão, São Paulo, Brasil",
                exactly_one=True,
                timeout=15,
                country_codes="br"
            )

            if local and coordenadas_validas(local):
                return (local.latitude, local.longitude)

    except (GeocoderTimedOut, GeocoderServiceError):
        pass

    return None


# Calcula a distância em quilômetros
def calcular_distancia(origem, destino):
    return round(geodesic(origem, destino).km, 2)
