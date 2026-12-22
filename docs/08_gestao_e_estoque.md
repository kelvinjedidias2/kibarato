# 21/12/2026 — Gestão de funcionários, ofertas e estoque

A implementação amplia a branch de revisão sem alterar a main. O cadastro de produtos-base ainda é do admin técnico. O dono pode criar contas de funcionários (sem privilégios administrativos), editar a função ou revogar o vínculo; o gerente administra ofertas e estoque somente de sua loja.

## Arquivos e motivos
- stores/access.py: owned_store limita gestão de funcionários ao proprietário da rede.
- stores/forms.py: UserCreationForm do Django valida e faz hash da senha; formulários não aceitam loja, saldo nem privilégios enviados pelo navegador.
- stores/views.py: busca a loja autorizada antes do ID de um funcionário/oferta, prevenindo IDOR. POST, CSRF e mensagens de erro.
- stores/models.py: InventoryMovement registra delta, saldo após, tipo, razão, usuário e data. Restrições SQL protegem contra saldo ou movimento inválido.
- stores/services.py: transaction.atomic une saldo e histórico; select_for_update bloqueia a linha no PostgreSQL; F("stock") atualiza no banco. Falha cancela ambas as escritas.
- stores/migrations/0002 e 0003: criar tabela e importar saldo existente como movimento de abertura (sem alterar saldo). O admin passa a tratar saldo como somente leitura. O importador legado usa o mesmo serviço.
- config/settings.py: segredo literal removido; chave temporária se não houver env (somente desenvolvimento). Produção deve usar config.postgres, segredo novo e revisão de deploy. Chaves historicamente expostas não podem ser reaproveitadas.
- stores/test_management.py: 12 novos testes sobre escopo, permissões, CSRF, saldo negativo e histórico.

## Como testar em WSL2
Na raiz do repositório (sem mudanças locais não salvas):
```bash
git fetch origin
git switch review/multiloja
git pull --ff-only origin review/multiloja
cd backend
python manage.py check
python manage.py migrate --plan
# Faça backup do banco antes de migrar dados reais.
python manage.py migrate
python manage.py test -v 2
python manage.py makemigrations --check --dry-run
```
Git fetch atualiza referências; switch troca branch; pull --ff-only só avança o histórico sem merge inesperado. Migrate cria tabela e registra saldo de abertura. Test usa banco separado. Makemigrations --check verifica se há mudanças de modelo sem migration.

Resultado local em 21/12: 30 testes aprovados em SQLite. PostgreSQL 17 e corrida concorrente ainda requerem execução. A configuração é desenvolvimento; não publicar para clientes reais.

## Demonstração
Entre como dono, abra a filial, crie funcionário e atribua função. Em Estoque, crie oferta de produto previamente cadastrado, com saldo zero. Movimente +10 por entrada, -2 por avaria. Histórico exibe saldos 10 e 8. A tentativa de saída de 9 deve falhar e manter 8. Gerente de outra loja não pode acessar o formulário por URL. A edição de preço não muda estoque. Revogar vínculo bloqueia acesso mesmo com sessão aberta.
