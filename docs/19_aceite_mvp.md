# Aceite do MVP — 28/12/2026

## Evidência verificável

Branch de revisão: [review/multiloja](https://github.com/kelvinjedidias2/kibarato/tree/review/multiloja). Baseline funcional revisada: [759c0ed](https://github.com/kelvinjedidias2/kibarato/commit/759c0ed7f7eeaa59d7f8ff96fb467cbb14739d91). A documentação posterior não altera lógica do aplicativo.

[Execução GitHub Actions 52391869829](https://github.com/kelvinjedidias2/kibarato/actions/runs/52391869829) concluída com sucesso. Evidência conferida dos logs:

| Etapa | Resultado |
|---|---|
| Django system check | 0 problemas |
| makemigrations --check --dry-run | No changes detected |
| migrate | Sucesso |
| Django com PostgreSQL 17 (incl. concorrência e comunicação HTTP do ERP) | 93 testes |
| desktop.tests | 6 testes |
| ops.tests | 6 testes |
| Total de testes executados/aprovados | 105 |
| Ensaio real PostgreSQL | 31 tabelas comparadas, inclusive venda offline, estoque, caixa e fiscal; origem intacta |

Não é cobertura percentual, nem prova de todos os cenários. Não rodamos auditoria independente, teste de volume ou GUI visual real.

## Estado por área

| Área | Estado no MVP | Gate pendente antes de piloto |
|---|---|---|
| Multiloja | Gestão, papéis, ofertas, isolamento por aplicação e testes | RLS/estratégia de catálogo privado, revisão de admins e LGPD |
| E-commerce | Catálogo/carrinho/pedido demonstrativo | Pagamento real, fulfillment, devoluções |
| Estoque | Movimento/ajuste, saldo central compartilhado e transações | Compras, inventário operacional, transferências, estornos |
| PDV | Caixa, múltiplos itens, dinheiro/troco e Pix/cartão manual | TEF/Pix conciliado, periféricos, sangria, suprimento, múltiplos meios, recibos fiscais |
| ERP desktop | Cache, fila SQLite e API idempotente testados | Teste GUI real, autenticação local, resolução assistida, quotas, sincronização automática |
| Reforma 2027 | Base versionada, contexto, inventário de transição e simulação restrita | Enquadramento regional RR/Suframa, Simples, ICMS/ST, IS, créditos, NF-e/NFC-e homologadas |
| Backup | CLI PostgreSQL/SQLite, verificação e restauração isolada CI | Agendamento, criptografia externa, cópias fora do host, monitoramento e RTO medido |
| Segurança | Testes acesso/CSRF, proteção de configuração, headers, hashes, revogação e dependências | TLS ambiente real, rate limit, MFA, privilégio mínimo, revisão independente |

## Histórico real (datas locais Boa Vista, UTC-4)

Não modificar o histórico para aparentar dias de atividade. Referências aos commits efetivamente publicados, com data convertida de UTC.

| Data | Commit | Incremento |
|---|---|---|
| 18/06/2026 | [6ebb828](https://github.com/kelvinjedidias2/kibarato/commit/6ebb828249a2744086761f06a3a9fe8eb9cb5993) | Interface original (main preservada). |
| 18/12 | [e3e9744](https://github.com/kelvinjedidias2/kibarato/commit/e3e9744bf1b91e8971dfcff6250dcc22dcb23dac), [1a78d6b](https://github.com/kelvinjedidias2/kibarato/commit/1a78d6b3d9ed7e41fa58f7d524884da109f20262), [bb3a811](https://github.com/kelvinjedidias2/kibarato/commit/bb3a81120ddb64825118450b5cbd1627dbf00906) | Multiloja, catálogo, PostgreSQL/importação. |
| 21/12 | [44a27c7](https://github.com/kelvinjedidias2/kibarato/commit/44a27c786234203e7900e6807836d56f94a9d212), [d1ee2b0](https://github.com/kelvinjedidias2/kibarato/commit/d1ee2b0c7d12330ee68604d7ee4a95644c9de58c), [e68d444](https://github.com/kelvinjedidias2/kibarato/commit/e68d44497a75a4ec21fe6659fbe1de3a741cbd13) | Funcionários, estoque, carrinho, CI, painel. |
| 21/12 | [2d2662f](https://github.com/kelvinjedidias2/kibarato/commit/2d2662fc3b4418cb3224badf30bc992f7714ca22), [ed3fd89](https://github.com/kelvinjedidias2/kibarato/commit/ed3fd892de5571c23caa6ec9808a7944d7dcc872) | Base fiscal e inventário. |
| 26/12 | [fad26ab](https://github.com/kelvinjedidias2/kibarato/commit/fad26aba300714b4aea62c9b80a7ac605279877b) | PDV. |
| 28/12 | [0fb5305](https://github.com/kelvinjedidias2/kibarato/commit/0fb53058b978f1ce6ac2f1db5c282d560834f1c9) | ERP desktop e sync. |
| 28/12 | [759c0ed](https://github.com/kelvinjedidias2/kibarato/commit/759c0ed7f7eeaa59d7f8ff96fb467cbb14739d91) | Backup, recuperação e segurança. |

## Estimativa de infraestrutura

Faixas de planejamento, não cotação nem contratação. Premissa demo: computador existente, <1 GB de dados fictícios, baixa concorrência, uma central e terminais locais. Piloto hipotético: 2 filiais, 1–2 terminais por filial, até 500 pedidos/dia como hipótese a medir.

- Local: R$0 incremental de licença/hospedagem, sem contar energia, internet e hardware existentes.
- Hospedagem gratuita: R$0 se couber nos limites; cold start/limites/sem SLA, armazenamento e backup devem ser planejados. Não usar dados reais.
- VPS de demonstração: cerca de R$52–98/mês, hipótese de 8–15 EUR a R$6,50/EUR (conversão ilustrativa histórica, não cotação atual); inclui margem básica de infraestrutura, não suporte.
- Piloto pago: orçamento inicial R$120–360/mês para app/DB/backup simples, ou R$300–720 com componentes separados. São estimativas, não garantias de capacidade/segurança; não incluem hardware, suporte, domínio, serviços fiscais, impostos, processamento de pagamentos ou contingência.
- Ver [premissas e fontes do plano original](05_plano_multiloja.md). Revalidar preços, região, SLA e limites antes de comprar. Recomendo demo local sem novos gastos.

## 29/12 — janela pretendida de aceite, não promessa

1. Verificar CI do commit documental sem regressão e main preservada.
2. Executar guia de instalação no equipamento de apresentação.
3. Rodar checklist de papéis, web, PDV, offline/reinício/retry e recuperação em dados fictícios.
4. Registrar screenshots reais sem segredos, evidência de GUI e vídeo curto; se falhar, registrar o erro e limitar a apresentação.
5. Classificar regressões bloqueantes (perda de dados, vazamento, venda duplicada) e corrigir/retestar antes de marcar versão.
6. Com aprovação, identificar versão demonstrativa via tag/pré-release se disponível; não equivale a deploy ou lançamento comercial.

A release final, publicação de hospedagem, merge em main e teste visual presencial não são afirmados neste documento. O objetivo é uma demonstração tecnicamente defensável, não operar caixa real em 2027 imediatamente.
