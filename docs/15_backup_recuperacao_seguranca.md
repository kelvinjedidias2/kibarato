# Backup, recuperação e revisão de segurança — KI BARATO

Incremento de dezembro de 2026. Notas em primeira pessoa, desenvolvidas com assistência de IA para estudo, reprodução e defesa em entrevistas. A revisão é limitada ao código e aos cenários testados; não é auditoria independente nem homologação comercial.

## 1. Problema e estratégia

Meu ERP possui dois bancos: PostgreSQL central (pedidos, estoque, fiscal, caixas, dispositivos) e SQLite local (catálogo e fila de vendas offline). Sincronizar não substitui backup: exclusão, falha de disco e corrupção podem afetar ambos.

Implementei uma ferramenta de linha de comando separada do site. Não exponho rotas HTTP de backup ou restauração, nem disponibilizo cópias para clientes. O operador técnico precisa de acesso explícito ao servidor/arquivo. O backup central usa o formato custom de pg_dump e a API de backup do SQLite copia uma visão consistente, inclusive alterações confirmadas em WAL. Cada arquivo recebe manifesto JSON com SHA-256, tamanho, tipo, origem e horário UTC. SHA-256 detecta corrupção acidental, mas não autentica um invasor que possa modificar também o manifesto.

A criação escreve primeiro em diretório temporário privado e publica sem sobrescrever. Em POSIX o arquivo publicado fica com permissão 0600; no Windows, configure ACLs da pasta. O volume deve permitir hard links (falha segura se não permitir). A restauração SQLite usa arquivo novo e verifica integrity_check/foreign_key_check; a PostgreSQL cria banco novo antes de pg_restore, com transação única e exit-on-error. Não uso DROP, --clean ou --create. Se a restauração PostgreSQL falhar, o banco de destino novo permanece para investigação; não apago automaticamente.

## 2. Backup do PostgreSQL via Docker Compose

No WSL, a partir da raiz, com o ambiente de demonstração já configurado e o banco iniciado:

```bash
docker compose ps
python -m ops.backup pg-backup --compose --user kibarato --database kibarato --archive backups/central-2026-12-28.dump
python -m ops.backup verify backups/central-2026-12-28.dump --kind postgres-custom
```

Substitua usuário e banco pelos valores do ambiente, não pela senha. A opção --compose executa os clientes da imagem postgres:17 dentro do serviço db. Em ambientes com autenticação local diferente, configure um usuário de backup com privilégios adequados e arquivo .pgpass privado no container. Em host com clientes instalados, omita --compose e configure PGHOST, PGPORT, PGSSLMODE, PGSSLROOTCERT e .pgpass. Nunca passe senha em argumentos, logs ou Git.

Guarde juntos arquivo .dump e .manifest.json. A verificação de checksum não prova que todos os dados são recuperáveis: o ensaio de restauração é obrigatório.

## 3. Restaurar em banco novo e validar

```bash
python -m ops.backup pg-restore --compose --user kibarato --database kibarato_recuperacao_20261228 --archive backups/central-2026-12-28.dump
```

O destino não pode existir nem ter o mesmo nome do banco de origem. Use infraestrutura isolada, sem tráfego real, e restaure somente arquivos confiáveis. Dumps podem conter SQL executável. O usuário precisa de CREATEDB e privilégios suficientes; não conceda isso ao usuário web em produção.

A ferramenta não muda .env, nem o servidor ativo. Conecte uma instância separada ao banco recuperado, confira migrações, usuários, filiais, pedidos, pagamentos, estoque e histórico fiscal. Antes de qualquer troca de produção: desative escrituras, reconcilie dados após o horário do backup, confirme credenciais e aprove o plano de recuperação. Dados entre a captura e a falha podem faltar. O backup lógico não cobre roles/tablespaces do cluster, mídia externa, configuração, certificados ou point-in-time recovery (PITR/WAL archiving).

## 4. SQLite local

Feche o aplicativo para a recuperação (backup pode funcionar com conexões concorrentes; para migração é prudente fechar). Execute da raiz:

```bash
python -m ops.backup sqlite-backup ~/.kibarato/erp.sqlite3 backups/terminal-2026-12-28.sqlite3
python -m ops.backup verify backups/terminal-2026-12-28.sqlite3 --kind sqlite-erp
python -m ops.backup sqlite-restore backups/terminal-2026-12-28.sqlite3 ~/erp-recuperado.sqlite3
python -m desktop.app --db ~/erp-recuperado.sqlite3
```

Não execute dois terminais operacionais usando uma cópia e o original. A fila preserva UUIDs; o servidor trata o reenvio idempotentemente enquanto o registro central existe. Se o PostgreSQL também foi restaurado para uma data anterior, vendas já marcadas como sincronizadas no cliente podem faltar na central: compare UUIDs e concilie manualmente, sem reenviar ou alterar status às cegas.

O manifesto ao lado de uma cópia restaurada registra o estado na hora da restauração; deixa de coincidir quando o novo banco recebe escritas. Não confunda banco em uso com backup imutável.

## 5. Recuperação de credenciais

Uma cópia antiga pode reintroduzir sessões web ou credenciais de dispositivos revogadas. Depois de validar a restauração e **somente no ambiente isolado**, execute com aprovação operacional:

```bash
python manage.py invalidate_restored_credentials --confirm-recovery
```

Isso encerra sessões web e revoga dispositivos, mas preserva pedidos, estoque e histórico. Revise usuários, senhas, papéis, chaves e tokens; gire segredos comprometidos. Como o cliente está vinculado ao dispositivo, reprovisionar com outro UUID requer procedimento supervisionado para preservar filas pendentes; não apague o banco local. Por isso o comando não é acionado automaticamente.

## 6. Revisão de segurança

| Área | Alteração / evidência |
|---|---|
| Dependências | Django 5.2.8 → 5.2.20 (correções da série LTS); psycopg 3.2.13, python-dotenv 1.2.5, gunicorn 27.0.1. Testar regressão; disponibilidade de nova versão não é prova de ausência de falhas. |
| Configuração de produção | Rejeito chave curta/fraca ou placeholder, hosts curinga, senha PostgreSQL de exemplo e TLS sem verify-full. CA confiável pode ser indicada via POSTGRES_SSLROOTCERT. DEBUG=0, HTTPS, cookies seguros e HSTS inicial de 3600 segundos. |
| Desenvolvimento | Docker Compose permanece local e explicitamente não é implantação de produção. Não exponho runserver à internet. |
| Privacidade | Cache-Control no-store/private em rotas de gestão, autenticação, administração, sincronização e lojas; nosniff, DENY e Referrer-Policy same-origin. |
| Autorização | Preservo os tests de isolamento e CSRF existentes. Alterações de oferta e revogação/edição de vínculo no fluxo do lojista usam lock de filial; backend sincroniza preço/permissão antes de aceitar. Administração global continua restrita. |
| Recuperação | Comando explícito para invalidar credenciais restauradas, sem apagar histórico. |
| Segredos | .gitignore e .dockerignore excluem bancos, dumps, sidecars, .env e .pgpass; não publicar backups nem senhas no GitHub. |

Referências consultadas: https://www.djangoproject.com/weblog/2026/dec/02/security-releases/ e https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/ ; https://www.postgresql.org/docs/17/app-pgdump.html ; https://www.postgresql.org/docs/17/app-pgrestore.html ; https://docs.python.org/3.12/library/sqlite3.html#sqlite3.Connection.backup .

Resultado local da revisão: `python -m pip_audit -r backend/requirements.txt --progress-spinner off` retornou "No known vulnerabilities found" para a resolução consultada nesta data; isso não comprova ausência de falhas ou cobertura de imagens/SO. O check de produção com credenciais fictícias reportou W005 (HSTS subdomínios) e W021 (preload); não ativei sem domínio/HTTPS verificados, pois afeta todo o domínio.

Para produção, configure o proxy para validar hosts, remover cabeçalhos encaminhados pelo cliente e só habilitar DJANGO_TRUST_PROXY=1 se o proxy for confiável. Configure certificados e execute `python manage.py check --deploy --settings=config.postgres` com ambiente de produção real. HSTS longo exige planejamento. Não declare o sistema seguro apenas porque passa testes.

## 7. Testes e política de backup

```bash
python -m unittest desktop.tests ops.tests -v
cd backend
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

A CI faz um ensaio real: cria venda offline fictícia no PostgreSQL 17, gera dump, restaura em kibarato_recovery_ci, compara todas as tabelas e testa a recusa de destinos existentes. Só roda no serviço descartável da CI.

Sugestão inicial (não é serviço agendado): backup central diário e antes de migrações; backup local após operação e antes de manutenção. Mantenha cópias separadas da máquina original, acesso restrito e criptografia externa; teste recuperação periodicamente. Estratégia 3-2-1: três cópias, duas mídias, uma fora do local. RPO inicial pretendido de até 24h, não garantido se o job falhar ou houver fila offline; RTO precisa ser medido em ambiente real. Não automatizei retenção ou limpeza, não existe backup remoto configurado, nem criptografia dos arquivos. Para produção, implementar monitoramento, recuperação por ponto no tempo, MFA/admin, rate limits no proxy, autenticação/disco protegidos no desktop, auditoria de dependências contínua e testes de carga e segurança independentes.

## 8. Entrevistas em inglês

**How do you make database recovery safer?** I use consistent logical backups, SHA-256 manifests and restore-to-new-database procedures. The CI restores a real PostgreSQL dump and compares table contents rather than just checking that a dump file exists.

**Why back up SQLite separately?** Unsynchronized transactions may exist only on the terminal. I use SQLite's backup API and preserve the transactional outbox, including UUIDs, without copying a live database file blindly.

**What is the difference between RPO and RTO?** Recovery point objective is the acceptable data loss window; recovery time objective is the acceptable downtime. They are targets, not claims until validated.

**What is your approach to security?** Defense in depth: explicit permissions, safe configuration, dependency updates, cache control, credential revocation and regression tests. Production still requires operational controls, independent review and fiscal certification.
