# AGENTS.md — Diretrizes para Agentes de Engenharia

1. **Fonte da Verdade:** `PRD_Motor_de_Escalas (1).md` e documentos em `docs/`.
2. **Idioma:**
   - Interface do usuário, mensagens de validação, evidências jurídicas e documentação em **Português do Brasil (pt-BR)**.
   - Código, identificadores, classes, funções e comentários técnicos em **Inglês**.
3. **Regra de Ouro Multi-Tenant:**
   - Nunca confiar em `tenant_id` enviado pelo cliente.
   - Toda tabela privada deve possuir `tenant_id NOT NULL` e política RLS fail-closed.
   - Usar `SET LOCAL app.current_tenant_id` dentro de transações explícitas.
4. **Regra de Ouro do Motor Trabalhista:**
   - Domínio puro em `backend/app/domain/` sem dependência de FastAPI, SQLAlchemy ou React.
   - Nunca usar `float` para valores financeiros ou frações críticas de tempo; usar inteiros (segundos) ou `Decimal`.
   - Nunca inventar interpretações jurídicas: quando faltar parâmetro ou homologação, retornar `INCONCLUSIVO` ou `CONDICIONAL`.
5. **Qualidade:**
   - Executar `pytest` (incluindo testes de RLS em PostgreSQL real) e `vitest` antes de declarar qualquer etapa concluída.
