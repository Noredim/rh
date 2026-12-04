# PRD — Plataforma Universal de Jornadas e Escalas de Trabalho

**Versão:** 1.1 — SaaS multi-tenant | **Data-base normativa:** 03/12/2026 | **Idioma:** pt-BR | **Produto:** Wars Lab (nome provisório)

## 1. Visão e objetivo

Construir uma aplicação web que permita modelar, simular, validar, dimensionar, gerar e auditar escalas de trabalho brasileiras. O núcleo deve ser um motor determinístico de regras, independente da interface e do cadastro de funcionários. O produto deve atender operações administrativas, comerciais e contínuas 24h, inclusive 12x36 diurna, noturna e mista. A conformidade é condicionada ao perfil normativo completo e homologado; nunca emitir garantia jurídica absoluta baseada apenas no nome da escala.

### Resultados esperados

- Criar e validar um modelo sem cadastrar funcionários, empresa ou CPF.
- Visualizar calendário, horas efetivas, repousos e ocorrências, inclusive fronteiras de períodos.
- Reutilizar modelos versionados para dimensionar e escalar equipes.
- Gerar escalas com cobertura operacional, descansos e restrições individuais.
- Explicar por que uma escala é inválida e o que precisa ser alterado.
- Auditar escalas existentes e simular migração 6x1 → 5x2, inclusive custo e efetivo.

## 2. Arquitetura recomendada

| Camada | Tecnologia | Justificativa |
|---|---|---|
| Backend | Python 3.12+, FastAPI, Pydantic | API tipada, OpenAPI e ecossistema de otimização |
| Motor | Python puro, OR-Tools CP-SAT | Validação determinística e geração por restrições |
| Persistência | PostgreSQL, SQLAlchemy 2, Alembic | Integridade, histórico, transações e migrations |
| Frontend | React + TypeScript + Vite | Interface modular de calendário e formulários |
| UI | Tailwind CSS, shadcn/ui, TanStack Query | Componentes acessíveis e estado remoto |
| Calendário | FullCalendar ou grade própria | Visões semanal, mensal e timeline; verificar licença dos plugins |
| Jobs | Redis + RQ | Simulações longas e otimização assíncrona |
| Testes | pytest, Hypothesis, Vitest, Playwright | Testes de regras, fronteiras, propriedades e E2E |
| Deploy | Docker Compose, Nginx | Desenvolvimento e implantação reproduzíveis |

Evitar microserviços prematuros: monólito modular com worker separado. IA generativa não decide conformidade. O solver propõe, o motor independente valida novamente. Fixar versões compatíveis em lockfiles. Usar imagens oficiais suportadas, sem tags `latest`. O SaaS deverá nascer multi-tenant, com isolamento obrigatório por empresa desde a primeira migration; nunca tratar isso como funcionalidade futura.

### 2.1. Serviços no Compose

- `frontend`: build estático servido por Nginx; /api encaminhado ao backend. Vite com hot reload em override de desenvolvimento.
- `backend`: FastAPI, porta interna 8000, endpoints `/health/live` e `/health/ready`.
- `db`: PostgreSQL, volume persistente, healthcheck; não expor publicamente.
- `redis`: fila e cache, rede interna.
- `worker`: mesma imagem do backend, execução de jobs RQ com timeout e cancelamento.
- `migrate`: serviço one-shot Alembic antes de servir tráfego.
- `compose.yaml`, `compose.dev.yaml`, `.env.example`, Dockerfiles multi-stage, `.dockerignore`, README.
- Comando de aceite: `docker compose up --build -d`. Logs estruturados, restart policy, healthchecks, execução não-root quando possível, credenciais via variáveis/segredos. Não usar senha padrão em produção. Incluir instruções de backup e restauração de PostgreSQL.

### 2.2. Organização do repositório

```text
/
  PRD.md
  README.md
  compose.yaml
  compose.dev.yaml
  .env.example
  backend/
    app/
      api/v1/
      domain/{calendar,rules,models,validation,optimization,payroll}/
      services/
      persistence/
      jobs/
      security/
    migrations/
    tests/{unit,integration,properties,fixtures}/
  frontend/
    src/{features,components,api,types,pages}/
    tests/
  docs/{legal,adr,api}/
  infra/nginx/
```

## 3. Perfis e modos de utilização

- Simulador avulso: modelos anônimos, sem dados pessoais, sem vínculo obrigatório com empresa; cálculo imediato.
- Administrador: empresas, unidades, perfis, usuários e regras internas.
- RH/DP: contratos, instrumentos coletivos, homologação e publicação.
- Gestor: demanda, escalas, substituições e cobertura.
- Auditor: leitura de resultados, evidências e histórico.
- Colaborador: consulta da própria escala quando habilitado em fase posterior.
- Administrador da plataforma: gerencia clientes, licenças e operação SaaS em painel separado, sem acesso rotineiro aos dados de RH dos clientes.

## 3.1. Arquitetura SaaS multi-tenant (requisito transversal P0)

Uma única instalação Docker Compose atende múltiplas empresas independentes. Cada cliente é um `Tenant` (fronteira de segurança, contratação e faturamento). No MVP cada tenant corresponde a uma empresa contratante; suas unidades, filiais, departamentos e CNPJs vinculados vivem dentro desse limite. Empresas contratantes independentes nunca compartilham registros privados. Caso exista grupo econômico, acesso consolidado entre tenants exige autorização explícita e funcionalidade própria, fora do padrão.

```mermaid
flowchart TD
    A[Plataforma SaaS] --> B[Empresa A]
    A --> C[Empresa B]
    A --> D[Empresa C]
    B --> E[Usuários, unidades e dados A]
    C --> F[Usuários, unidades e dados B]
    D --> G[Usuários, unidades e dados C]
```

### Estratégia de isolamento

Adotar PostgreSQL compartilhado com tabelas compartilhadas, coluna `tenant_id` obrigatória e Row-Level Security (RLS) como segunda camada de proteção, além de autorização e escopo no backend. Essa abordagem é recomendada para o SaaS inicial por facilitar implantação, migrations e manutenção. Preparar a possibilidade futura de banco dedicado por cliente de grande porte sem mudar o domínio. Não usar apenas filtros de interface, subdomínio ou UUID como mecanismo de autorização.

| ID | Requisito | Critério de aceite |
|---|---|---|
| MT001 | Provisionamento de tenant | Criar empresa com UUID, slug exclusivo, razão social, CNPJ, responsável, timezone, status e administrador inicial por convite; provisionamento transacional e idempotente |
| MT002 | Identidade | Login central com conta de identidade e vínculos independentes por empresa; usuários só veem tenants em que possuem membership ativo |
| MT003 | Contexto ativo | Seleção explícita de empresa após login quando houver mais de um vínculo; validar membership e status no servidor a cada operação protegida |
| MT004 | Escopo padrão | Todas as consultas e operações privadas usam tenant derivado de contexto autenticado e autorizado; nunca confiar em tenant_id enviado pelo cliente como prova de acesso |
| MT005 | Isolamento de persistência | RLS ativa e políticas de leitura/escrita por tenant, role de aplicação sem privilégios de bypass, contexto transacional e fail-closed sem tenant; workers também sujeitos às políticas |
| MT006 | Integridade relacional | FKs compostas `(tenant_id, id)` nas referências privadas; índices e unicidade por tenant (matrícula, código de setor, nome de modelo conforme regra); impedir vínculo acidental entre entidades de clientes diferentes |
| MT007 | Cadastros e configuração | Funcionários, cargos, unidades, turnos, modelos, acordos, demanda, escalas, relatórios, auditoria e configurações pertencem ao tenant |
| MT008 | Administração delegada | Administrador da empresa convida, desativa usuários, atribui papéis e escopo de unidades/setores apenas na própria empresa; não pode conceder perfil de plataforma |
| MT009 | Permissões granulares | RBAC por tenant com escopo opcional de unidade/setor e ação (ver, criar, editar, validar, publicar, exportar, administrar); negar por padrão |
| MT010 | Troca de empresa | Ao trocar contexto, reemitir contexto autorizado, invalidar consultas antigas e recarregar dados, permissões e configurações; não reutilizar resultados do tenant anterior |
| MT011 | Dados globais | Catálogo legal e templates públicos são somente leitura para clientes; cópia para tenant gera registro privado e independente, sem compartilhar funcionários ou configurações |
| MT012 | Jobs | Job guarda tenant, ator, parâmetros/revisões e autorização; worker estabelece contexto próprio por transação; validar novamente ao ler/publicar resultado; cotas e limites por tenant |
| MT013 | Cache e arquivos | Chaves de cache, artefatos, relatórios e arquivos segregados por tenant; autorização em cada download; expiração de links e nenhuma exposição pública automática |
| MT014 | Auditoria | Log de alterações e ações com tenant, usuário, recursos, horário e decisão; administrador do cliente vê somente logs próprios |
| MT015 | Ciclo de vida comercial | Trial, ativo, suspenso, encerrado; licença por plano com limites configuráveis (usuários, funcionários, unidades, jobs, módulos), sem alterar regras trabalhistas |
| MT016 | Suspensão | Suspensão bloqueia operações conforme política contratual; preservar dados e definir acesso de leitura/exportação autorizado, sem apagar automaticamente |
| MT017 | Suporte | Acesso excepcional de suporte somente autorizado, temporário, limitado, com justificativa, auditoria, MFA e revogação; sem impersonação silenciosa |
| MT018 | LGPD e portabilidade | Exportação, retenção e exclusão por tenant sob autorização e requisitos legais; restauração de dados de um cliente não pode sobrescrever dados de outro |
| MT019 | Observabilidade e capacidade | Métricas de uso, falhas, latência e consumo por tenant, sem conteúdo pessoal nos logs; cotas e limites evitam que um cliente monopolize recursos |
| MT020 | Setup inicial | Onboarding com dados da empresa, unidades, usuários, calendário, jornadas, perfil legal, preferências e convite de RH; dados de demonstração jamais compartilhados entre tenants |
| MT021 | Evolução | Migrations versionadas, testes de isolamento em CI, revisão de políticas RLS e catálogo dos tipos de dados globais/privados a cada nova entidade |

### Governança de configurações

| Nível | Exemplos | Quem altera |
|---|---|---|
| Plataforma global | Fonte legal, versão homologada de regra, templates públicos, planos e limites do produto | Administrador da plataforma autorizado |
| Empresa | Identidade visual, timezone padrão, calendário, regras internas, políticas de jornada, parâmetros de custo, acordos, notificações, permissões, integrações | Administrador da empresa e RH conforme permissão |
| Unidade/setor | Horários, demanda, feriados locais, competências, responsáveis, escopo de acesso | Gestor autorizado |
| Contrato/funcionário | Jornada contratual, restrições, ACT/CCT aplicável, disponibilidade | RH autorizado |

Configurações da empresa e unidades podem restringir mais a jornada, mas não afastar limites legais obrigatórios. Toda alteração relevante tem versão, vigência e trilha de aprovação; o cálculo registra a configuração efetiva utilizada.

### Matriz mínima de papéis

| Papel | Administração SaaS | Dados da empresa | Escalas | Usuários/configurações |
|---|---|---|---|---|
| Admin plataforma | Clientes e licenças | Sem acesso habitual | Sem acesso habitual | Somente plataforma |
| Admin empresa | Não | Empresa própria | Gerenciar | Empresa própria |
| RH/DP | Não | Conforme escopo | Modelar, validar e publicar conforme permissão | Configuração trabalhista autorizada |
| Gestor | Não | Unidades/setores atribuídos | Planejar e propor | Sem gestão de usuários salvo delegação |
| Auditor | Não | Leitura autorizada | Leitura e evidência | Não |
| Colaborador | Não | Próprios registros permitidos | Própria escala | Próprio perfil |

### API e interface do SaaS

- `/platform/tenants`, `/platform/plans`, `/platform/subscriptions`: administração exclusiva de plataforma, segregada do painel RH.
- `/me/tenants`, `/me/tenant-context`: listar vínculos próprios e selecionar contexto autorizado.
- `/tenant/settings`, `/tenant/users`, `/tenant/invitations`, `/tenant/roles`, `/tenant/audit`: gestão do cliente ativo.
- Rotas de domínio existentes são sempre tenant-scoped; IDs não conferem autorização. APIs públicas de simulação usam domínio separado, sem leitura de registros privados e sem persistência em tenant até que o usuário autenticado escolha salvar.
- Interface com identidade da empresa ativa, seletor quando houver vínculos múltiplos e menus conforme permissão. Zerar cache e cancelar requisições pendentes na troca de empresa.
- Tela de gestão SaaS: empresas, status, plano, limites, uso agregado, onboarding, suspensão/reativação e histórico. Faturamento automatizado e integração com gateway podem ser evoluções; MVP suporta controle manual de licenças.

### Persistência e execução

Entidades privadas: `tenant_id NOT NULL` e referência ao Tenant; chaves compostas para relacionamento dentro do mesmo tenant. Incluir `TenantSettings`, `TenantBranding`, `Invitation`, `Role`, `Permission`, `MembershipRole`, `ScopeGrant`, `Plan`, `Subscription`, `Entitlement`, `TenantUsage`, `SupportAccessGrant`; definir claramente quais são globais e quais são privadas. `User` é identidade global, enquanto perfil, papel e status de acesso são específicos da membership. Administrador global é papel separado de membership do cliente. Aplicar RLS no PostgreSQL nas tabelas privadas, usar contexto local à transação para não vazar através do pool de conexões, e garantir que o usuário de runtime não seja dono das tabelas nem possua bypass. Separar credencial de migrations da credencial de runtime. Acesso administrativo excepcional deverá seguir fluxo auditado, nunca uma consulta irrestrita por conveniência. Backup global protegido e testes de recuperação seletiva em ambiente isolado.

## 4. Base normativa e política de conformidade

Referências primárias a conferir e homologar antes de produção:

- [EC 141/2026](https://planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc141.htm), arts. 1–10.
- [Decreto 13.173/2026](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/decreto/d13173.htm), arts. 2–5.
- [Portaria MTE 2.041/2026 retificada](https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/legislacao/portarias-1/portarias-vigentes-3/copy2_of_Portaria_MTE_2041_2026_retificada.pdf), especialmente arts. 2–10, 13–18.
- [CLT consolidada](https://planalto.gov.br/ccivil_03/decreto-lei/del5452compilado.htm), arts. 58, 59, 59-A, 59-B, 60, 62, 66, 67, 71, 73, 134, 386, 611-A e 611-B.
- Lei 605/1949, Lei 10.101/2000, LC 150/2015, normas de categorias, ACT/CCT e normas regulamentadoras aplicáveis.
- [FAQ oficial MTE — escala 5x2](https://www.gov.br/trabalho-e-emprego/pt-br/acesso-a-informacao/perguntas-frequentes/escala-5x2).

| Vigência geral | Teto normal semanal | Repousos semanais | Divisor padrão mensalista integral |
|---|---:|---:|---:|
| Até 15/12/2026 | 44h | 1 | 220 |
| 16/12/2026–15/12/2027 | 42h | 2 | 210 |
| Desde 16/12/2027 | 40h | 2 | 200 |

O teto não é meta obrigatória. Preservar jornada contratual inferior e divisor mais favorável. Durante a transição, 5 × 8h = 40h é compatível com o teto; 5 × 8h24 exige fundamento válido de compensação para classificação como hora normal. Para semanas/mês que atravessam marcos legais, aplicar vigência por data e uma política de apuração homologada, sem inventar um rateio jurídico: se ausente, marcar inconclusivo e bloquear homologação.

### 4.1. Perfis normativos

CLT urbana geral, comércio, rural, doméstico, parcial, turnos ininterruptos, atividades insalubres, categorias especiais, empregados públicos celetistas e regime estatutário (somente pacote específico). Cadastrar autorização de domingos/feriados, município/UF, categoria, regras especiais, vigência, fonte e escopo. Contratos administrativos vigentes abrangidos pelo art. 9 da EC exigem perfil transitório específico: registrar data do contrato, aditamento e prazo legal, sem presumir dispensa das folgas. Exceção do art. 8 da EC (diploma e remuneração >= 2,5 tetos RGPS) exige verificação cumulativa, exclusões e controle adotado; repousos permanecem. Não classificar automaticamente empregados do art. 62 da CLT, menores, aprendizes, motoristas, categorias regulamentadas ou estatutários pelo perfil geral.

Instrumentos coletivos: registrar número, sindicato, abrangência territorial/categoria, validade, documento/fonte, cláusula, parâmetros e aprovação jurídica. Não aceitar regras coletivas incompatíveis com normas superiores; preservar condições mais favoráveis. Regras não homologadas nunca produzem status válido definitivo. Revisões normativas devem criar nova versão, não modificar retrospectivamente laudos existentes.

## 5. Escalas e modelos independentes

RF001: criar modelo sem employee_id e sem dados pessoais. Campos: nome, descrição, regime, perfil normativo, timezone IANA (ex. America/Cuiaba), jurisdição, jornada contratual de referência, início/fim de vigência, data âncora, tipo de ciclo, quantidade de dias do ciclo, lista ordenada de jornadas/descansos, autorização de compensação/horas extras, política dominical, instrumentos de referência.

RF002: editor visual permite marcar trabalho, repouso semanal, descanso de ciclo, folga compensatória, feriado, ausência ou indisponibilidade; editar entrada, saída, dia relativo de saída, intervalos com horários reais, múltiplos segmentos, turno e observações. Ausência/feriado não é automaticamente repouso semanal. Mostrar eventos que atravessam meia-noite.

RF003: ciclos semanal fixo, contínuo, quinzenal, rotativo, personalizado de N dias, alternância de turnos e múltiplas fases. Templates são sugestões, não autorização legal.

| Template | Ciclo | Observação |
|---|---|---|
| 5x2 fixo | 7 dias | 5 trabalho, 2 repousos |
| 5x2 rotativo/intercalado | N dias | Validar todas as transições |
| 6x1 | 7 dias | Histórico e simulação; futuro depende de fundamento excepcional |
| 4x3, 4x2, 6x2 | N dias | Validar horas e repousos, não presumir legalidade |
| 12x36 diurno | 48h | Ex. 07:00–19:00 |
| 12x36 noturno/misto | 48h | Ex. 19:00–07:00 do dia seguinte |
| 24x72 e outros plantões | N horas | Apenas perfil legal específico documentado |
| Parcial, turnos ininterruptos, jornada fracionada | variável | Limites próprios |

RF004: simular período arbitrário e, por padrão, 12 meses; expandir ciclos antes e depois da janela suficiente para todas as restrições (inclusive histórico dominical, sequência, fechamento e ciclos inteiros). Se histórico operacional desconhecido, pedir contexto; modelo teórico pode expandir ciclicamente, assinalando essa hipótese. Validar datas de vigência e anos bissextos.

RF005: biblioteca de modelos com busca, filtros, duplicar, importar/exportar JSON, versionar, arquivar e homologar. Alterar modelo homologado gera revisão; planejamentos publicados mantêm a versão antiga.

RF006: resultado por regra, período e evento: VÁLIDO NO PERFIL, CONDICIONAL, INVÁLIDO, INCONCLUSIVO. Condicional indica exigência normativa não comprovada, inconclusivo indica dados insuficientes. Não permitir publicação final com violação impeditiva ou condição pendente.

## 6. Regras de negócio do motor

| ID | Regra | Comportamento |
|---|---|---|
| RN001 | Vigência | Resolver perfil e versão por data de prestação; preservar histórico |
| RN002 | Jornada contratual | Teto legal não substitui limite contratual mais favorável |
| RN003 | Jornada normal diária | Regra geral 8h; excedente exige compensação válida ou classificação extraordinária |
| RN004 | Jornada semanal | Aplicar 44/42/40h pela fase, incluindo limites menores |
| RN005 | Extraordinárias | Regra geral até 2h extras/dia, adicional mínimo 50%; exceções somente perfil documentado |
| RN006 | Sobreposição | Bloquear segmentos incompatíveis ou jornadas concorrentes da mesma pessoa |
| RN007 | Intervalo intrajornada | <=4h sem mínimo geral; >4 e <=6h: 15min; >6h: 60min; redução coletiva válida até o mínimo aplicável (CLT 611-A, III, regra geral 30min). Verificar pausas especiais |
| RN008 | Interjornada | Mínimo geral 11h consecutivas entre saída e entrada; regimes especiais têm regra própria |
| RN009 | Repouso semanal | Dois repousos de 24h cada desde 16/12/26, salvo compensação coletiva válida; antes, mínimo geral de 1 |
| RN010 | Descanso cumulativo | Não confundir interjornada e repouso; no geral, 35h para repouso isolado e 59h para dois consecutivos; regra específica para regimes especiais |
| RN011 | Sequência | Bloquear 7 dias consecutivos de trabalho no regime geral; em compensação coletiva garantir repouso após no máximo 6 dias. O modelo estrito 5x2 exige também seu ciclo de cinco dias |
| RN012 | Domingos | Comércio: ao menos 1 a cada 3 semanas; art. 386 CLT: revezamento quinzenal; geral: preferência de 1 a cada 4 semanas; diferenciar obrigação de preferência |
| RN013 | Compensação de repousos | Só com ACT/CCT válido: mínimo mensal ceil(2 × dias_do_mês / 7); 28→8, 29/30/31→9; limite de sequência permanece |
| RN014 | Feriados e domingos | Exigir autorização aplicável e tratar pagamento em dobro/folga compensatória conforme regime; não duplicar parcelas indevidamente |
| RN015 | Virada de dia | Usar timestamps completos; jornada que termina amanhã continua a mesma jornada |
| RN016 | Virada de semana/mês/ano | Nunca zerar sequência, descanso, ciclo ou banco de horas por mudança de período |
| RN017 | Trabalho noturno | Separar tempo cronológico e tempo legal/remunerável; perfil urbano geral 22h–05h, hora de 52min30s e adicional mínimo 20%; prorrogação, regime 12x36 e normas rurais/domésticas/especiais em regras próprias |
| RN018 | Banco de horas | Tipo, prazo, saldo, vencimento, créditos e débitos, autorização e limites; saldo anterior à transição segue instrumento válido |
| RN019 | Férias e afastamentos | Bloquear alocação durante indisponibilidade; alertar início de férias nos dois dias anteriores a feriado ou repouso (CLT 134 §3) |
| RN020 | Salário | Não reduzir remuneração mensal/piso em razão da EC; divisores 210/200 ou menor mais favorável; distinguir divisor salarial de teto mensal |
| RN021 | Turnos ininterruptos | Jornada padrão de 6h, salvo negociação coletiva; respeitar limites constitucionais, repousos e norma específica |
| RN022 | Insalubridade | Validar requisitos adicionais de prorrogação, autorizações e restrições ocupacionais |
| RN023 | Tempo parcial | Aplicar CLT art. 58-A e perfil correspondente; não assumir extras em todo regime parcial |
| RN024 | 12x36 | Ver seção específica; autorização, jornada e descanso, média mensal, horas extras/compensação e repousos |
| RN025 | Integridade de dados | Hora final, intervalo e sequência devem ser consistentes; datas/zonas obrigatórias quando necessárias |
| RN026 | Evidência | A ocorrência inclui regra/versão, fundamento, data, limite, observado, diferença, severidade e sugestão |
| RN027 | Incerteza | Regra especial ausente, conflito normativo ou dado insuficiente => inconclusivo, não válido |
| RN028 | Cobertura | Nenhuma jornada irregular pode ser publicada para suprir demanda; informar déficit e alternativas |

### 6.1. Regras específicas do 12x36

- RN036A: aceitar diurno, noturno e misto; jornada 07h–19h ou 19h–07h+1. Próxima entrada apenas após 36h contínuas da saída, salvo regime diverso devidamente homologado. Não inferir 36h apenas por marcação de dia de folga.
- RN036B: exigir instrumento autorizador nos termos do art. 59-A da CLT/legislação específica; verificar sua compatibilidade com a EC e Portaria. Separar intervalo usufruído, remunerado/indenizado conforme fundamento, tempo de presença e efetivo trabalho; nunca assumir que todo plantão de 12h tenha exatamente 12h efetivas.
- RN036C: verificar média de duração no mês-calendário conforme Decreto art. 3 e Portaria art. 8; se superior ao teto, calcular excedente e tratamento via ACT/CCT aplicável. Não confundir média com divisor de salário. Método proporcional para período parcial e mês de transição deve ser homologado, não estimado silenciosamente.
- RN036D: verificar dois repousos semanais ou regime coletivo excepcional aplicável; distinguir descansos do ciclo de repousos legalmente contabilizados. Não dar aprovação automática ao 12x36 apenas por alternância de datas.
- RN036E: apurar adicionais noturnos, hora reduzida e prorrogação conforme perfil, inclusive peculiaridades legais do 12x36; não aplicar genericamente regra de folha de outro regime.
- RN036F: trocas de plantão, faltas, coberturas e horas extras não podem romper descanso protegido. Registrar origem, autorização e resultado da nova validação.

## 7. Algoritmo de cálculo e tratamento temporal

- Armazenar instantes em UTC com timezone original; representar datas locais para agrupamentos, intervalos legais e feriados. Usar intervalos semiabertos [início,fim), segundos inteiros ou precisão racional para equivalência noturna; nunca float para valores financeiros.
- `tempo_efetivo = soma(duração dos segmentos de trabalho)`; excluir pausas não computáveis conforme regra. `presença = saída final - entrada inicial`. Segmentar em meia-noite, fronteira noturna, pausa, semana, mês e marco de vigência, preservando ID da jornada original.
- `descanso = início_da_próxima_jornada - fim_da_anterior`, sem contar intervalos internos como repouso. Detectar descansos máximos disjuntos e sua alocação a repousos sem dupla contagem.
- `horas_noturnas_urbanas_equivalentes = segundos_noturnos / 3150` quando a unidade legal se aplicar; manter horas físicas separadas. Para remuneração, usar Decimal e política explícita de arredondamento no fechamento, não em cada minuto.
- Apurar horas diárias por jornada e data conforme regra; semana de referência configurada/homologada e semana de remuneração segunda–domingo conforme Portaria. Validar também sequências móveis, não apenas semana fixa. Não duplicar excesso diário e semanal na folha: classificar segmentos e aplicar política específica de compensação.
- Aferir médias mensais conforme perfil e ato vigente; exemplo matemático para mês integral quando homologado: `media_semanal = horas_normativas_no_mes × 7 / dias_do_mes`. Não usar 200/210 como teto mensal de horas trabalhadas.
- Resultados são reproduzíveis com hash dos inputs, versão das regras, motor e período. A mesma entrada gera mesma validação.

## 8. Empresas, pessoas e demanda

RF010: empresas, CNPJ, unidades, setores, locais, calendário municipal/estadual/nacional, timezone, funcionamento, feriados, política interna. Cadastro de feriados precisa de origem, vigência e confirmação local.

RF011: funcionários: matrícula, nome, regime, vínculo, datas de contrato, unidade/setor, cargo, competências, jornada contratual, perfil normativo, ACT/CCT, disponibilidade, restrições, preferências, afastamentos e saldos. Minimizar dados sensíveis; registrar restrição operacional em vez de diagnóstico.

RF012: tipos de turno com horários, pausas, requisitos de qualificação, remuneração e local. Demanda por intervalo de tempo, dia, unidade, turno, função e competência; considerar cobertura durante intervalos.

RF013: dimensionamento. Exemplo simplificado: 10 postos/dia × 7 dias / 5 jornadas por pessoa = 14 pessoas teóricas; para operação 24h, calcular cobertura por intervalos efetivos, qualificações e descansos; informar premissas e margem de absenteísmo separadamente. Não confundir mínimo teórico com prova de viabilidade.

RF014: aplicar modelo a uma pessoa ou grupo com fase inicial distinta; manter versões, exceções e validação individual.

## 9. Geração automática e auditoria

RF020: gerar escala em janela definida, considerando histórico anterior, compromissos posteriores, regras e pessoal disponível. CP-SAT utiliza variáveis binárias de alocação pessoa/turno, constraints duras de disponibilidade, descanso, sobreposição, regime, limites e cobertura mínima. Preferências, custo, distribuição de finais de semana e estabilidade entram como objetivos ponderados configuráveis.

RF021: solver devolve `FEASIBLE`, `OPTIMAL`, `INFEASIBLE`, `UNKNOWN`/timeout; em caso inviável ou timeout, não publicar escala parcial como válida. Exibir déficit por posto/horário, limites e alternativas, inclusive simular contratações. Diagnóstico não deve afirmar causa única sem evidência.

RF022: editor manual com drag-and-drop, revalidação incremental e validação completa antes de publicar. Trocas, substituições e cancelamentos versionados.

RF023: importar CSV/XLSX com mapeamento de colunas, prévia, validação de tipos e relatório de rejeições. Auditar sem alterar registro original. Exportar CSV/XLSX/PDF e JSON de evidências.

RF024: relatório compara planejado vs realizado, extras, repousos, cobertura, banco, custos estimados, desvios e regras aplicadas. Integração de ponto/folha/eSocial posterior, sem declarar transmissão automática nesta versão.

## 10. Modelo de dados (entidades principais)

| Entidade | Dados principais |
|---|---|
| Tenant, User, Membership | identidade, papéis, isolamento |
| Company, Unit, Sector | estrutura, timezone, jurisdição |
| LegalSource, RuleSetVersion, RuleDefinition | fonte, vigência, escopo, versão, parâmetros, aprovação |
| CollectiveAgreement | documento, número, categoria, abrangência, vigência, cláusulas |
| LegalProfile | regime e referências normativas aplicáveis |
| ShiftTemplate, ShiftSegment | entrada, saída relativa, pausas, classificação |
| ScheduleModel, ModelVersion, CycleDay | modelo independente, âncora, ciclo, eventos, versão |
| Employee, EmploymentContract | dados mínimos, jornada, vigência, restrições |
| Availability, Absence, Holiday | disponibilidade, afastamento e calendário |
| DemandSlot, Skill | cobertura necessária e qualificação |
| SchedulePlan, PlanRevision, Assignment | escala, revisão, alocação, modelo opcional |
| ValidationRun, Finding | inputs/versões, resultado, evidência |
| OptimizationJob | status, parâmetros, métricas, resultado |
| TimeBankLedger, TimeRecord | lançamentos, apuração real |
| AuditEvent | ator, operação, timestamp, alteração |

UUIDs, timestamps, constraints e índices por tenant e data; isolamento de tenant em todas as consultas, conforme MT001–MT021. ModelVersion não depende de Employee. Modelos salvos pertencem ao tenant e continuam independentes de funcionários. Templates públicos opcionais somente leitura; simulações anônimas temporárias com limite de tamanho e sem dados pessoais, sem acesso ao domínio privado.

## 11. API REST /api/v1

| Método e rota | Finalidade |
|---|---|
| POST /models | Criar modelo sem funcionário |
| GET /models | Listar modelos |
| GET /models/{id} | Consultar modelo e versões |
| POST /models/{id}/versions | Criar revisão |
| POST /simulations | Simular definição inline ou versão salva, sem employee_id |
| GET /simulations/{id} | Resultado/calendário/paginação |
| POST /validations | Validar modelo, escala ou eventos importados |
| GET /validations/{id} | Evidências e regras |
| GET /legal-profiles | Perfis e vigências |
| GET /rulesets | Versões e fontes |
| CRUD /companies, /employees, /shifts, /agreements, /demand | Cadastros |
| POST /staffing/estimate | Dimensionamento |
| POST /optimization-jobs | Solicitar geração |
| GET /optimization-jobs/{id} | Status e resultado |
| POST /optimization-jobs/{id}/cancel | Cancelar |
| POST /plans/{id}/publish | Revalidar e publicar atomicamente |
| POST /imports | Prévia de escala importada |
| GET /exports/{id} | Download autorizado |

Exemplo de simulação sem vínculo:

```json
{
  "model": {
    "name": "12x36 noturno",
    "cycle_type": "continuous",
    "anchor_date": "2027-01-01",
    "timezone": "America/Cuiaba",
    "legal_profile_code": "CLT_URBAN_12X36",
    "cycle_days": [
      {"index": 0, "events": [{"type": "WORK", "start": "19:00", "end": "07:00", "end_day_offset": 1, "breaks": [{"start": "00:00", "start_day_offset": 1, "end": "01:00", "end_day_offset": 1}]}]},
      {"index": 1, "events": []}
    ]
  },
  "period": {"start": "2027-01-01", "end": "2027-12-31"}
}
```

O dia sem novo plantão não é automaticamente DSR. O backend determina intervalos reais e exige parâmetros normativos adicionais. Resposta inclui status, rule_set_versions, totals, findings, períodos semanais/mensais, calendar e assumptions. Usar HTTP 422 para input malformado, 409 para conflito de versão, 403 para falta de permissão. Erro de conformidade é resultado de validação, não erro de transporte.

## 12. Interface e experiência

1. Dashboard com modelos, simulações e alertas.
2. Calculadora avulsa: escolher template ou construir ciclo, perfil, período e horários; botão Validar sem cadastro de funcionário.
3. Editor de ciclo: grade de dias, segmentos, entrada/saída + indicador D+1, pausa e tipo de descanso.
4. Resultado: calendário mensal/semanal, timeline de horas, chips de turno, resumo de horas físicas/normativas, menor descanso, sequência máxima, repousos, domingos, extras, correções sugeridas.
5. Biblioteca: duplicar, versionar, homologar, comparar.
6. Cadastros e demanda.
7. Planejamento coletivo: matriz funcionários × datas e cobertura por faixa horária.
8. Auditoria, relatórios e administração normativa.

Visual corporativo responsivo, pt-BR, datas dd/mm/aaaa, horas HH:mm, dinheiro BRL, contraste acessível, sem depender exclusivamente da cor. Exibir status textual e fonte de cada regra. Não exibir dados pessoais em simulações avulsas.

## 13. Segurança e requisitos não funcionais

- Autenticação, RBAC, isolamento multi-tenant, TLS em produção, sessões seguras, rate limiting para simulador anônimo; senhas com hash moderno, sem segredos em Git.
- LGPD: finalidade, minimização, acesso restrito, retenção, exportação e eliminação conforme base legal; proteger dados de saúde, remuneração e contratos. Logs sem dados pessoais desnecessários.
- Auditoria de publicações e mudanças legais; trilha imutável por versão. Validação server-side obrigatória.
- Alvo inicial: validar um modelo anual em até 2s para operação comum, medir em hardware documentado; jobs maiores assíncronos com progresso e limites. Teste de carga com 100/500 funcionários; metas revisadas por medição, não promessa.
- OpenAPI, migrations reproduzíveis, fixtures fictícias, CI com lint/typecheck/testes, observabilidade, backup, recuperação e healthchecks.

## 14. Casos de teste obrigatórios

| ID | Cenário | Resultado esperado |
|---|---|---|
| CT01 | 5x2 08–17, almoço 1h, seg–sex, contrato 40h | 40h, 2 repousos, sem excesso no perfil geral |
| CT02 | 42h em 5 × 8h24 sem acordo | Excedente diário sinalizado; não aprovar como jornada normal |
| CT03 | Mesmo cenário com acordo válido em 2027 antes de 16/12 | Validar normalidade conforme cláusula e demais regras |
| CT04 | 42h após 16/12/2027 | Não aprovar 42h como normal |
| CT05 | Folgas seg/ter na semana A e sáb/dom na B | 10 dias consecutivos: bloquear |
| CT06 | Saída 22h e entrada 07h no dia seguinte | 9h: violação de 2h interjornada |
| CT07 | Saída sexta 17h e entrada segunda 08h | 63h de descanso: suficiente para 59h no geral |
| CT08 | Jornada >6h com pausa 20min sem regra especial | Bloquear |
| CT09 | Jornada >4h até 6h sem pausa | Bloquear |
| CT10 | 12x36 07–19 e próxima entrada após 36h | Descanso correto; validar autorização/média/repousos separadamente |
| CT11 | 12x36 19–07+1 e próxima entrada às 19h do terceiro dia | 36h reais; apurar noite e pausa sem duplicar jornada |
| CT12 | 12x36 com próximo plantão 1h antes do permitido | Bloquear |
| CT13 | Mês de 31 dias com 16 plantões de 12h integralmente computáveis | 192h físicas; média ilustrativa 43h21m17s (192×7/31); identificar excedente sob política homologada |
| CT14 | Modelo parcial ou mês que cruza vigência sem política homologada | Inconclusivo, não adivinhar rateio |
| CT15 | Regime de repouso compensatório válido em fevereiro de 28 dias com 7 repousos | Bloquear (mínimo 8) |
| CT16 | Fevereiro bissexto com 8 repousos nesse regime | Bloquear (mínimo 9) |
| CT17 | Domingo no comércio sem repouso dominical por >3 semanas | Bloquear |
| CT18 | Escala atravessa 31/12 e 01/01 | Preservar sequência e descanso |
| CT19 | Duas jornadas sobrepostas | Bloquear |
| CT20 | Funcionário em férias | Bloquear alocação |
| CT21 | Sem demanda suficiente de pessoal | Solver informa inviabilidade; não publica irregularidade |
| CT22 | Modelo sem funcionário, sem perfil normativo obrigatório | Permitir rascunho; validação inconclusiva |
| CT23 | Modelo sem funcionário, perfil completo | Validar estruturalmente |
| CT24 | Troca de jornada noturna para diurna sem descanso | Bloquear |
| CT25 | ACT expirado ou categoria divergente | Condicional/inválido, conforme hipótese |
| CT26 | Intervalo cruza meia-noite | Segmentar corretamente e excluir apenas duração correspondente |
| CT27 | Regra nova publicada sem alterar revisão anterior | Resultado anterior segue reproduzível |
| CT28 | Tenant A solicita modelo privado de tenant B | Negar acesso |
| CT29 | Regime 12x36/24x72 sem fundamento necessário | Não homologar |
| CT30 | Simulação repetida com mesmos inputs e versão | Resultado determinístico |

Adicionar testes por propriedades: soma de segmentos preservada ao dividir fronteiras; nenhum repouso é contado duas vezes; jornada noturna não perde minutos; equivalência de âncoras separadas por ciclo completo; alterações manuais não passam sem revalidação.

### Testes de isolamento SaaS (bloqueantes desde o MVP)

| ID | Cenário | Resultado esperado |
|---|---|---|
| MTCT01 | Criar dois clientes, ambos com matrícula 001 | Registros independentes, sem conflito global |
| MTCT02 | Usuário A lista funcionários, modelos e relatórios | Apenas dados autorizados de A |
| MTCT03 | Usuário A tenta consultar, alterar, arquivar ou exportar recurso B | Negado sem exposição de dados |
| MTCT04 | Contexto de tenant inexistente/sem membership ou membership revogada | Negado |
| MTCT05 | Inserção de vínculo entre funcionário A e turno B | Rejeição pelo backend e integridade do banco |
| MTCT06 | Consulta de runtime sem contexto de tenant | Sem acesso a registros privados |
| MTCT07 | Reuso de conexão, alternando tenants | Contexto anterior não permanece |
| MTCT08 | Usuário membro de A e B troca empresa | UI, cache, autorização, configurações e dados refletem somente o tenant ativo |
| MTCT09 | Jobs concorrentes A/B e resultados de otimização | Segregação de inputs, resultados e relatórios |
| MTCT10 | Gestor de unidade A1 consulta unidade A2 sem escopo | Negado |
| MTCT11 | Admin empresa convida usuário e atribui perfil | Vínculo apenas à própria empresa, sem privilégios SaaS |
| MTCT12 | Cliente copia template público | Cópia privada; alterações não afetam catálogo global nem outro tenant |
| MTCT13 | Suspender empresa A | Aplicar política de suspensão apenas a A; B segue funcionando |
| MTCT14 | Exportar ou restaurar dados de uma empresa | Nenhum registro de outro tenant no resultado ou sobrescrita |
| MTCT15 | Duas empresas com regras internas e calendários diferentes | Validações usam exclusivamente configuração efetiva da empresa correspondente |
| MTCT16 | Simulação avulsa sem login | Funciona sem funcionário, sem listar dados privados de empresas |
| MTCT17 | Acesso de suporte excepcional e expiração | Apenas escopo autorizado durante vigência, com log e revogação |
| MTCT18 | Filas, arquivos, notificações ou cache | Não entregar conteúdo de um tenant a outro |

Executar testes de integração com PostgreSQL real e role de runtime, além de testes de API e E2E. Nenhuma funcionalidade privada pode ser liberada se falhar isolamento ou autorização.

## 15. Roadmap e aceite

### Fase 1 — MVP prioritário

Compose funcional, fundação multi-tenant (provisionamento, login, memberships, RBAC, RLS, configurações, painel SaaS básico e onboarding), engine temporal, perfis gerais homologáveis, editor de modelos sem funcionários, templates 5x2/12x36 diurno/noturno e ciclos genéricos, calendário de 12 meses, validador com evidências e biblioteca versionada. Cobrir testes temporais, normativos e de isolamento essenciais. Não declarar suporte homologado a regimes especiais ainda não implementados.

### Fase 2 — Operacional

Empresas, usuários, funcionários, instrumentos coletivos, demanda, dimensionamento, solver, publicação e importação/exportação.

### Fase 3 — Expansão

Pacotes normativos por categoria, folha indicativa, banco de horas, integrações ponto/eSocial, app colaborador e análises. Suporte universal configurável desde a arquitetura, cobertura jurídica ampliada por pacotes testados.

### Definition of Done

- `docker compose up --build` funciona com README e seed fictício.
- Fluxo 5x2 e 12x36 validável sem funcionário funciona de ponta a ponta.
- Duas empresas fictícias isoladas na mesma instalação; testes MTCT implementados para todas as funcionalidades liberadas, com PostgreSQL real e política de acesso de runtime.
- Resultado explica cada violação, períodos e premissas; fluxo de aprovação impede pendências.
- Testes obrigatórios implementados para os pacotes liberados; CI verde.
- Nenhuma regra jurídica implícita ou hardcoded na UI; catálogo versionado e revisão de especialista trabalhista, incluindo ACT/CCT e casos de transição, antes de alegar conformidade em produção.

## 16. Instrução de execução para Antigravity

Leia este PRD integralmente. Construa primeiro a Fase 1 em um repositório modular, com Docker Compose. Antes de codificar, produza plano técnico curto, decisões arquiteturais, esquema de dados e matriz RN→testes. Implemente o núcleo temporal e os testes antes da UI. Não invente parâmetros legais ausentes: modele uma pendência de homologação e retorne INCONCLUSIVO. Use dados fictícios, preserve histórico e documente premissas. Entregue aplicação executável, migrations, API OpenAPI, testes, README com comandos, seed e roteiro de demonstração. A cada fase, execute testes e relate cobertura real, limitações e riscos remanescentes. Só inicie as fases seguintes depois de validar o MVP.
