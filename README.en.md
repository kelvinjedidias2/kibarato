# KI BARATO — Multi-store supermarket management prototype

[Português](README.md) | [Architecture](docs/17_arquitetura_atual.md) | [Interview guide (PT/EN)](docs/18_portfolio_entrevistas.md) | [Validation and scope](docs/19_aceite_mvp.md)

An AI-assisted portfolio project using Python 3.12, Django, PostgreSQL 17, SQLite, Tkinter, Docker Compose and GitHub Actions. It demonstrates a low-complexity modular architecture for supermarket chains. It is **not** production-ready or certified for commercial fiscal operations.

## What it demonstrates

- Central store management, store-scoped roles, product offers, inventory movements and reporting.
- Web catalog/cart, transactional checkout and a shared central inventory.
- Online point-of-sale with cash sessions, change, manual card/Pix records and non-fiscal receipts.
- Desktop sales interface with durable local SQLite queue, provisional stock and retry-safe synchronization through a versioned, authenticated API.
- Effective-dated Brazilian 2027 tax reference and order context snapshots; restrictive educational simulation, not real tax calculation or invoicing.
- Verified PostgreSQL/SQLite backups, isolated restore and credential invalidation after recovery.

## Quickstart (local demo only)

Requires Git, Docker and Docker Compose. On Windows use WSL2 and a Tk-enabled Python 3.12 for desktop. Use a **new checkout and disposable database**.

```bash
git clone --branch review/multiloja https://github.com/kelvinjedidias2/kibarato.git kibarato-demo
cd kibarato-demo
cp -n .env.example .env
python3 -c "import secrets; print(secrets.token_hex(32)); print(secrets.token_urlsafe(64))"
nano .env
```

Replace the database password and Django key placeholders with the two generated values, in that order. Keep credentials private. Confirm git check-ignore .env. Do not use an existing production configuration.

```bash
docker compose up -d --build
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_demo --confirm-demo
```

Open http://127.0.0.1:8000/ and http://127.0.0.1:8000/gestao/. The seed generates four random passwords (terminal output only) and fictional stores/offers. Open a cash session using demo_caixa at demo-centro. In the administrative terminal:

```bash
docker compose exec web python manage.py create_sync_device --store demo-centro --operator demo_caixa --label "Demo terminal"
```

Keep the token private. From the project root on a graphical machine with Tk installed:

```bash
python3 -m desktop.app --db ./demo-terminal.sqlite3
```

On Windows use py -3.12 -m desktop.app --db ./demo-terminal.sqlite3. Enter the local HTTP origin and token. Sync the catalog; stop the web container to simulate an outage, create a fictional sale, restart the GUI, start the web container and sync again. Do not close the central cash session before pending sales are reconciled. A real Linux Tkinter GUI smoke test now runs in Xvfb with simulated transport; Windows/hardware validation remains manual. See the complete [demo guide](docs/16_instalacao_demonstracao.md).

## Test evidence

The [December 28 CI run](https://github.com/kelvinjedidias2/kibarato/actions/runs/52391869829) passed 93 Django PostgreSQL tests, 6 desktop tests and 6 backup tests (105 total). A real PostgreSQL dump was restored to a new database and 31 tables were compared, preserving the source. The [December 29 final run](https://github.com/kelvinjedidias2/kibarato/actions/runs/52613552344) additionally passed a Chromium browser journey and a real Tkinter window journey (107 tests total), with [16 screenshots](docs/evidencias/2026-12-29/README.md). This is not a code coverage metric or production security certification.

```bash
docker compose exec web python manage.py check
docker compose exec web python manage.py makemigrations --check --dry-run
docker compose exec web python manage.py test -v 2
python3 -m unittest desktop.tests ops.tests -v
```

The local Compose configuration is not a public deployment. Stop with docker compose stop; do not delete database volumes or commit credentials, local databases or backups.

See the [final acceptance and release guide](docs/20_validacao_e_release.md) for browser/desktop UI test reproduction and release scope.

## Limitations and next steps

No real card/Pix processing, NF-e/NFC-e issuance, fiscal contingency, complete Brazilian tax calculation (including Roraima/ALC and Simples), hardware certification, automatic conflict reconciliation, central offline stock quotas, automated offsite backups, or independent security audit. Future commercial use requires specialist review, load and security testing, operational monitoring and production hosting with appropriate TLS and database privileges. No claims of real customers or production operation.

Documentation is written as a study guide to support reproduction and interviews. The project was developed with AI assistance, and its real Git history and CI evidence are retained. See [Portuguese documentation](README.md).
