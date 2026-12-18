> Plano registrado em 17/12/2026, antes da publicação da branch de revisão. Os resultados e afirmações de ausência de alterações remotas referem-se àquela auditoria local.

# KI BARATO — plano técnico executável
**17–30/12/2026 | Revisão 1 | Portfólio full-stack**

## 1. Ponto de partida comprovado

Repositório público: https://github.com/kelvinjedidias2/kibarato
Branch: main; base dos patches: `6ebb828249a2744086761f06a3a9fe8eb9cb5993`.
Foram lidos os 39 arquivos versionados da árvore e comparados os hashes Git dos blobs com as cópias locais: 39/39 coincidentes. A branch principal aparece sem proteção no resultado consultado. Nenhuma alteração externa, criação de branch, commit ou push foi efetuada. Os patches são diffs locais para aprovação humana.

| Data (UTC) | SHA abreviado | Mensagem real |
|---|---|---|
| 15/06/2026 | 460e6b6 | Projeto inicial KI BARATO |
| 15/06/2026 | 0fafc95 | Adiciona gitignore e remove arquivos sensiveis |
| 18/06/2026 | 6ebb828 | Cria interface inicial do KI BARATO |

Histórico consultado: https://github.com/kelvinjedidias2/kibarato/commits/main/

### Auditoria de arquivos e funções
| Arquivo real | Evidência / limitações | Ação |
|---|---|---|
| backend/config/settings.py | Django 5.2.8 gerado; SQLite, chave secreta literal, DEBUG=True, ALLOWED_HOSTS vazio; apps core/products/accounts | registrar stores; configuração de PostgreSQL separada; retirar chave literal antes de publicação |
| backend/requirements.txt | Django 5.2.8, psycopg[binary] 3.2.12, python-dotenv 1.2.1, gunicorn 23.0.0 | atualizar para versões de segurança compatíveis após teste; pin e audit; dependências atuais foram instaladas |
| docker-compose.yml | Postgres 17 com volume nomeado e porta 5432 exposta; web runserver; .env ausente do Git; sem healthcheck | configurar banco real na web, healthcheck, não expor 5432 |
| backend/Dockerfile | python:3.12-slim; runserver, adequado só para dev | produção Gunicorn, usuário não-root, build reproducível, collectstatic |
| backend/products/models.py | Category(name), Product(category CASCADE, name, description, price decimal 10,2, stock inteiro não negativo, active, created_at) | manter histórico legado; StoreProduct governa preço/estoque por loja; SKU e proteção de alterações após MVP |
| backend/products/migrations/0001_initial.py | migration inicial de Category/Product | não reescrever; adicionar migrações futuras |
| backend/products/admin.py | CRUD de ambos, filtros e busca; acesso global por permissão Django | limitar admin global a superusuário; painel lojista separado |
| backend/products/views.py, tests.py | placeholders | APIs e testes futuros; não há API hoje |
| backend/core/views.py | consulta Product.active=True sem loja | listar lojas públicas e catálogo StoreProduct filtrado por slug |
| backend/core/templates/core/home.html | Bootstrap CDN, cards, busca e carrinho visual sem ação | busca funcional, escolha de loja, carrinho futuro; HTML inicial dos patches é funcional mas sem design final |
| backend/core/urls.py, backend/config/urls.py | somente home e admin | rotas de catálogo, gestão e autenticação |
| backend/accounts/models.py, views.py, tests.py, admin.py | placeholders; usuário padrão Django | usar autenticação nativa; cadastro/gestão de membros depois |
| README.md | vazio | instalação reproduzível, arquitetura, limitações, vídeo demo |
| docs/01_jornada_inicial.md e 02_arquitetura.md | relatam PostgreSQL e Docker; não constituem prova de uso real | corrigir discrepância; registrar decisões/demonstrações |
| docs/03_diario_de_bordo.md e 04_proximos_passos.md | início de documentação e sprints planejadas | diário factual de atividades feitas; jamais inventar commits |

O PostgreSQL existe como serviço Compose, mas o Django da branch inspecionada usa SQLite. Não foi acessado banco real, volume Docker ou dados privados do computador. O arquivo .env não está na árvore. Conferir se credenciais antigas foram versionadas (sem copiá-las para relatório); rotacionar a chave Django e qualquer senha exposta, invalidar sessões e segredos; remoção em commits novos não revoga credenciais. Reescrita de histórico exige aprovação separada.

## 2. Escopo até 30 de dezembro

Premissas: um desenvolvedor com auxílio de IA, 4–5 horas produtivas por dia nos dias ativos (~52–60h), 2 redes de teste, 2 filiais da mesma rede e 1 filial de outra rede para isolamento, até 100 produtos fictícios, 1 terminal por loja, baixo volume, nenhuma venda real, nenhuma integração fiscal/pagamento ou contratação. O notebook Lenovo com 4 GB RAM e WSL2 roda serviços mínimos; evitar Kubernetes, brokers, Redis, Electron, Next.js e microserviços agora. PostgreSQL em container único, Django monólito modular, templates HTML; desktop Tkinter/ttk e SQLite. Para SQL e concorrência, sempre validar no PostgreSQL antes de release.

**Essencial (P0):** catálogo multiloja, login, dono cria loja, gerente consulta estoque apenas da filial, cadastro de ofertas pelo admin técnico inicialmente, carrinho/checkout simulado, registro central de pedido e movimento, validação de isolamento, documentação e apresentação local reproduzível.
**Demonstrável condicional (P1):** PDV desktop pequeno (buscar produto, quantidade, total, finalizar venda fictícia offline, persistir localmente e reenviar sem duplicar); tela ERP de leitura de estoque e caixa; evidência de sincronização com backend. Se P0 atrasar, entregar P1 separado como protótipo offline sem prometer integração pronta.
**Fora do prazo:** ERP contábil/financeiro/compras completo, gestão fiscal NFC-e/SEFAZ e periféricos certificados, PIX/cartão real, balança, logística, preço por região/promoções complexas, múltiplos terminais em concorrência offline, gestão SaaS self-service avançada, disponibilidade 24/7, integração com sistemas externos, RLS abrangente, auditoria independente de segurança. Fase posterior: 6–12+ semanas estimadas para piloto limitado; produção fiscal depende de requisitos e validações especializadas.

Critério demo: usuário dono cria nova filial; gerente A não acessa estoque privado de B nem C digitando URL; catálogo público mostra preço/saldo da filial escolhida; compra de demonstração baixa saldo uma única vez; desktop perde internet, registra venda, reinicia e mantém fila, volta online e sincroniza uma vez; dono confere venda; restauração de backup em banco descartável. Se algum critério falhar, identificá-lo no README e não apresentar como concluído.

## 3. Arquitetura escolhida

```mermaid
flowchart TD
  Web[Cliente - catálogo e carrinho] --> Django[Monólito Django]
  Owner[Dono / gerente - painel web] --> Django
  Desktop[ERP e PDV local Tkinter] --> Local[SQLite local e outbox]
  Local <-->|HTTPS API eventos/v1| Django
  Django --> PG[(PostgreSQL central)]
  PG --> Backup[Backup criptografado externo]
```

O servidor é autoridade para redes, vínculos, catálogo, preços, vendas confirmadas e estoque consolidado. A loja local é autoridade temporária sobre vendas offline realizadas naquele terminal, dentro do saldo alocado. Não replicar tabelas PostgreSQL inteiras para o caixa; enviar eventos mínimos e versões. Não confundir sincronização (troca de eventos) com backup (cópia recuperável).
 
### Modelo relacional
Atual nos patches:
- Network(id, name, owner_id FK auth.User PROTECT), dono tem todas as lojas da rede.
- Store(id, network_id FK PROTECT, name, slug único global, active, public). Loja privada por padrão.
- StoreMembership(store_id, user_id, role manager/cashier, active), unique(store,user), validação de role no banco.
- StoreProduct(store, product, price Decimal, stock, active), unique(store,product), checks não negativos; produto global técnico existente, não catálogo privado da rede. A relação protege produto e loja de exclusão destrutiva quando há estoque.
- Category e Product legados continuam preservados; preço/saldo legado não alimenta o catálogo multiloja. Não duplicar saldo legado em cada loja.
- Owner: perfil derivado do dono da rede; gerente ativo só sua filial; caixa ativo só sua loja e futuras vendas; usuários comuns não devem ser staff do Django Admin. Superuser é operador técnico global, não proprietário comercial.

Próximos modelos propostos (ainda não criados):
- Order(uuid, store_id, channel WEB/POS, status, customer opcional, terminal_id opcional, created_at, total Decimal) e OrderLine(order, store_product, sku/name_snapshot, qty, unit_price, subtotal); validar filiação em serviço, não aceitar store arbitrária do cliente.
- InventoryMovement(uuid, store_product, qty_signed, kind, source_id, created_at, actor), UNIQUE(source_id, store_product, kind) ou chave por linha; estoque derivado/ajustado em transação única; cancelamento via movimento reverso.
- Terminal(uuid, store_id, active, credential_hash, last_sync); credencial provisionada manualmente e revogável; nunca superuser.
- SyncEvent(event_uuid unique global, terminal_id, seq, payload_hash, status, response, received_at); unique(terminal,seq); mesmo UUID com payload diferente -> conflito.
- CashSession(store, terminal, opened_at, closed_at, opening_amount, status); caixa aberto requisito para venda offline; recibo não fiscal.
- Para produção multiempresa, avaliar catálogo por rede e RLS PostgreSQL. No MVP produtos globais só podem ser editados pelo admin de plataforma; ofertas são isoladas. Nunca vender isso como isolamento total de catálogo privado.

### Invariantes de segurança e estoque
1. Filtrar querysets antes de lookup por IDs; membership ativo e escopo da rede/loja no servidor, não confiar em hidden input, slug, JS ou token de outra loja.
2. Restringir escritas via serviços `@transaction.atomic`, selecionar registros com `select_for_update()` em ordem determinística, validar quantidade >0, preço e estoque no servidor, usar Decimal para dinheiro, e persistir pedido + movimentos numa mesma transação. Estoque online só diminui com pedido aceito; rollback total se uma linha faltar.
3. Movimentos/linhas precisam pertencer à mesma filial do pedido. Bloquear edição destrutiva de produtos com histórico; usar versões/snapshots, índices por store/date/status.
4. Distinguir catálogo público (intencionalmente compartilhado) de estoque/gestão privada. No demo exibimos quantidade pública; produção deve decidir mostrar somente disponibilidade.
5. Nunca alterar estoque diretamente em mais de um lugar após adoção do ledger. Recebimentos e ajustes por eventos. Transferências entre lojas exigem transação/coerência explícita.
6. Usar endpoint autenticado e HTTPS, apagar dados sensíveis dos logs, menor privilégio, sessões Django CSRF, proteção login/rate limit, senha forte, MFA administrativo, secrets/env, dependências auditadas, cabeçalhos seguros, cookies secure, allowed hosts explícitos. Rodar check --deploy em staging HTTPS; usar Django deployment checklist (https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/).

### PDV e sincronização (P1)
SQLite: terminal/meta (loja, catálogo_version), catalog(store_product_id, nome, preço em centavos, quantidade disponível, versão), cash_session, sale(uuid/seq, timestamp UTC, total), sale_line, outbox(event_uuid, payload JSON, created_at, status, attempts, next_retry). Um clique Finalizar abre transação SQLite, grava venda, itens e outbox juntos; somente depois exibe recibo não fiscal. Se offline, status pendente; reinício lê fila do disco. Sem armazenar número de cartão, CPF ou senha em texto; proteger arquivo com permissões e criptografia do dispositivo.
- GET /api/v1/terminal/catalog?cursor=...: credencial vinculada a uma loja, versão/saldo/preço e revisões; cursor emitido pelo server; aplicar lote em transação.
- POST /api/v1/terminal/events: eventos de venda com UUID, terminal implícito da autenticação, seq, data ISO 8601, itens store_product_id, qty, price_snapshot, versão; servidor nunca aceita filial fornecida como autoridade.
- Resposta por evento: accepted/duplicate (mesmo resultado) ou conflict/rejected com motivo, ID central; duplicidade com payload alterado 409. Chave de idempotência e bloqueio na mesma transação do pedido. Repetir após timeout mesmo UUID, backoff 1/2/4... até 60s com jitter; limite de tentativas e revisão manual; não apagar pendente antes de confirmação.
- Desconexão não permite estoque global exato. Para o MVP, reservar quantitativo de uma filial para único terminal antes de offline, descontar do saldo disponível ao e-commerce, impedir venda acima de quota local; no retorno consolidar e liberar sobra por procedimento administrativo. Se quota/conflitos não estiverem implementados, cenário demo com estoque segregado e aviso explícito, nunca produção.
- Conflito de preço/versão: preservar preço que foi cobrado na venda local, colocar em revisão se não compatível com alocação/política; sem sobrescrita silenciosa. Servidor confirma/recusa, não avançar cursor até persistir lote.
- ERP desktop mínimo: abas Catálogo/Estoque, PDV, Fila e Histórico; visão central via web. Não implementar compras/contabilidade completos.

### Backup e continuidade
- Antes de migrações: cópia do SQLite legado e pg_dump -Fc do banco real, fora do volume/container; nunca executar down -v em dados úteis.
- Backup diário central (RPO demonstrativo 24h, RTO alvo 2h), 7 diários + 4 semanais, cópia externa criptografada, teste de restauração isolado e contagem por tabela; não incluir secrets no dump distribuído. Em produção estudar WAL/PITR e monitorar jobs.
- Local: SQLite backup API em vez de copiar arquivo durante escrita; preservar outbox pendente, criptografar e separar do computador. Restauração requer reconciliar eventos idempotentes, nunca reiniciar seq sem novo terminal.
- Dados pessoais mínimos; política de retenção e acesso; requisitos LGPD/fiscais exigem avaliação antes da venda real.

## 4. Cronograma executável

Datas são metas de trabalho futuro, não registros de atividades realizadas. Cada dia terá mudanças pequenas, testes e notas reais; aprovação prévia para qualquer ação remota.

| Data | h | Entrega, caminhos e aceite |
|---|---:|---|
| 17/12 | 4 | Auditoria e patches 01–03 (este pacote), verificar hashes e testes SQLite, revisar arquitetura e escopo. |
| 18/12 | 4 | Aplicar localmente após revisão; config/postgres.py, .env, Compose; backup, migrate em cópia do ambiente; 18 testes no PostgreSQL 17. Não avançar se migration/isolamento falhar. |
| 19/12 | 5 | stores/forms.py/views.py/templates: dono cria filiais, CRUD de vínculos pelo painel com escopo e testes POST/CSRF, desativação, seed fictício; owner A/B/C. |
| 20/12 | 5 | products: cadastro oferta/estoque por loja via painel, permissões gerente/dono, proteção de IDs, SKU e pesquisa; demo de preços distintos. Planejar retirada gradual de campos legados. |
| 21/12 | 4 | Novo módulo inventory/: movimentos e serviço transacional; entradas/ajustes e teste concorrência PostgreSQL; não permitir saldo negativo. |
| 22/12 | 5 | Novo orders/: carrinho de uma loja, POST com CSRF, checkout simulado e pedido/linhas, serviço atômico, snapshot de preço, validação de estoque, testes de mistura de lojas e duplicação. |
| 23/12 | 5 | Dashboard dono com indicador pedidos por filial, vendas e estoque; filtros por datas; teste de escopo rede; melhorar templates responsivos e navegação. Gate P0 funcional. |
| 24/12 | 3 | Preparar API sync/terminal model, migração, autenticação de terminal revogável e contrato JSON; testes negativos de filial e payload. Se P0 incompleto, recuperar P0. |
| 25/12 | 0–2 | Folga/reserva: sem dependência crítica; revisão manual e notas reais. |
| 26/12 | 5 | desktop/ (Tkinter/ttk, sqlite3): esquema SQLite, catálogo de teste/cache, UI PDV, abrir caixa, gravação atômica venda/outbox; teste reinício offline. |
| 27/12 | 5 | sync/: endpoint idempotente e worker desktop com timeout/backoff; sequência e conflitos; teste repetir envio/reiniciar. Se inviável, manter protótipo isolado. |
| 28/12 | 4 | Teste integrado: estoque, pedido web, terminal, queda e retorno; quota/reserva se implementável; backup e restore testados; testes negativos. |
| 29/12 | 4 | Hardening de staging, atualizar versões fixadas, check --deploy, CI GitHub Actions proposta local, revisão visual e documentação PT/EN; não publicar sem aprovação. |
| 30/12 | 4 | Aceite final e correções; README com quickstart, vídeo 3–5 min, screenshots, diagrama e cobertura medida; release proposta local, demo com dados fictícios, relatório de pendências. |

Total: 57–59 h. Se disponibilidade cair, remover melhorias visuais e P1 offline antes de sacrificar segurança/isolamento. Nenhuma promessa de produção em 14 dias.

## 5. Plano de testes
- Unitários: constraints de ofertas/membership, escopo, regras de preço/quantidade, UUID/seq, cálculo Decimal.
- Integração: Django TestCase para login/CSRF (Client(enforce_csrf_checks=True)), adulteração de URL e POST, sessão, catalog private/active, autorização de gerente, caixa, dono e superuser, restrição de IDs entre rede/loja, conflitos.
- PostgreSQL TransactionTestCase: duas transações simultâneas tentando consumir última unidade; uma vence, outra falha, sem negativo; deadlock retry limitado; migração em DB vazio e cópia legado; validar FK/check/unique reais.
- Offline: teste de rede desligada, reinício, timeout antes/depois commit HTTP, reenvio duplicado, payload adulterado, terminal revogado, queda de energia simulada, reconciliação e fila preservada.
- Operações: pg_dump/restore em DB separado, checagem integridade, volume preservado, healthchecks, logs sem credenciais, backup fora do host, teste de acesso HTTPS.
- CI proposto: .github/workflows/ci.yml com Python 3.12, service postgres:17, validate migrations, check, tests, lint e audit; sem segredos reais. Pipeline ainda não criado.
- Evidência atual: 18/18 testes SQLite, manage.py check sem problemas, makemigrations --check sem alterações, três patches reaplicados em cópia limpa com git apply --check; PostgreSQL local bloqueado por criação de socket, Docker não disponível; CI, backup restaurado e testes concorrentes ainda não executados. Não é uma auditoria de segurança completa.

## 6. Custo estimado

Valores mensais, referência em 17/12/2026, conversão ilustrativa USD 1 = R$6, EUR 1 = R$6,50 (não é cotação consultada); excluir IOF/câmbio, impostos, domínio, comércio fiscal, periféricos, mão de obra, pagamentos e internet. Valores podem variar por região e plano. Premissa demo: <1 GB banco, 100 produtos fictícios, poucas sessões/dia; produção piloto: 2 lojas, 1–2 terminais por loja, até 500 pedidos/dia como hipótese de dimensionamento a medir, 2–4 GB RAM app inicialmente.

| Cenário | Componentes | Faixa/mês |
|---|---|---|
| Local portfólio | WSL2/Python/Docker/PostgreSQL/SQLite/Tkinter; usar computador e internet existentes | R$0 incremental em licenças/hospedagem (energia não incluída) |
| Demo hospedada grátis | Render free web + Neon free Postgres, URL gratuita, sem fotos próprias ou upload persistente; dump externo local | R$0 se dentro de limites. Cold start, limites e sem SLA; não usar dados reais. Neon free 1 GB e 100 CU-hours por projeto; Render Postgres grátis expira em 30 dias e não oferece backups. |
| VPS demonstrativa | Hetzner CX23 Europa €5,49/mês excl. IPv4/IVA; adicionar IPv4, espaço backups e margem; app e DB juntos | €8–15 (~R$52–98). Risco de ponto único de falha, latência Brasil, gestão e patches por conta própria. |
| Piloto pago | VPS 2–4GB ou PaaS + PostgreSQL gerenciado, backup remoto e logs; testar capacidade/região | USD 20–60 (~R$120–360) estimativa de orçamento, não cotação. Mais suporte/HA/monitoramento pode aumentar. |
| Piloto com serviços separados | app 2–4 GB, DB gerenciado com backup, storage, monitoramento | USD 50–120 (~R$300–720) orçamento conservador, não cotação. |

Domínio se necessário: reservar R$40–100/ano (estimativa; opcional). Hardware físico e serviços fiscais não estimados sem requisitos. Não contratar nada antes de aprovação. Recomendo R$0 até aceite demo; versão pública só após revisão de segurança e autorização.
Referências oficiais: https://render.com/docs/free ; https://render.com/pricing ; https://neon.com/faqs ; https://docs.hetzner.com/general/infrastructure-and-availability/price-adjustment/ ; https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/ . Conferir preços e limites novamente na contratação.

## 7. Portfólio honesto
README em português e resumo inglês: "Multi-store supermarket management prototype | Django, PostgreSQL, offline-first POS". Mostrar decisões técnicas, tradeoffs do estoque offline, schema/migrations, testes de isolamento, Git diff e vídeo real. Diário em docs/03_diario_de_bordo.md apenas com atividades executadas e resultado; nenhuma data fictícia, contribuição fabricada ou commit retroativo. Um commit real por unidade revisada, somente após autorização; preservar histórico original.
