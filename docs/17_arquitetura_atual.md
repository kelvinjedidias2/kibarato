# Arquitetura implementada — referência de 28/12/2026

Este documento atualiza o desenho conceitual das primeiras fases, sem apagar os registros históricos. Premissa: MVP modular, baixo volume, duas redes fictícias e PostgreSQL como fonte central. O código é a fonte de verdade; não represento recursos futuros como ativos.

## Componentes e fluxo

```mermaid
flowchart LR
  C[Cliente web] --> W[Django: core e orders]
  G[Gestão e PDV web] --> S[stores e pos]
  D[Terminal Tkinter] --> L[(SQLite cache e fila)]
  L -->|HTTPS Bearer JSON; manual| A[sync v1]
  A --> S
  W --> T[Serviços transacionais]
  S --> T
  T --> F[fiscal: contexto e versões]
  T --> P[(PostgreSQL 17)]
  F --> P
  P --> B[ops backup + manifesto]
  L --> B
  B --> R[Recuperação em destino novo]
```

O Django é um monólito modular. Não são microserviços: os apps compartilham banco/transações e deploy. Evito custo operacional antes de conhecer os gargalos. O desktop é cliente, nunca fala SQL diretamente com a central.

## Mapa do repositório

| Caminho | Responsabilidade e motivo |
|---|---|
| backend/config/settings.py, postgres.py, security.py | Configuração ambiente, PostgreSQL, validações e política de cache/headers. |
| backend/products/models.py | Category e Product globais legados, administrados tecnicamente; não guardar preço atual de filial aqui. |
| backend/stores/models.py, access.py, services.py | Network, Store, StoreMembership, StoreProduct, InventoryMovement; escopo, movimentação e integridade. |
| backend/stores/views.py, templates/ | Gestão autorizada, estoque, funcionários, indicadores. |
| backend/core/ | Home e catálogo das filiais públicas. |
| backend/orders/ | Order e OrderLine, carrinho, checkout_web, estoque transacional e recibo. |
| backend/pos/ | CashSession, Payment, abrir/vender/fechar caixa, recibo não fiscal, checkout_pos. |
| backend/fiscal/ | Identidade por estabelecimento, regime/classificação com vigência, TaxReference, contexto de pedido/linha e inventário de transição. |
| backend/sync/ | SyncDevice e OfflineSubmission, autorização revogável, API catalog/ e sales/, validação e replay. |
| desktop/app.py, storage.py, client.py | GUI Tkinter, SQLite, HTTP/HTTPS e processamento da fila local. |
| ops/backup.py, pg_recovery_smoke.py | Backup verificável, restauração isolada e ensaio com PostgreSQL. |
| .github/workflows/django-postgres.yml | CI de migrações, testes Django, desktop e backup/restore. |
| docker-compose.yml, backend/Dockerfile, .env.example | Ambiente local reprodutível; não é configuração pública de produção. |

## Modelo de dados (relações selecionadas)

```mermaid
erDiagram
  USER ||--o{ NETWORK : owns
  NETWORK ||--o{ STORE : contains
  STORE ||--o{ STORE_MEMBERSHIP : grants
  USER ||--o{ STORE_MEMBERSHIP : assigned
  STORE ||--o{ STORE_PRODUCT : offers
  PRODUCT ||--o{ STORE_PRODUCT : referenced
  STORE_PRODUCT ||--o{ INVENTORY_MOVEMENT : records
  STORE ||--o{ ORDER : receives
  ORDER ||--o{ ORDER_LINE : contains
  STORE_PRODUCT ||--o{ ORDER_LINE : sold
  STORE ||--o{ CASH_SESSION : runs
  CASH_SESSION ||--o{ PAYMENT : records
  ORDER ||--o| PAYMENT : has
  STORE ||--o{ SYNC_DEVICE : registers
  SYNC_DEVICE ||--o{ OFFLINE_SUBMISSION : sends
  ORDER ||--o| OFFLINE_SUBMISSION : matched
  ORDER ||--o| ORDER_FISCAL_CONTEXT : snapshots
  STORE ||--o{ FISCAL_INVENTORY_SNAPSHOT : captures
```

O diagrama é uma visão lógica simplificada, não substitui os modelos e migrations. O catálogo técnico global Product **não** é privado por rede; ofertas, estoque, movimentos e dados comerciais têm escopo por filial. O Order.id (identificador do pedido) é distinto de Order.request_id (UUID único da tentativa).

## Three sales channels, one central authority

- **Web:** cart tied to one public store; validate offer/quantity/availability and idempotency key, create Order and lines and movements atomically.
- **Online PDV:** check store/actor/cash session, server-calculated price and expected total, payment record, same stock and fiscal context.
- **Offline desktop:** cache and provisional local quantities; enqueue immutable original sale UUID/content in SQLite, manual sync to a token-scoped device; central service reuses POS checkout. Price mismatch, stock shortage or closed session can cause conflicts. Do not mark as confirmed until server acknowledges.

```mermaid
sequenceDiagram
  participant D as Desktop
  participant L as SQLite
  participant A as Django sync API
  participant P as PostgreSQL
  D->>L: Commit sale and UUID, pending
  Note over D,L: Can remain disconnected/restart
  D->>A: Submit original sale with Bearer token
  A->>P: Validate and lock; atomic checkout
  alt Valid
    P-->>A: Order ID
    A-->>D: Accepted
    D->>L: Persist confirmation
  else Conflict
    A-->>D: HTTP 409
    D->>L: Keep conflict for review
  end
  Note over D,A: Lost response: retry original UUID
```

## Por que estas decisões?

- **Isolamento:** autentico usuário, verifico papel e filial, só então busco objetos. Slug/UUID não é autorização. Não alego RLS PostgreSQL nem isolamento físico de bancos.
- **Atomicidade:** uma falha no conjunto central reverte a venda. Bloqueio por filial e linhas em ordem determinística, evita disputas pela última unidade, com redução de paralelismo.
- **Dinheiro:** Decimal no servidor e centavos inteiros no desktop; nunca confiar em total vindo do cliente.
- **Idempotência:** UUID e dados/contexto da operação distinguem repetição válida de colisão/adulteração. Uma resposta perdida não leva a uma segunda baixa.
- **Offline:** não existe garantia de estoque global durante desconexão; cache não é reserva central de cota. O horário central de recebimento é usado para venda/contexto fiscal.
- **Fiscal:** vigências e snapshots tornam contexto rastreável, mas não são apuração, legislação garantida ou documento fiscal.
- **Segurança:** credenciais de dispositivo aleatórias, hash no servidor, revogação, TLS fora de DEBUG, controle de acesso, CSRF web, validação de configuração e dependências. Sem auditoria independente, criptografia SQLite, MFA ou rate limit completo.
- **Continuidade:** backup separado de sincronização, SHA-256 detecta corrupção acidental, restauração em destino novo protege origem. Não prova autenticidade contra adulteração do manifesto. Não há agenda, retenção remota ou PITR implantados.

## Contrato HTTP implementado

| Rota | Método | Autorização e finalidade |
|---|---|---|
| / | GET | Lista lojas públicas. |
| /loja/slug/ | GET | Catálogo público da filial. |
| /gestao/ | GET | Login e painel escopado. |
| /gestao/pdv/loja/slug/ | GET/POST | Consultar/abrir caixa conforme autorização. |
| /gestao/fiscal/loja/slug/ | GET | Rotas por filial, proprietário autorizado; consulte fiscal/urls.py. |
| /api/sync/v1/catalog/ | GET | Bearer de dispositivo, catálogo e caixa. |
| /api/sync/v1/sales/ | POST | Bearer, JSON e submissão de venda; conflitos 409. |

Para contrato, exemplos e provisionamento, seguir [ERP offline](14_erp_offline_sync.md). Não exponho token real em README.

## Evolução para operação comercial

Primeiro estabilizar a demonstração e testar o hardware. Depois, desenhar reconciliação de conflitos, administração de dispositivos/caixas, estornos, transferências, compras e relatórios; testar volume e manter a trilha de movimentos. Integrar NF-e/NFC-e, ICMS/ST, Simples e ALC/Suframa com especialista fiscal e homologação da UF. Só então configurar servidor de produção, TLS, usuários de banco restritos, backups externos criptografados automáticos com alertas, política LGPD e testes independentes. O MVP não deve receber operações de clientes.
