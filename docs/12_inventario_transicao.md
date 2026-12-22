# Inventário de transição — 21/12/2026

Notas didáticas em primeira pessoa, elaboradas com assistência de IA para estudo e revisão.

## Problema de negócio

Quero entregar ao contador um registro reproduzível dos saldos. O art. 381 da LC 214/2025 prevê crédito presumido de CBS sobre determinados bens em estoque em 1/1/2027, quando satisfeitos os requisitos legais. Não posso inferir elegibilidade sem as notas de entrada, o regime, a origem e a valoração. Fonte: https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214compilado.htm

## Solução implementada

- Criei duas tabelas: cabeçalho da captura por filial, com data UTC, data local se conhecida, CNPJ e responsável; linhas com quantidade sistêmica, nome, oferta, situação ativa e NCM vigente (se cadastrado).
- Não aceito data fornecida pelo cliente. Uma captura em dezembro não representa o estoque de 1/1/2027. Agendar e reconciliar a contagem no momento correto será tarefa operacional.
- Incluí ofertas inativas: um produto não vendido pelo catálogo ainda pode estar fisicamente em estoque.
- Dentro de uma transação, bloqueio a filial e suas ofertas. A movimentação de estoque e o checkout usam ordem de bloqueio compatível. Assim evito misturar saldos anteriores e posteriores de uma venda concorrente pelos fluxos normais. A serialização por filial é conservadora e reduz paralelismo; revisar com testes de carga para alta escala.
- Salvei cópias dos valores em vez de recalcular o arquivo com o estado atual. Não ofereço edição/exclusão pela interface; isso não equivale a armazenamento inviolável.
- Exportei CSV com isolamento por proprietário e proteção contra fórmulas no campo de nome. Custos e documentos de entrada ficam vazios; **não concedo crédito nem calculo valores legais**. O arquivo contém dados internos: não publique inventários reais no GitHub.
- A contagem física, notas/XML de compra, unidade comercial, método legal de valoração e revisão contábil ainda são necessários. Não é arquivo SPED nem obrigação acessória homologada.

## Testar no ambiente descartável

1. Aplicar migrações depois de revisar o plano.
2. Entrar como proprietário, selecionar uma filial em /gestao/, abrir Fiscal > Inventário de transição.
3. Registrar saldo atual; baixar o CSV. Movimentar estoque e baixar a captura anterior: seu saldo permanece inalterado.
4. Tentar abrir a URL com usuário de outra rede ou gerente sem acesso fiscal: o servidor deve negar, mesmo conhecendo o identificador.
5. Rodar `python manage.py test fiscal` no diretório backend; depois executar a suíte toda e verificar a CI PostgreSQL.

## Entrevista

**Por que separar captura de saldo?** Porque inventário é um fato temporal, e o saldo corrente muda a cada venda. Copiar apenas valores essenciais permite reconstruir o registro sem falsificar o passado.

**Por que uma transação?** O cabeçalho e todas as linhas devem existir juntos ou nenhum deles existir. A ordem de locks reduz deadlocks.

**Qual o limite?** Meu CSV é uma ferramenta preparatória para conferência. Não determina crédito, não resolve ICMS/ST ou regimes especiais e não substitui software fiscal homologado.
