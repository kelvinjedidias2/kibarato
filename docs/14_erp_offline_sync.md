# ERP desktop e sincronização — 28/12/2026

Documento de estudo em primeira pessoa, elaborado com assistência de IA. O objetivo é compreender e reproduzir o código para defendê-lo em entrevistas, não simular autoria manual ou certificação comercial.

## Problema de negócio

Quando a internet cai, o operador precisa continuar lançando vendas demonstrativas. Eu não quero abrir o PostgreSQL diretamente para o computador do caixa, nem criar dois estoques independentes que sobrescrevam um ao outro. Solução: cache local, fila persistente (outbox) e API central autorizada.

```text
Tkinter → SQLite (profile, offers, sales, sale_items)
                  │
           HTTPS / Bearer / JSON
                  ↓
Django /api/sync/v1 → checkout_pos → PostgreSQL
                       │
                       ├─ Order e OrderLine
                       ├─ Payment e CashSession
                       ├─ InventoryMovement
                       └─ contexto fiscal
```

## Decisões de engenharia

1. **Tkinter e SQLite:** biblioteca padrão Python, baixo consumo, sem Electron ou navegador. Adequado para máquina com 4 GB de RAM. A interface é um MVP de operação de vendas, não um ERP administrativo completo.
2. **Centavos inteiros:** 12,30 vira 1230; evita aritmética monetária de ponto flutuante no cliente. O Django converte para Decimal.
3. **Outbox:** cada venda recebe UUID, conteúdo original, horário informado pelo cliente e status persistente antes de tentar a rede. Não apago uma venda em conflito.
4. **Autorização:** um dispositivo pertence a uma filial e operador. Token aleatório de 256 bits, somente SHA-256 no servidor; o token é exibido uma vez e fica em memória no aplicativo. A API ignora cookies. Revogação e remoção de autorização impedem novos envios. HTTPS obrigatório fora do modo DEBUG; cliente só admite HTTP em localhost e não segue redirecionamentos.
5. **Idempotência:** UUID único de Order e hash canônico da submissão, vinculado ao dispositivo. Reenvio após perda de resposta retorna o mesmo pedido; conteúdo alterado ou outro dispositivo não se apropria do UUID.
6. **Conflito:** servidor valida cada preço unitário, disponibilidade, caixa, permissões e estoque; usa as transações do PDV. Não aceita totais manipulados nem força estoque negativo. Um preço alterado ou caixa fechado exige revisão humana (HTTP 409). A fila para no primeiro conflito; reenvio dos conflitos só por ação explícita e com o conteúdo original.
7. **Cache conservador:** saldo exibido = saldo da última captura menos itens ainda não incorporados (pendentes, conflitos, aceitos sem nova captura). Após confirmação e atualização do catálogo, o saldo vem do servidor. Se a confirmação se perder, o saldo pode ficar temporariamente subestimado até reenvio idempotente. Não há garantia de disponibilidade global durante desconexão.
8. **Hora e fiscal:** horário do computador é metadado não confiável; Order e contexto fiscal usam a hora de recebimento central. Não é emissão fiscal ou registro legal de uma venda offline. Não backdateio notas nem calculo tributos reais.

## Arquivos

| Caminho | Responsabilidade |
|---|---|
| desktop/app.py | Interface Tkinter: conexão, busca, carrinho, pagamento demonstrativo, fila e histórico. |
| desktop/storage.py | Persistência SQLite, reserva provisória, outbox, reconciliação de catálogo. |
| desktop/client.py | Transporte HTTPS/JSON e autenticação Bearer, sem redirecionamentos. |
| desktop/tests.py | Seis testes locais, incluindo rede simulada, perda de confirmação, conflitos, identidade. |
| backend/sync/models.py | SyncDevice e OfflineSubmission (origem e hash do envio aceito). |
| backend/sync/services.py | Validação, autorização, transação, reuso de checkout_pos. |
| backend/sync/views.py e urls.py | API versionada e respostas 200, 400, 401, 409, 413, 415. |
| backend/sync/management/commands/ | Provisionar e revogar credencial de dispositivo por administrador técnico. |
| backend/sync/tests.py | Testes da API e integração HTTP real com processo desktop/SQLite. |
| .github/workflows/django-postgres.yml | CI PostgreSQL + suíte desktop. |

## Roteiro completo de instalação no WSL

Somente banco descartável de desenvolvimento, sem dados reais. Se existir banco importante, backup e restauração validados antes de migrar.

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
```

Para criar uma base fictícia nova, seguir docs/10_dashboard_demo.md. O comando de seed não deve ser usado em uma base existente. Entrar no painel web como operador, abrir um caixa na filial. Consultar o slug de filial e nome de usuário exibidos pela demo.

Provisionar credencial na máquina administradora, substituindo os valores de exemplo pelos valores reais da DEMO (não é uma rota pública):

```bash
python manage.py create_sync_device --store demo-centro --operator demo_caixa --label "Terminal 01"
```

Guardar a credencial com segurança, nunca publicar em GitHub ou capturas. Não use o token como senha de usuário. A saída informa o UUID do dispositivo e o token. Em outro terminal, executar `python manage.py runserver 127.0.0.1:8000` no backend para demo local.

A partir da raiz do repositório, abrir com Python 3.12 e Tk instalado:

```bash
python -m unittest desktop.tests -v
python -m desktop.app
```

No Ubuntu/WSL, se Tk não estiver instalado: `sudo apt install python3-tk`. A janela exige WSLg/ambiente gráfico ou Python no Windows com Tcl/Tk. No Windows PowerShell, na raiz da cópia do projeto, `py -3.12 -m desktop.app`. Servidor e desktop devem conseguir alcançar o mesmo localhost (no WSL/Windows, verificar configuração de rede). Não exponha runserver à internet.

Por padrão o SQLite é criado em ~/.kibarato/erp.sqlite3; para outro terminal ou uma demonstração separada, use `python -m desktop.app --db ./demo-terminal.sqlite3`. Um banco existente não pode ser vinculado a outro dispositivo ou origem. Nunca coloque arquivos de dados reais no Git.

## Roteiro da demonstração

1. No ERP, informar servidor http://127.0.0.1:8000 e token; clicar Sincronizar. A filial, operador, caixa, estoque e data de captura aparecem.
2. Desligar o servidor de demonstração. Buscar o produto, adicionar quantidade, registrar venda com pagamento hipotético. Conferir status Pendente e saldo local reduzido. Fechar e reabrir o app para mostrar persistência.
3. Ligar o servidor de novo, manter o mesmo caixa aberto, informar token e sincronizar. O pedido aparece na gestão web; a fila passa para Sincronizada e o saldo central diminui uma única vez.
4. Criar nova venda offline, alterar o preço unitário no painel central, reconectar. O sistema registra Conflito e não altera estoque/pedido central. Fazer revisão humana; botão Reenviar conflitos só reenvia o conteúdo original, sem ajustar preço nem trocar caixa. Se não for possível sanar, preservar dados e encaminhar para resolução manual.
5. Revogar dispositivo com `python manage.py revoke_sync_device UUID-DO-DISPOSITIVO`. Uma sincronização futura é negada; vendas pendentes não são apagadas. Rotação/migração do banco local requer procedimento supervisionado ainda pendente.

## Entrevista

**Why SQLite for the desktop and PostgreSQL for the server?** SQLite supports durable local transactions with minimal dependencies; PostgreSQL is the centralized authority for concurrent writes and integrity.

**What happens if a response is lost?** I keep the original UUID and resend the same payload. The server checks both identity and content, returning the existing order instead of creating a duplicate.

**How do you handle offline inventory conflicts?** I reserve stock locally using the last snapshot, but never treat the local balance as globally authoritative. The server rechecks prices and stock in a transaction; conflicts stop the queue for human review.

**How do you secure the sync API?** I bind revocable device credentials to an operator and store, hash tokens at rest and revalidate authorization on each request. TLS is required outside development. The client rejects redirects.

## Limitações de produção (explícitas)

- Interface desktop de vendas e consultas, sem compras, contabilidade, relatórios completos, administração offline, cadastro local de produtos ou abertura/fechamento offline. O caixa deve permanecer aberto até concluir a fila.
- Não há NFC-e de contingência, impressora fiscal, TEF, recebimento Pix, emissão fiscal, regime especial Roraima ou homologação.
- O cache não garante estoque global; offline não autoriza cumprir pedidos reais. Conflito não é resolvido automaticamente; recuperação supervisionada, estornos e conciliação são pendentes.
- SQLite não está criptografado. Proteção do endpoint/disco, autenticação local, instalação assinada, rate limit, rotação de tokens e monitoramento são requisitos para produção. Não use em máquinas compartilhadas sem controles.
- Sincronização manual por lote de até 100 envios; não há serviço automático em segundo plano. O app usa thread para não bloquear a GUI durante HTTP. GUI precisa de teste visual em máquina gráfica e hardware real.
- Não feche o caixa central enquanto houver lançamentos locais pendentes. O servidor não consegue saber que existem vendas ainda desconectadas. Backup/restore e recuperação de dispositivo serão próximos passos.
