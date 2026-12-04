# Wars Lab — Plataforma Universal de Jornadas e Escalas de Trabalho

Plataforma SaaS multi-tenant para modelagem, simulação, validação determinística e auditoria de jornadas e escalas de trabalho brasileiras (CLT, EC 141/2026, Decreto 13.173/2026, Portaria MTE 2.041/2026).

> **Status:** Fase 1 (MVP Prioritário) concluída e validada.

## Pré-requisitos

- Docker e Docker Compose (`docker compose` ou `docker-compose`)
- Porta `80` disponível (ou configurada via `APP_PORT` no `.env`)

## Instalação e Execução

1. Copie o arquivo de variáveis de ambiente:
```bash
cp .env.example .env
```

2. Suba a aplicação completa (PostgreSQL, Redis, migrations + seed, FastAPI, Worker RQ e Frontend React/Nginx):
```bash
docker compose up --build -d
# ou, em ambientes com docker-compose standalone:
DOCKER_BUILDKIT=0 docker-compose up --build -d
```

3. Acesse os serviços:
- **Aplicação Web (pt-BR):** `http://localhost`
- **Calculadora Avulsa (sem login):** `http://localhost/calculadora`
- **Documentação OpenAPI:** `http://localhost/api/docs`
- **Healthcheck Readiness:** `http://localhost/api/v1/health/ready`

## Execução dos Testes

### Backend (Unitários, Propriedades Hypothesis e Isolamento RLS em PostgreSQL real)
```bash
docker-compose exec -T backend pytest -v
```

### Frontend (Vitest)
```bash
cd frontend && npm install && npm test
```

## Backup e Restauração do PostgreSQL

- **Backup:**
```bash
docker-compose exec -T db pg_dump -U wars_migrator -d wars_escalas -Fc > backup_wars_escalas.dump
```
- **Restauração:**
```bash
docker-compose exec -T db pg_restore -U wars_migrator -d wars_escalas --clean --if-exists < backup_wars_escalas.dump
```

---

## Roteiro de Demonstração da Fase 1

### 1. Simulação Avulsa sem Cadastro de Funcionários
1. Acesse `http://localhost/calculadora` (não requer login).
2. Selecione o template **5x2 Administrativo (08:00–17:00)**, informe o período `01/01/2028` a `31/12/2028` e clique em **Validar Escala**.
3. Observe o status **`VÁLIDO NO PERFIL`**, totais de horas, menor interjornada e o calendário mensal/semanal.
4. Altere o template para **12x36 Noturno (19:00–07:00+1)** com o checkbox de ACT/CCT desmarcado e clique em **Validar Escala**.
5. Observe o status **`CONDICIONAL`** com a evidência `RN036B` exigindo instrumento autorizador, e o cálculo das horas noturnas equivalentes (52m30s) com indicador `+1` nos turnos que atravessam a meia-noite.

### 2. Isolamento Multi-Tenant e Troca de Empresa
1. Acesse `http://localhost/login`.
2. Entre como **`rh@alfa.example.com`** / **`Alfa@2026!`** e acesse **Biblioteca de Modelos**: apenas os modelos da *Alfa Logística* são visíveis.
3. Faça logout e entre como **`consultor@warslab.example.com`** / **`Consultor@2026!`** (usuário vinculado a duas empresas).
4. Utilize o seletor **Empresa ativa** no cabeçalho para alternar entre **Alfa Logística** (`RH_DP`) e **Beta Saúde** (`AUDITOR`), verificando a troca imediata de contexto, permissões e dados isolados.

### 3. Administração SaaS
1. Entre como **`admin@warslab.example.com`** / **`WarsLab@2026!`**.
2. Acesse **Painel SaaS** no menu lateral para visualizar empresas, provisionar um novo tenant ou suspender/reativar um cliente.

## Documentação Técnica

- [Arquitetura](docs/ARCHITECTURE.md)
- [Modelo de Dados e RLS](docs/DATABASE_MODEL.md)
- [Plano de Implementação](docs/IMPLEMENTATION_PLAN.md)
- [Matriz de Rastreabilidade](docs/REQUIREMENTS_TRACEABILITY.md)
- [Segurança Multi-Tenant](docs/SECURITY.md)
- [Base Normativa e Regras](docs/LEGAL_RULES.md)
