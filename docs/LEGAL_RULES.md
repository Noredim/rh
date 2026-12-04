# Base Normativa, Vigências e Regras Trabalhistas

> **Aviso de Conformidade:** Este sistema é um motor determinístico de apoio à análise de jornadas. Nenhuma escala é declarada juridicamente válida apenas pelo nome comercial (ex.: "5x2" ou "12x36"). A conformidade depende do perfil normativo completo, vigência e instrumentos coletivos homologados.

## 1. Marcos Legais de Vigência (EC 141/2026, Decreto 13.173/2026, Portaria MTE 2.041/2026)

| Período de Vigência | Teto Semanal Geral | Repousos Semanais Mínimos | Divisor Salarial Padrão |
|---|---:|---:|---:|
| Até 15/12/2026 | 44h | 1 | 220 |
| 16/12/2026 a 15/12/2027 | 42h | 2 | 210 |
| A partir de 16/12/2027 | 40h | 2 | 200 |

- O teto legal **não** substitui limite contratual mais favorável (`RN002`).
- Para semanas ou meses que cruzam marcos de transição sem política de apuração homologada configurada no perfil, o motor retorna **`INCONCLUSIVO`** (`CT14`, `RN027`) e bloqueia homologação.

## 2. Os Quatro Status Oficiais de Validação

1. **`VÁLIDO NO PERFIL`**: Todas as regras aplicáveis ao perfil normativo homologado foram satisfeitas sem pendências.
2. **`CONDICIONAL`**: A estrutura temporal é compatível, mas depende de requisito normativo/documental externo não comprovado na simulação (ex.: existência de ACT/CCT válido para 12x36 ou compensação de 8h24).
3. **`INVÁLIDO`**: Há violação objetiva e impeditiva de regra legal ou contratual (ex.: interjornada < 11h, sequência >= 7 dias consecutivos no regime geral, intervalo < 60min em jornada > 6h sem redução coletiva válida).
4. **`INCONCLUSIVO`**: Dados insuficientes, perfil normativo ausente/não homologado, regra especial ausente ou conflito normativo sem política definida.

## 3. Regras Implementadas na Fase 1

- **RN001–RN005:** Vigência por data, limite contratual, jornada diária (8h), teto semanal (44/42/40h), limite de 2h extras/dia.
- **RN006:** Bloqueio de sobreposição de jornadas.
- **RN007:** Intervalo intrajornada (`<=4h`: 0; `>4h e <=6h`: 15min; `>6h`: 60min ou mínimo coletivo autorizado).
- **RN008:** Descanso interjornada mínimo de 11h consecutivas no regime geral.
- **RN009–RN010:** Repousos semanais (1 ou 2 conforme data) e descanso cumulativo (35h para 1 repouso isolado; 59h para 2 repousos consecutivos).
- **RN011:** Bloqueio de 7 dias consecutivos de trabalho; verificação de ciclo estrito 5x2 quando selecionado.
- **RN012:** Domingos (comércio: mínimo 1 a cada 3 semanas; art. 386 CLT: quinzenal; geral: preferência 1 a cada 4 semanas).
- **RN013:** Compensação de repousos com ACT/CCT válido: mínimo mensal `ceil(2 * dias_do_mes / 7)` (28 dias → 8; 29/30/31 dias → 9).
- **RN015–RN017:** Virada de dia/semana/mês/ano sem zerar contadores; trabalho noturno urbano (22h–05h, hora reduzida de 52m30s = 3150s).
- **RN025–RN027:** Integridade, evidência completa (`regra`, `versão`, `fundamento`, `data`, `limite`, `observado`, `diferença`, `severidade`, `sugestão`) e princípio da incerteza.
- **RN036A–F:** Regras específicas de 12x36 (36h reais entre saída e próxima entrada, exigência de instrumento autorizador → `CONDICIONAL` se não informado, média mensal no mês-calendário, distinção entre dia sem plantão e DSR legal, apuração noturna).
