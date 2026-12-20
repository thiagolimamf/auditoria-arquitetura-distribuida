"""D01: simulação discreta de duas filas em série (aplicação e banco)."""

from dataclasses import dataclass
from heapq import heapreplace
from math import ceil
from random import Random


# Parâmetros do experimento. Taxas inteiras em req/s e tempos de serviço em ms.
SEMENTE = 20261220
FATORES = range(1, 11)
AQUECIMENTO_S = 10
MEDICAO_S = 60
ROTAS = ("Cardapios", "Pedidos", "Pagamentos", "Relatorios")
TAXAS_BASE = (12, 8, 6, 4)
TEMPOS_APP_MS = (45, 34, 42, 60)
VARIACAO_APP = 0.25
INSTANCIAS = 12
ACERTO_CACHE = 0.90
BANCO_NORMAL_MS = 2.5
BANCO_GARGALO_MS = 6.25
PERCENTIL = 0.95
TIMEOUT_MS = 1500
META_P95_MS = 1000
META_ERRO_PCT = 1.0
SATURACAO_PCT = 95.0

# Código, pico exclusivo em Cardápios, cache no gateway, tempo por operação no banco.
CENARIOS = (
    ("D0", False, False, BANCO_NORMAL_MS),
    ("D1", False, True, BANCO_NORMAL_MS),
    ("P0", True, False, BANCO_NORMAL_MS),
    ("P1", True, True, BANCO_NORMAL_MS),
    ("BD", False, True, BANCO_GARGALO_MS),
)

INICIO_MS = AQUECIMENTO_S * 1000
JANELA_MS = MEDICAO_S * 1000
FIM_MS = INICIO_MS + JANELA_MS
CARDAPIOS = ROTAS.index("Cardapios")
PEDIDOS = ROTAS.index("Pedidos")
POR_SERVICO = INSTANCIAS // len(ROTAS)


def taxas(pico, fator):
    """Manter o mesmo volume total nos dois perfis."""
    if not pico:
        return tuple(taxa * fator for taxa in TAXAS_BASE)
    volumes = list(TAXAS_BASE)
    volumes[CARDAPIOS] += (fator - 1) * sum(TAXAS_BASE)
    return tuple(volumes)


def gerar_carga(pico, fator):
    """Gerar uma vez por perfil e patamar. Nenhum sorteio durante o atendimento."""
    carga = []
    for rota, taxa in enumerate(taxas(pico, fator)):
        for inicio, segundos in ((0, AQUECIMENTO_S), (AQUECIMENTO_S, MEDICAO_S)):
            # Mesma sequência por rota e janela. Elevar a taxa só adiciona chegadas.
            rng = Random(f"{SEMENTE}/{rota}/{inicio}")
            for _ in range(taxa * segundos):
                chegada = (inicio + rng.random() * segundos) * 1000
                duracao = TEMPOS_APP_MS[rota] * (1 + rng.uniform(-VARIACAO_APP, VARIACAO_APP))
                acerto = rota == CARDAPIOS and rng.random() < ACERTO_CACHE
                carga.append((chegada, rota, duracao, acerto))
    carga.sort()
    return carga


class Grupo:
    """Fila única em ordem de chegada. O menor horário livre fica na raiz do heap."""

    def __init__(self, quantidade):
        self.livres = [0.0] * quantidade
        self.ocupado_ms = 0.0

    def atender(self, chegada, duracao):
        inicio = max(chegada, self.livres[0])
        fim = inicio + duracao
        heapreplace(self.livres, fim)
        # O trabalho atrasado continua, mas só conta a interseção com a janela.
        if inicio < FIM_MS and fim > INICIO_MS:
            self.ocupado_ms += min(fim, FIM_MS) - max(inicio, INICIO_MS)
        return fim

    def utilizacao(self):
        return 100 * self.ocupado_ms / (len(self.livres) * JANELA_MS)


def percentil(valores):
    return sorted(valores)[ceil(PERCENTIL * len(valores)) - 1]


def dentro_das_metas(p95, erro, app, banco):
    return (p95 < META_P95_MS and erro < META_ERRO_PCT
            and app < SATURACAO_PCT and banco < SATURACAO_PCT)


@dataclass(frozen=True)
class Resultado:
    pedidos: int
    p95_ms: float
    erro_pct: float
    app_pct: float
    banco_pct: float
    fila_banco_ms: float
    atraso_cardapios_pct: float
    grupos_pct: tuple[float, ...]


def medir(carga, monolito, cache, banco_ms):
    """Usar recursos novos a cada comparação. A fila do banco recebe todas as rotas."""
    if monolito:
        grupos = [Grupo(INSTANCIAS)]
        destino = grupos * len(ROTAS)  # Todas as rotas apontam para o mesmo objeto.
    else:
        grupos = [Grupo(POR_SERVICO) for _ in ROTAS]
        destino = grupos

    fila_banco = []
    leituras = 0
    for chegada, rota, duracao, acerto in carga:
        if rota == CARDAPIOS and chegada >= INICIO_MS:
            leituras += 1
        if cache and acerto:
            continue
        fim_app = destino[rota].atender(chegada, duracao)
        fila_banco.append((fim_app, chegada, rota))

    # Instâncias paralelas podem terminar em ordem diferente da chegada ao gateway.
    fila_banco.sort()
    banco = Grupo(1)
    esperas, latencias = [], []
    leituras_atrasadas = 0
    for fim_app, chegada, rota in fila_banco:
        fim = banco.atender(fim_app, banco_ms)
        if chegada < INICIO_MS:
            continue
        esperas.append(max(0.0, fim - banco_ms - fim_app))
        latencia = fim - chegada
        if rota == PEDIDOS:
            latencias.append(latencia)
        elif rota == CARDAPIOS and latencia > TIMEOUT_MS:
            leituras_atrasadas += 1

    uso = tuple(g.utilizacao() for g in grupos)
    return Resultado(
        pedidos=len(latencias),
        p95_ms=percentil(latencias),
        erro_pct=100 * sum(t > TIMEOUT_MS for t in latencias) / len(latencias),
        app_pct=sum(uso) / len(uso),  # Grupos de mesmo tamanho em cada arquitetura.
        banco_pct=banco.utilizacao(),
        fila_banco_ms=percentil(esperas),
        atraso_cardapios_pct=100 * leituras_atrasadas / leituras,
        grupos_pct=uso,
    )


def main():
    if INSTANCIAS <= 0 or INSTANCIAS % len(ROTAS):
        raise ValueError("O total de instâncias deve ser positivo e divisível pelas rotas.")
    print(f"Seed {SEMENTE} | D=distribuido P=pico 0=sem cache 1=com cache BD=banco lento")
    print(f"M={INSTANCIAS} compartilhadas | S={POR_SERVICO} por servico | "
          f"p95 em ms | erros e atrasos acima de {TIMEOUT_MS} ms")
    print("Cen   x Arq  N_Ped   p95_Ped   Erro%   App%    BD%  p95_filaBD   Atr_C%  "
          "Meta  Uso% Card/Ped/Pag/Rel")
    for fator in FATORES:
        cargas = {pico: gerar_carga(pico, fator) for pico in (False, True)}
        for codigo, pico, cache, banco_ms in CENARIOS:
            for arq, monolito in (("M", True), ("S", False)):
                r = medir(cargas[pico], monolito, cache, banco_ms)
                ok = dentro_das_metas(r.p95_ms, r.erro_pct, r.app_pct, r.banco_pct)
                grupos = "-" if monolito else "/".join(f"{v:.1f}" for v in r.grupos_pct)
                print(f"{codigo:3} {fator:3}  {arq}   {r.pedidos:5} {r.p95_ms:9.1f} "
                      f"{r.erro_pct:7.2f} {r.app_pct:6.1f} {r.banco_pct:6.1f} "
                      f"{r.fila_banco_ms:11.1f} {r.atraso_cardapios_pct:8.2f}  "
                      f"{'OK' if ok else 'FALHA':5} {grupos}")


if __name__ == "__main__":
    main()
