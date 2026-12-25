# Leader Election Service

Simulacao de eleicao de lider em um cluster distribuido usando o algoritmo
Bully, com deteccao de falha por heartbeat e relogio injetavel para testes
deterministicos.

## Funcionalidades

- `register_node(id, priority)`: registra um no no cluster com uma
  prioridade de desempate.
- `heartbeat(id)`: renova a prova de vida de um no.
- `mark_failed(id)`: marca um no como falho imediatamente (crash detectado
  por outro mecanismo, ex: processo morreu).
- `trigger_election()`: executa uma rodada de eleicao — vence o no vivo de
  maior prioridade (algoritmo Bully); gera um numero de termo crescente.
- `current_leader()`: retorna o lider atual, ou `None` se ele nao enviou
  heartbeat dentro da janela configurada.
- `ensure_leader()`: retorna o lider saudavel atual, disparando uma nova
  eleicao automaticamente se o anterior estiver indisponivel.

## Problema resolvido / Arquitetura

Em um sistema distribuido com multiplas replicas, e comum que apenas uma
delas deva executar certas tarefas (ex: emitir jobs agendados, coordenar
migracoes) para evitar duplicacao. O algoritmo Bully resolve isso elegendo
deterministicamente o no de maior prioridade entre os que estao vivos no
momento da eleicao. A deteccao de "vivo" e feita por timeout de heartbeat:
um no que nao renova sua prova de vida dentro do timeout configurado e
considerado morto e excluido da eleicao, mesmo sem um crash explicito ter
sido reportado.

`src/leader_election/cluster.py` contem toda a logica em uma classe
`Cluster`, pensada para ser usada como biblioteca de coordenacao dentro
de um processo que gerencia o estado de varios nos (por exemplo, recebendo
heartbeats via rede e repassando para o `Cluster`).

## Instalacao

```powershell
pip install -r requirements.txt
```

## Uso

```python
from leader_election.cluster import Cluster

cluster = Cluster(heartbeat_timeout=5)
cluster.register_node("node-1", priority=10)
cluster.register_node("node-2", priority=20)

result = cluster.trigger_election()
print(result.leader_id)  # "node-2"

cluster.heartbeat("node-2")
leader = cluster.ensure_leader()
```

## Testes

```powershell
pytest -v
```

12 testes cobrindo eleicao por prioridade, exclusao por heartbeat expirado,
falha explicita, ausencia de nos vivos, reeleicao automatica e
desempate deterministico por id.

## Limitacoes conhecidas

- Simulacao em processo unico; em um cluster real a deteccao de heartbeat
  viria de uma camada de rede (gossip, ping RPC) e a eleicao precisaria de
  um protocolo de consenso real como Raft para garantir que todos os nos
  concordem com o mesmo lider mesmo sob particao de rede.
- Nao implementa o fluxo de mensagens "election"/"coordinator" do Bully
  original; apenas o resultado final (quem vence) e modelado.

## Licenca

MIT
