"""D01: simulação discreta de duas filas em série (aplicação e banco)."""

from argparse import ArgumentParser
from bisect import bisect_left
from dataclasses import dataclass
from functools import cache
from heapq import heappop, heappush, heapreplace
from math import ceil, floor
from random import Random


# Parâmetros do experimento. Taxas inteiras em req/s e tempos de serviço em ms.
SEMENTE = 20261220
FATORES = range(1, 11)
FATORES_ESCALA = range(10, 41)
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


# Segunda rodada. O número de instâncias varia, mas o fluxo e os custos são os mesmos.
def custos_medios(pico, fator):
    """Trabalho médio por rota em segundos de aplicação por segundo de relógio."""
    return tuple(
        taxa * (1 - ACERTO_CACHE if i == CARDAPIOS else 1) * TEMPOS_APP_MS[i] / 1000
        for i, taxa in enumerate(taxas(pico, fator))
    )


def piso_grupos(custos):
    return tuple(floor(custo) + 1 for custo in custos)


def indicadores(latencias):
    return percentil(latencias), 100 * sum(t > TIMEOUT_MS for t in latencias) / len(latencias)


def atende_pedidos(p95, erro):
    return p95 < META_P95_MS and erro < META_ERRO_PCT


def saidas_app(fluxo, instancias):
    """Mesmo atendimento FIFO de Grupo, com saídas reutilizáveis entre alocações."""
    livres = [0.0] * instancias
    eventos = []
    houve_espera = False
    for chegada, rota, duracao, _ in fluxo:
        if livres[0] > chegada:
            houve_espera = True
        fim = max(chegada, livres[0]) + duracao
        heapreplace(livres, fim)
        eventos.append((fim, chegada, rota))
    return eventos, houve_espera


def saidas_ideais(fluxo):
    """Menor instante possível para a k-ésima saída do banco, em cada posição k."""
    fim = 0.0
    saidas = []
    for entrada in sorted(t + d for t, _, d, _ in fluxo):
        fim = max(fim, entrada) + BANCO_NORMAL_MS
        saidas.append(fim)
    return saidas


def banco_inviavel(eventos, pedidos, ideais):
    """Provar a falha inclusive para todas as ampliações desta alocação.

    Em FIFO, acrescentar servidores à aplicação só pode adiantar as saídas
    individuais. Quem já chegou ao banco antes do primeiro instante possível
    de um Pedido continuará à frente dele. O horário de saída nessa posição
    com aplicação sem filas é um limite inferior para o fim desse Pedido.
    """
    limites = []
    for chegada, duracao in pedidos:
        anteriores = bisect_left(eventos, (chegada + duracao,))
        limites.append(ideais[anteriores] - chegada)
    return not atende_pedidos(*indicadores(limites))


def buscar_minimo(piso, visitar):
    """Priorizar o menor total, sem supor que o p95 final seja monotônico."""
    fila = [(sum(piso), piso)]
    vistos = {piso}
    while fila:
        total, tamanhos = heappop(fila)
        passou, ampliaveis = visitar(tamanhos)
        if passou:
            return tamanhos
        for i in ampliaveis:
            proximo = tamanhos[:i] + (tamanhos[i] + 1,) + tamanhos[i + 1:]
            if proximo not in vistos:
                vistos.add(proximo)
                heappush(fila, (total + 1, proximo))
    return None


@dataclass(frozen=True)
class Medida:
    p95: float
    erro: float
    uso_banco: float
    atrasos: tuple[float, ...]


def concluir_no_banco(eventos, separados, totais):
    """Contar os prazos desde a entrada no gateway, inclusive além de FIM_MS."""
    bancos = [Grupo(1) for _ in ROTAS] if separados else [Grupo(1)] * len(ROTAS)
    atrasados = [0] * len(ROTAS)
    latencias = []
    for fim_app, chegada, rota in eventos:
        fim = bancos[rota].atender(fim_app, BANCO_NORMAL_MS)
        if chegada >= INICIO_MS:
            latencia = fim - chegada
            if rota == PEDIDOS:
                latencias.append(latencia)
            if latencia > TIMEOUT_MS:
                atrasados[rota] += 1
    assert len(latencias) == totais[PEDIDOS]
    demais = tuple(100 * n / totais[i] for i, n in enumerate(atrasados) if i != PEDIDOS)
    return Medida(*indicadores(latencias), max(b.utilizacao() for b in bancos), demais)


def piso_de_pedidos(tamanho, saidas):
    """Descartar tamanhos menores só se falham mesmo com espera zero no banco."""
    while tamanho > 1:
        eventos, _ = saidas(tamanho - 1)
        minimo = [fim + BANCO_NORMAL_MS - t for fim, t, rota in eventos
                  if rota == PEDIDOS and t >= INICIO_MS]
        # Menos instâncias em FIFO não adiantam a saída de nenhum pedido.
        if not atende_pedidos(*indicadores(minimo)):
            break
        tamanho -= 1
    return tamanho


def dimensionar(pico, fator):
    """Compartilhar as mesmas entradas entre as três arquiteturas e os dois mínimos."""
    fluxo = [r for r in gerar_carga(pico, fator) if not r[3]]
    por_rota = [[] for _ in ROTAS]
    for requisicao in fluxo:
        por_rota[requisicao[1]].append(requisicao)
    pedidos = [(t, d) for t, _, d, _ in por_rota[PEDIDOS] if t >= INICIO_MS]
    ideais = saidas_ideais(fluxo)
    totais = tuple(taxa * MEDICAO_S for taxa in taxas(pico, fator))
    custos = custos_medios(pico, fator)

    @cache
    def saidas(rota, tamanho):
        return saidas_app(fluxo if rota is None else por_rota[rota], tamanho)

    @cache
    def testar(tamanhos, separados):
        mono = len(tamanhos) == 1
        partes = [saidas(None if mono else i, n) for i, n in enumerate(tamanhos)]
        eventos = sorted(e for grupo, _ in partes for e in grupo)
        medida = concluir_no_banco(eventos, separados, totais)
        passou = atende_pedidos(medida.p95, medida.erro)
        # Se o grupo já inicia todas as tarefas imediatamente, mais instâncias
        # reproduzem as mesmas saídas. Em S4, só o grupo de Pedidos afeta a meta.
        ampliar = tuple(i for i, (_, espera) in enumerate(partes)
                        if espera and (not separados or i == PEDIDOS))
        if not passou and not separados and banco_inviavel(eventos, pedidos, ideais):
            ampliar = ()
        return medida, passou, ampliar

    resultados = []
    for nome in ("M1", "S1", "S4"):
        mono, separados = nome == "M1", nome == "S4"
        piso = piso_grupos((sum(custos),) if mono else custos)
        grupo = 0 if mono else PEDIDOS
        livre = [1] * len(piso)
        livre[grupo] = piso_de_pedidos(
            piso[grupo], lambda n: saidas(None if mono else PEDIDOS, n)
        )
        for modo, base in (("Ped", tuple(livre)), ("Apl", piso)):
            melhor = buscar_minimo(base, lambda ns: testar(ns, separados)[1:])
            # Sem solução, apresentar uma medição no piso de capacidade média.
            referencia = melhor if melhor is not None else piso
            medida, passou, _ = testar(referencia, separados)
            assert passou == (melhor is not None)
            resultados.append((nome, modo, melhor, referencia, medida))
    saidas.cache_clear()
    testar.cache_clear()
    return resultados


def escala():
    print(f"Seed {SEMENTE} | Dist=distribuido | Ped=so Pedidos Apl=aplicacao dimensionada")
    print("N=- sem solucao: medidas e alocacao de referencia no piso de capacidade media")
    print("Perfil  x Arq Modo   N  App(C/P/Pg/R)   p95_ms   Erro%    BD%  Atrasos% C/Pg/R")
    for pico in (False, True):
        perfil = "Pico" if pico else "Dist"
        for fator in FATORES_ESCALA:
            for nome, modo, melhor, referencia, m in dimensionar(pico, fator):
                total = "-" if melhor is None else str(sum(melhor))
                alocacao = "/".join(map(str, referencia))
                atrasos = "/".join(f"{v:.2f}" for v in m.atrasos)
                print(f"{perfil:6} {fator:2}  {nome}  {modo}  {total:>3}  {alocacao:13}"
                      f"{m.p95:9.2f} {m.erro:7.3f} {m.uso_banco:6.2f}  {atrasos}")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--escala", action="store_true",
                        help="dimensionar de 10x a 40x em vez da rodada original de 1x a 10x")
    if parser.parse_args().escala:
        escala()
    else:
        main()
