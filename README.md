# D01 · Escalabilidade de uma plataforma de delivery

Esta página preserva a [rodada original de 1× a 10× com 12 instâncias](#objetivo). A [segunda rodada, de 10× a 40×](#escala), permite variar o número de instâncias e a quantidade de bancos. [Ver os resultados de escala](#resultado-escala).

## Objetivo

Verificar se um monólito modular replicado com cache de cardápios mantém o atendimento de **Pedidos** até dez vezes a demanda inicial. A alternativa da consultoria reserva três instâncias para cada um dos quatro serviços. O experimento isola o efeito dessa divisão sobre as filas da aplicação e do banco.

## Como rodar

Na raiz do repositório, com Python 3.10 ou superior, execute

```sh
cd experimento
python simulacao.py
```

O programa usa apenas a biblioteca padrão. Imprime uma linha por combinação de cenário, carga e arquitetura. Não grava arquivos. A semente e os parâmetros ficam no início de [simulacao.py](experimento/simulacao.py).

## Hipótese e critério de refutação

Com cache e banco normal, o monólito deve cumprir **todas** as metas abaixo nos dois perfis, em cada patamar de 1× a 10×. Uma violação refuta a suficiência dessa configuração no modelo. Se os serviços fixos cumprirem as metas no mesmo caso, vale investigar o isolamento do módulo que causou a disputa.

| Métrica | Meta proposta para o teste |
|---|---:|
| p95 do registro de Pedidos | < 1.000 ms |
| Pedidos que ultrapassam o prazo de 1.500 ms | < 1% |
| Ocupação média das 12 instâncias | < 95% |
| Ocupação do banco | < 95% |

Os limites são critérios experimentais. Não representam medições da plataforma. Se ambas as opções falharem sob pressão no banco, esse resultado isolado não justifica separar os módulos.

## Procedimento

1. Gerar chegadas sintéticas com semente `20261220`. Em cada patamar, partir de filas vazias, aquecer por 10 s e medir por 60 s. Distribuir os instantes de chegada uniformemente em cada janela, mantendo as contagens exatas.
2. Aumentar o total de 30 a 300 requisições por segundo, em dez passos de 30. Na carga distribuída, multiplicar todas as taxas iniciais pelo mesmo fator. No pico, atribuir **todo o acréscimo** a Cardápios. Em 10×, as taxas do pico são 282, 8, 6 e 4 req/s.
3. Reutilizar as mesmas chegadas, custos e decisões de cache em cada comparação. Um acerto no gateway dispensa aplicação e banco. Considerar 90% de probabilidade de acerto nas leituras de Cardápios com cache ativo.
4. Enfileirar cada requisição restante na primeira instância livre de seu grupo. O monólito compartilha 12 instâncias. Os serviços têm quatro filas independentes de três instâncias cada, sem empréstimo de capacidade.
5. Ao terminar a etapa de aplicação, liberar a instância e entrar na fila única do banco, em ordem de chegada ao banco. Cada operação ocupa o banco por 2,5 ms, ou 6,25 ms no controle de gargalo. Cada arquitetura recebe uma cópia independente do mesmo banco simulado.

| Rota | Taxa inicial (req/s) | Tempo médio na aplicação (ms) |
|---|---:|---:|
| Cardápios | 12 | 45 |
| Pedidos | 8 | 34 |
| Pagamentos | 6 | 42 |
| Relatórios | 4 | 60 |

Os tempos de aplicação variam uniformemente em ±25% da média de cada rota. As taxas e os custos são hipóteses sintéticas. O banco processa uma operação por vez. A mudança no custo por operação reduz a capacidade de 400 para 160 operações/s no cenário de gargalo.

| Cenário | Perfil | Cache | Banco |
|---|---|---|---|
| D0 | Distribuído | Desligado | Normal |
| D1 | Distribuído | Ligado | Normal |
| P0 | Pico em Cardápios | Desligado | Normal |
| P1 | Pico em Cardápios | Ligado | Normal |
| BD | Distribuído | Ligado | Gargalo |

Os quatro primeiros cenários cruzam dois perfis e duas políticas de cache. O quinto repete D1 alterando apenas o custo no banco. Uma execução cobre **5 cenários × 10 cargas × 2 arquiteturas = 100 combinações**.

## Métricas

- **Pedidos**. A latência vai da chegada até a conclusão no banco, incluindo filas. O p95 usa a posição ⌈0,95 × N⌉ na lista ordenada. O erro é a fração de Pedidos que demoram mais de 1.500 ms. Todos os Pedidos da janela entram no cálculo, inclusive os que terminam depois dela. Um timeout não cancela trabalho.
- **Aplicação**. Somar o tempo ocupado dentro da janela e dividir por 12 × 60 s. Nos serviços, observar também cada grupo de três. A média global pode ocultar uma fila saturada.
- **Banco**. Dividir o tempo ocupado na janela por 60 s. Usar 95% como sinal de saturação e verificar o p95 de espera na fila do banco entre as requisições medidas que o acessaram.
- **Cardápios**. Acompanhar também a fração de leituras acima do prazo, incluindo os acertos de cache no total. Isso revela se Pedidos manteve desempenho enquanto Cardápios acumulava atrasos.

## Resultado esperado

O cache deve reduzir a disputa por instâncias e permitir que o monólito cumpra as metas em D1 e P1. Sem cache, o isolamento pode proteger Pedidos durante o pico e deixar Cardápios sobrecarregado. No controle BD, a fila do banco deve crescer nas duas arquiteturas.

## Resultado obtido

**Com cache e banco normal, as duas arquiteturas cumpriram as quatro metas nos 20 casos de cada uma.** A execução não refutou a recomendação de manter o monólito modular nas condições simuladas. O maior p95 de Pedidos do monólito nesses casos foi 49,3 ms. Nenhum dos 31.200 registros de Pedidos ultrapassou o prazo.

Uma única execução com Python 3.13.14 e semente `20261220` levou 1,51 s nesta máquina. O [protocolo anterior à execução](https://github.com/thiagolimamf/auditoria-arquitetura-distribuida/commit/4f8a1dbded6e6a865fe80b99beef5f9bfed5d759) fixa as metas e o [código executado](https://github.com/thiagolimamf/auditoria-arquitetura-distribuida/blob/96b22fb293cd1c2004bfc66478dc458dd5398c99/experimento/simulacao.py) define as filas.

### Comparação em 10× (300 req/s)

Cada célula mostra **monólito / serviços fixos**. A janela de 60 s contém 4.800 Pedidos em D0, D1 e BD e 480 em P0 e P1.

| Cenário | p95 Pedidos (ms) | Erros (%) | Aplicação (%) | Banco (%) |
|---|---:|---:|---:|---:|
| D0 · Distribuído, sem cache | 5.862,7 / 301,2 | 86,56 / 0,00 | 100,0 / 88,6 | 69,0 / 61,7 |
| D1 · Distribuído, com cache | 49,3 / 301,3 | 0,00 / 0,00 | 68,3 / 68,3 | 48,1 / 48,1 |
| P0 · Pico, sem cache | 8.208,1 / 44,1 | 97,08 / 0,00 | 100,0 / 31,4 | 66,9 / 21,2 |
| P1 · Pico, com cache | 44,0 / 44,1 | 0,00 / 0,00 | 17,0 / 17,1 | 11,6 / 11,6 |
| BD · Banco lento, com cache | 13.455,7 / 13.442,6 | 100,00 / 100,00 | 68,3 / 68,3 | 100,0 / 100,0 |

### O que mudou ao aumentar a carga

- **Com cache**, em D1 a 10×, as duas opções usaram 68,3% da capacidade de aplicação. Nos serviços fixos, Pedidos ocupou 90,3% do seu grupo, enquanto Cardápios usou 18,6% do próprio grupo. Essa capacidade ociosa ficou indisponível para Pedidos. No pico P1, os p95 ficaram a 0,1 ms de distância.
- **Sem cache**, o monólito cruzou o limite de ocupação da aplicação em 9× nos dois perfis. Em 10×, os erros em Pedidos chegaram a 86,56% em D0 e 97,08% em P0. Os serviços protegeram Pedidos, mas em ambos os casos **100% das leituras de Cardápios** ultrapassaram 1,5 s. Em P0, a média global de 31,4% escondeu as três instâncias de Cardápios a 100%.
- **Com banco lento**, ambas as opções atingiram 96,2% de ocupação no banco em 8×. Em 10×, a espera p95 na fila do banco superou 13 s e todos os Pedidos ultrapassaram o prazo. Nesse cenário, repartir a aplicação manteve o gargalo comum.

<details>
<summary>Saída da execução única · 100 combinações</summary>

`M` significa monólito e `S`, serviços fixos. `p95_filaBD` mede espera no banco em milissegundos. `Atr_C%` mede o percentual de leituras de Cardápios acima do prazo. `Meta` aplica os quatro limites aos valores antes do arredondamento. Um resultado `OK` pode coexistir com atrasos em Cardápios.

```text
Seed 20261220 | D=distribuido P=pico 0=sem cache 1=com cache BD=banco lento
M=12 compartilhadas | S=3 por servico | p95 em ms | erros e atrasos acima de 1500 ms
Cen   x Arq  N_Ped   p95_Ped   Erro%   App%    BD%  p95_filaBD   Atr_C%  Meta  Uso% Card/Ped/Pag/Rel
D0    1  M     480      44.0    0.00   10.9    7.5         0.7     0.00  OK    -
D0    1  S     480      44.0    0.00   10.9    7.5         0.7     0.00  OK    18.1/9.0/8.4/8.0
D1    1  M     480      44.0    0.00    6.9    4.8         0.2     0.00  OK    -
D1    1  S     480      44.0    0.00    6.9    4.8         0.2     0.00  OK    2.0/9.0/8.4/8.0
P0    1  M     480      44.0    0.00   10.9    7.5         0.7     0.00  OK    -
P0    1  S     480      44.0    0.00   10.9    7.5         0.7     0.00  OK    18.1/9.0/8.4/8.0
P1    1  M     480      44.0    0.00    6.9    4.8         0.2     0.00  OK    -
P1    1  S     480      44.0    0.00    6.9    4.8         0.2     0.00  OK    2.0/9.0/8.4/8.0
BD    1  M     480      47.9    0.00    6.9   12.1         4.3     0.00  OK    -
BD    1  S     480      47.9    0.00    6.9   12.1         4.3     0.00  OK    2.0/9.0/8.4/8.0
D0    2  M     960      44.1    0.00   21.7   15.0         1.9     0.00  OK    -
D0    2  S     960      44.3    0.00   21.7   15.0         1.9     0.00  OK    36.1/17.9/16.8/16.0
D1    2  M     960      44.1    0.00   13.7    9.7         1.3     0.00  OK    -
D1    2  S     960      44.3    0.00   13.7    9.7         1.3     0.00  OK    4.2/17.9/16.8/16.0
P0    2  M     480      44.0    0.00   22.1   15.0         1.9     0.00  OK    -
P0    2  S     480      44.0    0.00   22.1   15.0         1.8     0.00  OK    62.9/9.0/8.4/8.0
P1    2  M     480      44.0    0.00    8.1    5.6         0.4     0.00  OK    -
P1    2  S     480      44.0    0.00    8.1    5.6         0.4     0.00  OK    6.9/9.0/8.4/8.0
BD    2  M     960      49.4    0.00   13.7   24.2         6.1     0.00  OK    -
BD    2  S     960      49.9    0.00   13.7   24.2         6.0     0.00  OK    4.2/17.9/16.8/16.0
D0    3  M    1440      44.5    0.00   32.5   22.5         2.3     0.00  OK    -
D0    3  S    1440      45.0    0.00   32.5   22.5         2.2     0.00  OK    53.9/27.1/25.2/23.9
D1    3  M    1440      44.4    0.00   20.5   14.5         2.0     0.00  OK    -
D1    3  S    1440      44.9    0.00   20.5   14.5         1.9     0.00  OK    6.0/27.1/25.2/23.9
P0    3  M     480      44.1    0.00   33.4   22.5         2.3     0.00  OK    -
P0    3  S     480      44.2    0.00   31.4   21.2         1.7    93.22  OK    100.0/9.0/8.4/8.0
P1    3  M     480      44.0    0.00    9.3    6.4         0.7     0.00  OK    -
P1    3  S     480      44.0    0.00    9.3    6.4         0.7     0.00  OK    11.6/9.0/8.4/8.0
BD    3  M    1440      52.1    0.00   20.5   36.3         9.4     0.00  OK    -
BD    3  S    1440      53.2    0.00   20.5   36.3         8.7     0.00  OK    6.0/27.1/25.2/23.9
D0    4  M    1920      44.7    0.00   43.4   30.0         2.8     0.00  OK    -
D0    4  S    1920      48.9    0.00   43.4   30.0         2.5     0.00  OK    71.9/36.1/33.8/31.9
D1    4  M    1920      44.4    0.00   27.4   19.3         2.2     0.00  OK    -
D1    4  S    1920      48.6    0.00   27.4   19.3         2.2     0.00  OK    7.9/36.1/33.8/31.9
P0    4  M     480      44.4    0.00   44.6   30.0         2.5     0.00  OK    -
P0    4  S     480      44.2    0.00   31.4   21.2         1.9   100.00  OK    100.0/9.0/8.4/8.0
P1    4  M     480      44.0    0.00   10.4    7.1         1.0     0.00  OK    -
P1    4  S     480      44.0    0.00   10.4    7.1         1.0     0.00  OK    15.9/9.0/8.4/8.0
BD    4  M    1920      55.6    0.00   27.4   48.3        13.3     0.00  OK    -
BD    4  S    1920      58.3    0.00   27.4   48.3        11.4     0.00  OK    7.9/36.1/33.8/31.9
D0    5  M    2400      45.1    0.00   54.3   37.5         3.5     0.00  OK    -
D0    5  S    2400      55.7    0.00   54.3   37.5         3.0     0.00  OK    89.9/45.2/42.2/39.9
D1    5  M    2400      44.6    0.00   34.2   24.1         2.4     0.00  OK    -
D1    5  S    2400      55.5    0.00   34.2   24.1         2.3     0.00  OK    9.6/45.2/42.2/39.9
P0    5  M     480      44.7    0.00   55.8   37.5         3.2     0.00  OK    -
P0    5  S     480      44.2    0.00   31.4   21.2         1.6   100.00  OK    100.0/9.0/8.4/8.0
P1    5  M     480      44.0    0.00   11.5    7.9         1.2     0.00  OK    -
P1    5  S     480      44.0    0.00   11.5    7.9         1.1     0.00  OK    20.7/9.0/8.4/8.0
BD    5  M    2400      62.2    0.00   34.2   60.3        19.8     0.00  OK    -
BD    5  S    2400      68.1    0.00   34.2   60.3        16.1     0.00  OK    9.6/45.2/42.2/39.9
D0    6  M    2880      47.4    0.00   65.2   45.0         4.2     0.00  OK    -
D0    6  S    2880      61.3    0.00   63.2   43.7         3.5    93.22  OK    100.0/54.2/50.6/48.0
D1    6  M    2880      44.7    0.00   41.1   28.9         2.8     0.00  OK    -
D1    6  S    2880      60.9    0.00   41.1   28.9         2.4     0.00  OK    11.6/54.2/50.6/48.0
P0    6  M     480      48.9    0.00   67.1   45.0         3.8     0.00  OK    -
P0    6  S     480      44.1    0.00   31.4   21.2         1.7   100.00  OK    100.0/9.0/8.4/8.0
P1    6  M     480      44.0    0.00   12.7    8.7         1.3     0.00  OK    -
P1    6  S     480      44.0    0.00   12.7    8.7         1.2     0.00  OK    25.2/9.0/8.4/8.0
BD    6  M    2880      74.6    0.00   41.1   72.4        32.2     0.00  OK    -
BD    6  S    2880      80.0    0.00   41.1   72.4        24.7     0.00  OK    11.6/54.2/50.6/48.0
D0    7  M    3360      54.5    0.00   76.0   52.5         4.7     0.00  OK    -
D0    7  S    3360      71.8    0.00   69.5   48.2         3.9   100.00  OK    100.0/63.2/58.8/56.0
D1    7  M    3360      45.0    0.00   47.9   33.7         3.3     0.00  OK    -
D1    7  S    3360      71.4    0.00   47.9   33.8         2.8     0.00  OK    13.4/63.2/58.8/56.0
P0    7  M     480      58.7    0.00   78.3   52.5         4.4     0.00  OK    -
P0    7  S     480      44.1    0.00   31.4   21.2         1.7   100.00  OK    100.0/9.0/8.4/8.0
P1    7  M     480      44.0    0.00   13.8    9.5         1.4     0.00  OK    -
P1    7  S     480      44.0    0.00   13.8    9.5         1.3     0.00  OK    29.8/9.0/8.4/8.0
BD    7  M    3360     105.2    0.00   47.9   84.4        63.0     0.00  OK    -
BD    7  S    3360     112.9    0.00   47.9   84.4        54.1     0.00  OK    13.4/63.2/58.8/56.0
D0    8  M    3840      77.4    0.00   86.8   60.0         5.2     0.00  OK    -
D0    8  S    3840      89.0    0.00   75.9   52.7         4.1   100.00  OK    100.0/72.3/67.2/64.1
D1    8  M    3840      45.4    0.00   54.7   38.5         3.7     0.00  OK    -
D1    8  S    3840      88.9    0.00   54.7   38.5         3.1     0.00  OK    15.1/72.3/67.2/64.1
P0    8  M     480      93.4    0.00   89.6   60.0         5.0     0.00  OK    -
P0    8  S     480      44.1    0.00   31.4   21.2         1.6   100.00  OK    100.0/9.0/8.4/8.0
P1    8  M     480      44.0    0.00   14.8   10.1         1.5     0.00  OK    -
P1    8  S     480      44.1    0.00   14.8   10.1         1.5     0.00  OK    33.9/9.0/8.4/8.0
BD    8  M    3840     260.4    0.00   54.7   96.2       220.3     0.00  FALHA -
BD    8  S    3840     276.5    0.00   54.7   96.2       213.5     0.00  FALHA 15.1/72.3/67.2/64.1
D0    9  M    4320     206.0    0.00   97.7   67.5         5.6     0.00  FALHA -
D0    9  S    4320     126.7    0.00   82.3   57.2         4.3   100.00  OK    100.0/81.4/75.7/72.0
D1    9  M    4320      46.6    0.00   61.5   43.3         4.2     0.00  OK    -
D1    9  S    4320     126.3    0.00   61.5   43.3         3.4     0.00  OK    16.7/81.4/75.7/72.0
P0    9  M     480     856.9    0.00  100.0   67.0         5.3     0.00  FALHA -
P0    9  S     480      44.0    0.00   31.4   21.2         1.5   100.00  OK    100.0/9.0/8.4/8.0
P1    9  M     480      44.0    0.00   16.0   10.9         1.6     0.00  OK    -
P1    9  S     480      44.0    0.00   16.0   10.9         1.6     0.00  OK    38.6/9.0/8.4/8.0
BD    9  M    4320    5331.5   81.83   61.5  100.0      5262.0     8.58  FALHA -
BD    9  S    4320    5331.5   81.90   61.5  100.0      5242.7     8.56  FALHA 16.7/81.4/75.7/72.0
D0   10  M    4800    5862.7   86.56  100.0   69.0         5.6    86.69  FALHA -
D0   10  S    4800     301.2    0.00   88.6   61.7         4.7   100.00  OK    100.0/90.3/84.1/80.0
D1   10  M    4800      49.3    0.00   68.3   48.1         4.5     0.00  OK    -
D1   10  S    4800     301.3    0.00   68.3   48.1         3.8     0.00  OK    18.6/90.3/84.1/80.0
P0   10  M     480    8208.1   97.08  100.0   66.9         5.4    96.13  FALHA -
P0   10  S     480      44.1    0.00   31.4   21.2         1.6   100.00  OK    100.0/9.0/8.4/8.0
P1   10  M     480      44.0    0.00   17.0   11.6         1.6     0.00  OK    -
P1   10  S     480      44.1    0.00   17.1   11.6         1.6     0.00  OK    42.7/9.0/8.4/8.0
BD   10  M    4800   13455.7  100.00   68.3  100.0     13335.1    10.31  FALHA -
BD   10  S    4800   13442.6  100.00   68.3  100.0     13306.3    10.31  FALHA 18.6/90.3/84.1/80.0
```

</details>

## Limitações do modelo

O teste compara a alocação das 12 instâncias com **um banco único por arquitetura**. Não testa failover, réplica de leitura, execução assíncrona dos relatórios, chamadas entre serviços, idempotência ou a API externa de pagamentos. As rotas geram trabalhos independentes. O modelo não reproduz todo o fluxo de uma compra.

A taxa de acerto do cache é uma premissa. Não há catálogo real, expiração, invalidação ou teste do limite de cinco minutos. O modelo libera a instância antes da espera no banco e usa filas sem limite. Os tempos sob sobrecarga dependem da duração da janela. Uma semente e uma execução não medem variabilidade entre execuções, custo de operação nem capacidade real de produção.

<a id="escala"></a>

## Segunda rodada · Quando distribuir de 10× a 40×?

### Hipótese

Com cache e capacidade de aplicação ajustável, o monólito deve atender Pedidos até perto do limite do banco único. Antes desse ponto, espera-se que ele precise de, no máximo, tantas instâncias quanto os serviços dimensionados separadamente. Depois, repartir a aplicação sobre o mesmo banco não deve sustentar toda a demanda. Quatro bancos independentes devem ampliar a faixa atendida.

### Previsão antes da execução

Cada operação ocupa o banco por 2,5 ms, o que dá **400 operações/s**. Seja `f` o fator da demanda. Com 90% de probabilidade de acerto no gateway, a taxa média que precisa de banco é

| Perfil | Operações/s após o cache | Em 20× | Em 40× | Limite nominal de um banco |
|---|---:|---:|---:|---:|
| Distribuído | (12 × 0,1 + 8 + 6 + 4) × f = 19,2 × f | 384 | 768 | 20,83× |
| Pico em Cardápios | (30 × f − 18) × 0,1 + 18 = 3 × f + 16,2 | 76,2 | 136,2 | 127,93×, fora do teste |

Em 21× distribuído, a média prevista é 403,2 operações/s. Numa janela curta, a fila pode crescer sem violar de imediato as metas. Com banco por serviço, o maior volume previsto em 40× distribuído é o de Pedidos, com 320 operações/s. O pico exclusivo de Cardápios deve permanecer abaixo do limite do banco nas três opções.

### Procedimento

Dentro de `experimento/`, executar uma única vez:

```sh
python simulacao.py --escala
```

1. Gerar 31 patamares inteiros de 10× a 40× em cada perfil, sempre com cache. Reutilizar a semente, o aquecimento, a janela, os custos e as mesmas requisições da primeira rodada em cada comparação. Cada configuração começa com filas vazias.
2. Comparar **M1**, monólito com um grupo de aplicação e um banco, **S1**, quatro serviços com grupos de tamanhos independentes e um banco, e **S4**, os mesmos serviços com quatro bancos de 400 operações/s cada. Cada requisição que passa pelo gateway faz uma operação no banco correspondente. A ordem das alocações é Cardápios, Pedidos, Pagamentos e Relatórios.
3. Buscar o menor total inteiro de instâncias de aplicação, com pelo menos uma por grupo. Avaliar em ordem crescente de total, desempatar pela ordem das alocações e reaproveitar cálculos idênticos. Parar ao encontrar a primeira solução. Descartar apenas tamanhos comprovadamente insuficientes ou equivalentes a outros já avaliados.
4. Registrar o **mínimo de Pedidos** com apenas as duas metas solicitadas. Comparar com o **mínimo dimensionado**, que usa as mesmas metas e reserva capacidade de aplicação para toda a demanda média de cada grupo. Para esse segundo cálculo, o número de instâncias de cada grupo deve superar estritamente a soma de `taxa média após cache × tempo médio de aplicação em segundos` de suas rotas. Esse piso evita beneficiar uma opção por represar outras rotas antes do banco. Não garante prazos nessas rotas.
5. Manter a capacidade do banco fora dos critérios de aprovação. Confrontar o primeiro descumprimento observado com o limite nominal e registrar qualquer recuperação em patamares posteriores. Um caso sem solução será indicado por um traço, nunca por zero instâncias.

### Métricas e critério de refutação

As duas metas são **p95 de Pedidos < 1.000 ms** e **menos de 1% dos Pedidos acima de 1.500 ms**. Usar os valores sem arredondamento e incluir pedidos concluídos depois da janela. Registrar total e distribuição de instâncias, ocupação do banco mais ocupado e atrasos nas demais rotas. Os 95% de ocupação da primeira rodada servem apenas de alerta.

Refuta a previsão de suficiência uma falha do monólito antes do limite nominal. Refuta a previsão de economia um patamar abaixo do limite em que S1 precisa de menos instâncias que M1. Se S1 cumprir as duas metas onde M1 falha, há um contraexemplo para Pedidos. Verificar se a vantagem persiste com os grupos dimensionados e se o banco consegue absorver o fluxo em regime contínuo. Se S4 também falhar dentro da faixa prevista, a expectativa de que quatro bancos bastariam fica refutada.

### Resultado esperado

O limite operacional deve surgir primeiro no perfil distribuído, perto de 21× para M1 e S1 dimensionados. Espera-se que S4 cumpra as metas até 40× nos dois perfis. Se o mínimo de Pedidos favorecer serviços que deixam filas crescer em outras rotas, esse ganho não demonstra que a plataforma inteira suporta a carga. A comparação de um banco com quatro também altera a capacidade total disponível.

<a id="resultado-escala"></a>

### Resultado obtido

**Em carga distribuída, o banco único entrou em alerta em 20×. Com os grupos da aplicação dimensionados, as duas opções de banco único deixaram de atender Pedidos em 22×.** No pico exclusivo de Cardápios, as três atenderam até 40×.

A execução única de `python simulacao.py --escala` levou 6,89 s com Python 3.13.14. São 31 fatores × 2 perfis × 3 arquiteturas × 2 critérios de dimensionamento = **372 registros**. O [protocolo](https://github.com/thiagolimamf/auditoria-arquitetura-distribuida/commit/cb5e4c50bf64bf94e17d02609281777ba569786c) e o [código executado](https://github.com/thiagolimamf/auditoria-arquitetura-distribuida/blob/0ac9801a3fc01377c00d98aa12570b625adec9e0/experimento/simulacao.py) foram registrados antes da rodada.

#### Primeiro fator sem solução e mínimo no último fator aprovado

**Ped** considera apenas as metas de Pedidos. **Apl** também dimensiona os grupos da aplicação para a carga média. Os números contam instâncias de aplicação. As linhas S4 têm quatro bancos. Nenhuma arquitetura voltou a passar depois da primeira falha.

| Perfil | Arquitetura | Primeira falha Ped | Último mínimo Ped | Primeira falha Apl | Último mínimo Apl |
|---|---|---:|---:|---:|---:|
| Distribuído | M1 · monólito | 22× | 17 em 21× | 22× | 18 em 21× |
| Distribuído | S1 · serviços, banco único | Até 40× sem falha | 14 em 40× | 22× | 20 em 21× |
| Distribuído | S4 · serviços, quatro bancos | Até 40× sem falha | 14 em 40× | Até 40× sem falha | 35 em 40× |
| Pico | M1 · monólito | Até 40× sem falha | 7 em 40× | Até 40× sem falha | 7 em 40× |
| Pico | S1 · serviços, banco único | Até 40× sem falha | 4 em 40× | Até 40× sem falha | 9 em 40× |
| Pico | S4 · serviços, quatro bancos | Até 40× sem falha | 4 em 40× | Até 40× sem falha | 9 em 40× |

#### Onde a hipótese se sustenta e onde falha

**Otimizar apenas Pedidos refutou duas previsões.** Já em 10× distribuído, S1 passou com 6 instâncias e M1 precisou de 9. Em 22×, M1 ficou sem solução, enquanto S1 passou com 9 instâncias (1/6/1/1), p95 de 523,43 ms e 0% de erros em Pedidos. Mas **100% das requisições de Pagamentos e Relatórios ultrapassaram 1,5 s** nessa alocação. A fila da aplicação reteve parte da demanda antes do banco, que ficou ocupado apenas 59,57% da janela. O modelo permite que um Pedido termine mesmo com o pagamento atrasado.

**Com capacidade para as demais rotas**, M1 nunca precisou de mais instâncias que S1 nos patamares em que ambos passaram. Os dois falharam a partir de 22× distribuído. A tabela mostra o que acontece perto do limite. Nos casos sem solução, as métricas ilustram o piso calculado para a aplicação, sem representar um mínimo aprovado.

| Carga distribuída | Arquitetura | Instâncias avaliadas | p95 Pedidos (ms) | Erros | Banco mais ocupado | Metas |
|---|---|---:|---:|---:|---:|---|
| 20× | M1 | 17 | 168,87 | 0% | 96,17% | Cumpridas |
| 20× | S1 | 19 | 177,62 | 0% | 96,15% | Cumpridas |
| 21× | M1 | 18 | 738,96 | 0% | 99,88% | Cumpridas |
| 21× | S1 | 20 | 784,05 | 0% | 99,90% | Cumpridas |
| 22× | M1 | 18 | 3.807,33 | 70,909% | 100% | Falha |
| 22× | S1 | 20 | 3.898,29 | 76,809% | 100% | Falha |
| 22× | S4 | 20 | 522,38 | 0% | 43,91% | Cumpridas |
| 40× | S4 | 35 | 361,17 | 0% | 79,92% | Cumpridas |

**No pico exclusivo de Cardápios**, M1 precisou de 7 instâncias em 40×, com p95 de 91,95 ms, 0% de erros e 34,06% de uso do banco. S1 e S4 precisaram de 9 instâncias dimensionadas (6/1/1/1). O crescimento concentrado em leituras servidas pelo cache não reproduziu o limite da carga distribuída.

#### Decisão de arquitetura e limites

Manter o monólito e **planejar a ampliação da capacidade de dados antes de 20× distribuído**. O alerta de ocupação apareceu em 20×. Em 21× a demanda média prevista já supera a capacidade do banco, embora as metas ainda tenham sido cumpridas na janela de 60 s. Sustentar esse fluxo indefinidamente exigiria eliminar o déficit de capacidade. O primeiro descumprimento em 22× marca o limite observado nessa janela, não um ponto universal de migração.

S4 funcionou até 40×, com 3/11/11/10 instâncias em 40× distribuído. Ao passar de um para quatro bancos, a capacidade nominal agregada sobe de 400 para 1.600 operações/s, sem transferência de capacidade ociosa entre bancos. A comparação não separa o efeito do isolamento do efeito de comprar mais capacidade. Também não avaliou um banco único mais rápido, redução de consultas, réplicas de leitura ou particionamento mantendo o monólito. **Não há evidência de que apenas dividir o banco resolva nem de que seja necessário migrar para microsserviços.**

O resultado depende da semente, da duração, da taxa de acertos e dos custos sintéticos. Os mínimos não incluem folga para falhas. Não se mediram custos monetários, coordenação entre bancos, chamadas síncronas entre serviços ou disponibilidade real do fluxo de compra.

<details>
<summary>Mínimos de instâncias de aplicação nos 31 patamares</summary>

Cada célula mostra **Ped / Apl**. Um traço indica ausência de solução no modelo. M1, S1 e S4 seguem a ordem da tabela anterior.

| Fator | Distribuído M1 | Distribuído S1 | Distribuído S4 | Pico M1 | Pico S1 | Pico S4 |
|---|---:|---:|---:|---:|---:|---:|
| 10× | 9 / 9 | 6 / 10 | 6 / 10 | 3 / 3 | 4 / 5 | 4 / 5 |
| 11× | 9 / 9 | 6 / 10 | 6 / 10 | 3 / 3 | 4 / 5 | 4 / 5 |
| 12× | 10 / 10 | 7 / 12 | 7 / 12 | 3 / 3 | 4 / 5 | 4 / 5 |
| 13× | 11 / 11 | 7 / 13 | 7 / 13 | 3 / 3 | 4 / 5 | 4 / 5 |
| 14× | 12 / 12 | 7 / 13 | 7 / 13 | 3 / 3 | 4 / 5 | 4 / 5 |
| 15× | 13 / 13 | 8 / 14 | 8 / 14 | 3 / 3 | 4 / 5 | 4 / 5 |
| 16× | 13 / 14 | 8 / 15 | 8 / 15 | 3 / 3 | 4 / 6 | 4 / 6 |
| 17× | 14 / 14 | 8 / 16 | 8 / 16 | 3 / 3 | 4 / 6 | 4 / 6 |
| 18× | 15 / 15 | 8 / 16 | 8 / 16 | 4 / 4 | 4 / 6 | 4 / 6 |
| 19× | 16 / 16 | 9 / 18 | 9 / 18 | 4 / 4 | 4 / 6 | 4 / 6 |
| 20× | 17 / 17 | 9 / 19 | 9 / 19 | 4 / 4 | 4 / 6 | 4 / 6 |
| 21× | 17 / 18 | 9 / 20 | 9 / 20 | 4 / 4 | 4 / 6 | 4 / 6 |
| 22× | — / — | 9 / — | 9 / 20 | 4 / 4 | 4 / 6 | 4 / 6 |
| 23× | — / — | 10 / — | 10 / 21 | 4 / 4 | 4 / 7 | 4 / 7 |
| 24× | — / — | 10 / — | 10 / 22 | 4 / 4 | 4 / 7 | 4 / 7 |
| 25× | — / — | 10 / — | 10 / 23 | 5 / 5 | 4 / 7 | 4 / 7 |
| 26× | — / — | 10 / — | 10 / 24 | 5 / 5 | 4 / 7 | 4 / 7 |
| 27× | — / — | 11 / — | 11 / 24 | 5 / 5 | 4 / 7 | 4 / 7 |
| 28× | — / — | 11 / — | 11 / 25 | 5 / 5 | 4 / 7 | 4 / 7 |
| 29× | — / — | 11 / — | 11 / 25 | 5 / 5 | 4 / 7 | 4 / 7 |
| 30× | — / — | 12 / — | 12 / 27 | 5 / 5 | 4 / 7 | 4 / 7 |
| 31× | — / — | 12 / — | 12 / 27 | 5 / 5 | 4 / 8 | 4 / 8 |
| 32× | — / — | 12 / — | 12 / 28 | 5 / 6 | 4 / 8 | 4 / 8 |
| 33× | — / — | 12 / — | 12 / 28 | 6 / 6 | 4 / 8 | 4 / 8 |
| 34× | — / — | 13 / — | 13 / 30 | 6 / 6 | 4 / 8 | 4 / 8 |
| 35× | — / — | 13 / — | 13 / 30 | 6 / 6 | 4 / 8 | 4 / 8 |
| 36× | — / — | 13 / — | 13 / 31 | 6 / 6 | 4 / 8 | 4 / 8 |
| 37× | — / — | 13 / — | 13 / 32 | 6 / 6 | 4 / 8 | 4 / 8 |
| 38× | — / — | 14 / — | 14 / 34 | 6 / 6 | 4 / 9 | 4 / 9 |
| 39× | — / — | 14 / — | 14 / 34 | 6 / 6 | 4 / 9 | 4 / 9 |
| 40× | — / — | 14 / — | 14 / 35 | 7 / 7 | 4 / 9 | 4 / 9 |

</details>

<details>
<summary>Como a busca verifica o mínimo sem definir um teto de instâncias</summary>

A busca ordena as alocações pelo total de instâncias. A primeira opção aprovada é a mais barata nessa contagem. O algoritmo não pressupõe que o p95 final sempre melhora ao adicionar instâncias.

- Numa fila FIFO com os mesmos trabalhos, acrescentar servidores não atrasa o início de nenhuma requisição. Se uma quantidade menor já falha com espera zero no banco, todos os tamanhos abaixo dela também falham.
- Quando um grupo inicia todas as tarefas assim que chegam, novas instâncias repetem os mesmos horários. Em S4 os outros grupos não interferem no banco de Pedidos.
- Para o banco único, cada Pedido tem uma entrada mais cedo possível, calculada sem fila de aplicação. As requisições que já chegaram ao banco antes desse instante continuarão à frente do Pedido em qualquer ampliação dos grupos. Mesmo a fila ideal, calculada sem espera na aplicação, precisa processar essa quantidade de operações. Se esse limite inferior de latência já viola uma das metas, as ampliações daquela alocação podem ser descartadas.

</details>

<details>
<summary>Saída integral da segunda rodada · 372 registros</summary>

A coluna `N` mostra o mínimo aprovado. Quando `N` é um traço, a alocação e as métricas ao lado ilustram o piso de capacidade média. `BD%` é a ocupação do banco mais ocupado. `C/P/Pg/R` indica Cardápios, Pedidos, Pagamentos e Relatórios. A última coluna registra os percentuais acima de 1,5 s nas três outras rotas, incluindo acertos do cache no total de Cardápios.

```text
Seed 20261220 | Dist=distribuido | Ped=so Pedidos Apl=aplicacao dimensionada
N=- sem solucao: medidas e alocacao de referencia no piso de capacidade media
Perfil  x Arq Modo   N  App(C/P/Pg/R)   p95_ms   Erro%    BD%  Atrasos% C/Pg/R
Dist   10  M1  Ped    9  9               129.21   0.000  48.12  0.00/0.00/0.00
Dist   10  M1  Apl    9  9               129.21   0.000  48.12  0.00/0.00/0.00
Dist   10  S1  Ped    6  1/3/1/1         300.90   0.000  33.19  0.00/100.00/100.00
Dist   10  S1  Apl   10  1/3/3/3         301.32   0.000  48.09  0.00/0.00/0.00
Dist   10  S4  Ped    6  1/3/1/1         300.35   0.000  19.99  0.00/100.00/100.00
Dist   10  S4  Apl   10  1/3/3/3         300.35   0.000  19.99  0.00/0.00/0.00
Dist   11  M1  Ped    9  9               525.92   0.000  52.59  0.00/0.00/0.00
Dist   11  M1  Apl    9  9               525.92   0.000  52.59  0.00/0.00/0.00
Dist   11  S1  Ped    6  1/3/1/1         655.69   0.000  35.42  0.00/100.00/100.00
Dist   11  S1  Apl   10  1/3/3/3         657.88   0.000  52.81  0.00/0.00/0.00
Dist   11  S4  Ped    6  1/3/1/1         655.69   0.000  21.86  0.00/100.00/100.00
Dist   11  S4  Apl   10  1/3/3/3         655.69   0.000  21.86  0.00/0.00/0.00
Dist   12  M1  Ped   10  10              304.63   0.000  57.67  0.00/0.00/0.00
Dist   12  M1  Apl   10  10              304.63   0.000  57.67  0.00/0.00/0.00
Dist   12  S1  Ped    7  1/4/1/1         122.58   0.000  37.87  0.00/100.00/100.00
Dist   12  S1  Apl   12  1/4/4/3         123.76   0.000  57.74  0.00/0.00/0.00
Dist   12  S4  Ped    7  1/4/1/1         121.93   0.000  24.02  0.00/100.00/100.00
Dist   12  S4  Apl   12  1/4/4/3         121.93   0.000  24.02  0.00/0.00/0.00
Dist   13  M1  Ped   11  11              212.79   0.000  62.53  0.00/0.00/0.00
Dist   13  M1  Apl   11  11              212.79   0.000  62.53  0.00/0.00/0.00
Dist   13  S1  Ped    7  1/4/1/1         165.09   0.000  40.15  0.00/100.00/100.00
Dist   13  S1  Apl   13  1/4/4/4         165.53   0.000  62.54  0.00/0.00/0.00
Dist   13  S4  Ped    7  1/4/1/1         165.06   0.000  26.02  0.00/100.00/100.00
Dist   13  S4  Apl   13  1/4/4/4         165.06   0.000  26.02  0.00/0.00/0.00
Dist   14  M1  Ped   12  12              161.86   0.000  67.38  0.00/0.00/0.00
Dist   14  M1  Apl   12  12              161.86   0.000  67.38  0.00/0.00/0.00
Dist   14  S1  Ped    7  1/4/1/1         312.81   0.000  42.47  0.00/100.00/100.00
Dist   14  S1  Apl   13  1/4/4/4         313.21   0.000  67.39  0.00/0.00/0.00
Dist   14  S4  Ped    7  1/4/1/1         312.62   0.000  28.01  0.00/100.00/100.00
Dist   14  S4  Apl   13  1/4/4/4         312.62   0.000  28.01  0.00/0.00/0.00
Dist   15  M1  Ped   13  13              133.08   0.000  72.18  0.00/0.00/0.00
Dist   15  M1  Apl   13  13              133.08   0.000  72.18  0.00/0.00/0.00
Dist   15  S1  Ped    8  1/5/1/1          90.53   0.000  44.75  0.00/100.00/100.00
Dist   15  S1  Apl   14  1/5/4/4          91.67   0.000  72.20  0.00/0.00/0.00
Dist   15  S4  Ped    8  1/5/1/1          90.13   0.000  30.02  0.00/100.00/100.00
Dist   15  S4  Apl   14  1/5/4/4          90.13   0.000  30.02  0.00/0.00/0.00
Dist   16  M1  Ped   13  13              705.61   0.000  76.27  0.00/0.00/0.00
Dist   16  M1  Apl   14  14              116.72   0.000  77.01  0.00/0.00/0.00
Dist   16  S1  Ped    8  1/5/1/1         115.83   0.000  47.06  0.00/100.00/100.00
Dist   16  S1  Apl   15  1/5/5/4         118.01   0.000  77.01  0.00/0.00/0.00
Dist   16  S4  Ped    8  1/5/1/1         115.37   0.000  32.02  0.00/100.00/100.00
Dist   16  S4  Apl   15  1/5/5/4         115.37   0.000  32.02  0.00/0.00/0.00
Dist   17  M1  Ped   14  14              315.75   0.000  81.54  0.00/0.00/0.00
Dist   17  M1  Apl   14  14              315.75   0.000  81.54  0.00/0.00/0.00
Dist   17  S1  Ped    8  1/5/1/1         178.47   0.000  49.32  0.00/100.00/100.00
Dist   17  S1  Apl   16  1/5/5/5         180.12   0.000  81.73  0.00/0.00/0.00
Dist   17  S4  Ped    8  1/5/1/1         177.91   0.000  34.01  0.00/100.00/100.00
Dist   17  S4  Apl   16  1/5/5/5         177.91   0.000  34.01  0.00/0.00/0.00
Dist   18  M1  Ped   15  15              230.92   0.000  86.52  0.00/0.00/0.00
Dist   18  M1  Apl   15  15              230.92   0.000  86.52  0.00/0.00/0.00
Dist   18  S1  Ped    8  1/5/1/1         380.37   0.000  51.52  0.00/100.00/100.00
Dist   18  S1  Apl   16  1/5/5/5         382.21   0.000  86.43  0.00/0.00/0.00
Dist   18  S4  Ped    8  1/5/1/1         379.79   0.000  35.98  0.00/100.00/100.00
Dist   18  S4  Apl   16  1/5/5/5         379.79   0.000  35.98  0.00/0.00/0.00
Dist   19  M1  Ped   16  16              202.05   0.000  91.33  0.00/0.00/0.00
Dist   19  M1  Apl   16  16              202.05   0.000  91.33  0.00/0.00/0.00
Dist   19  S1  Ped    9  1/6/1/1          91.73   0.000  53.65  6.01/100.00/100.00
Dist   19  S1  Apl   18  2/6/5/5          97.90   0.000  91.36  0.00/0.00/0.00
Dist   19  S4  Ped    9  1/6/1/1          91.35   0.000  38.03  6.01/100.00/100.00
Dist   19  S4  Apl   18  2/6/5/5          91.35   0.000  38.03  0.00/0.00/0.00
Dist   20  M1  Ped   17  17              168.87   0.000  96.17  0.00/0.00/0.00
Dist   20  M1  Apl   17  17              168.87   0.000  96.17  0.00/0.00/0.00
Dist   20  S1  Ped    9  1/6/1/1         126.76   0.000  55.66  7.51/100.00/100.00
Dist   20  S1  Apl   19  2/6/6/5         177.62   0.000  96.15  0.00/0.00/0.00
Dist   20  S4  Ped    9  1/6/1/1         126.38   0.000  40.02  7.51/100.00/100.00
Dist   20  S4  Apl   19  2/6/6/5         126.38   0.000  40.02  0.00/0.00/0.00
Dist   21  M1  Ped   17  17              818.66   0.000  99.78  0.00/0.00/0.00
Dist   21  M1  Apl   18  18              738.96   0.000  99.88  0.00/0.00/0.00
Dist   21  S1  Ped    9  1/6/1/1         199.25   0.000  57.64  8.31/100.00/100.00
Dist   21  S1  Apl   20  2/6/6/6         784.05   0.000  99.90  0.00/0.00/0.00
Dist   21  S4  Ped    9  1/6/1/1         198.95   0.000  42.00  8.31/100.00/100.00
Dist   21  S4  Apl   20  2/6/6/6         198.95   0.000  42.00  0.00/0.00/0.00
Dist   22  M1  Ped    -  18             3807.33  70.909 100.00  7.30/71.40/72.63
Dist   22  M1  Apl    -  18             3807.33  70.909 100.00  7.30/71.40/72.63
Dist   22  S1  Ped    9  1/6/1/1         523.43   0.000  59.57  8.73/100.00/100.00
Dist   22  S1  Apl    -  2/6/6/6        3898.29  76.809 100.00  6.85/67.56/69.09
Dist   22  S4  Ped    9  1/6/1/1         522.38   0.000  43.91  8.73/100.00/100.00
Dist   22  S4  Apl   20  2/6/6/6         522.38   0.000  43.91  0.00/0.00/0.00
Dist   23  M1  Ped    -  19             6972.16  89.121 100.00  9.06/89.53/89.57
Dist   23  M1  Apl    -  19             6972.16  89.121 100.00  9.06/89.53/89.57
Dist   23  S1  Ped   10  1/7/1/1          91.55   0.000  61.66  9.28/100.00/100.00
Dist   23  S1  Apl    -  2/7/6/6        6893.16  88.976 100.00  9.07/89.48/89.64
Dist   23  S4  Ped   10  1/7/1/1          90.87   0.000  46.02  9.27/100.00/100.00
Dist   23  S4  Apl   21  2/7/6/6          90.87   0.000  46.02  0.00/0.00/0.00
Dist   24  M1  Ped    -  20            10203.39  98.655 100.00  10.02/98.96/99.18
Dist   24  M1  Apl    -  20            10203.39  98.655 100.00  10.02/98.96/99.18
Dist   24  S1  Ped   10  1/7/1/1         130.26   0.000  63.65  9.83/100.00/100.00
Dist   24  S1  Apl    -  2/7/7/6       10204.10  98.481 100.00  10.05/98.94/99.32
Dist   24  S4  Ped   10  1/7/1/1         129.57   0.000  48.00  9.83/100.00/100.00
Dist   24  S4  Apl   22  2/7/7/6         129.57   0.000  48.00  0.00/0.00/0.00
Dist   25  M1  Ped    -  21            13446.24 100.000 100.00  10.16/100.00/100.00
Dist   25  M1  Apl    -  21            13446.24 100.000 100.00  10.16/100.00/100.00
Dist   25  S1  Ped   10  1/7/1/1         214.10   0.000  65.63  10.16/100.00/100.00
Dist   25  S1  Apl    -  2/7/7/7       13446.60 100.000 100.00  10.16/100.00/100.00
Dist   25  S4  Ped   10  1/7/1/1         213.59   0.000  49.99  10.16/100.00/100.00
Dist   25  S4  Apl   23  2/7/7/7         213.59   0.000  49.99  0.00/0.00/0.00
Dist   26  M1  Ped    -  22            16714.66 100.000 100.00  10.19/100.00/100.00
Dist   26  M1  Apl    -  22            16714.66 100.000 100.00  10.19/100.00/100.00
Dist   26  S1  Ped   10  1/7/1/1         780.85   0.000  67.13  10.19/100.00/100.00
Dist   26  S1  Apl    -  2/8/7/7       16682.61 100.000 100.00  10.19/100.00/100.00
Dist   26  S4  Ped   10  1/7/1/1         780.19   0.000  51.50  10.19/100.00/100.00
Dist   26  S4  Apl   24  2/8/7/7          80.03   0.000  52.03  0.00/0.00/0.00
Dist   27  M1  Ped    -  23            19951.77 100.000 100.00  10.18/100.00/100.00
Dist   27  M1  Apl    -  23            19951.77 100.000 100.00  10.18/100.00/100.00
Dist   27  S1  Ped   11  1/8/1/1         109.18   0.000  69.68  10.18/100.00/100.00
Dist   27  S1  Apl    -  2/8/7/7       19840.20 100.000 100.00  10.18/100.00/100.00
Dist   27  S4  Ped   11  1/8/1/1         108.35   0.000  54.03  10.18/100.00/100.00
Dist   27  S4  Apl   24  2/8/7/7         108.35   0.000  54.03  0.00/0.00/0.00
Dist   28  M1  Ped    -  23            23123.94 100.000 100.00  10.09/100.00/100.00
Dist   28  M1  Apl    -  23            23123.94 100.000 100.00  10.09/100.00/100.00
Dist   28  S1  Ped   11  1/8/1/1         155.05   0.000  71.67  10.09/100.00/100.00
Dist   28  S1  Apl    -  2/8/8/7       23127.75 100.000 100.00  10.09/100.00/100.00
Dist   28  S4  Ped   11  1/8/1/1         154.24   0.000  56.02  10.09/100.00/100.00
Dist   28  S4  Apl   25  2/8/8/7         154.24   0.000  56.02  0.00/0.00/0.00
Dist   29  M1  Ped    -  24            26294.42 100.000 100.00  10.05/100.00/100.00
Dist   29  M1  Apl    -  24            26294.42 100.000 100.00  10.05/100.00/100.00
Dist   29  S1  Ped   11  1/8/1/1         264.05   0.000  73.58  10.05/100.00/100.00
Dist   29  S1  Apl    -  2/8/8/7       26273.93 100.000 100.00  10.05/100.00/100.00
Dist   29  S4  Ped   11  1/8/1/1         262.96   0.000  57.91  10.05/100.00/100.00
Dist   29  S4  Apl   25  2/8/8/7         262.96   0.000  57.91  0.00/0.00/0.00
Dist   30  M1  Ped    -  25            29468.94 100.000 100.00  9.99/100.00/100.00
Dist   30  M1  Apl    -  25            29468.94 100.000 100.00  9.99/100.00/100.00
Dist   30  S1  Ped   12  1/9/1/1          96.85   0.000  75.72  9.99/100.00/100.00
Dist   30  S1  Apl    -  2/9/8/8       29412.26 100.000 100.00  9.99/100.00/100.00
Dist   30  S4  Ped   12  1/9/1/1          95.73   0.000  60.05  9.99/100.00/100.00
Dist   30  S4  Apl   27  2/9/8/8          95.73   0.000  60.05  0.00/0.00/0.00
Dist   31  M1  Ped    -  26            32704.46 100.000 100.00  9.99/100.00/100.00
Dist   31  M1  Apl    -  26            32704.46 100.000 100.00  9.99/100.00/100.00
Dist   31  S1  Ped   12  1/9/1/1         129.28   0.000  77.71  9.99/100.00/100.00
Dist   31  S1  Apl    -  2/9/8/8       32533.05 100.000 100.00  9.99/100.00/100.00
Dist   31  S4  Ped   12  1/9/1/1         127.88   0.000  62.04  9.99/100.00/100.00
Dist   31  S4  Apl   27  2/9/8/8         127.88   0.000  62.04  0.00/0.00/0.00
Dist   32  M1  Ped    -  27            35906.77 100.000 100.00  10.00/100.00/100.00
Dist   32  M1  Apl    -  27            35906.77 100.000 100.00  10.00/100.00/100.00
Dist   32  S1  Ped   12  1/9/1/1         187.73   0.000  79.73  10.00/100.00/100.00
Dist   32  S1  Apl    -  2/9/9/8       35918.05 100.000 100.00  10.00/100.00/100.00
Dist   32  S4  Ped   12  1/9/1/1         186.24   0.000  64.04  10.00/100.00/100.00
Dist   32  S4  Apl   28  2/9/9/8         186.24   0.000  64.04  0.00/0.00/0.00
Dist   33  M1  Ped    -  27            39160.24 100.000 100.00  10.04/100.00/100.00
Dist   33  M1  Apl    -  27            39160.24 100.000 100.00  10.04/100.00/100.00
Dist   33  S1  Ped   12  1/9/1/1         484.55   0.000  81.51  10.04/100.00/100.00
Dist   33  S1  Apl    -  2/9/9/8       39242.75 100.000 100.00  10.04/100.00/100.00
Dist   33  S4  Ped   12  1/9/1/1         483.42   0.000  65.81  10.04/100.00/100.00
Dist   33  S4  Apl   28  2/9/9/8         483.42   0.000  65.81  0.00/0.00/0.00
Dist   34  M1  Ped    -  28            42395.33 100.000 100.00  10.02/100.00/100.00
Dist   34  M1  Apl    -  28            42395.33 100.000 100.00  10.02/100.00/100.00
Dist   34  S1  Ped   13  1/10/1/1         99.84   0.000  83.74  10.02/100.00/100.00
Dist   34  S1  Apl    -  2/10/9/9      42312.56 100.000 100.00  10.02/100.00/100.00
Dist   34  S4  Ped   13  1/10/1/1         98.43   0.000  68.05  10.02/100.00/100.00
Dist   34  S4  Apl   30  2/10/9/9         98.43   0.000  68.05  0.00/0.00/0.00
Dist   35  M1  Ped    -  29            45585.26 100.000 100.00  9.98/100.00/100.00
Dist   35  M1  Apl    -  29            45585.26 100.000 100.00  9.98/100.00/100.00
Dist   35  S1  Ped   13  1/10/1/1        132.70   0.000  85.74  9.98/100.00/100.00
Dist   35  S1  Apl    -  2/10/9/9      45378.68 100.000 100.00  9.98/100.00/100.00
Dist   35  S4  Ped   13  1/10/1/1        131.41   0.000  70.04  9.98/100.00/100.00
Dist   35  S4  Apl   30  2/10/9/9        131.41   0.000  70.04  0.00/0.00/0.00
Dist   36  M1  Ped    -  30            48832.76 100.000 100.00  10.02/100.00/100.00
Dist   36  M1  Apl    -  30            48832.76 100.000 100.00  10.02/100.00/100.00
Dist   36  S1  Ped   13  1/10/1/1        248.33   0.000  87.63  10.02/100.00/100.00
Dist   36  S1  Apl    -  2/10/10/9     48792.51 100.000 100.00  10.02/100.00/100.00
Dist   36  S4  Ped   13  1/10/1/1        247.44   0.000  71.92  10.02/100.00/100.00
Dist   36  S4  Apl   31  2/10/10/9       247.44   0.000  71.92  0.00/0.00/0.00
Dist   37  M1  Ped    -  31            52073.36 100.000 100.00  9.98/100.00/100.00
Dist   37  M1  Apl    -  31            52073.36 100.000 100.00  9.98/100.00/100.00
Dist   37  S1  Ped   13  1/10/1/1        620.11   0.000  89.29  9.98/100.00/100.00
Dist   37  S1  Apl    -  2/11/10/9     51921.88 100.000 100.00  9.98/100.00/100.00
Dist   37  S4  Ped   13  1/10/1/1        618.75   0.000  73.58  9.98/100.00/100.00
Dist   37  S4  Apl   32  2/11/10/9        85.39   0.000  74.05  0.00/0.00/0.00
Dist   38  M1  Ped    -  32            55307.05 100.000 100.00  9.99/100.00/100.00
Dist   38  M1  Apl    -  32            55307.05 100.000 100.00  9.99/100.00/100.00
Dist   38  S1  Ped   14  1/11/1/1        109.94   0.000  91.75  9.99/100.00/100.00
Dist   38  S1  Apl    -  3/11/10/10    55243.68 100.000 100.00  9.99/100.00/100.00
Dist   38  S4  Ped   14  1/11/1/1        107.73   0.000  76.04  9.99/100.00/100.00
Dist   38  S4  Apl   34  3/11/10/10      107.73   0.000  76.04  0.00/0.00/0.00
Dist   39  M1  Ped    -  32            58545.65 100.000 100.00  10.04/100.00/100.00
Dist   39  M1  Apl    -  32            58545.65 100.000 100.00  10.04/100.00/100.00
Dist   39  S1  Ped   14  1/11/1/1        153.06   0.000  93.76  10.04/100.00/100.00
Dist   39  S1  Apl    -  3/11/10/10    58404.48 100.000 100.00  10.04/100.00/100.00
Dist   39  S4  Ped   14  1/11/1/1        151.03   0.000  78.03  10.04/100.00/100.00
Dist   39  S4  Apl   34  3/11/10/10      151.03   0.000  78.03  0.00/0.00/0.00
Dist   40  M1  Ped    -  33            61804.73 100.000 100.00  10.04/100.00/100.00
Dist   40  M1  Apl    -  33            61804.73 100.000 100.00  10.04/100.00/100.00
Dist   40  S1  Ped   14  1/11/1/1        363.72   0.000  95.65  10.04/100.00/100.00
Dist   40  S1  Apl    -  3/11/11/10    61792.23 100.000 100.00  10.04/100.00/100.00
Dist   40  S4  Ped   14  1/11/1/1        361.17   0.000  79.92  10.04/100.00/100.00
Dist   40  S4  Apl   35  3/11/11/10      361.17   0.000  79.92  0.00/0.00/0.00
Pico   10  M1  Ped    3  3                94.62   0.000  11.60  0.00/0.00/0.00
Pico   10  M1  Apl    3  3                94.62   0.000  11.60  0.00/0.00/0.00
Pico   10  S1  Ped    4  1/1/1/1          73.53   0.000  10.04  9.57/0.00/0.00
Pico   10  S1  Apl    5  2/1/1/1          73.53   0.000  11.60  0.00/0.00/0.00
Pico   10  S4  Ped    4  1/1/1/1          73.53   0.000   5.53  9.57/0.00/0.00
Pico   10  S4  Apl    5  2/1/1/1          73.53   0.000   7.09  0.00/0.00/0.00
Pico   11  M1  Ped    3  3               113.60   0.000  12.47  0.00/0.00/0.00
Pico   11  M1  Apl    3  3               113.60   0.000  12.47  0.00/0.00/0.00
Pico   11  S1  Ped    4  1/1/1/1          73.53   0.000  10.04  10.19/0.00/0.00
Pico   11  S1  Apl    5  2/1/1/1          73.53   0.000  12.47  0.00/0.00/0.00
Pico   11  S4  Ped    4  1/1/1/1          73.53   0.000   5.53  10.19/0.00/0.00
Pico   11  S4  Apl    5  2/1/1/1          73.53   0.000   7.96  0.00/0.00/0.00
Pico   12  M1  Ped    3  3               123.28   0.000  13.10  0.00/0.00/0.00
Pico   12  M1  Apl    3  3               123.28   0.000  13.10  0.00/0.00/0.00
Pico   12  S1  Ped    4  1/1/1/1          73.64   0.000  10.05  10.03/0.00/0.00
Pico   12  S1  Apl    5  2/1/1/1          73.53   0.000  13.10  0.00/0.00/0.00
Pico   12  S4  Ped    4  1/1/1/1          73.53   0.000   5.54  10.03/0.00/0.00
Pico   12  S4  Apl    5  2/1/1/1          73.53   0.000   8.60  0.00/0.00/0.00
Pico   13  M1  Ped    3  3               143.69   0.000  13.82  0.00/0.00/0.00
Pico   13  M1  Apl    3  3               143.69   0.000  13.82  0.00/0.00/0.00
Pico   13  S1  Ped    4  1/1/1/1          73.53   0.000  10.06  9.99/0.00/0.00
Pico   13  S1  Apl    5  2/1/1/1          73.53   0.000  13.82  0.00/0.00/0.00
Pico   13  S4  Ped    4  1/1/1/1          73.53   0.000   5.55  9.99/0.00/0.00
Pico   13  S4  Apl    5  2/1/1/1          73.53   0.000   9.31  0.00/0.00/0.00
Pico   14  M1  Ped    3  3               166.40   0.000  14.61  0.00/0.00/0.00
Pico   14  M1  Apl    3  3               166.40   0.000  14.61  0.00/0.00/0.00
Pico   14  S1  Ped    4  1/1/1/1          73.53   0.000  10.06  10.03/0.00/0.00
Pico   14  S1  Apl    5  2/1/1/1          73.53   0.000  14.57  0.00/0.00/0.00
Pico   14  S4  Ped    4  1/1/1/1          73.53   0.000   5.55  10.03/0.00/0.00
Pico   14  S4  Apl    5  2/1/1/1          73.53   0.000  10.06  0.00/0.00/0.00
Pico   15  M1  Ped    3  3               217.04   0.000  15.32  0.00/0.00/0.00
Pico   15  M1  Apl    3  3               217.04   0.000  15.32  0.00/0.00/0.00
Pico   15  S1  Ped    4  1/1/1/1          73.53   0.000  10.07  10.02/0.00/0.00
Pico   15  S1  Apl    5  2/1/1/1          73.53   0.000  15.22  0.00/0.00/0.00
Pico   15  S4  Ped    4  1/1/1/1          73.53   0.000   5.56  10.02/0.00/0.00
Pico   15  S4  Apl    5  2/1/1/1          73.53   0.000  10.71  0.00/0.00/0.00
Pico   16  M1  Ped    3  3               360.82   0.000  15.99  0.00/0.00/0.00
Pico   16  M1  Apl    3  3               360.82   0.000  15.99  0.00/0.00/0.00
Pico   16  S1  Ped    4  1/1/1/1          73.53   0.000  10.07  9.99/0.00/0.00
Pico   16  S1  Apl    6  3/1/1/1          73.53   0.000  16.07  0.00/0.00/0.00
Pico   16  S4  Ped    4  1/1/1/1          73.53   0.000   5.57  9.99/0.00/0.00
Pico   16  S4  Apl    6  3/1/1/1          73.53   0.000  11.56  0.00/0.00/0.00
Pico   17  M1  Ped    3  3               647.63   0.000  16.73  0.00/0.00/0.00
Pico   17  M1  Apl    3  3               647.63   0.000  16.73  0.00/0.00/0.00
Pico   17  S1  Ped    4  1/1/1/1          73.64   0.000  10.09  10.08/0.00/0.00
Pico   17  S1  Apl    6  3/1/1/1          73.53   0.000  16.93  0.00/0.00/0.00
Pico   17  S4  Ped    4  1/1/1/1          73.53   0.000   5.58  10.08/0.00/0.00
Pico   17  S4  Apl    6  3/1/1/1          73.53   0.000  12.42  0.00/0.00/0.00
Pico   18  M1  Ped    4  4                91.72   0.000  17.68  0.00/0.00/0.00
Pico   18  M1  Apl    4  4                91.72   0.000  17.68  0.00/0.00/0.00
Pico   18  S1  Ped    4  1/1/1/1          73.53   0.000  10.08  10.08/0.00/0.00
Pico   18  S1  Apl    6  3/1/1/1          73.53   0.000  17.68  0.00/0.00/0.00
Pico   18  S4  Ped    4  1/1/1/1          73.53   0.000   5.57  10.08/0.00/0.00
Pico   18  S4  Apl    6  3/1/1/1          73.53   0.000  13.17  0.00/0.00/0.00
Pico   19  M1  Ped    4  4               107.34   0.000  18.47  0.00/0.00/0.00
Pico   19  M1  Apl    4  4               107.34   0.000  18.47  0.00/0.00/0.00
Pico   19  S1  Ped    4  1/1/1/1          73.53   0.000  10.06  10.10/0.00/0.00
Pico   19  S1  Apl    6  3/1/1/1          73.53   0.000  18.46  0.00/0.00/0.00
Pico   19  S4  Ped    4  1/1/1/1          73.53   0.000   5.55  10.10/0.00/0.00
Pico   19  S4  Apl    6  3/1/1/1          73.53   0.000  13.95  0.00/0.00/0.00
Pico   20  M1  Ped    4  4               122.03   0.000  19.20  0.00/0.00/0.00
Pico   20  M1  Apl    4  4               122.03   0.000  19.20  0.00/0.00/0.00
Pico   20  S1  Ped    4  1/1/1/1          73.53   0.000  10.07  10.09/0.00/0.00
Pico   20  S1  Apl    6  3/1/1/1          73.56   0.000  19.19  0.00/0.00/0.00
Pico   20  S4  Ped    4  1/1/1/1          73.53   0.000   5.56  10.09/0.00/0.00
Pico   20  S4  Apl    6  3/1/1/1          73.53   0.000  14.68  0.00/0.00/0.00
Pico   21  M1  Ped    4  4               152.10   0.000  20.02  0.00/0.00/0.00
Pico   21  M1  Apl    4  4               152.10   0.000  20.02  0.00/0.00/0.00
Pico   21  S1  Ped    4  1/1/1/1          73.53   0.000  10.07  10.13/0.00/0.00
Pico   21  S1  Apl    6  3/1/1/1          73.64   0.000  19.94  0.00/0.00/0.00
Pico   21  S4  Ped    4  1/1/1/1          73.53   0.000   5.57  10.13/0.00/0.00
Pico   21  S4  Apl    6  3/1/1/1          73.53   0.000  15.43  0.00/0.00/0.00
Pico   22  M1  Ped    4  4               238.40   0.000  20.64  0.00/0.00/0.00
Pico   22  M1  Apl    4  4               238.40   0.000  20.64  0.00/0.00/0.00
Pico   22  S1  Ped    4  1/1/1/1          73.53   0.000  10.07  10.08/0.00/0.00
Pico   22  S1  Apl    6  3/1/1/1          75.39   0.000  20.54  0.00/0.00/0.00
Pico   22  S4  Ped    4  1/1/1/1          73.53   0.000   5.57  10.08/0.00/0.00
Pico   22  S4  Apl    6  3/1/1/1          73.53   0.000  16.03  0.00/0.00/0.00
Pico   23  M1  Ped    4  4               331.35   0.000  21.35  0.00/0.00/0.00
Pico   23  M1  Apl    4  4               331.35   0.000  21.35  0.00/0.00/0.00
Pico   23  S1  Ped    4  1/1/1/1          73.53   0.000  10.08  10.08/0.00/0.00
Pico   23  S1  Apl    7  4/1/1/1          74.10   0.000  21.46  0.00/0.00/0.00
Pico   23  S4  Ped    4  1/1/1/1          73.53   0.000   5.57  10.08/0.00/0.00
Pico   23  S4  Apl    7  4/1/1/1          73.53   0.000  16.95  0.00/0.00/0.00
Pico   24  M1  Ped    4  4               496.10   0.000  22.07  0.00/0.00/0.00
Pico   24  M1  Apl    4  4               496.10   0.000  22.07  0.00/0.00/0.00
Pico   24  S1  Ped    4  1/1/1/1          73.53   0.000  10.07  10.10/0.00/0.00
Pico   24  S1  Apl    7  4/1/1/1          74.10   0.000  22.25  0.00/0.00/0.00
Pico   24  S4  Ped    4  1/1/1/1          73.53   0.000   5.57  10.10/0.00/0.00
Pico   24  S4  Apl    7  4/1/1/1          73.53   0.000  17.75  0.00/0.00/0.00
Pico   25  M1  Ped    5  5                85.68   0.000  22.93  0.00/0.00/0.00
Pico   25  M1  Apl    5  5                85.68   0.000  22.93  0.00/0.00/0.00
Pico   25  S1  Ped    4  1/1/1/1          73.53   0.000  10.06  10.05/0.00/0.00
Pico   25  S1  Apl    7  4/1/1/1          74.29   0.000  22.93  0.00/0.00/0.00
Pico   25  S4  Ped    4  1/1/1/1          73.53   0.000   5.55  10.05/0.00/0.00
Pico   25  S4  Apl    7  4/1/1/1          73.53   0.000  18.42  0.00/0.00/0.00
Pico   26  M1  Ped    5  5                93.22   0.000  23.66  0.00/0.00/0.00
Pico   26  M1  Apl    5  5                93.22   0.000  23.66  0.00/0.00/0.00
Pico   26  S1  Ped    4  1/1/1/1          73.53   0.000  10.06  10.05/0.00/0.00
Pico   26  S1  Apl    7  4/1/1/1          74.29   0.000  23.66  0.00/0.00/0.00
Pico   26  S4  Ped    4  1/1/1/1          73.53   0.000   5.55  10.05/0.00/0.00
Pico   26  S4  Apl    7  4/1/1/1          73.53   0.000  19.15  0.00/0.00/0.00
Pico   27  M1  Ped    5  5               104.91   0.000  24.48  0.00/0.00/0.00
Pico   27  M1  Apl    5  5               104.91   0.000  24.48  0.00/0.00/0.00
Pico   27  S1  Ped    4  1/1/1/1          73.53   0.000  10.06  10.08/0.00/0.00
Pico   27  S1  Apl    7  4/1/1/1          73.64   0.000  24.48  0.00/0.00/0.00
Pico   27  S4  Ped    4  1/1/1/1          73.53   0.000   5.55  10.08/0.00/0.00
Pico   27  S4  Apl    7  4/1/1/1          73.53   0.000  19.98  0.00/0.00/0.00
Pico   28  M1  Ped    5  5               119.11   0.000  25.21  0.00/0.00/0.00
Pico   28  M1  Apl    5  5               119.11   0.000  25.21  0.00/0.00/0.00
Pico   28  S1  Ped    4  1/1/1/1          73.53   0.000  10.05  10.06/0.00/0.00
Pico   28  S1  Apl    7  4/1/1/1          73.64   0.000  25.18  0.00/0.00/0.00
Pico   28  S4  Ped    4  1/1/1/1          73.53   0.000   5.55  10.06/0.00/0.00
Pico   28  S4  Apl    7  4/1/1/1          73.53   0.000  20.67  0.00/0.00/0.00
Pico   29  M1  Ped    5  5               144.97   0.000  25.89  0.00/0.00/0.00
Pico   29  M1  Apl    5  5               144.97   0.000  25.89  0.00/0.00/0.00
Pico   29  S1  Ped    4  1/1/1/1          73.53   0.000  10.05  10.04/0.00/0.00
Pico   29  S1  Apl    7  4/1/1/1          73.64   0.000  25.82  0.00/0.00/0.00
Pico   29  S4  Ped    4  1/1/1/1          73.53   0.000   5.55  10.04/0.00/0.00
Pico   29  S4  Apl    7  4/1/1/1          73.53   0.000  21.31  0.00/0.00/0.00
Pico   30  M1  Ped    5  5               211.10   0.000  26.65  0.00/0.00/0.00
Pico   30  M1  Apl    5  5               211.10   0.000  26.65  0.00/0.00/0.00
Pico   30  S1  Ped    4  1/1/1/1          73.53   0.000  10.06  10.07/0.00/0.00
Pico   30  S1  Apl    7  4/1/1/1          73.53   0.000  26.56  0.00/0.00/0.00
Pico   30  S4  Ped    4  1/1/1/1          73.53   0.000   5.55  10.07/0.00/0.00
Pico   30  S4  Apl    7  4/1/1/1          73.53   0.000  22.05  0.00/0.00/0.00
Pico   31  M1  Ped    5  5               320.02   0.000  27.32  0.00/0.00/0.00
Pico   31  M1  Apl    5  5               320.02   0.000  27.32  0.00/0.00/0.00
Pico   31  S1  Ped    4  1/1/1/1          73.53   0.000  10.07  10.05/0.00/0.00
Pico   31  S1  Apl    8  5/1/1/1          73.64   0.000  27.45  0.00/0.00/0.00
Pico   31  S4  Ped    4  1/1/1/1          73.53   0.000   5.56  10.05/0.00/0.00
Pico   31  S4  Apl    8  5/1/1/1          73.53   0.000  22.94  0.00/0.00/0.00
Pico   32  M1  Ped    5  5               698.23   0.000  27.93  0.00/0.00/0.00
Pico   32  M1  Apl    6  6                88.93   0.000  28.20  0.00/0.00/0.00
Pico   32  S1  Ped    4  1/1/1/1          73.53   0.000  10.06  10.05/0.00/0.00
Pico   32  S1  Apl    8  5/1/1/1          73.64   0.000  28.20  0.00/0.00/0.00
Pico   32  S4  Ped    4  1/1/1/1          73.53   0.000   5.55  10.05/0.00/0.00
Pico   32  S4  Apl    8  5/1/1/1          73.53   0.000  23.69  0.00/0.00/0.00
Pico   33  M1  Ped    6  6                93.64   0.000  28.90  0.00/0.00/0.00
Pico   33  M1  Apl    6  6                93.64   0.000  28.90  0.00/0.00/0.00
Pico   33  S1  Ped    4  1/1/1/1          73.53   0.000  10.06  10.02/0.00/0.00
Pico   33  S1  Apl    8  5/1/1/1          73.64   0.000  28.90  0.00/0.00/0.00
Pico   33  S4  Ped    4  1/1/1/1          73.53   0.000   5.55  10.02/0.00/0.00
Pico   33  S4  Apl    8  5/1/1/1          73.53   0.000  24.39  0.00/0.00/0.00
Pico   34  M1  Ped    6  6               108.77   0.000  29.59  0.00/0.00/0.00
Pico   34  M1  Apl    6  6               108.77   0.000  29.59  0.00/0.00/0.00
Pico   34  S1  Ped    4  1/1/1/1          73.53   0.000  10.07  10.00/0.00/0.00
Pico   34  S1  Apl    8  5/1/1/1          74.10   0.000  29.59  0.00/0.00/0.00
Pico   34  S4  Ped    4  1/1/1/1          73.53   0.000   5.56  10.00/0.00/0.00
Pico   34  S4  Apl    8  5/1/1/1          73.53   0.000  25.08  0.00/0.00/0.00
Pico   35  M1  Ped    6  6               137.27   0.000  30.30  0.00/0.00/0.00
Pico   35  M1  Apl    6  6               137.27   0.000  30.30  0.00/0.00/0.00
Pico   35  S1  Ped    4  1/1/1/1          73.53   0.000  10.07  9.99/0.00/0.00
Pico   35  S1  Apl    8  5/1/1/1          74.10   0.000  30.25  0.00/0.00/0.00
Pico   35  S4  Ped    4  1/1/1/1          73.53   0.000   5.56  9.99/0.00/0.00
Pico   35  S4  Apl    8  5/1/1/1          73.53   0.000  25.75  0.00/0.00/0.00
Pico   36  M1  Ped    6  6               164.98   0.000  30.98  0.00/0.00/0.00
Pico   36  M1  Apl    6  6               164.98   0.000  30.98  0.00/0.00/0.00
Pico   36  S1  Ped    4  1/1/1/1          73.53   0.000  10.07  9.97/0.00/0.00
Pico   36  S1  Apl    8  5/1/1/1          74.10   0.000  30.94  0.00/0.00/0.00
Pico   36  S4  Ped    4  1/1/1/1          73.53   0.000   5.56  9.97/0.00/0.00
Pico   36  S4  Apl    8  5/1/1/1          73.53   0.000  26.43  0.00/0.00/0.00
Pico   37  M1  Ped    6  6               196.48   0.000  31.68  0.00/0.00/0.00
Pico   37  M1  Apl    6  6               196.48   0.000  31.68  0.00/0.00/0.00
Pico   37  S1  Ped    4  1/1/1/1          73.53   0.000  10.05  9.97/0.00/0.00
Pico   37  S1  Apl    8  5/1/1/1          75.32   0.000  31.64  0.00/0.00/0.00
Pico   37  S4  Ped    4  1/1/1/1          73.53   0.000   5.55  9.97/0.00/0.00
Pico   37  S4  Apl    8  5/1/1/1          73.53   0.000  27.13  0.00/0.00/0.00
Pico   38  M1  Ped    6  6               255.84   0.000  32.45  0.00/0.00/0.00
Pico   38  M1  Apl    6  6               255.84   0.000  32.45  0.00/0.00/0.00
Pico   38  S1  Ped    4  1/1/1/1          73.53   0.000  10.05  9.99/0.00/0.00
Pico   38  S1  Apl    9  6/1/1/1          75.33   0.000  32.57  0.00/0.00/0.00
Pico   38  S4  Ped    4  1/1/1/1          73.53   0.000   5.54  9.99/0.00/0.00
Pico   38  S4  Apl    9  6/1/1/1          73.53   0.000  28.06  0.00/0.00/0.00
Pico   39  M1  Ped    6  6               359.96   0.000  33.19  0.00/0.00/0.00
Pico   39  M1  Apl    6  6               359.96   0.000  33.19  0.00/0.00/0.00
Pico   39  S1  Ped    4  1/1/1/1          73.53   0.000  10.06  9.99/0.00/0.00
Pico   39  S1  Apl    9  6/1/1/1          75.39   0.000  33.30  0.00/0.00/0.00
Pico   39  S4  Ped    4  1/1/1/1          73.53   0.000   5.55  9.99/0.00/0.00
Pico   39  S4  Apl    9  6/1/1/1          73.53   0.000  28.79  0.00/0.00/0.00
Pico   40  M1  Ped    7  7                91.95   0.000  34.06  0.00/0.00/0.00
Pico   40  M1  Apl    7  7                91.95   0.000  34.06  0.00/0.00/0.00
Pico   40  S1  Ped    4  1/1/1/1          73.53   0.000  10.06  9.99/0.00/0.00
Pico   40  S1  Apl    9  6/1/1/1          75.39   0.000  34.06  0.00/0.00/0.00
Pico   40  S4  Ped    4  1/1/1/1          73.53   0.000   5.55  9.99/0.00/0.00
Pico   40  S4  Apl    9  6/1/1/1          73.53   0.000  29.55  0.00/0.00/0.00
```

</details>
