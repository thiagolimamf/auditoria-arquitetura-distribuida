# D01 · Doze instâncias para uma plataforma de delivery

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

## Limitações do modelo

O teste compara a alocação das 12 instâncias com **um banco único por arquitetura**. Não testa failover, réplica de leitura, execução assíncrona dos relatórios, chamadas entre serviços, idempotência ou a API externa de pagamentos. As rotas geram trabalhos independentes. O modelo não reproduz todo o fluxo de uma compra.

A taxa de acerto do cache é uma premissa. Não há catálogo real, expiração, invalidação ou teste do limite de cinco minutos. O modelo libera a instância antes da espera no banco e usa filas sem limite. Os tempos sob sobrecarga dependem da duração da janela. Uma semente e uma execução não medem variabilidade entre execuções, custo de operação nem capacidade real de produção.
