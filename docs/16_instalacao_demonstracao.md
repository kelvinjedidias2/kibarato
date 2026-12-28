# Instalação e demonstração do KI BARATO — 28/12/2026

Este guia é para o MVP de portfólio, **somente com dados fictícios**. Uso uma cópia nova, independente do projeto original. Não é instalação comercial, nem emissão de nota fiscal.

## 1. Preparar o ambiente no Windows + WSL2

Uso Ubuntu no WSL, Git, Docker com Compose e Python 3.12. No notebook de 4 GB de RAM, prefiro dois containers (web + PostgreSQL) e Tkinter no Windows; fecho aplicações pesadas. Não preciso de Kubernetes, Redis, Node ou serviços pagos para a demo. Verifico:

```bash
git --version
docker --version
docker compose version
python3 --version
```

Se o Docker não responder, inicio o serviço/mecanismo Docker instalado e verifico a integração com WSL. Se não tiver Docker, a alternativa é SQLite descartável para demonstração, mas os testes de concorrência exigem PostgreSQL (seção 6).

## 2. Obter uma cópia sem tocar na main original

```bash
git clone --branch review/multiloja https://github.com/kelvinjedidias2/kibarato.git kibarato-demo
cd kibarato-demo
git status
git log -5 --oneline
```

Se privado, autentico o Git pelo método autorizado da minha conta. Não colo tokens na URL ou no histórico do terminal.

Por que? O clone cria uma cópia independente, e a branch contém os incrementos do MVP. O log permite verificar a versão verdadeira. Se já tenho uma cópia com alterações, não faço reset nem sobrescrevo arquivos: uso outra pasta.

## 3. Configurar e iniciar PostgreSQL + Django

No terminal WSL, na raiz da nova cópia:

```bash
cp -n .env.example .env
python3 -c "import secrets; print(secrets.token_hex(32)); print(secrets.token_urlsafe(64))"
nano .env
```

Substituo somente os placeholders POSTGRES_PASSWORD e DJANGO_SECRET_KEY pelos dois valores gerados, respectivamente. Deixo os demais valores de desenvolvimento do exemplo. Não gravo segredos no Git. Confirmo que o arquivo está ignorado com `git check-ignore .env`. Se já existia .env, não substituo uma configuração real e não reutilizo o banco dela.

```bash
docker compose up -d --build
docker compose ps
docker compose exec web python manage.py check
docker compose exec web python manage.py migrate --plan
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_demo --confirm-demo
```

O seed cria, em banco vazio, quatro usuários, duas redes, três filiais e nove ofertas. As senhas aleatórias aparecem **uma única vez**; guardo só localmente e não filmo a saída. O comando recusa banco já populado. Não executo novamente para recuperar senhas. A branch usa volume nomeado para PostgreSQL; não executo `docker compose down -v`.

Abro http://127.0.0.1:8000/ (catálogo) e http://127.0.0.1:8000/gestao/ (login). O Compose limita a porta web ao localhost. Não disponibilizo runserver na internet. Se o servidor não responde, consulto `docker compose logs --tail=80 web db` sem publicar logs sensíveis.

## 4. Testar o fluxo web

| Conta fictícia | Resultado que devo verificar |
|---|---|
| demo_dono | Filiais Centro e Bairro, indicadores, estoque e histórico, funcionários, ofertas, fiscal e PDV. |
| demo_gerente | Gestão apenas da filial Centro. |
| demo_caixa | PDV da filial Centro e seus caixas; sem métricas financeiras de gestão. |
| demo_outra_rede | Rede externa; não acessa gestão Centro/Bairro. |

1. Consulto Centro e Bairro em http://127.0.0.1:8000/loja/demo-centro/ e http://127.0.0.1:8000/loja/demo-bairro/. Comparo preço do arroz e quantidade por filial.
2. Adiciono um produto ao carrinho do Centro, finalizo pedido demonstrativo e guardo UUID/recibo. Confirmo no painel do proprietário estoque e pedido. Sem pagamento real.
3. Entro como gerente em janela privada e tento abrir http://127.0.0.1:8000/gestao/loja/demo-bairro/estoque/. Espero recusa. Como dono da outra rede, tento o mesmo para Centro.
4. Entro como caixa, abro PDV Centro em http://127.0.0.1:8000/gestao/pdv/loja/demo-centro/, abro caixa com R$50 de fundo hipotético. Vendo um item em dinheiro, confiro total e troco. Registro outro em Pix/cartão apenas como meio manual, não pagamento liquidado.
5. Mantenho o caixa aberto até concluir a fila offline da próxima seção.
6. Como proprietário, abro Fiscal e consulto o contexto da venda. A simulação de 2027 é limitada e não emite notas; em RR/ALC e situações especiais, o cálculo é bloqueado. Sigo [guia fiscal](11_modulo_fiscal_2027.md) e [inventário de transição](12_inventario_transicao.md) apenas com dados de exemplo.

## 5. Demonstrar ERP desktop e sincronização

No WSL, provisiono um dispositivo autorizado:

```bash
docker compose exec web python manage.py create_sync_device --store demo-centro --operator demo_caixa --label "Terminal demo"
```

Anoto token/UUID em local seguro. No Windows, na raiz da mesma cópia acessível ao Python do Windows, verifico Tkinter e inicio:

```powershell
py -3.12 -m tkinter
py -3.12 -m desktop.app --db ./demo-terminal.sqlite3
```

Ou no WSL com ambiente gráfico WSLg e pacote python3-tk já instalado:

```bash
python3 -m tkinter
python3 -m desktop.app --db ./demo-terminal.sqlite3
```

O banco padrão é ~/.kibarato/erp.sqlite3 se não uso --db. Uso uma base nova por dispositivo. Não copio credenciais para arquivos versionados. No app, informo servidor http://127.0.0.1:8000 e token; sincronizo catálogo e verifico operador e caixa. Se Windows não alcançar WSL, verifico integração localhost e firewall; não exponho a API de desenvolvimento publicamente.

Para simular queda de rede sem derrubar o banco:

```bash
docker compose stop web
```

Registro uma venda fictícia no desktop, vejo status Pendente e saldo provisório. Fecho e reabro o aplicativo para verificar persistência. No WSL:

```bash
docker compose start web
```

Reinformo a credencial, clico Sincronizar, verifico status sincronizado e pedido no painel. Sincronizar novamente não deve duplicar o pedido. Testo conflito opcional: nova venda offline e alteração de preço pelo dono antes de sincronizar; espero conflito preservado, sem alteração do estoque central. Não resolvo conflito alterando UUID ou descartando fila. Depois de concluir/reconciliar as vendas, encerro o caixa no PDV.

**Evidência:** o protocolo e o SQLite foram testados automaticamente, inclusive comunicação HTTP real; a execução visual no Windows/WSLg é um teste manual a realizar e registrar, não uma evidência já obtida.

## 6. Reproduzir os testes

```bash
docker compose exec web python manage.py check
docker compose exec web python manage.py makemigrations --check --dry-run
docker compose exec web python manage.py test -v 2
python3 -m unittest desktop.tests ops.tests -v
```

O check valida configuração, makemigrations --check verifica se esquema e modelos divergem, os testes Django usam um banco de teste isolado. Nunca executo sobre dados comerciais. A CI fornece PostgreSQL 17 e executa também restauração real.

**Alternativa sem Docker** (não substitui PostgreSQL para validar concorrência): em uma cópia nova sem .env, no WSL:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export DJANGO_SETTINGS_MODULE=config.settings
export DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')"
python manage.py migrate
python manage.py seed_demo --confirm-demo
python manage.py runserver 127.0.0.1:8000
```

Mantenho .venv fora dos commits (não uso git add -A indiscriminadamente). Sem Docker, os comandos de gestão do guia são executados no backend sem prefixo docker compose exec web. O desktop roda da raiz. O modo SQLite não prova semântica de bloqueio/concorrência PostgreSQL.

## 7. Backup e recuperação demonstrativa

Com DB ainda ativo e a partir da raiz (em WSL):

```bash
python3 -m ops.backup pg-backup --compose --user kibarato --database kibarato --archive backups/central-demo.dump
python3 -m ops.backup verify backups/central-demo.dump --kind postgres-custom
python3 -m ops.backup pg-restore --compose --user kibarato --database kibarato_recuperacao_demo --archive backups/central-demo.dump
```

O destino deve ser novo. Não mudo a conexão web nem o banco original. Para SQLite, fecho a GUI, faço backup com a API própria e recupero para arquivo novo, conforme [guia de recuperação](15_backup_recuperacao_seguranca.md). Não versiono bancos, dumps ou manifestos. Se a operação recusar destino existente, escolho outro nome, não apago o destino.

Ao terminar, `docker compose stop` pausa os serviços e preserva dados. Não remover volume. Na sessão seguinte, `docker compose start`.

## 8. Roteiro de vídeo — 5 a 7 minutos (a gravar)

- 0:00: problema de negócio e arquitetura.
- 0:40: catálogo por loja, preços/saldo diferentes, gestão central.
- 1:40: pedido e PDV, troco e estoque compartilhado.
- 2:40: offline, reinício, fila, retorno e confirmação.
- 4:10: isolamento de redes e contexto fiscal sem emissão de nota.
- 5:00: testes CI e backup restaurado.
- 6:00: limitações, próximos passos e tecnologias.

Oculto senhas, tokens, .env e logs de autenticação. Gravo somente funcionalidades efetivamente executadas e indico falhas. Não uso dados de cliente, nem afirmo certificação. A apresentação técnica e o roteiro em inglês estão em [Portfólio e entrevistas](18_portfolio_entrevistas.md).
