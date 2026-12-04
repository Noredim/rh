# Arquitetura do Sistema — Plataforma Universal de Jornadas e Escalas (Wars Lab)

**Versão:** 1.0 (Fase 1 — MVP) | **Data-base:** 03/12/2026 | **Idioma:** pt-BR

## 1. Visão Geral

A plataforma é um **monólito modular multi-tenant** com worker assíncrono separado, projetada para modelar, simular, validar, dimensionar, gerar e auditar jornadas e escalas de trabalho brasileiras.

O núcleo de cálculo e conformidade reside em um **domínio Python puro** (`backend/app/domain/`), totalmente desacoplado de framework web (FastAPI), ORM (SQLAlchemy) e interface (React). Isso garante determinismo, reprodutibilidade, testabilidade por propriedades (Hypothesis) e evolução segura das regras trabalhistas.

## 2. Diagrama de Arquitetura

```mermaid
flowchart LR
    User[Navegador / Usuário] --> Nginx[Nginx Reverse Proxy :80]
    Nginx -->|/api/*| API[Backend FastAPI :8000]
    Nginx -->|/*| Web[Frontend React + Vite]
    API --> PG[(PostgreSQL 16 + RLS)]
    API --> Redis[(Redis 7)]
    Worker[Worker RQ] --> PG
    Worker --> Redis
    API --> Domain[Domínio Puro: Motor Temporal + Conformidade]
    Worker --> Domain
```

## 3. Estrutura de Diretórios

```text
/
  compose.yaml                 # Produção / homologação
  compose.dev.yaml             # Override de desenvolvimento (hot reload)
  .env.example                 # Variáveis de ambiente modelo
  .gitignore
  TASKS.md                     # Controle contínuo de tarefas
  CHANGELOG.md                 # Registro de alterações
  AGENTS.md                    # Convenções para agentes de IA
  README.md                    # Guia de instalação, execução e demo
  docs/
    ARCHITECTURE.md            # Este documento
    DATABASE_MODEL.md          # Modelagem ER, RLS e chaves compostas
    IMPLEMENTATION_PLAN.md     # Roadmap e dependências entre módulos
    REQUIREMENTS_TRACEABILITY.md # Matriz RF/RN/MT -> CT/MTCT
    SECURITY.md                # Isolamento multi-tenant, RBAC, LGPD
    LEGAL_RULES.md             # Base normativa, vigências e status
  infra/
    nginx/
      nginx.conf               # Proxy reverso /api -> backend, /* -> frontend
  backend/
    Dockerfile                 # Multi-stage Python 3.12-slim
    pyproject.toml             # Dependências fixadas e configuração pytest/ruff
    alembic.ini
    migrations/                # Migrations versionadas (credencial owner)
    app/
      main.py                  # Entrypoint FastAPI + middlewares + healthchecks
      core/                    # Config, logging estruturado JSON, database, redis
      security/                # JWT, senhas Argon2/bcrypt, RBAC, contexto de tenant
      persistence/             # Models SQLAlchemy 2, repositórios base tenant-scoped
      domain/                  # Domínio puro (sem I/O, sem ORM, sem FastAPI)
        calendar/              # Expansão de ciclos, viradas de dia/mês/ano, feriados
        models/                # Estruturas imutáveis de jornada, turno, intervalo
        rules/                 # Catálogo versionado de regras normativas e vigências
        validation/            # Avaliador determinístico, evidências e 4 status
        optimization/          # Interface/stub para OR-Tools CP-SAT (Fase 2)
        payroll/               # Equivalência noturna e métricas (Fase 1/3)
      services/                # Casos de uso (Auth, Tenant, Simulation, ModelLibrary, Audit)
      api/v1/                  # Routers REST (/auth, /me, /platform, /tenant, /simulations, /models, /rulesets)
      jobs/                    # Worker RQ e tarefas assíncronas tenant-scoped
      seed.py                  # Seed idempotente (plataforma + 2 empresas fictícias)
    tests/
      unit/                    # Testes unitários do domínio e regras (CT01..CT30)
      properties/              # Testes Hypothesis (invariantes temporais)
      integration/             # Testes com PostgreSQL real + RLS (MTCT01..MTCT18)
      fixtures/                # Massas de dados fictícias
  frontend/
    Dockerfile                 # Multi-stage Node 22 build -> Nginx static
    package.json
    vite.config.ts
    tailwind.config.ts
    src/
      api/                     # Cliente HTTP, interceptors de tenant, tipos OpenAPI
      components/              # Componentes UI reutilizáveis (shadcn-style + Tailwind)
      features/
        auth/                  # Login, troca de empresa ativa
        dashboard/             # Visão geral e alertas
        calculator/            # Calculadora avulsa + editor visual de ciclos
        calendar/              # Calendário mensal/semanal acessível (não só cor)
        models/                # Biblioteca de modelos versionados
        rules/                 # Administração e consulta de regras normativas
        tenant-admin/          # Gestão de usuários, papéis, configurações e auditoria
        platform-admin/        # Painel SaaS (tenants, planos, suspensão)
      pages/                   # Rotas da aplicação
      tests/                   # Testes Vitest
```

## 4. Princípios Arquiteturais

1. **Multi-Tenancy P0 (Shared DB, Shared Schema + RLS):**
   - Toda tabela privada possui `tenant_id UUID NOT NULL`.
   - O backend deriva o `tenant_id` exclusivamente do token/contexto autenticado e valida o membership ativo no PostgreSQL a cada requisição.
   - A conexão SQLAlchemy de runtime utiliza uma role sem privilégio `BYPASSRLS` nem ownership das tabelas (`app_runtime`), executando `SET LOCAL app.current_tenant_id = '<uuid>'` no início de cada transação (fail-closed).
   - Migrations utilizam credencial separada (`app_migrator` / superuser).
2. **Domínio Determinístico e Independente:**
   - O motor temporal trabalha com instantes em UTC, datas/horários no timezone IANA configurado (padrão `America/Cuiaba` ou do modelo/empresa), intervalos semiabertos `[início, fim)`, e precisão em segundos inteiros / `Decimal` para equivalência noturna.
   - Nunca emite aprovação jurídica absoluta apenas pelo nome da escala; retorna um dos 4 status: `VÁLIDO NO PERFIL`, `CONDICIONAL`, `INVÁLIDO`, `INCONCLUSIVO`.
3. **Segregação de Dados Públicos vs Privados:**
   - Simulações avulsas anônimas executam no domínio puro em memória (com rate limiting e limite de janela), sem leitura ou escrita em tabelas privadas de tenants.
   - Catálogo legal global e templates públicos são somente leitura para tenants; ao copiar um template, cria-se um registro privado independente no tenant.
