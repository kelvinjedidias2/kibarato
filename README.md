# KI BARATO

Plataforma demonstrativa de gestão de redes de supermercados, desenvolvida em Python/Django, PostgreSQL e HTML/CSS/JavaScript.

## Estado da branch review/multiloja

- Administração de filiais e acesso por papel, com isolamento.
- Catálogo e carrinho web, pedidos transacionais e histórico de estoque.
- Painel de vendas e dados fictícios para demonstração.
- Base fiscal versionada para a transição de 2027 e captura de inventário.
- PDV online demonstrativo: sessão de caixa, venda, pagamento manual, troco e fechamento.

- ERP desktop Tkinter com catálogo SQLite e fila de vendas offline.
- Sincronização inicial autenticada com confirmação idempotente e conflitos preservados.
- Backup verificável e recuperação em destinos novos (PostgreSQL e SQLite), revisão de configuração e dependências.

O projeto está em desenvolvimento. Não é certificado para operação fiscal real; pagamentos, NF-e/NFC-e, resolução de conflitos assistida e controles de produção ainda são etapas futuras.

## Documentação técnica

- [Plano multiloja](docs/05_plano_multiloja.md)
- [Guia multiloja](docs/06_guia_multiloja.md)
- [Gestão e estoque](docs/08_gestao_e_estoque.md)
- [Carrinho e pedidos](docs/09_carrinho_pedidos.md)
- [Painel e demonstração](docs/10_dashboard_demo.md)
- [Base fiscal 2027](docs/11_modulo_fiscal_2027.md)
- [Inventário de transição](docs/12_inventario_transicao.md)
- [PDV e caixa](docs/13_pdv_caixa.md)
- [ERP desktop e sincronização](docs/14_erp_offline_sync.md)
- [Backup, recuperação e segurança](docs/15_backup_recuperacao_seguranca.md)

O workflow GitHub Actions aplica migrações e executa os testes em PostgreSQL 17 e os testes do cliente SQLite. As notas didáticas foram desenvolvidas com assistência de IA para estudo, revisão e reprodução.
