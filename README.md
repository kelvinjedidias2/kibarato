# KI BARATO

Plataforma demonstrativa de gestão de redes de supermercados, desenvolvida em Python/Django, PostgreSQL e HTML/CSS/JavaScript.

[English version](README.en.md) · [Instalação e demonstração](docs/16_instalacao_demonstracao.md) · [Portfólio e entrevistas](docs/18_portfolio_entrevistas.md)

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

## Comece aqui

1. [Instalação local e roteiro de demonstração](docs/16_instalacao_demonstracao.md): PostgreSQL, Docker, dados fictícios e GUI offline.
2. [Arquitetura atual e diagramas](docs/17_arquitetura_atual.md): componentes, modelo de dados e fluxo de sincronização.
3. [Portfólio e perguntas de entrevista PT/EN](docs/18_portfolio_entrevistas.md): decisões, Git/GitHub e exercícios.
4. [Aceite, evidências, custos e próximos passos](docs/19_aceite_mvp.md): relatório atualizado e limites.

**Evidência de 28/12/2026:** [CI PostgreSQL 17](https://github.com/kelvinjedidias2/kibarato/actions/runs/52391869829) com 105 testes aprovados e ensaio real de recuperação de 31 tabelas em banco novo. **Atualização 29/12:** [CI final](https://github.com/kelvinjedidias2/kibarato/actions/runs/52613552344), 107 testes aprovados, 16 capturas reais de Chromium e Tkinter em Xvfb; [galeria](docs/evidencias/2026-12-29/README.md). Hardware/Windows real ainda requer teste.

- [Validação final e publicação do MVP](docs/20_validacao_e_release.md): roteiro de aceite de 29/12 e evidências.

## Documentação técnica por etapa

As notas abaixo são registros históricos do incremento em que foram escritas. Para estado atual, use o guia de aceite acima.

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

O workflow GitHub Actions aplica migrações e executa os testes em PostgreSQL 17 e os testes do cliente SQLite, backup local e ensaio de recuperação PostgreSQL. As notas didáticas foram desenvolvidas com assistência de IA para estudo, revisão e reprodução.
