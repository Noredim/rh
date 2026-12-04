# Plano de Implementação — Plataforma de Jornadas e Escalas

**Foco Atual:** Fase 1 — MVP Prioritário

## 1. Etapas da Fase 1

| Etapa | Escopo | Dependências | Critério de Conclusão |
|---|---|---|---|
| **1. Infraestrutura** | Repo modular, Dockerfiles multi-stage, `compose.yaml`, `compose.dev.yaml`, Nginx, PostgreSQL, Redis, FastAPI, Worker RQ, Alembic, React/Vite, healthchecks, logs JSON | Nenhuma | `docker compose up --build -d` sobe todos os serviços saudáveis |
| **2. Fundação SaaS** | Auth JWT, Users, Tenants, Memberships, RBAC, RLS (`app_runtime`), Tenant Settings, Plans/Subscriptions, Onboarding, Audit, Painel SaaS/Empresa, Seed com 2 empresas fictícias | Etapa 1 | Testes MTCT01–MTCT18 aprovados em PostgreSQL real |
| **3. Motor de Jornadas** | Domínio puro: expansão de ciclos, 5x2, 6x1, 12x36 diurno/noturno/misto, ciclos N dias, intervalos, interjornada, repousos, horas noturnas (52m30s), viradas de dia/mês/ano | Etapa 1 | Testes unitários e Hypothesis aprovados |
| **4. Motor de Conformidade** | Regras versionadas (`RN001`–`RN028`, `RN036A`–`F`), vigências EC 141/2026 (44h/42h/40h), 4 status (`VÁLIDO NO PERFIL`, `CONDICIONAL`, `INVÁLIDO`, `INCONCLUSIVO`), evidências e sugestões | Etapa 3 | Casos de teste CT01–CT30 aplicáveis à Fase 1 aprovados |
| **5. Calculadora & Biblioteca** | Endpoints `/api/v1/simulations`, `/api/v1/models`, `/api/v1/validations`, `/api/v1/legal-profiles`, `/api/v1/rulesets`; simulação anônima com rate limit; versionamento e import/export JSON | Etapas 2, 3, 4 | API OpenAPI completa e testada |
| **6. Interface Web (pt-BR)** | Login, Seletor de Empresa, Dashboard, Calculadora Avulsa, Editor Visual de Ciclos, Calendário Semanal/Mensal acessível, Resultados, Biblioteca de Modelos, Regras, Admin SaaS/Empresa, Auditoria | Etapa 5 | Vitest aprovado + fluxo E2E funcional via Nginx |
| **7. Validação Final Fase 1** | Execução integral de testes, revisão de segurança/RLS, atualização de `TASKS.md`, `CHANGELOG.md`, `README.md` e roteiro de demonstração | Etapa 6 | Todos os critérios da seção 10 do prompt e DoD do PRD atendidos |

## 2. Fases Futuras (Fora do escopo de execução imediata até aprovação da Fase 1)

- **Fase 2 — Operacional:** Funcionários, contratos, instrumentos coletivos completos, demanda por posto/faixa horária, dimensionamento, solver OR-Tools CP-SAT, editor manual drag-and-drop, publicação atômica, importação/exportação CSV/XLSX/PDF.
- **Fase 3 — Expansão:** Pacotes normativos setoriais completos, folha indicativa, banco de horas, integração ponto/eSocial, app colaborador e analytics.
