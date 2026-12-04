# Plano de Treinamento Prático — Fluxo Completo 100% na Ferramenta

Este roteiro guia você passo a passo dentro da interface web **Wars Lab** (`http://localhost`) simulando toda a operação para **1 funcionário fictício**, sem precisar abrir Swagger ou exportar/importar JSON manualmente.

## Cenário Fictício do Treinamento
- **Empresa:** Alfa Logística (`rh@alfa.example.com` / `Alfa@2026!`)
- **Funcionário:** João da Silva | **Matrícula:** `1001` | **Cargo:** `Operador Logístico`
- **Modelo de Escala:** `5x2 Administrativo (08:00–17:00)` (e teste de dimensionamento `12x36`)

---

## Módulo 1 — Acesso e Contexto (`http://localhost/login`)
1. Entre com **`rh@alfa.example.com`** e senha **`Alfa@2026!`**.
2. Confirme no cabeçalho a empresa ativa: **`Alfa Logística`**.

---

## Módulo 2 — Simular e Salvar a Escala na Calculadora (`/calculadora`)
1. Em **Carregar Template**, selecione **`5x2 Administrativo (08:00–17:00)`**.
2. Clique em **Validar Escala** e confira o status **`VÁLIDO NO PERFIL`** e o calendário Mensal/Semanal.
3. Clique em **Salvar na Biblioteca** para gravar o modelo dentro da empresa.

---

## Módulo 3 — Dimensionar e Cadastrar Efetivo, Férias, Turno e Demanda (`/operacao`)
1. Acesse **Cadastros & Efetivo** (`/operacao`).
2. **Dimensionamento Inteligente (RF013):**
   - Selecione Regime **`12x36 (média 3,5/sem)`**, Cobertura **`1 turno/dia`** (ou `24h contínuas`), **`2`** postos e **`7`** dias/semana → clique em **Calcular Efetivo** e veja a explicação automática por turmas (`4` ou `8` pessoas).
3. **Funcionários:**
   - Preencha Matrícula `1001`, Nome `João da Silva`, Cargo `Operador Logístico` e clique em **Cadastrar Funcionário**.
4. **Férias e Afastamentos:**
   - Selecione `1001 — João da Silva`, escolha `Férias` (ex.: `2027-07-05` a `2027-07-06`) e clique em **Registrar Férias / Afastamento**.
5. **Turnos e Demandas:**
   - Crie o turno `M1` (`08:00` às `17:00`) e, logo ao lado em **Demanda Operacional**, selecione o turno `M1`, informe `1` vaga e clique em **Cadastrar Demanda**.

---

## Módulo 4 — Vincular Escala Diretamente ao Funcionário (`/modelos`)
1. Acesse **Biblioteca de Modelos** (`/modelos`).
2. No modelo desejado, clique em **Aplicar ao Efetivo**.
3. Selecione **`1001 — João da Silva`**, escolha a turma (`Dia 1 / Turma A`), o período e clique em **Gerar Escala do Efetivo**.
   - O sistema pula automaticamente os dias de férias registrados no Módulo 3.
4. Clique em **Abrir Matriz em Planejamento →** (ou acesse **Planejamento & Solver**).

---

## Módulo 5 — Conferir Matriz Visual, Rodar Solver e Publicar (`/planejamento`)
1. Em **Planejamentos**, clique em **Ver Matriz** para visualizar a grade **Funcionários × Datas** diretamente na tela.
2. Teste também o botão **Gerar Escala** no card **Solver CP-SAT** para gerar automaticamente a partir das demandas cadastradas no Módulo 3.
3. Clique em **Publicar** (revalidação atômica) e em **CSV** se desejar exportar.

---

## Módulo 6 — Banco de Horas, Folha Indicativa e Auditoria (`/analises` e `/auditoria`)
1. Em **Banco de Horas & Folha** (`/analises`), selecione `1001 — João da Silva`, lance `+ Crédito (min)` / `- Débito (min)` e simule a **Folha Indicativa** em BRL.
2. Em **Auditoria** (`/auditoria`), confira o histórico completo de todas as operações executadas.
