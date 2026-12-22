# 21/12/2026 — Carrinho, pedidos e checkout demonstrativo

O catálogo agora permite montar um carrinho separado por filial. O servidor calcula os valores e confirma disponibilidade; nenhuma cobrança de cartão/PIX nem emissão fiscal.

## Arquitetura e aprendizado
- orders/models.py: Order usa UUID; OrderLine preserva nome, quantidade e preço daquele momento. O índice unique em request_id é a proteção de idempotência, isto é, repetir a mesma solicitação não gera outra venda. ForeignKey PROTECT mantém registros históricos.
- orders/views.py: sessão Django armazena carrinhos por filial e um UUID por versão. Um formulário POST protegido por CSRF altera o carrinho; servidor não aceita preço vindo do navegador. Só a sessão que comprou pode ver seu recibo. Cada alteração do carrinho gera novo identificador.
- orders/services.py: checkout_web usa transaction.atomic; trava filial e ofertas, ordena bloqueios por identificador, confere se cada item pertence à loja, usa record_movement para registrar saídas e cria o pedido com Decimal. Se faltar saldo em qualquer linha, tudo é desfeito.
- stores/views.py: lista de pedidos acessível exclusivamente a proprietário/gerente da filial.
- orders/tests.py: 11 novos testes de checkout, tentativa de misturar filiais, rollback, retry, CSRF, manipulação de UUID/preço.
- orders/test_concurrency.py: dois compradores tentam adquirir a última unidade; teste específico PostgreSQL, ignorado em SQLite por não ter a mesma semântica de bloqueio.
- .github/workflows/django-postgres.yml: automação CI (integração contínua) para migrar e testar usando PostgreSQL 17 descartável. Credenciais são fictícias, somente para o container temporário do job; não usar em produção.

## Comandos equivalentes (WSL2)
```bash
git fetch origin
git switch review/multiloja
git pull --ff-only origin review/multiloja
cd backend
python manage.py migrate
python manage.py test -v 2
```
O primeiro comando atualiza a visão do remoto, switch seleciona a branch que revisamos, pull --ff-only atualiza sem criar merge inesperado. Migrate aplica mudanças estruturais; test cria base temporária isolada. Antes de migrar ambiente com dados, faça backup. Para PostgreSQL execute o passo Docker do docs/06_guia_multiloja.md.

## Teste manual
1. Abra catálogo público de uma filial com oferta ativa e saldo positivo.
2. Adicione duas unidades ao carrinho; confirme o total.
3. Finalize pedido demonstrativo. Receba recibo, verifique redução do saldo e histórico.
4. Repita POST com o mesmo token: deve retornar o mesmo pedido.
5. Entre como proprietário ou gerente; consulte Pedidos no estoque.
6. Acesse outra filial com gerente não autorizado: deve receber 404.
7. Com 1 unidade, tente comprar 2: não registrar venda nem baixar saldo.

Resultado local: 41 testes aprovados, 1 ignorado (PostgreSQL). Teste de concorrência e execução do workflow aguardam comprovação. Não é checkout comercial: sem dados de pagamento, fiscal, logística, cancelamentos ou reservas offline.
