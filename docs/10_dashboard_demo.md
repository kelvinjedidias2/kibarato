# 21/12/2026 — Painel consolidado e dados fictícios

O painel agora calcula quantidade de pedidos, total de vendas demonstrativas, unidades em estoque e ofertas por filial. O proprietário vê todas as próprias filiais, o gerente vê apenas as filiais atribuídas e o caixa não recebe indicadores financeiros. Período selecionável (24 horas/7/30 dias/todo histórico); estoque é o saldo atual, não histórico.

## Aprenda a consultar indicadores
- `manageable_stores(user)` aplica a permissão antes de qualquer consulta a pedidos/ofertas.
- `values("store_id").annotate(revenue=Sum("total"), orders=Count("id"))` agrupa os pedidos por filial no banco. Consultamos estoque separadamente para não multiplicar as linhas pelo JOIN entre pedidos e produtos.
- `Decimal` evita arredondamento binário em dinheiro.
- Templates Django renderizam os resultados, com CSS responsivo; dados de outra rede nunca são enviados ao navegador.

## Demo local em banco descartável
Primeiro faça backup e não use banco real. Num checkout separado e novo, com SQLite local vazio e DEBUG=True:

```bash
cd backend
python manage.py migrate
python manage.py seed_demo --confirm-demo
python manage.py runserver
```

O comando gera senhas aleatórias para quatro usuários de exemplo, apenas no terminal; não copie para GitHub. Cria duas redes, três filiais (uma externa privada), nove ofertas e movimentos iniciais. Recusa banco já populado ou configuração de produção. Acesse http://localhost:8000/ para catálogo e http://localhost:8000/gestao/ para entrar no painel. Compre dois produtos (simulação), depois entre com demo_dono e veja pedidos e estoque. A conta demo_gerente vê só Centro e demo_caixa não vê métricas financeiras. A conta demo_outra_rede não acessa as lojas da primeira rede.

## Verificação
```bash
python manage.py check
python manage.py test -v 2
python manage.py makemigrations --check --dry-run
```
Atualização local de 21/12: 47 testes aprovados, 1 ignorado por requerer PostgreSQL. CI PostgreSQL configurado, resultado ainda pendente. Não há PDV, API de sincronização, backup automatizado nem pagamentos reais nesta versão.
