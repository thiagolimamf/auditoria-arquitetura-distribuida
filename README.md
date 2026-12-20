# D01 · Doze instâncias para uma plataforma de delivery

Esta página preserva a rodada original de 1× a 10×. A [segunda rodada, de 10× a 40×](#escala), permite variar o número de instâncias e a quantidade de bancos.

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
