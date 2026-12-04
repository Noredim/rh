# CHANGELOG

Todas as alterações relevantes do projeto serão documentadas neste arquivo.

## [0.3.0] - 2026-12-03 (Fase 3 — Expansão Concluída)
### Adicionado
- **Persistência & RLS:** Migration `20261203_0003_phase3_expansion_rls.py` para `time_bank_ledgers` e `time_records` com RLS fail-closed.
- **Folha Indicativa (`Decimal`):** `backend/app/domain/payroll/calculator.py` com divisores `220/210/200` (EC 141/2026), preservação de divisor contratual menor, extras 50%/100% e adicional noturno 20% sobre hora reduzida (`3150s`).
- **APIs & Suporte Auditado:** Endpoints `/time-bank`, `/time-records`, `/payroll/estimate`, `/reports/planned-vs-actual` e `/platform/support-access` (`MTCT17`).
- **Interface Web:** Página **Banco de Horas & Folha** (`/analises`).
- **Portas Docker:** Frontend Nginx na porta `80` e override de desenvolvimento backend na porta `8090` (evitando `8080` e `8030`).

## [0.2.0] - 2026-12-03 (Fase 2 — Operacional Concluída)
### Adicionado
- **Persistência & RLS:** Migration `20261203_0002_phase2_operational_rls.py` com 11 novas tabelas privadas protegidas por RLS fail-closed e chaves compostas por tenant.
- **Solver OR-Tools CP-SAT:** Otimizador em `backend/app/domain/optimization/solver.py` com bloqueio de férias/afastamentos (`CT20`), interjornada 11h/36h (`CT24`), sequência máxima de 6 dias, teto semanal e diagnóstico de déficit (`CT21`).
- **APIs Operacionais & Planejamento:** Endpoints `/employees`, `/employees/{id}/absences`, `/shifts`, `/demand`, `/agreements`, `/staffing/estimate`, `/optimization-jobs`, `/plans/{id}/publish`, `/imports` e `/exports/{plan_id}`.
- **Interface Web:** Páginas **Cadastros & Efetivo** (`/operacao`) e **Planejamento & Solver** (`/planejamento`).
- **Testes:** 34/34 testes backend aprovados (incluindo `MTCT01`, `MTCT09`, `MTCT14`, `CT20`, `CT21`, `CT24`).

## [0.1.0] - 2026-12-03 (Fase 1 — MVP Prioritário Concluído)
### Adicionado
- **Documentação:** `docs/ARCHITECTURE.md`, `docs/DATABASE_MODEL.md`, `docs/IMPLEMENTATION_PLAN.md`, `docs/REQUIREMENTS_TRACEABILITY.md`, `docs/SECURITY.md`, `docs/LEGAL_RULES.md`, `TASKS.md`, `AGENTS.md`, `README.md`.
- **Infraestrutura:** `compose.yaml`, `compose.dev.yaml`, `infra/nginx/nginx.conf`, Dockerfiles multi-stage (`backend/Dockerfile`, `frontend/Dockerfile`), `.env.example`, `.gitignore`, `.dockerignore`.
- **Fundação Multi-Tenant & RLS:** Schema PostgreSQL com `tenant_id`, chaves compostas `(tenant_id, id)`, políticas RLS fail-closed com role `app_runtime`, `SET LOCAL app.current_tenant_id`, autenticação JWT, RBAC granular, painel SaaS, painel da empresa, auditoria segregada e seed com 2 empresas fictícias (`Alfa Logística` e `Beta Saúde`).
- **Motor Temporal & Conformidade (Domínio Puro):** Expansão de ciclos (5x2, 6x1, 12x36 diurno/noturno/misto, ciclos personalizados), cálculo de horas efetivas, horas noturnas equivalentes (52m30s), virada de meia-noite/mês/ano, vigências EC 141/2026 (44h/42h/40h) e avaliador determinístico com os 4 status oficiais (`VÁLIDO NO PERFIL`, `CONDICIONAL`, `INVÁLIDO`, `INCONCLUSIVO`).
- **API REST (`/api/v1`) & Interface Web (pt-BR):** Calculadora avulsa (anônima e autenticada), editor visual de ciclos, calendário semanal/mensal acessível, biblioteca de modelos versionados, catálogo normativo e painéis administrativos.
- **Testes:** 28 testes backend (`pytest` unitários CT01–CT30, Hypothesis por propriedades e integração RLS em PostgreSQL real) e testes frontend (`vitest`).
