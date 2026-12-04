# Matriz de Rastreabilidade — Requisitos × Testes

## 1. Requisitos Multi-Tenant (MT001–MT021)

| Requisito | Descrição Resumida | Implementação | Teste(s) |
|---|---|---|---|
| MT001 | Provisionamento de tenant com slug, CNPJ, timezone, admin | `services/tenant_service.py`, `/platform/tenants` | MTCT01, MTCT11 |
| MT002 | Identidade centralizada + memberships independentes | `persistence/models/saas.py` (`User`, `Membership`) | MTCT02, MTCT04 |
| MT003 | Seleção explícita de contexto ativo | `/me/tenants`, `/me/tenant-context` | MTCT04, MTCT08 |
| MT004 | Escopo derivado do backend, nunca de parâmetro do cliente | `security/dependencies.py` | MTCT03, MTCT06 |
| MT005 | RLS ativa + role `app_runtime` sem bypass + fail-closed | `migrations/`, `core/database.py` | MTCT06, MTCT07 |
| MT006 | FKs compostas `(tenant_id, id)` e unicidade por tenant | `persistence/models/` | MTCT01, MTCT05 |
| MT007 | Cadastros e modelos pertencem ao tenant | `companies`, `schedule_models`, `audit_events` | MTCT02, MTCT03 |
| MT008 | Admin empresa gerencia apenas própria empresa | `/tenant/users`, `/tenant/roles` | MTCT11 |
| MT009 | RBAC granular por tenant e escopo unidade/setor | `roles`, `permissions`, `scope_grants` | MTCT10 |
| MT010 | Troca de empresa invalida cache/queries no frontend e reemite contexto | `AuthContext` + `queryClient.clear()` | MTCT08 |
| MT011 | Catálogo legal e templates públicos somente leitura; cópia privada | `/legal-profiles`, `/models/from-template` | MTCT12 |
| MT012 | Jobs RQ com `tenant_id`, contexto por transação e limites | `jobs/worker.py`, `jobs/tasks.py` | MTCT09, MTCT18 |
| MT013 | Chaves de cache e exports segregados por tenant | `core/redis.py` (`tenant:{id}:...`) | MTCT18 |
| MT014 | Auditoria segregada por tenant | `audit_events` + RLS | MTCT02, MTCT03 |
| MT015 | Planos, licenças e limites configuráveis | `plans`, `subscriptions`, `entitlements` | MTCT13 |
| MT016 | Suspensão bloqueia operações preservando dados | `TenantStatus.SUSPENDED` middleware/guard | MTCT13 |
| MT017 | Acesso excepcional de suporte auditado e temporário | `support_access_grants` | MTCT17 |
| MT018 | Portabilidade e exportação isolada por tenant | `services/export_service.py` | MTCT14 |
| MT019 | Observabilidade com `tenant_id` sem PII em logs | `core/logging.py` | MTCT18 |
| MT020 | Onboarding e seed com 2 empresas fictícias isoladas | `app/seed.py`, `/tenant/onboarding` | MTCT01, MTCT15 |
| MT021 | Migrations versionadas e testes de isolamento em CI | `alembic`, `tests/integration/test_rls_isolation.py` | MTCT01–MTCT18 |

## 2. Regras de Negócio e Funcionais (RF / RN → CT)

| Regra / RF | Descrição | Teste(s) Obrigatório(s) |
|---|---|---|
| RF001–RF006 | Modelo independente, editor, simulação 12 meses, biblioteca, 4 status | CT22, CT23, CT27, CT30 |
| RN001 | Vigência por data de prestação (44h / 42h / 40h) | CT03, CT04, CT14, CT27 |
| RN002–RN004 | Jornada contratual, normal diária (8h) e semanal | CT01, CT02, CT03, CT04 |
| RN005 | Horas extraordinárias (limite 2h/dia regra geral) | CT02, CT13 |
| RN006 | Sobreposição de jornadas | CT19 |
| RN007 | Intervalo intrajornada (<=4h: 0; >4..6h: 15m; >6h: 60m) | CT08, CT09, CT26 |
| RN008 | Interjornada (11h consecutivas regra geral) | CT06, CT24 |
| RN009–RN010 | Repouso semanal (1 ou 2 conforme vigência) e descanso cumulativo (35h / 59h) | CT01, CT07 |
| RN011 | Sequência máxima (bloquear 7 dias consecutivos; 5x2 estrito) | CT05, CT18 |
| RN012 | Política de domingos (comércio 1/3 sem, geral 1/4 sem, art. 386) | CT17 |
| RN013 | Compensação de repousos `ceil(2 * dias_mes / 7)` | CT15, CT16 |
| RN015–RN016 | Virada de dia (meia-noite) e fronteiras semana/mês/ano | CT11, CT18, CT26 |
| RN017 | Trabalho noturno (22h–05h, hora 52m30s = 3150s) | CT11 |
| RN025–RN027 | Integridade, evidência detalhada, incerteza (`INCONCLUSIVO`/`CONDICIONAL`) | CT14, CT22, CT25, CT29 |
| RN036A–F | Regras específicas 12x36 (36h reais, autorização, média mensal, repousos, noite) | CT10, CT11, CT12, CT13, CT29 |
| MT001–MT021 | Isolamento SaaS | CT28, MTCT01–MTCT18 |
