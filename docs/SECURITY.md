# Segurança e Isolamento Multi-Tenant

## 1. Modelo de Ameaças e Controles

1. **Vazamento Cross-Tenant (IDOR / Broken Access Control):**
   - **Controle 1 (Backend):** O `tenant_id` ativo é extraído exclusivamente do JWT assinado (`active_tenant_id`) e validado contra `memberships` (`status = 'active'`) e `tenants` (`status IN ('trial', 'active')`) no banco. Parâmetros `tenant_id` enviados no corpo/query são ignorados ou rejeitados se divergirem.
   - **Controle 2 (Banco de Dados — RLS):** Todas as tabelas privadas têm `ENABLE ROW LEVEL SECURITY` e `FORCE ROW LEVEL SECURITY`. A role `app_runtime` não possui `BYPASSRLS`. Sem `SET LOCAL app.current_tenant_id`, nenhuma linha é visível ou gravável (fail-closed).
   - **Controle 3 (Integridade Relacional):** FKs compostas `(tenant_id, id)` impedem associação entre registros de empresas diferentes.
2. **Pool de Conexões e Vazamento de Sessão:**
   - Uso obrigatório de `SET LOCAL` dentro de blocos transacionais explícitos (`async with session.begin()` / `with session.begin()`), resetando automaticamente ao encerrar/fazer rollback da transação.
3. **Separação de Credenciais:**
   - `MIGRATION_DATABASE_URL`: usada apenas pelo serviço `migrate` (Alembic) e criação de políticas RLS.
   - `DATABASE_URL`: usada pelo `backend` e `worker` com a role restrita `app_runtime`.
4. **Autenticação e Senhas:**
   - Hash de senhas com `argon2` / `bcrypt` (passlib/pwdlib).
   - Tokens JWT assinados com algoritmo HS256/RS256 e segredo via variável de ambiente (`JWT_SECRET_KEY`), nunca hardcoded em produção.
5. **Simulador Anônimo:**
   - Endpoint público `/api/v1/simulations/public` opera estritamente em memória no domínio puro, sem acesso a banco de dados privado, com rate limiting por IP via Redis e limite máximo de janela/dias de ciclo.
6. **Cache e Filas (Redis/RQ):**
   - Chaves de cache prefixadas com `tenant:{tenant_id}:...` (ou `public:sim:...` para anônimo).
   - Jobs RQ recebem `tenant_id` e `actor_user_id` no payload e reabrem transação com `SET LOCAL app.current_tenant_id` antes de qualquer consulta.
7. **LGPD e Logs:**
   - Logs estruturados em JSON registram `request_id`, `tenant_id`, `user_id` e ação, sem expor senhas, tokens ou dados pessoais sensíveis.
