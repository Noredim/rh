# Modelagem de Dados — PostgreSQL & RLS

**Versão:** 1.0 (Fase 1) | **Banco:** PostgreSQL 16

## 1. Classificação de Tabelas (Global vs Privada)

| Tipo | Tabelas | Isolamento |
|---|---|---|
| **Globais (Plataforma / Catálogo)** | `users`, `plans`, `legal_sources`, `legal_profiles`, `rule_set_versions`, `rule_definitions`, `public_templates` | Sem `tenant_id`; leitura controlada por papel/API; catálogo legal somente leitura para tenants |
| **Vínculo Identidade ↔ Tenant** | `tenants`, `memberships`, `invitations`, `support_access_grants` | Protegidas por autorização de plataforma/usuário/tenant |
| **Privadas (Tenant-Scoped com RLS)** | `tenant_settings`, `tenant_branding`, `subscriptions`, `entitlements`, `tenant_usage`, `roles`, `permissions`, `role_permissions`, `membership_roles`, `scope_grants`, `companies`, `units`, `sectors`, `holidays`, `collective_agreements`, `schedule_models`, `model_versions`, `cycle_days`, `validation_runs`, `findings`, `audit_events` | `tenant_id UUID NOT NULL`, FK composta `(tenant_id, id)`, **RLS obrigatória (fail-closed)** |

## 2. Diagrama Entidade-Relacionamento (Núcleo Fase 1)

```mermaid
erDiagram
    TENANTS ||--o{ MEMBERSHIPS : has
    USERS ||--o{ MEMBERSHIPS : has
    TENANTS ||--|| TENANT_SETTINGS : has
    TENANTS ||--o{ SUBSCRIPTIONS : has
    PLANS ||--o{ SUBSCRIPTIONS : defines
    TENANTS ||--o{ ROLES : defines
    MEMBERSHIPS ||--o{ MEMBERSHIP_ROLES : assigned
    ROLES ||--o{ MEMBERSHIP_ROLES : grants
    TENANTS ||--o{ COMPANIES : owns
    COMPANIES ||--o{ UNITS : contains
    UNITS ||--o{ SECTORS : contains
    TENANTS ||--o{ SCHEDULE_MODELS : owns
    SCHEDULE_MODELS ||--o{ MODEL_VERSIONS : versions
    MODEL_VERSIONS ||--o{ CYCLE_DAYS : contains
    TENANTS ||--o{ VALIDATION_RUNS : records
    VALIDATION_RUNS ||--o{ FINDINGS : produces
    TENANTS ||--o{ AUDIT_EVENTS : logs
```

## 3. Estratégia de Row-Level Security (RLS)

Todas as tabelas privadas possuem política equivalente a:

```sql
ALTER TABLE <tabela> ENABLE ROW LEVEL SECURITY;
ALTER TABLE <tabela> FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_policy ON <tabela>
    USING (
        current_setting('app.bypass_rls', true) = 'on'
        OR tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
    )
    WITH CHECK (
        current_setting('app.bypass_rls', true) = 'on'
        OR tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
    );
```

- **Fail-closed:** Se `app.current_tenant_id` não estiver definido na transação (ou for string vazia), `NULLIF(..., '')::uuid` retorna `NULL`, e `tenant_id = NULL` é sempre falso, bloqueando qualquer leitura ou escrita.
- **Role de Runtime (`app_runtime`):** Criada sem `SUPERUSER` e sem `BYPASSRLS`. Todas as tabelas pertencem à role de migration (`postgres` / `app_migrator`).
- **Contexto Transacional (`SET LOCAL`):** Em cada sessão SQLAlchemy para requisição ou job de tenant, executa-se `SET LOCAL app.current_tenant_id = :tid`, garantindo que o pool de conexões nunca vaze contexto para a próxima transação.
- **Chaves Compostas:** Relacionamentos privados usam `FOREIGN KEY (tenant_id, parent_id) REFERENCES parent_table (tenant_id, id)` para impedir no nível do banco qualquer vínculo acidental entre registros de empresas diferentes (MT006 / MTCT05).

## 4. Entidades Principais (Fase 1)

1. **`tenants`**: `id (UUID PK)`, `slug (UNIQUE)`, `legal_name`, `trade_name`, `cnpj`, `timezone`, `status (trial|active|suspended|closed)`, `created_at`, `updated_at`.
2. **`users`**: `id (UUID PK)`, `email (UNIQUE)`, `full_name`, `password_hash`, `is_platform_admin`, `is_active`, `created_at`.
3. **`memberships`**: `id (UUID PK)`, `tenant_id (FK)`, `user_id (FK)`, `status (active|invited|revoked)`, `created_at`, `UNIQUE(tenant_id, user_id)`.
4. **`roles` & `permissions` & `scope_grants`**: RBAC granular por tenant e escopo opcional de unidade/setor.
5. **`plans` & `subscriptions`**: Limites configuráveis (`max_users`, `max_units`, `max_models`, `max_simulations_per_day`, `modules`).
6. **`legal_sources`, `legal_profiles`, `rule_set_versions`, `rule_definitions`**: Catálogo normativo versionado com `valid_from`, `valid_to`, `approval_status (homologated|pending|draft|deprecated)`, `legal_basis`, `parameters (JSONB)`.
7. **`schedule_models`, `model_versions`, `cycle_days`**: Modelos independentes de `employee_id`, com `cycle_type`, `anchor_date`, `timezone`, `legal_profile_code`, `status (draft|homologated|archived)`, `version_number`.
8. **`validation_runs`, `findings`**: Registro imutável de simulações/validações executadas, com hash dos inputs, versões de regras utilizadas, status global e lista de ocorrências detalhadas.
9. **`audit_events`**: `id`, `tenant_id`, `actor_user_id`, `action`, `resource_type`, `resource_id`, `decision`, `details (JSONB)`, `created_at`.
