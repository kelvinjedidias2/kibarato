# PDV físico demonstrativo — 26/12/2026

Notas didáticas em primeira pessoa, produzidas com assistência de IA. O objetivo é revisar, executar e explicar o trabalho; não atribuir falsamente autoria manual.

## Problema de negócio

A loja vende tanto no catálogo web quanto no balcão. Se eu mantiver dois estoques independentes, posso vender duas vezes a última unidade. Quero registrar a operação do caixa, estoque, venda e contexto fiscal em um único banco PostgreSQL, preservando o sistema existente.

## Desenho

- Criei o app Django `pos`; reutilizei Store, StoreProduct, InventoryMovement, Order, OrderLine e fiscal.services.capture_order_context.
- CashSession vincula filial e operador, fundo inicial, abertura, fechamento, dinheiro esperado e contado. Um operador tem no máximo um caixa aberto por filial (restrição UNIQUE parcial). Um caixa encerrado não pode receber uma nova venda.
- Payment relaciona um pedido a uma sessão de caixa e registra método, recebido e troco. A venda gravada usa Order.channel = POS. Não guardo número de cartão, credenciais bancárias ou dados sensíveis de pagamento. Por enquanto há uma forma por venda; Pix e cartão são registros manuais.
- A venda ativa não depende da filial ter catálogo público: uma loja física privada também pode operar.
- A diferença de caixa é contado menos esperado. Esperado = fundo inicial + total vendido em dinheiro. Pix/cartão não entram no dinheiro físico. Ainda não há sangria, suprimento, estorno ou integração TEF; não use para operação real.

## Arquivos

| Arquivo | Decisão |
|---|---|
| backend/pos/models.py | Modelos e constraints do banco, FK PROTECT para não remover acidentalmente fatos históricos. |
| backend/pos/services.py | Validação, bloqueios, transações e serviços reutilizáveis por uma futura API. |
| backend/pos/forms.py | Tipos, casas decimais e métodos de pagamento permitidos. |
| backend/pos/views.py | Autorizar acesso antes de buscar uma sessão/recibo; HTTP POST nas mutações, token CSRF. |
| backend/pos/urls.py | Rotas /gestao/pdv/loja/<slug>/... |
| backend/pos/templates/pos/ | Tela de abertura, venda com múltiplos itens, troco, fechamento, resumo e recibo imprimível. |
| backend/pos/migrations/0001_initial.py | Migração aditiva: cria apenas as tabelas e constraints do app. |
| backend/pos/tests.py | Integração HTTP, idempotência, isolamento, rollback, concorrência. |
| backend/config/settings.py e urls.py | Registro do aplicativo e suas rotas. |
| backend/stores/templates/stores/dashboard.html | Botão Abrir PDV para cada filial ativa autorizada. |

## Fluxo transacional

1. O cliente envia UUID de tentativa, IDs de produto, quantidades, método e total confirmado.
2. Valido formato, permissões e sessão. Bloqueio Store e CashSession com SELECT FOR UPDATE.
3. Se UUID já existe, a venda só é reapresentada se filial, operador, sessão, conteúdo, total e método coincidirem. Não deduzo estoque outra vez.
4. Busco e bloqueio ofertas **da filial** em ordem de PK. Calculo preço com Decimal no servidor. Se o total mudou, rejeito e solicito nova confirmação. Não confio no JavaScript.
5. Registro Order/OrderLine, movimentações, pagamento e contexto fiscal na mesma transaction.atomic(). Qualquer falha reverte o conjunto.
6. No fechamento uso a mesma ordem de bloqueio para não concorrer incorretamente com uma venda da mesma filial. Salvo esperado e contado, e não permito fechamento repetido.

A serialização por filial favorece integridade, mas reduz paralelismo; para alta escala é necessário teste de carga. Em SQLite select_for_update não tem a mesma semântica. O workflow testa também PostgreSQL 17.

## Como executar (WSL)

No repositório existente e sem alterações locais pendentes:

```bash
git status
git fetch origin
git switch review/multiloja
git pull --ff-only origin review/multiloja
cd backend
python -m pip install -r requirements.txt
python manage.py migrate --plan
python manage.py migrate
python manage.py test
python manage.py runserver
```

Use um banco de desenvolvimento novo e descartável. Antes de migrar dados reais, faça backup e valide restauração. Para criar dados fictícios, leia docs/10_dashboard_demo.md e execute o seed apenas em banco novo, com DEBUG habilitado. Não publique senhas.

## Roteiro de demonstração

1. Acessar /gestao/ e fazer login com operador de caixa da demo.
2. Abrir PDV da filial autorizada e abrir caixa com fundo de R$ 50,00.
3. Selecionar um produto e quantidade; adicionar outro item se desejar. Conferir preço atual.
4. Selecionar dinheiro e informar dinheiro entregue suficiente. Confirmar; visualizar troco e recibo **sem valor fiscal**.
5. Registrar uma venda Pix ou cartão manualmente (simulada).
6. Como proprietário, verificar vendas e estoque no painel e contexto fiscal em Fiscal. Como operador, verificar apenas seus caixas e recibos.
7. Contar saldo hipotético e encerrar o caixa. Conferir diferença.
8. Tentar reutilizar o caixa fechado e acessar recibo de outra rede: não deve funcionar.

## Git e entrevista

Depois de implementar, reviso a diferença entre o commit anterior e os arquivos novos. Em desenvolvimento local, git diff permite inspeção, git add seleciona arquivos e git commit registra o incremento. Aqui a publicação usa a API GitHub para criar árvore/commit com o pai anterior e avançar a branch sem force push. CI executa migrações e testes após publicar. A main permanece intacta.

**Why did you use transactions?** I need inventory, order, payment record and tax snapshot to succeed together or roll back together.

**How did you prevent duplicate sales?** I used a unique request UUID and verified the payload on retry, together with row locking and a database transaction.

**How did you prevent overselling across channels?** Both web and point-of-sale sales lock the same store and adjust the same stock records through a common movement service.

**How do you isolate tenants?** I scope every query by authorized store and, for a cashier, the operator's session. Managers/owners can read branch-wide history but cannot impersonate another cashier's sale or closure.

## Limites explícitos

É um PDV **online**, demonstrativo, com interface web. Não é software fiscal homologado, não processa Pix/cartões nem emite NFC-e; o recibo é não fiscal. Ainda não há leitor de código de barras, balança, impressora térmica dedicada, autorização de descontos, estornos, múltiplos meios por venda, sangria/suprimento, fechamento supervisor após desligamento de funcionário ou offline. A desativação de filial/operador impede novas ações; um fluxo auditado de recuperação de caixa precisa ser implementado antes de produção. A interface não foi validada com hardware real de supermercado. O módulo fiscal continua com restrições regionais e classificação manual; não calcula tributos reais na venda. Não utilize uma base com dados reais para testes.
