# Plano de Melhoria de Fluxo e Experiência — Tudo 100% Dentro da Ferramenta

**Data:** 03/12/2026 | **Objetivo:** Eliminar dependências externas (`/api/docs`, JSON manual) e unificar o fluxo completo **Dimensionamento → Efetivo → Vínculo de Escala → Geração e Visualização** dentro da interface web.

---

## 1. Diagnóstico: Por que o fluxo ficou fragmentado?

Durante a implementação incremental das Fases 1, 2 e 3, os módulos foram construídos espelhando os blocos da API, gerando **4 quebras de continuidade** para o usuário final:

1. **Telas incompletas na UI de Operação (`/operacao`):**
   - O backend já possui endpoints para **Demandas** (`POST /api/v1/demand`), **Férias/Afastamentos** (`POST /api/v1/employees/{id}/absences`) e **Instrumentos Coletivos** (`POST /api/v1/agreements`), mas esses formulários não foram expostos na interface web. Por isso, o treinamento acabou precisando recorrer ao `/api/docs` (Swagger) para cadastrar uma demanda antes de rodar o solver.
2. **Exportação JSON confundida com fluxo operacional:**
   - O botão "Exportar JSON" em `/modelos` foi criado apenas para portabilidade (`RF005`), mas faltou o botão **"Aplicar Modelo ao Efetivo"** (`RF014`), que permite vincular um modelo já validado (`5x2`, `12x36`, etc.) diretamente a um ou mais funcionários dentro do sistema.
3. **Dimensionamento Teórico (`RF013`) desconectado da linguagem operacional:**
   - O campo *"Jornadas/pessoa na semana"* força o usuário a fazer conta manual (ex.: saber que `12x36` equivale a `3,5` jornadas/semana em média), além de não distinguir cobertura de **12h (1 turno)** vs **24h (dia + noite)**.
4. **Planejamento (`/planejamento`) sem Matriz Visual:**
   - Ao gerar uma escala pelo solver CP-SAT, a tela mostra apenas o resumo e o botão de download CSV, sem exibir a **Matriz Funcionários × Datas** diretamente na tela para conferência antes de publicar.

---

## 2. Análise Consolidada do Dimensionamento Inteligente (`RF013`)

### Problema no 12x36
- Na escala `12x36`, o ciclo é de **48h (2 dias)**, alternando semanas de 4 plantões e semanas de 3 plantões (média de **3,5 plantões/semana**).
- Exemplo prático: **2 postos/dia**, **7 dias/semana**, em **12x36**:
  - Se cada posto opera **12h/dia** (1 turno): `2 × 7 = 14 plantões/semana ÷ 3,5 = 4 pessoas` (2 na Turma A, 2 na Turma B).
  - Se cada posto opera **24h/dia** (dia + noite): `4 pessoas (dia) + 4 pessoas (noite) = 8 pessoas`.

### Melhoria Proposta
1. Substituir o campo numérico solto por:
   - **Regime da equipe:** `5x2 (5 jor/sem)`, `6x1 (6 jor/sem)`, `12x36 (3,5 jor/sem — ciclo 48h)` ou `Personalizado`.
   - **Cobertura diária do posto:** `1 turno (ex: 8h ou 12h)` ou `24h contínuas (2 turnos: Dia + Noite)`.
   - **Dias de operação na semana:** `5 dias (Seg–Sex)`, `6 dias (Seg–Sáb)` ou `7 dias (Todos os dias)`.
2. Exibir resultado explicado em linguagem humana (número de turmas, recomendação de folguista com margem de absenteísmo e alerta sobre teto mensal no `12x36`).
3. Botão direto **"Criar Turnos e Demandas Sugeridos"** a partir do dimensionamento, evitando redigitação.

---

## 3. Plano de Implementação (Unificação 100% na UI)

| Etapa | Escopo | Arquivos Afetados |
|---|---|---|
| **Etapa 1 — Dimensionamento Inteligente (`RF013`)** | Atualizar `POST /api/v1/staffing/estimate` para aceitar `regime_type` (`5x2`, `6x1`, `12x36`, `custom`) e `coverage_mode` (`single_shift`, `24h`), retornando cálculo por turmas e explicação em pt-BR. Atualizar UI em `/operacao`. | `backend/app/api/v1/operational.py`, `frontend/src/pages/OperationalCadastrosPage.tsx` |
| **Etapa 2 — Cadastros Completos na UI (`/operacao`)** | Adicionar abas/seções na própria UI para: **1) Funcionários + Férias/Afastamentos** (com alerta CLT 134 §3º); **2) Turnos + Demandas (Vagas por Turno)**; **3) Instrumentos Coletivos (ACT/CCT)**. Eliminar qualquer necessidade de `/api/docs`. | `frontend/src/pages/OperationalCadastrosPage.tsx` |
| **Etapa 3 — Vínculo Direto de Escala ao Efetivo (`RF014`)** | Criar endpoint `POST /api/v1/employees/{id}/apply-model` (e lote para múltiplos funcionários com fase/turma inicial A/B) que expande o `ScheduleModel` escolhido, valida contra férias/regras e grava as alocações em um `SchedulePlan`. Expor botão **"Aplicar ao Efetivo"** em `/modelos` e no card do funcionário em `/operacao`. | `backend/app/api/v1/planning.py`, `frontend/src/pages/ModelsLibraryPage.tsx`, `frontend/src/pages/OperationalCadastrosPage.tsx` |
| **Etapa 4 — Matriz Visual Funcionários × Datas (`/planejamento`)** | Exibir a grade visual interativa (**Funcionários nas linhas × Dias nas colunas**) diretamente em `/planejamento` ao selecionar um plano ou gerar pelo Solver CP-SAT, diferenciando turnos diurnos, noturnos, folgas e férias (com ícones + texto), além de permitir publicar e exportar. | `frontend/src/pages/CollectivePlanningPage.tsx` |
| **Etapa 5 — Testes & Atualização do Guia** | Adicionar testes backend para o vínculo modelo→efetivo (`RF014`) e novo `staffing/estimate`, validar build/Vitest no frontend e atualizar `docs/TRAINING_GUIDE.md` para fluxo 100% visual na UI. | `backend/tests/`, `frontend/src/tests/`, `docs/TRAINING_GUIDE.md` |

---

## 4. Fluxo Final Esperado para o Usuário (Zero Ferramentas Externas)

1. **Simular / Escolher Modelo** (`/calculadora` ou `/modelos`) → Validar e homologar.
2. **Dimensionar e Cadastrar** (`/operacao`) → Calcular efetivo por regime (`5x2`, `12x36`, `24h`), cadastrar funcionários, férias, turnos, demandas e ACT/CCT.
3. **Vincular ou Gerar** (`/modelos` ou `/planejamento`) → Ou aplica um modelo diretamente aos funcionários (Turma A / Turma B) ou gera automaticamente via Solver CP-SAT.
4. **Conferir na Matriz, Publicar e Apurar** (`/planejamento` e `/analises`) → Visualizar a matriz Funcionários × Datas, publicar atomicamente, controlar Banco de Horas e simular Folha Indicativa.

---

## 5. Padrão Visual Guiado e Insights Preventivos (Referência dos Prints)

Para evitar que o usuário preencha parâmetros errados antes mesmo de clicar em "Validar" ou "Gerar", a interface da **Calculadora (`/calculadora`)** e do **Planejamento (`/planejamento`)** deve adotar **insights preventivos contextuais** em cada etapa:

1. **Seletor Visual de Tipo de Escala + Guia em 3 Passos:**
   - Cards clicáveis de topo (`5x2`, `6x1`, `5x1`, `6x2`, `12x36`) com preenchimento automático dos horários padrão.
   - Caixa informativa *"Como configurar sua escala em 3 passos"* logo abaixo da seleção.
2. **Insight Anti-Erro: Jornada do Colaborador vs. Funcionamento da Empresa:**
   - Caixa azul preventiva junto à seleção de dias:
     > *"Marque aqui os dias que **cada colaborador** trabalha (`5x2 = 5 dias`, `6x1 = 6 dias`). **Isto não é o funcionamento da empresa.** Se a empresa abre 7 dias por semana, o revezamento da equipe para cobrir todos os dias é feito no Planejamento Coletivo."*
3. **Editor de Turno em 4 Blocos Coloridos + Correção em 1 Clique:**
   - **Entrada** (verde), **Intervalo Início** (amarelo), **Intervalo Fim** (amarelo) e **Saída** (azul), com pills rápidas no 12x36 (`Diurno 07:00–19:00`, `Noturno 19:00–07:00`, `Personalizado`).
   - Se a jornada ultrapassar 6h sem intervalo, exibir alerta inline da **CLT Art. 71** com botão **`✓ Aplicar intervalo sugerido (13:00 – 14:00)`** (ou `01:00 – 02:00` no noturno).
   - Se houver trabalho entre `22:00` e `05:00`, exibir barra explicativa da **Hora Noturna Reduzida (Art. 73 CLT / ficta 8/7)** e 4 cards de resumo em tempo real (**Normais**, **Noturnas**, **Total / Turno**, **Plantões/semana**).
4. **Matriz Mensal Interativa com Legenda `T / F / FE / FC` e Domingos em Vermelho:**
   - Cabeçalho com Domingos destacados em vermelho (`1 Dom`, `8 Dom`...) e dias úteis em verde.
   - Células compactas com sigla + horário (`T 08:00–17:00`, `F`, `FE`, `FC`) e resumo explicando a média semanal (ex.: *"48h em uma semana / 36h na outra → média de 42h"*).

