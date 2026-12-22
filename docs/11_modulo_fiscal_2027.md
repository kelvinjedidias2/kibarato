# Reforma Tributária 2027 — base fiscal do KI BARATO

**Data de pesquisa e implementação: 21/12/2026.** Projeto desenvolvido com assistência de IA; estas notas em primeira pessoa são material de estudo para revisar, reproduzir e defender as decisões em entrevista. Não são uma declaração de autoria manual de cada linha, nem parecer tributário.

## Por que decidi criar um app fiscal?

Quero que a plataforma atenda redes de supermercados no Brasil. Em vez de adicionar um campo de imposto fixo ao Product, separei o domínio fiscal: a operação depende do estabelecimento, do regime, da classificação, da data e de particularidades regionais. Um produto pode ter a mesma descrição comercial em duas filiais, mas o enquadramento da operação pode ser diferente. Meu sistema deve preservar a informação usada na data da venda.

## Pesquisa de referência

- EC 132/2023 e LC 214/2025 (texto atualizado, inclusive LC 227/2026): https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214compilado.htm
- Receita/Ministério da Fazenda, cartilha de dezembro de 2026: https://www.gov.br/fazenda/pt-br/assuntos/noticias/2026/dezembro/cartilha-da-receita-federal-tira-duvidas-sobre-a-cbs-e-desmonta-boatos-sobre-a-reforma-tributaria/
- Reforma do consumo e transição: https://www.gov.br/receitafederal/pt-br/acesso-a-informacao/acoes-e-programas/reforma-tributaria-do-consumo/entenda
- Art. 125 e Anexo I: alimentos legalmente classificados com alíquota zero; arts. 135 e 136 e anexos VII/VIII: redução de 60% para itens elegíveis. Não classificar por nome do produto.
- Referência geral 2027: CBS 10,4%; IBS 0,1% (0,05 estadual + 0,05 municipal). ICMS/ISS permanecem em 2027; PIS/Cofins são substituídos pela CBS. Não aplicar a referência regular automaticamente ao Simples, nem somar percentuais aos preços atuais.
- Imposto Seletivo: início em 2/2/2027 conforme cartilha atualizada; não calculado nesta fase.
- Simples Nacional: opção de IBS/CBS pelo regime regular é distinta da opção pelo Simples; https://www.gov.br/receitafederal/pt-br/assuntos/noticias/2026/setembro/simples-nacional-2027-entenda-os-novos-prazos-e-faca-sua-escolha-com-consciencia-e-tranquilidade/
- Áreas de Livre Comércio: LC 214, arts. 458–460; inscrição Suframa e requisitos do benefício. Boa Vista/Bonfim: https://www.gov.br/suframa/pt-br/assuntos/invest-pt/alc
- CNPJ alfanumérico: https://www.gov.br/receitafederal/pt-br/acesso-a-informacao/acoes-e-programas/programas-e-atividades/cnpj-alfanumerico/cnpj-alfa ; algoritmo oficial: https://www.gov.br/receitafederal/pt-br/centrais-de-conteudo/publicacoes/documentos-tecnicos/cnpj/manual-dv-cnpj.pdf
- Portal NF-e: NT 2025.002 v1.61 publicada em 9/12/26 e tabelas oficiais cClassTrib: https://www.nfe.fazenda.gov.br/portal/principal.aspx. Leiautes e regras são atualizáveis e precisam de verificação na data de implantação.
- Art. 381: crédito presumido de estoque em 1/1/27 somente nas hipóteses legais. Não automatizar crédito sem documentação de entrada e conferência.

A referência de 2027 é um exemplo controlado para regime regular, limitada a 2027. A legislação pode mudar. O cálculo real exige validação profissional, base correta, operação, classificação, créditos, tratamento regional, ICMS/ST e demais tributos, e integração fiscal homologada.

## Estrutura de arquivos e decisões

| Arquivo | O que fiz e por quê |
|---|---|
| fiscal/validators.py | Normalizei CNPJ como texto de 14 caracteres e validei DV com módulo 11, inclusive letras (ASCII - 48), sem presumir inscrição ativa. Validei fuso IANA. |
| fiscal/models.py | Separei identidade por filial, versões de regime, classificações por oferta e referência de alíquotas. ForeignKey/OneToOneField e constraints protegem relações e duplicidade. |
| fiscal/migrations/0001_initial.py | Criei tabelas novas, sem apagar ou renomear tabelas antigas. |
| fiscal/migrations/0002_reference_2027.py | Registrei somente a referência oficial de 2027 com início/fim e fonte; não chutei alíquotas de 2028. |
| fiscal/services.py | Escolhi a versão vigente por data. Simulação usa Decimal e arredondamento por tributo; requer base explícita e revisão informada. Bloqueio conservador de RR/ALC, regimes especiais, Simples no DAS, classificação pendente e data sem referência. |
| fiscal/forms.py / views.py / urls.py | Django ModelForms, CSRF, autorização do proprietário e o escopo por filial antes da consulta de ID. Funcionários não alteram configuração tributária. |
| fiscal/templates/fiscal/ | Interface de cadastro, versões, simulador e histórico de pedido, com aviso explícito de demonstração. |
| orders/services.py | Capturei contexto fiscal e classificação na transação de venda, sem inserir cálculo fiscal nos totais nem alterar regras de estoque e idempotência. |
| fiscal/tests.py | Testei CNPJ, vigências, alíquotas, regras recusadas, acesso entre redes, CSRF, snapshot e virada de ano no fuso local. |

## Como funciona a vigência

```python
queryset.filter(valid_from__lte=day).order_by("-valid_from").first()
```
Seleciono a versão mais recente que já estava vigente na data da operação, não a última cadastrada. As versões só são adicionadas pela interface com data posterior à última. Travo a filial antes de inserir para evitar disputa entre dois gestores. Correções retroativas e vigências no mesmo dia exigirão processo auditado futuro.

Uma venda registra a configuração como JSON independente das tabelas mutáveis: identidade, regime, referência e classificação item a item. Não altero pedidos anteriores; eles não ganham dados fiscais inventados. O snapshot não é nota, apuração, nem garantia de imutabilidade física do banco: a aplicação não tem rota de edição, mas administradores de banco ainda podem alterar dados. Em produção será necessário controle adicional de auditoria e retenção.

## Como simular

Em ambiente fictício (não cadastro de empresa real):

1. Entre como proprietário em /gestao/, clique Fiscal da filial.
2. Cadastre identidade, CNPJ válido de teste (o exemplo oficial do algoritmo é 12.ABC.345/01DE-35), UF, município IBGE e fuso. Não usar CNPJ real no portfólio.
3. Cadastre versão do regime com vigência em 01/01/2027 e fonte. Em cenário didático de regime regular fora de RR, marque revisão para simulação.
4. Cadastre classificação de oferta; NCM 8 dígitos, CST 3, cClassTrib 6. **Consulte as tabelas oficiais e contador:** a validação de formato e prefixo não garante existência ou aplicabilidade do código. Não publicar classificação fiscal inventada.
5. Clique Simular e informe a data, a base de cálculo explícita de exemplo R$100,00. Para referência padrão, resultado parcial 10,40 CBS + 0,05 IBS estadual + 0,05 IBS municipal = 10,50. Redução de 60%: 4,20; zero: 0. Estes números não incluem ICMS, IS, créditos, base legal definida pelo sistema nem recolhimento.
6. Para RR, Simples no DAS ou benefício especial, a simulação numérica é recusada até implementar regras específicas. A intenção é evitar estimativa enganosa, não excluir o mercado regional.
7. Faça compra demonstrativa: a venda e o estoque continuam funcionando mesmo sem cadastro fiscal. O contexto sempre fica pendente de validação e pode ser consultado pelo proprietário.

## Git e testes (comandos equivalentes)

```bash
git fetch origin
git switch review/multiloja
git pull --ff-only origin review/multiloja
cd backend
python manage.py check
python manage.py migrate --plan
# Faça backup antes de migrar qualquer ambiente que contenha dados.
python manage.py migrate
python manage.py test -v 2
python manage.py makemigrations --check --dry-run
```
O check valida a configuração, migrate atualiza o esquema via migrations, test usa banco isolado e makemigrations --check evita alterações sem migrations. O workflow já existente testa PostgreSQL 17. Resultado local: 63 aprovados em SQLite e 1 ignorado por exigir PostgreSQL. O resultado remoto ainda será confirmado após a publicação.

## Como defender em entrevista

- **Por que um módulo separado?** Separação de responsabilidades e domínio fiscal versionado, podendo evoluir sem reescrever estoque.
- **Por que Decimal?** Dinheiro exige precisão; float pode introduzir erros de representação binária.
- **Por que uma vigência e snapshot?** Reprodutibilidade das informações registradas no momento da venda, mesmo após alteração de regra.
- **Por que CNPJ CharField?** Preserva letras e zeros, além de validar dígitos verificadores.
- **Por que não calcular tudo sozinho?** Leis, NF-e/NFC-e, contingência, bases, exceções e créditos exigem fontes oficiais, atualização e validação contábil. Minha arquitetura impede confundir uma simulação com obrigação fiscal.
- **Como evitar vazamento multiempresa?** Autorizo a filial no servidor e filtro a oferta/pedido dentro dela. Testes usam outra rede para tentar acesso e adulteração. Não confio no ID recebido do navegador.

## Limites e próximos passos

Não implementado: emissão NF-e/NFC-e, XML assinado/certificado e CSC, integração homologada SEFAZ, contingência fiscal, classificação automática NCM/cClassTrib, ICMS/ST, IS, créditos e apuração assistida, Simples no DAS, ALC/Suframa, compras reais, devoluções e exportação contábil oficial. O próximo módulo deve preservar as vendas e construir a integração fiscal a partir de provedor ou biblioteca validada, por estabelecimento, respeitando os leiautes vigentes. O PDV offline não poderá ser considerado emissor fiscal até essa homologação.
