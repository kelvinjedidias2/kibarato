# KI BARATO — validação final e release v1.0.0-MVP

Data de trabalho: 29/12/2026 (Boa Vista/RR). Notas de estudo em primeira pessoa, desenvolvidas com assistência de IA. A versão é demonstrativa, não um sistema fiscal homologado ou pronto para vendas reais.

## 1. Controle de mudanças

Antes de testar, conferi a árvore publicada na branch review/multiloja no commit 3590fe7dd34512f8607f8409baaf3bd91b80d53e. Os 156 arquivos locais correspondiam aos blobs do GitHub. A main permaneceu no commit 6ebb828249a2744086761f06a3a9fe8eb9cb5993. Trabalhei em cópia separada e não fiz merge, reset, force push ou alteração de dados reais.

O primeiro commit de testes [c7d0c7d](https://github.com/kelvinjedidias2/kibarato/commit/c7d0c7dee0176163bb0fb5e4d1693fdc149fe6cd) acrescenta:

| Arquivo | Finalidade |
|---|---|
| qa/web_smoke.py | Teste de aceitação com Chromium/Playwright, servidor Django real e base de teste descartável. |
| desktop/gui_smoke.py | Teste de janela Tkinter, botões, venda, reinício e fila em Xvfb; transporte simulado explicitamente. |
| .github/workflows/django-postgres.yml | Etapas de aceite visual, artefato temporário de capturas, além dos testes existentes. |
| .gitignore | Evitar versionar imagens locais de QA. |

O código dos módulos de negócio e as migrations anteriores permanecem os mesmos. Testes gráficos não substituem testes unitários de regras, integração HTTP ou concorrência em PostgreSQL.

## 2. Reproduzir o aceite

No computador local, em ambiente de teste isolado, siga [instalação](16_instalacao_demonstracao.md). Para a suite de interface, instalo as ferramentas **apenas no ambiente de desenvolvimento**:

```bash
python -m pip install -r backend/requirements.txt
python -m pip install playwright Pillow
python -m playwright install chromium
PYTHONPATH=.:backend QA_SCREENSHOTS=./qa-screenshots python backend/manage.py test qa.web_smoke -v 2
```

A variável CHROMIUM_EXECUTABLE pode apontar a um Chromium de sistema funcional. Para executar a GUI Tkinter em ambiente gráfico Linux com Xvfb, Tcl/Tk e xauth instalados:

```bash
QA_SCREENSHOTS=./qa-screenshots xvfb-run -a -s "-screen 0 1280x900x24" python -m unittest desktop.gui_smoke -v
```

No computador gráfico, também posso executar o teste GUI sem o prefixo xvfb-run. A CI reutiliza o Chrome/Chromium e o Xvfb do runner quando disponíveis e instala apenas o necessário. A CI cria PostgreSQL 17 temporário, executa o teste web com base de teste e o desktop com SQLite temporário. Não usa senhas da empresa e não manda vendas reais.

## 3. Critérios

| Jornada | Resultado esperado |
|---|---|
| Catálogo público, carrinho, pedido | Compra 1 unidade, recibo não fiscal, saldo reduzido uma vez. |
| PDV | Caixa de R$50, venda 2 unidades de R$25,90, recebido R$60, troco R$8,20, saldo central reduzido. |
| Fechamento | R$101,80 esperados e contados, diferença R$0. |
| Gestão | Dono vê Centro/Bairro, estoque e pedidos; gerente Centro não vê Bairro, outra rede não vê Centro; caixa sem indicadores financeiros. |
| Fiscal | Consulta contexto/versões, captura inventário, exportação CSV sem valor fiscal. |
| Responsividade | Painel proprietário em viewport 390x844 sem rolagem horizontal; não implica que todas as páginas foram testadas em todos os aparelhos. |
| Tkinter | Janela real, botões e campos acessíveis, carrinho, registro local, reabertura e reenvio sem duplicidade; transporte simulado. |
| Sincronização HTTP real | Suite Django existente testa transporte real com SQLite e PostgreSQL, separadamente da interface. |
| Backup | Ensaio da CI restaura PostgreSQL em destino novo e compara 31 tabelas; origem preservada. |
| Segurança | Testes de permissão, concorrência, configurações e revogação; não equivalem a auditoria independente. |

Capturas do teste web: home, catálogo, carrinho, pedido, venda PDV, recibo, painel, estoque, pedidos, funcionários, fiscal, inventário, painel mobile, fechamento. Capturas de GUI: venda e fila. A execução automatizada gera evidência, não certificação visual subjetiva.

## 4. Evidência e limitações

- [CI anterior, 28/12](https://github.com/kelvinjedidias2/kibarato/actions/runs/52410551921): sucesso com documentação e versão funcional.
- [CI de aceite visual, 29/12](https://github.com/kelvinjedidias2/kibarato/actions/runs/52612268601): consulto status, etapas e artefato kibarato-aceite-visual quando disponível.
- [Primeira tentativa com ambiente gráfico pronto](https://github.com/kelvinjedidias2/kibarato/actions/runs/52612873118): quatro capturas geradas, mas o teste parou na consulta ORM feita na mesma thread do Playwright (SynchronousOnlyOperation). Corrigi o teste para consultar em uma thread síncrona independente, sem desativar a proteção do Django. A lógica comercial não estava em falha.
- [Segunda tentativa](https://github.com/kelvinjedidias2/kibarato/actions/runs/52613163021): o pedido web e a consulta de saldo avançaram. O teste esperava erroneamente um link após abertura de caixa; a view real redireciona diretamente ao formulário de venda. Corrigi a expectativa, sem modificar o PDV.
- Local de 29/12: Django check sem problemas; migrations sem alterações. SQLite executou 93 casos, 91 aprovados e 2 pulados por exigirem PostgreSQL; 12/12 testes desktop e backup aprovados.
- O Chromium do executor local estava sem binário instalado e o download externo do navegador foi bloqueado. Também não havia display/Xvfb local. Por isso a renderização passou a depender do runner do GitHub; não alego validação visual local.

### Resultado final: aprovado

[Execução 52613552344](https://github.com/kelvinjedidias2/kibarato/actions/runs/52613552344), commit [29d2730](https://github.com/kelvinjedidias2/kibarato/commit/29d2730a1e2bdcf48d1ecee2e83aaaa4a80102d3), concluída com sucesso em 29/12/2026. Evidências do log:

- Django + PostgreSQL 17: 93 testes aprovados.
- Desktop SQLite: 6 testes aprovados.
- Backup SQLite: 6 testes aprovados.
- Aceite real no Chromium: 1 jornada com 14 telas, pedidos, PDV, estoque, fiscal, isolamento e painel mobile.
- Aceite Tkinter real em Xvfb: 1 jornada com janela, widgets, venda local, reinício, fila e retry; transporte simulado.
- **107 testes automatizados aprovados**, além do ensaio PostgreSQL que comparou 31 tabelas em destino novo (origem intacta).
- 16 capturas geradas e inspecionadas: [galeria permanente](evidencias/2026-12-29/README.md), [artefato original da CI](https://github.com/kelvinjedidias2/kibarato/actions/runs/52613552344/artifacts/18184111198) (temporário).

A revisão visual mostrou que catálogo, carrinho, pedidos, estoque e funcionários são interfaces HTML básicas; painel, PDV e fiscal têm layout estilizado. A GUI desktop é funcional e simples; o painel mobile passou a verificação de largura de 390 px (o botão Criar filial quebra em duas linhas). Não é um redesign nem uma certificação de UX. Valores/datas nos exemplos usam parcialmente formatação internacional; localização completa PT-BR está pendente. Não houve teste em todos os tamanhos, hardware ou navegadores.

Permanecem pendentes testes com Windows/WSLg, impressora, leitor, balança e outros periféricos reais, acessibilidade ampla, carga, pagamentos, regras fiscais/homologação, restauração em produção e controles operacionais descritos no [aceite](19_aceite_mvp.md).

## 5. Publicação de versão

1. Verifico o diff e a CI do commit candidato. O histórico é real e nenhum commit retroativo é criado.
2. Com autorização do proprietário, no GitHub abro Releases > Draft a new release.
3. Seleciono o destino review/multiloja (não main), a tag nova v1.0.0-MVP e o título. Confiro o SHA antes de publicar.
4. Marco **Pre-release**, pois a versão é destinada a estudo e apresentação, sem uso fiscal/comercial real.
5. Confiro a release publicada, seu commit/tag e a main. Para instalar, uso o código obtido na release e o [guia de instalação](16_instalacao_demonstracao.md).

No Git, a tag nomeia uma revisão exata; a release reúne descrição e arquivos de código-fonte. Não são um deploy, uma hospedagem pública, nem um instalador Windows. A branch continua evoluindo sem mover a tag. Se uma correção posterior for necessária, preparo nova versão e não altero a tag publicada.

## 6. Como defender em entrevista

**Por que teste visual se já tenho testes de backend?** O teste de API não prova que um formulário carrega, que o JavaScript calcula o troco ou que o operador consegue usar o botão; testo a interface real com dados descartáveis.

**Why use a pre-release?** The release is a reproducible portfolio milestone; it does not claim regulatory certification, hardware validation or production readiness.

**How did you preserve the existing project?** I checked the existing Git tree, applied additive changes on a review branch, and verified CI before tagging the intended revision. I avoided rewriting history and never used commercial data.
