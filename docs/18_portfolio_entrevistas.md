# Portfólio técnico e preparação para entrevistas — KI BARATO

## Como apresentar o projeto com honestidade

Sou responsável por definir o problema de negócio, o escopo e por revisar, estudar e demonstrar a solução. A implementação e as notas técnicas foram desenvolvidas com assistência de IA. Não afirmo ter escrito manualmente cada linha: quero entender cada decisão, conseguir reproduzi-la e explicar o que verifiquei pessoalmente. Não atribuo experiência de produção ou clientes reais ao MVP.

**Título para currículo:** KI BARATO — plataforma demonstrativa multiloja de supermercados | Python, Django, PostgreSQL, SQLite, Tkinter, Docker e GitHub Actions.

**Resumo em português:** Projeto de portfólio que demonstra gestão central por rede/filial, catálogo e pedidos web, PDV com caixa, aplicativo desktop com persistência offline e sincronização idempotente, contexto fiscal versionado e recuperação verificável. Testes em PostgreSQL comprovam cenários de isolamento, consistência e integração; emissão fiscal, pagamento real e operação comercial continuam fora do MVP.

**English résumé summary:** Multi-store supermarket management prototype with Django, PostgreSQL, SQLite and Tkinter. Features store-scoped access, transactional web/POS checkout, durable offline sales queue, idempotent synchronization, versioned tax context and tested backup recovery. AI-assisted development; prototype only, not a certified or production-ready fiscal system.

## Pitch de 60 segundos (PT)

Meu projeto resolve o problema de redes de supermercados que precisam administrar lojas diferentes e registrar vendas web e físicas com um estoque central consistente. A arquitetura é um monólito modular Django com PostgreSQL, organizações e filiais, permissões por papel e operações atômicas. O desktop Tkinter usa SQLite para registrar vendas demonstrativas sem internet e confirmar depois pela API. Diferencio uma venda pendente de uma confirmada; reenvios usam a mesma chave de idempotência e conflitos ficam preservados. Também preparei uma base fiscal versionada, sem pretender emitir notas oficiais, e um fluxo de backup com restauração em destino isolado. A CI do incremento de 28/12 passou 105 testes e comparou 31 tabelas após restauração. Meu próximo objetivo é testar a interface no equipamento real e evoluir segurança, reconciliação e conformidade com especialistas.

## 60-second pitch (EN)

KI BARATO is a portfolio prototype for supermarket chains. It uses a modular Django backend, PostgreSQL as the central source of truth, store-scoped permissions and atomic checkout across online and physical sales. A lightweight Tkinter client stores sales in SQLite during outages and submits them later using a revocable device credential. Identical retries do not create duplicate orders, and conflicts remain available for review. The project also has date-versioned tax context and verifiable backup recovery. The December 28 CI run passed 105 tests and compared 31 restored PostgreSQL tables. This is an AI-assisted learning project, not a production-ready or fiscally certified product.

## Questões técnicas — PT e EN

Leia os arquivos indicados, execute um exemplo e tente responder sem consultar o texto. As respostas são sugestões de estudo, não prova de que já dominei o assunto.

### 1. Por que Django e não microserviços? / Why Django instead of microservices?

PT: Um monólito modular permite compartilhar regras, transações e banco, reduzindo infraestrutura e complexidade. Separar apps não exige deploy separado. Só separaria serviços quando métricas, isolamento operacional ou escala justificassem.

EN: A modular monolith keeps transactions and business rules together while reducing deployment overhead. I would split services only when measured scaling or operational boundaries justify it.

Código: backend/config/ e apps stores, orders, pos, fiscal, sync.

### 2. Como evito acesso cruzado? / How do you avoid cross-tenant access?

PT: Autorizo o usuário no servidor e filtro primeiro o conjunto de filiais que pode acessar. Depois busco a oferta ou pedido nesse escopo. Alterar URL não concede autorização. Produto global técnico não é catálogo privado por rede; RLS é uma melhoria futura.

EN: I scope queries to authorized stores before resolving object identifiers. Guessing a URL does not grant access. The technical product catalog is shared; database-level RLS is not yet implemented.

Código: backend/stores/access.py, views.py, test_management.py, tests.py.

### 3. Como evito estoque negativo? / How do you prevent overselling?

PT: Uso transaction.atomic, bloqueios de linha no PostgreSQL e validação de quantidade/preço dentro da transação. Web e PDV usam o mesmo estoque. Se uma linha falha, a venda é revertida. Offline pode encontrar conflito porque saldo local não é estoque global.

EN: Online operations use atomic transactions, row locks and server-side validation against shared inventory. Offline availability is provisional and must be checked centrally.

Código: backend/stores/services.py, backend/orders/services.py, backend/orders/test_concurrency.py, backend/pos/services.py.

### 4. O que é idempotência? / What is idempotency?

PT: Repetir exatamente a mesma tentativa não causa novo efeito. O cliente conserva seu UUID; o servidor confirma identidade e dados/contexto antes de retornar pedido existente. O UUID da tentativa é separado do identificador do pedido.

EN: Repeating an identical request must not create another order or decrement stock twice. A stable request UUID, payload checks and database constraints support that property.

Código: backend/orders/models.py, backend/sync/services.py, desktop/storage.py.

### 5. E se a resposta da API se perder? / What if the API response is lost?

PT: Posso ter commit central sem a confirmação local. Reenvio a mesma venda, com o mesmo UUID e conteúdo. A central detecta a submissão já aceita e responde. Não apago a fila antes da confirmação persistida.

EN: The server may have committed even though the client timed out. I resend the original request and persist acknowledgment locally only after receiving it.

Código: backend/sync/tests.py, desktop/tests.py.

### 6. Por que SQLite e PostgreSQL? / Why SQLite and PostgreSQL?

PT: SQLite é leve, embutido, transacional e dispensa servidor local. PostgreSQL central suporta concorrência e constraints. SQLite não substitui os testes de SELECT FOR UPDATE do PostgreSQL.

EN: SQLite provides durable embedded persistence with low overhead; PostgreSQL supports concurrent centralized writes and integrity constraints. SQLite tests do not prove PostgreSQL locking behavior.

Código: desktop/storage.py, backend/config/postgres.py, workflow CI.

### 7. Por que não confiar no total do cliente? / Why not trust client totals?

PT: O navegador e o cliente podem ser modificados. Recalculo a partir das ofertas centrais com Decimal, valido preço esperado e recuso divergências. No desktop uso centavos inteiros para evitar erro de float.

EN: Clients are untrusted. The server recomputes amounts from the authoritative prices, verifies the expected total, and rejects mismatches using exact money representations.

Código: backend/pos/services.py, backend/sync/services.py, desktop/storage.py.

### 8. Como a reforma tributária influencia o desenho? / How does tax reform affect the design?

PT: Trato regime, classificação e referência como dados com vigência e preservo contexto de pedido. Não calculo tributos reais no checkout; RR/ALC e regimes especiais exigem regras adicionais. As regras de 2027 precisam ser revisadas antes de implantação com contador e documentação oficial.

EN: Tax rules change over time, so I store effective-dated configurations and capture sale context. I deliberately do not claim compliant calculation, tax reporting or fiscal-document issuance.

Código: backend/fiscal/models.py, services.py, validators.py e [guia fiscal](11_modulo_fiscal_2027.md).

### 9. Backup é sincronização? / Is synchronization a backup?

PT: Não. Sincronização transmite operações e estados, mas pode propagar erros. Backup preserva um ponto recuperável. Testei restauração em outro destino e comparação de tabelas; SHA-256 detecta dano acidental, não garante autenticidade.

EN: Synchronization exchanges data; backups preserve independently recoverable states. I restore to a new destination and verify integrity rather than trusting a dump merely because it exists.

Código: ops/backup.py, ops/pg_recovery_smoke.py.

### 10. O que é RPO/RTO? / What are RPO and RTO?

PT: RPO é a perda máxima de dados tolerada em tempo; RTO é o tempo de interrupção tolerável. A sugestão de backup diário não garante RPO de 24 horas e o RTO precisa ser medido.

EN: RPO describes tolerated data loss; RTO describes tolerated downtime. Targets must be validated with actual backup scheduling and recovery drills.

Código: [guia de recuperação](15_backup_recuperacao_seguranca.md).

### 11. Que segurança ainda falta? / What security controls are missing?

PT: Além de permissões, TLS e revisão de dependências, preciso de MFA administrativo, rate limit, proteção do disco/endpoint, logs com alertas, segregação de roles no banco, backups criptografados externos e auditoria independente. Não confundo teste automatizado com prova de segurança integral.

EN: Production still needs stronger administrative identity, rate limits, protected terminals, monitoring, least-privilege database roles, encrypted offsite backups and independent review.

Código: backend/config/security.py, backend/accounts/test_security.py, backend/sync/management/commands/.

### 12. Como medi a qualidade e o que faria diferente? / How did you assess quality and what would you improve?

PT: Contei testes executados, não percentual de cobertura não medido. O workflow valida migrações, 93 testes Django, 6 desktop e 6 backup, e restauração PostgreSQL. Eu adicionaria teste de GUI e hardware, teste de carga, reconciliação de conflitos e CI de análise estática/segurança contínua antes de piloto.

EN: I report executed test counts and recovery evidence, not invented coverage. I would add GUI/hardware testing, load testing, conflict reconciliation and continuous security checks before a pilot.

Evidência: [GitHub Actions — 28/12/2026](https://github.com/kelvinjedidias2/kibarato/actions/runs/52391869829).

## Git e GitHub, explicados passo a passo

Git é o controle de versões local; GitHub hospeda o histórico e executa CI. A branch review/multiloja guarda a evolução sem mexer na main. Commits são snapshots com pai e mensagem, não arquivos soltos. A publicação assistida foi feita por API GitHub: cria árvore de arquivos, commit com pai e atualiza a referência sem force. Os comandos abaixo são os equivalentes para eu praticar em uma branch minha, não afirmo que o agente executou git push localmente.

```bash
git status
git fetch origin
git switch review/multiloja
git pull --ff-only origin review/multiloja
git switch -c estudo/minha-branch
git log -5 --oneline
git diff
# Faço minha alteração, reviso e testo, então seleciono arquivos explicitamente:
git add docs/18_portfolio_entrevistas.md
git diff --cached
git commit -m "docs: acrescenta minhas notas de estudo"
# Só se eu quiser publicar esta branch:
git push -u origin estudo/minha-branch
```

Não executo os comandos de staging/commit sem uma alteração real. Não uso force push, datas retroativas ou commits fictícios. Antes de mesclar, abro Pull Request, reviso Files changed e Checks, e mantenho main até aprovação. No GitHub: Code mostra os arquivos; Commits mostra histórico real; Actions mostra testes; Releases, quando criado, identifica versão distribuível.

## Exercícios para dominar o código

- Desenhar Network → Store → StoreProduct → InventoryMovement sem olhar o diagrama.
- Reproduzir teste de acesso cruzado, explicar por que 404/negação não vaza objeto.
- Ler checkout_web e checkout_pos e marcar limites da transação e locks.
- Fazer uma venda offline com dado fictício, reiniciar e confirmar duas vezes; comparar estoque.
- Ler a migração fiscal 0002 e explicar vigência versus snapshot.
- Gerar um backup descartável, restaurar em nome novo, comparar com origem.
- Explicar limites e tradeoffs em inglês sem decorar respostas.
- Registrar meus resultados efetivamente observados no diário, com data real e sem segredos.

Para o vídeo e instalação, [guia de demonstração](16_instalacao_demonstracao.md). Para arquitetura e invariantes, [arquitetura atual](17_arquitetura_atual.md).
