# TASKS.md — Controle de Desenvolvimento (Fase 1)

Legenda: `[ ]` Pendente | `[/]` Em Execução | `[x]` Concluída | `[!]` Bloqueada

## Etapa 0 — Planejamento Técnico e Documentação
- [x] Ler integralmente `PRD_Motor_de_Escalas (1).md`
- [x] Inspecionar ambiente e ferramentas disponíveis
- [x] Criar `docs/ARCHITECTURE.md`
- [x] Criar `docs/DATABASE_MODEL.md`
- [x] Criar `docs/IMPLEMENTATION_PLAN.md`
- [x] Criar `docs/REQUIREMENTS_TRACEABILITY.md`
- [x] Criar `docs/SECURITY.md`
- [x] Criar `docs/LEGAL_RULES.md`
- [x] Criar `TASKS.md`, `CHANGELOG.md`, `AGENTS.md`, `README.md`

## Etapa 1 — Infraestrutura
- [x] Criar `.gitignore`, `.env.example`, `infra/nginx/nginx.conf`
- [x] Criar `backend/Dockerfile` (multi-stage Python 3.12) e `backend/pyproject.toml`
- [x] Criar `frontend/Dockerfile` (multi-stage Node 22 + Nginx) e configuração Vite/Tailwind
- [x] Criar `compose.yaml` e `compose.dev.yaml` com `db`, `redis`, `migrate`, `backend`, `worker`, `frontend`
- [x] Configurar FastAPI base, `/health/live`, `/health/ready` e logs estruturados JSON
- [x] Configurar Alembic com credenciais separadas de migration e runtime

## Etapa 2 — Fundação SaaS Multi-Tenant
- [x] Modelar entidades globais e privadas com `tenant_id` e FKs compostas
- [x] Criar migration inicial + políticas RLS fail-closed + role `app_runtime`
- [x] Implementar autenticação JWT, hash de senhas e troca de empresa ativa (`/me/tenants`, `/me/tenant-context`)
- [x] Implementar RBAC granular por tenant e escopo unidade/setor
- [x] Implementar painel/rotas de plataforma (`/platform/tenants`, `/platform/plans`)
- [x] Implementar painel/rotas de empresa (`/tenant/settings`, `/tenant/users`, `/tenant/roles`, `/tenant/audit`, `/tenant/companies`)
- [x] Implementar seed idempotente com 2 empresas fictícias isoladas (`Empresa Alfa`, `Empresa Beta`)
- [x] Implementar e executar testes MTCT essenciais em PostgreSQL real

## Etapa 3 — Motor de Jornadas (Domínio Puro)
- [x] Implementar modelos de domínio imutáveis (`CycleDayDefinition`, `ShiftEventDefinition`, `BreakDefinition`, `ConcreteShift`)
- [x] Implementar expansão de ciclos (5x2, 6x1, 12x36 diurno/noturno/misto, ciclos N dias)
- [x] Implementar segmentação temporal (meia-noite, fronteira noturna 22h–05h, semana, mês, ano, vigência)
- [x] Implementar cálculo de horas efetivas, presença, horas noturnas equivalentes (52m30s), interjornada e repousos
- [x] Implementar testes unitários e testes de propriedades com Hypothesis

## Etapa 4 — Motor de Conformidade
- [x] Implementar catálogo versionado de regras (`RN001`–`RN027`, `RN036A`–`C`) e perfis normativos
- [x] Implementar avaliador determinístico com os 4 status (`VÁLIDO NO PERFIL`, `CONDICIONAL`, `INVÁLIDO`, `INCONCLUSIVO`)
- [x] Implementar geração de evidências (`ValidationFinding`) e sugestões de correção
- [x] Implementar e executar casos de teste CT01–CT18, CT22, CT29, CT30 aplicáveis à Fase 1

## Etapa 5 — Calculadora Independente & Biblioteca de Modelos
- [x] Implementar API pública `/api/v1/simulations/public` (sem funcionário, sem persistência, rate-limited)
- [x] Implementar API privada `/api/v1/simulations`, `/api/v1/models`, `/api/v1/validations`, `/api/v1/legal-profiles`, `/api/v1/rulesets`, `/api/v1/templates`
- [x] Implementar versionamento, duplicação de template público, homologação e exportação JSON de modelos

## Etapa 6 — Interface Web (pt-BR)
- [x] Tela de Login e Seletor de Empresa Ativa
- [x] Dashboard com resumo e modelos da empresa ativa
- [x] Calculadora de Escalas Independente + Editor Visual de Jornadas
- [x] Calendário Semanal e Mensal acessível (ícones + texto + cor)
- [x] Visualização detalhada de Resultados, Evidências e Sugestões
- [x] Biblioteca de Modelos Versionados e Administração de Regras
- [x] Painel de Administração da Empresa, Auditoria e Painel SaaS
- [x] Testes Vitest

## Etapa 7 — Verificação Final e Entrega Fase 1
- [x] Executar suíte completa (Pytest, Hypothesis, RLS PostgreSQL, Vitest)
- [x] Subir e validar stack completa via `docker-compose up --build -d`
- [x] Atualizar `README.md`, `CHANGELOG.md` e roteiro de demonstração

## Fase 2 — Operacional
- [x] Modelagem e migration `20261203_0002` com RLS para `employees`, `absences`, `holidays`, `shift_templates`, `demand_slots`, `collective_agreements`, `schedule_plans`, `plan_revisions`, `assignments` e `optimization_jobs`
- [x] APIs operacionais (`/employees`, `/absences`, `/shifts`, `/demand`, `/agreements`, `/staffing/estimate`)
- [x] Solver Google OR-Tools CP-SAT (`backend/app/domain/optimization/solver.py`) com restrições duras de férias, sobreposição, interjornada (11h/36h), sequência máxima (6 dias), teto semanal e cobertura mínima
- [x] Publicação atômica (`/plans/{id}/publish`), prévia de importação CSV (`/imports`) e exportação segregada (`/exports/{plan_id}`)
- [x] Telas React pt-BR: Cadastros & Efetivo (`/operacao`) e Planejamento & Solver (`/planejamento`)
- [x] Testes `CT20`, `CT21`, `CT24`, `MTCT01`, `MTCT09`, `MTCT14`, `RF013`, `RF023` aprovados (34/34 pytest + 1/1 vitest)

## Fase 3 — Expansão
- [x] Modelagem e migration `20261203_0003` com RLS para `time_bank_ledgers` e `time_records`
- [x] Porta de dev ajustada para `8090` (evitando `8080`, `8030` e `8000`); Nginx em `80`
- [x] Motor de folha indicativa em `Decimal` (`backend/app/domain/payroll/calculator.py`) com divisores `220/210/200` e adicional noturno
- [x] APIs Fase 3 (`/time-bank`, `/time-records`, `/payroll/estimate`, `/reports/planned-vs-actual`, `/platform/support-access`)
- [x] Interface web **Banco de Horas & Folha** (`/analises`)
- [x] Suíte integral aprovada: `38/38 pytest` + `1/1 vitest` + Docker Compose saudável
