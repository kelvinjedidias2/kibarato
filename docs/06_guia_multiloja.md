> Registro do pacote pré-publicação (17/12/2026). Na branch de revisão, os patches já estão aplicados; não reaplique os diffs. Use as instruções de validação a partir da seção 2.

# KI BARATO — primeiros patches revisáveis
Base exata: `6ebb828249a2744086761f06a3a9fe8eb9cb5993`, main, repositório público https://github.com/kelvinjedidias2/kibarato. Nenhum commit/push/criação de branch remota efetuado. Pacote contém somente diffs e instruções, não inclui código-base inteiro, banco ou credenciais.

## O que muda
1. **01-estrutura-multiloja.patch**: registra app stores; Network, Store, StoreMembership e StoreProduct; migração 0001 compatível com products.0001 e auth.User; permissões de negócio; admin dos produtos e lojas restrito a superusuário; 9 testes.
2. **02-catalogo-e-gestao.patch**: página inicial com lojas, catálogo e busca por filial, login/logout, painel read-only de estoque para gestores e criação de loja pelo dono, com autorização servidor-side; mais 7 testes. Templates básicos (sem design final), sem carrinho ou pedido.
3. **03-postgres-e-importacao.patch**: config.postgres, .env.example, Compose com DB healthcheck e sem publicar porta 5432; comando import_legacy_offers com prévia por padrão e importação idempotente explícita para uma filial; mais 2 testes. NÃO copia dados entre SQLite e PostgreSQL automaticamente.

Patches complementares, aplicar na ordem. A configuração original de settings.py continua sendo usada se executar manage.py sem selecionar outra configuração: SQLite, apropriado apenas a testes locais. A chave antiga literal permanece nesse arquivo para evitar redistribuí-la no diff; não use esse settings em ambiente público. A config.postgres exige segredo novo, usa PostgreSQL e defaults de segurança quando DEBUG=0. Antes de publicar, remova a chave antiga de settings.py, rotacione segredos, configure HTTPS reverso e Gunicorn/estáticos, revise permissões, atualize dependências e rode check --deploy. Não deployar este pacote como está.

## 1. Revisão antes de aplicar
Baixe/descompacte o pacote numa pasta fora do repositório, por exemplo ~/kibarato-patches. Na raiz do repositório no WSL:
```bash
git status --short
git rev-parse HEAD
git log -3 --oneline
```
Se houver alteração não salva ou SHA diferente, pare e revise divergências. Não faça reset --hard nem sobrescreva arquivos. Faça cópia do diretório e do banco. Os comandos seguintes são para você após aprovação, não foram executados no GitHub.

```bash
# Branch local para análise, sem enviar nada ao GitHub:
git switch -c review/multiloja
PATCHES="$HOME/kibarato-patches"
for p in "$PATCHES"/0*.patch; do
  git apply --check "$p" || break
  git apply "$p" || break
done
git status --short
git diff --stat
git diff
```

Nota: git diff não mostra arquivos novos ainda não rastreados; abra cada arquivo novo listado em git status ou use git diff --no-index /dev/null caminho/do/arquivo para revisá-lo. Não precisa commit para executar testes. Se algum patch falhar, pare; não execute os posteriores.

## 2. Testar no SQLite (rápido, sem servidor Docker)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test -v 2
```
Resultado esperado: 18 testes OK; banco temporário, nenhum dado real modificado. Para evitar criar .venv dentro do repositório, opcionalmente use um caminho em ~/.venvs/kibarato. Não versionar .venv.

## 3. Testar banco PostgreSQL 17 no Docker
Antes de trocar configuração, confira volume existente, .env e dados por backup. Se já existe .env, preserve-o e adapte as variáveis, não sobrescreva. Se ainda não tiver .env, copie .env.example da raiz:
```bash
cd ..
cp -n .env.example .env
# Gere valores aleatórios separadamente; cole no editor .env, não no Git
python3 -c 'import secrets; print(secrets.token_urlsafe(32))'
python3 -c 'import secrets; print(secrets.token_urlsafe(64))'
nano .env
chmod 600 .env
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose exec web python manage.py shell -c "from django.db import connection; print(connection.vendor)"
docker compose exec web python manage.py migrate --plan
docker compose exec web python manage.py migrate
docker compose exec web python manage.py test -v 2
docker compose exec web python manage.py makemigrations --check --dry-run
```
Esperado: postgresql, db healthy, 18 testes. Em banco de testes local, usuário PostgreSQL precisa poder criar DB temporário. A imagem postgres inicializa usuário/senha apenas quando volume é vazio: se volume anterior tiver outras credenciais, altere .env para as credenciais válidas ou crie um ambiente descartável separado. Nunca use docker compose down -v para resolver erro de senha.
Compose usa runserver e loopback; é ambiente de desenvolvimento. Não disponibilizar via internet. Para produção, app e DB em rede protegida, segredo único, DEBUG=0, domínio/HTTPS, PG SSL conforme provedor, proxy confiável e Gunicorn, static files, revisão final. Não use sslmode=disable num DB remoto.

### Preservar cadastro existente
- Se o banco real é SQLite, antes de mudar configurações e no ambiente antigo, faça cópia do db.sqlite3 com serviço parado. Se precisar transferir dados de produtos, exporte fixture `python manage.py dumpdata products --indent 2 > products-legacy.json` usando explicitamente config.settings, depois de executar migrações no banco PostgreSQL novo importe com `docker compose exec -T web python manage.py loaddata /app/products-legacy.json` (coloque a fixture no backend montado e apague a cópia do repo após importação). Não sobrescreva um banco com produtos já existentes: valide IDs e duplicatas numa cópia descartável. Exportação só cobre Category/Product; contas, dados extras locais e outros apps exigem plano separado.
- Se o banco atual real já é PostgreSQL, tire pg_dump dele antes de migrate; não importe fixture SQLite por cima.
- Um backup e restore devem ser ensaiados antes de usar dados reais.

## 4. Demonstração manual em banco fictício
```bash
docker compose exec web python manage.py createsuperuser
```
Abra http://localhost:8000/admin/. No admin técnico:
1. Crie usuários demo ownerA, ownerB, managerA e cashierA (ativos, NÃO staff/superuser). Configure senhas fortes de demo local.
2. Crie Network "Rede A" com ownerA e "Rede B" com ownerB. Crie Store Centro e Bairro em Rede A, Loja X em Rede B; slugs distintos; ative public para as lojas de catálogo.
3. Crie memberships de managerA e cashierA apenas na Centro.
4. Cadastre Category "Mercearia" e Product "Arroz" com preço/estoque legados de demonstração.
5. Crie StoreProduct separado por filial: Centro R$10 estoque 3, Bairro R$12 estoque 7, Loja X sem oferta. Confira que rede e loja aparecem corretamente.
6. Acesse http://localhost:8000/ e escolha Centro e Bairro: valores devem ser distintos. Busque Arroz; produto inexistente retorna vazio.
7. Entre em http://localhost:8000/accounts/login/ com ownerA. Dashboard lista duas filiais, não Loja X; crie outra filial pelo formulário. Faça logout e entre como managerA: somente Centro; URL /gestao/loja/bairro/estoque/ (se slug bairro) dá 404; cashierA não abre estoque.
8. Não há fluxo de venda ainda. Configuração de vínculos e ofertas ainda requer admin técnico; extensão no cronograma.

### Se optar por usar o catálogo legado em UMA filial
Confirme por inventário real que preço/estoque antigos pertencem a ela. Prévia:
```bash
docker compose exec web python manage.py import_legacy_offers --store centro
# Somente após revisar:
docker compose exec web python manage.py import_legacy_offers --store centro --apply
```
Comando não sobrescreve ofertas existentes. Repetir na mesma loja não altera saldo. NÃO o execute indiscriminadamente em várias filiais: isso multiplicaria artificialmente o estoque. Se os campos antigos não têm origem conhecida, faça conferência física e cadastre saldos manualmente.

## 5. Backup/restore em desenvolvimento PostgreSQL
Use diretório privado fora do Git; valide a saída e tamanho do dump. Execute restore somente em DB novo e descartável:
```bash
mkdir -p "$HOME/kibarato-backups"
chmod 700 "$HOME/kibarato-backups"
DUMP="$HOME/kibarato-backups/kibarato-$(date +%F-%H%M).dump"
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$DUMP"
test -s "$DUMP" && chmod 600 "$DUMP"
docker compose exec -T db sh -c 'createdb -U "$POSTGRES_USER" kibarato_restore_test'
docker compose exec -T db sh -c 'pg_restore --exit-on-error -U "$POSTGRES_USER" -d kibarato_restore_test' < "$DUMP"
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d kibarato_restore_test -c "SELECT count(*) FROM stores_store;"'
```
Compare contagens de stores, offers, products e pedidos futuros com os originais; nunca restaurar sobre o banco ativo. Guardar cópia externa criptografada e testar regularmente.

## 6. Aprendizado: por que o modelo muda?
Um Product é como a ficha do arroz; StoreProduct é a oferta que uma loja possui. A mesma ficha pode ser vendida em 2 lojas com preço e quantidade diferentes. A FK liga registros; UniqueConstraint impede duplicar o mesmo produto na mesma loja, mesmo se dois processos tentarem gravá-lo. CheckConstraint impede preço negativo até quando a gravação não passa pelo formulário. A autorização consulta primeiro as lojas acessíveis ao usuário; um ID conhecido não concede acesso. Migration define alterações de schema de forma controlada, sem apagar tabelas existentes. TestCase cria DB temporário, prepara usuários/lojas e verifica resultados automaticamente. Isso distingue um projeto real de um simples layout.

## 7. Validação realizada e limites
- Python 3.12.16, Django 5.2.8 e dependências reais do repo instaladas.
- 39 blobs comparados ao GitHub sem divergências.
- Aplicação cumulativa dos três patches em cópia limpa: git apply --check OK.
- manage.py check OK; 18 testes SQLite OK; makemigrations --check --dry-run sem mudanças.
- Tentativa PostgreSQL com servidor temporário falhou por PermissionError ao criar socket AF_UNIX neste ambiente; Docker não disponível. Portanto PostgreSQL 17/Compose, migração e restore ainda não comprovados em execução. Execute etapa 3 no WSL.
- Segurança não completa: admin técnico global, catálogo de produtos global, ofertas isoladas por queries; não há RLS ou proteção completa de contas, vendas, sync, frontend final, CSRF test dedicado, autenticação de terminal ou CI. Não há patch de produção concluído.
- Nenhum commit/push realizado; revisar e autorizar separadamente quaisquer alterações externas.
