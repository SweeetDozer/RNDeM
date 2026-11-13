# RND-027 — Native Feedback Shadow Evaluation

2026-11-13. **CLOSED — ACCEPTED FOR CLOSURE.**

RND-027/E: final targeted review **ACCEPTED FOR CLOSURE**. Единственный P2 из
RND-027/C исправлен в RND-027/D и принят в E. Этот статус заменяет исторические
OPEN/STOP checkpoints ниже. Сохранены история первого implementation pass,
architecture review, correction и final review; итог приведён в разделе Final
closure. RND-028 и production confidence migration не начаты.

Вердикт первого pass: **READY FOR ARCHITECTURE REVIEW**. Integration integrity
подтверждена; observational evidence ограничена. Это не closure, не production
confidence migration и не начало RND-028.

## Контрольная точка и feasibility

Прочитаны AGENTS.md и RND-027/A audit из текущего чата. Branch `main`, HEAD
`c441e3e10f2ad4236990ae8c51d148f743caa7de`. RND-021–026 остаются CLOSED.
Первоначальная проверка обнаружила tracked modification `.gitignore`: добавлено
`sf4.py`, без завершающего newline. По первоначальному условию выполнен STOP;
затем пользователь явно разрешил продолжить и потребовал сохранить изменение.
Ни `.gitignore`, ни `sf4.py` в этом pass не редактировались.

До реализации повторён existing-API gate: genuine RND-025 acquisition, 32 fresh
center sessions на одном accumulated temporary store, 32 unique occurrences,
32 authoritative APPLY confirmations, A=28 HIT, B=4 HIT. RND-026 M0 parity gate
PASS. Gate и повторные прогоны не прибавляются к unique test count.

## Architecture и authority

Добавлены ровно три файла: отдельный scenario owner, verifier и этот документ.
Production contracts и closed components не изменялись.

`NativeShadowEpisode` эксклюзивно и последовательно владеет свежими native
dependencies до завершения observation. В owner только weak session reference;
после связывания он сохраняет bounded evidence, immutable records и scalar
diagnostics. Не удерживает world/session/exception/traceback. Root и все native
store/registry paths должны находиться внутри dedicated `/tmp` root.

Owner использует прежние retriever, activation, selector, coordinator, guard,
delivery, ShortMemory, evaluator, APPLY writer и reconciliation. Для обычных
episodes exploration отключена. Свежий world создаётся через публичный
constructor с объявленной initial column; накопленный store не сбрасывается.
Пустые служебные fixture stores/registries каждой fresh session тоже temporary.

Проверки provenance RND-025 перенесены в новый owner и расширены для трёх
объявленных contexts и допустимого отсутствия activated candidates. Старый owner
и его center-only contract не ослаблены. Experimental call wrappers наблюдают
настоящие вызовы и результаты; сохраняют ранее установленные instance wrappers.
Это явный trusted harness, не automatic production hook.

`ShadowObserver` получает только scalar snapshots. Его четыре RND-026 `Model`
создаются с `oracle=False`: observer не содержит native selector/activation,
coordinator, writer, session, world, callback или execution authority. Никаких
запросов дополнительных actions, exploration или production mutations.

M0 oracle находится у trajectory owner: production pure formula RND-026 должна
совпасть с authoritative metrics до/после каждого события и с настоящей native
activation при текущей context similarity. В production feedback применяется
только один раз, существующим policy-gated writer.

## Genuine acquisition и происхождение observation

Acquisition повторяет штатный RND-025 workflow. Два empty training readers,
отдельные sessions/authorizations/owners, три guarded actions и три real retained
transitions на session. Admission принимает полный набор; support groups 2/1.
Один CREATE на owner в общий isolated destination, writer-assigned IDs, fresh
authoritative readback; исходные feedback metrics обеих records `(0,0,.5,.5)`.

Normal creation order A→B: source `1` right `(0,1)`, effect `(0,-1,+1)`;
source `2` left `(1,0)`, effect `(+1,-1,0)`. Mirrored order B→A получает writer ID
`1` для left, `2` для right. IDs/order вручную не переназначаются. Оба локальных
`proposal:000001` не трактуются как глобальная identity. Session/request/evidence/
occurrence scopes независимы. Acquisition traces включены в temporary results.

Каждый положительный feedback проходит цепочку:

`persisted exact record → retrieved candidate → activation → actual selection
→ request → matching TargetCore/prediction → guard pass → one physical apply
→ owned-world consequence T+1 → exact retained ShortMemory transition
→ existing evaluator → policy-gated APPLY → authoritative confirmation`.

Owner проверяет source/core/action/effect/metrics continuity, request-selected
object, candidate/activation identities, physical signal, action/observation ticks,
pending/recent occurrence/transition, retained window identity, synchronized world
time и оба owned visual journal events. Evaluator единственный классифицирует
prediction против извлечённого actual effect. Pending, incomparable и invalid
results останавливают owner без MISS и без shadow update.

## Immutable event и pre-event forecasts

`ShadowEvent` — frozen структура; поля только exact built-in scalars и nested
tuples. Проверяются scalar types, finite floats, strings 1..256, tuple length
≤256, depth ≤16, traversal ≤4096 nodes и отдельные semantic bounds. UUID,
counts, ticks, tensor sizes, classification и digest bindings валидируются.

Состав:

- experiment/arm/session scope; source ID scoped конкретным experiment/store;
- canonical immutable TargetCore snapshot и SHA-256;
- occurrence, retained transition, action frame/ticks;
- context, actual T+1 values, action, predicted/actual effect tensors;
- genuine HIT/MISS, similarity, fixed agreement `.75`;
- canonical evaluator evidence payload/digest и native event-key digest;
- pre/post operational metrics, authoritative post-record snapshot;
- receipt snapshot/digest и confirmation status;
- global/per-source ordinals, eligible candidates, production activation;
- pre-event forecasts обеих sources, diagnostic proposals, envelope digest.

Внутренний TargetCore и persisted JSON имеют разные topology/context encodings;
event проверяет их семантическое соответствие без изменения production schema.

Forecasts фиксируются после настоящего native select, до входа coordinator и до
physical action, получения outcome или APPLY. Callback наблюдения не меняет
результат select. S1 не создаёт observer. В S2 прогнозы сохраняются отдельно от
production semantics; observer обновляется только явным последующим delivery.

Digest не является криптографической авторизацией произвольного Python caller.
Event factory/delivery принадлежат trusted isolated owner. Защита от враждебной
подмены всего Python runtime, конкурентных writers и внешних callbacks вне scope.

## Authoritative APPLY, uncertainty и replay

Разрешены два update пути:

1. `UPDATED` и fresh strict readback record/receipt/occurrence index.
2. `READBACK_FAILED` → existing read-only `RECONCILED_APPLIED`, затем тот же
   fresh readback и receipt verification.

Проверяются intended/previous/current record, immutable core, exact evidence/key,
receipt source/occurrence/classification/post-record fingerprint, timestamp,
неизменность unselected record и всех прошлых receipts/index entries. Новому APPLY
соответствует ровно одна новая receipt и occurrence binding. Перед delivery
authoritative state проверяется снова.

`RECONCILED_NOT_APPLIED` и reconciliation conflict завершают arm без update.
`WRITE_FAILED` означает `persistence_uncertain`, включая failure после возможного
replace и существующее misleading `retry_safe=True`. Writer status сохраняется;
blind retry нет. Его нельзя передать reconciliation, принимающей только
READBACK_FAILED. Неожиданное exception после возможной записи тоже terminal
uncertainty; primary object/traceback сохраняются bare raise.

Observer проверяет scope/source/core, event/evidence/receipt bindings и порядок.
Exact duplicate — no-op. Changed duplicate, source/occurrence conflict и новый
out-of-order event — STOP. Уже известный exact duplicate остаётся no-op независимо
от последующих принятых events.

Все модели клонируются, обновляются и проверяются до публикации. Проверяются
также bounded metric summaries. Единственная замена `_state=(models, events)`
публикует все model updates и processed-event marker вместе. Отказ второй модели
или metrics не оставляет частичных updates. После ошибки observer terminal;
production APPLY может уже быть подтверждён, что отражается отдельно.

History transient, максимум 64 events. Новый процесс начинает новый experiment.
Fresh observer не допускается к records с неизвестной nonzero feedback history.
Восстановления EWMA из counts, durable outbox и durable shadow recovery нет.
Temporary JSON — отчёт эксперимента, не restart protocol.

## Модели, metrics и diagnostic ranking

Per-source state не сбрасывается при смене context. Параметры объявлены заранее:
M1 Beta(1,1); M2 Beta(2,2) с posterior std; EWMA `.05` и `.20`, initial `.5`.
Обновляется только selected source и только подтверждённым outcome. Brier и ECE
из RND-026 считаются по pre-event probability выбранной source; ECE имеет 10 fixed
bins. Есть aggregate, per-source и per-context summaries с sample counts.

M0 confidence/activation не probabilities: Brier/ECE для M0 не вычисляются.
Diagnostic proposals используют deterministic argmax только среди production-
eligible candidates; tie-breaking — исходный writer/store order для всех моделей.
Model score corrections, exploration bonuses и принудительное A/B чередование
отсутствуют. На no-selection episode proposals — N/A, observation/update нет.

Counterfactual outcomes неизвестны. Ranking accuracy и selection regret — N/A
(`null`). Agreement с production не считается доказательством лучшего ranking.

## S0–S5 и фактические trajectories

S0: независимые acquisition histories с zero feedback. S1/S2 получают независимые
полные copies одного authoritative baseline; policy, context schedule, thresholds,
world dynamics и budgets одинаковы. S1 работает без observer.

S1/S2 semantic comparison включает source/action, actual T+1, evaluator outcome,
physical count, operational metrics, activation/eligibility, receipt source/
classification/application attribution и count, occurrence count и terminal state.
Каждая сторона отдельно проверяет receipt/evidence/index consistency и uniqueness.
UUID, session IDs, timestamps и зависящие от них hashes побайтово не сравниваются.
Forecasts/rankings не входят в production equivalence projection.

| Arm | Episodes | Confirmed HIT/MISS | Terminal | S1/S2 |
|---|---:|---:|---|---|
| CENTER | 64 | 64/0 | budget_complete | PASS |
| MIXED | 5 | 2/2 | no_selection | PASS |
| MIRROR_CENTER | 64 | 64/0 | budget_complete | PASS |
| MIRROR_MIXED | 5 | 2/2 | no_selection | PASS |

CENTER: первые восемь selections `1,2,1,2,1,2,1,2`, далее только source `1`.
Итог source `1`: 60 HIT; source `2`: 4 HIT. В mirror физические right/left
меняются местами вследствие обычного acquisition order; ID trajectory та же.

MIXED normal schedule `[1,0,2]`, mirror `[1,2,0]`, оба циклические и объявлены
до наблюдений. Ни один action/source не назначается расписанием.

| Normal episode | Column | Source/action | Actual T+1 | Outcome |
|---:|---:|---|---|---|
| 0 | 1 | 1/right | right | HIT |
| 1 | 0 | 2/left | остаётся left | MISS |
| 2 | 2 | 1/right | остаётся right | MISS |
| 3 | 1 | 2/left | left | HIT |
| 4 | 0 | none | нет execution consequence | no_selection |

По source/context: `1/center HIT=1`, `1/right MISS=1`, `2/left MISS=1`,
`2/center HIT=1`. Mirror: `1/center HIT=1`, `1/left MISS=1`, `2/right MISS=1`,
`2/center HIT=1`. На краях context similarity `1/3`, effect similarity для
clamped boundary action `2/3 < .75`. Это genuine classifier MISS, без sensor fault,
редактирования records/effects или evaluator output.

После четырёх events metrics source 1 (HM): confidence `.290`, repeatability `.361`;
source 2 (MH): `.285`, `.361`; обе hits/misses 1/1. На следующем крайнем context
scores примерно `.3454833` и `.3444833`, ниже `.35`. Activation возвращает пустой
набор, production выбирает none. Пороги не снижались ради продолжения.

S3: identical event replay не меняет models/metrics; conflicts и reordering
отвергаются, secondary model/metric failures атомарны. S4: отдельные negative
fixtures покрывают guard denial, missing T+1, source/occurrence/core/journal
mismatch, policy denial, reconciled applied/not-applied/conflict, uncertain
WRITE_FAILED после replace, post-write exception и observer failures. Негативные
fault injections не считаются настоящими mixed observations. S5: mirrored
acquisition и обе mirrored trajectories реально выполнены; MIXED честно ограничен
четырьмя observations, CENTER полностью дошёл до budget.

## Forecast results и ограничения

Значения для normal arms; mirrored arms дают те же metrics при отражении labels.

| Model | CENTER n | Brier | ECE | MIXED n | Brier | ECE |
|---|---:|---:|---:|---:|---:|---:|
| M1 | 64 | .01706696 | .07780621 | 4 | .34722222 | .33333333 |
| M2 | 64 | .02617257 | .11420176 | 4 | .30500000 | .30000000 |
| EWMA .05 | 64 | .05346383 | .17803499 | 4 | .26281250 | .26250000 |
| EWMA .20 | 64 | .01988094 | .06212494 | 4 | .30500000 | .30000000 |

Ranking disagreements с production на confirmed events: CENTER — 4 для каждой
модели из 64; MIXED — 2 из 4. Counterfactual качество этих proposals неизвестно.

MIXED end estimates: Beta means обеих sources `.5`, M2 std `.18898224`; EWMA .05
source 1 `.49875`, source 2 `.50125`; EWMA .20 `.48` и `.52`. Одинаковые counts
не устраняют зависимость EWMA от порядка HM/MH. Непосредственно перед вторым
наблюдением каждой source M1 predicts `2/3` после HIT и `1/3` после MISS.

CENTER all-HIT history и starvation source 2 делают aggregate scores сильно
зависимыми от production selection. MIXED содержит всего два observations на
source и по одному на крайний context. Это deterministic context generalization,
не стационарная Bernoulli-среда. ECE на таком числе observations не доказывает
calibration superiority. Mirrored runs — controls, не дополнительные независимые
выборки и не counterfactual исходного arm.

**Genuine classifier feedback не означает counterfactual knowledge.**

**Shadow evaluation не означает улучшенную native policy.**

Level 1 integrity подтверждён. Level 2 prequential measurement работает в пределах
доступной selected history, статистические выводы ограничены. Level 3 вне scope.

## Verification и safety

Новый verifier после RND-027/D: **63 unique unittest methods PASS** в checkout
и в свежей isolated `/tmp` copy. До correction было 48 новых + 309 existing = 357;
добавлено 15 permanent tests. Повторные runs не суммируются.

Existing suites:

| Suite | Unique PASS |
|---|---:|
| RND-021 bounded acquisition | 40 |
| RND-022 exploration | 41 |
| RND-023 first acquired loop | 22 |
| RND-024 feedback loop | 33 |
| RND-025 competing selection | 40 |
| RND-026 diagnostic bench | 29 |
| Stage 2 evaluation / APPLY / replay | 15 / 11 / 15 |
| Native retrieval/activation/selector | 5 |
| Guarded execution | 8 |
| Policy-gated CREATE | 8 |
| Stage 1 persistence | 9 |
| Native representation | 10 |
| Native Heart B2 | 23 |
| **Existing total** | **309** |
| **Including corrected verifier** | **372** |

Все launches: `PYTHONDONTWRITEBYTECODE=1 python -B`. Writable fixtures, copies,
logs/results только `/tmp`. Проверки включают scalar/event bounds, exact dedup,
atomicity, no future leakage, no update unselected source, M0 parity, source/context
metrics, natural termination, temporary confinement, primary exception safety,
weakref/GC release sessions/worlds/exception payloads и no restart from counts.

Baseline inventory: 619 files, включая 12 Production Memory files и 119 ignored
`.pyc`. Все исходные файлы/каталоги, weights, Stage 1/2 и RND-021–026 сохраняются.
Root `sf4.py` SHA-256:
`0e3190a815dd4e65ac768e586b04cd877d845c67e0641fdbddc7e232fbcec975`.
Пользовательский `.gitignore` сохранён: SHA-256
`2ef2ae53b66d2e3461dd455f917f522e5ac9ffb4d27f6ed16520894b2d0253cd`.
Staging пуст; tracked diff остаётся только исходным `.gitignore`. Новые файлы
first pass остаются untracked для review. Новых repository service/cache/lock/
manifest files нет.

Substrate baseline **FAIL** повторно подтверждён и остаётся открытым: runtime
imports `clc.patterns` только в `native_bounded_delivery.py`, `native_heart_session.py`,
`native_session.py`. FAIL не включён в PASS count; новых violators нет.

Evidence: `/tmp/rnd027b-baseline.json`, `/tmp/rnd027b-target-final.log`,
`/tmp/rnd027b-regressions.json`, `/tmp/rnd027b-regression-*.log`,
`/tmp/rnd027b-final-experiment/results.json`, `/tmp/rnd027b-substrate.log`.
Fresh-copy и final inventory evidence: `/tmp/rnd027b-validation-result.json`,
`/tmp/rnd027b-final-safety.json`.

Commits, tags и remote operations не выполнялись. Production policy и contracts
не менялись. Исторический first-pass STOP заменён следующим targeted checkpoint.

## RND-027/D — Retrieval failure vs natural no-selection correction

Исторический checkpoint D: **OPEN FOR TARGETED REVIEW — READY FOR TARGETED
REVIEW**. Последующий final review и closure приведены ниже.

RND-027/C воспроизвёл P2: возврат `no_selection` происходил до проверки retrieval
status/candidate chain. Реальный read error возвращал `STORE_INVALID`, однако
owner и S1/S2 semantic projection не отличали его от natural MIXED termination.
Это был дефект terminal classification и доказательства parity, а не источник
fabricated feedback: первые четыре events оставались genuine, пятый не обновлял
shadow даже в исходной версии.

### Исправленная граница

Новый owner-local retrieval boundary вызывает тот же production retriever ровно
один раз, проверяет результат до возврата native Heart и допускает activation
только после успешной проверки:

| Native retrieval | Candidate chain | Experimental outcome |
|---|---|---|
| OK, две acquired candidates | source/core/action/effect/creation/metrics/context/IDs valid | обычная activation/selection |
| NO_COMPARABLE_RECORDS, empty tuple | valid_empty | допустимый no_selection/no_comparable_records |
| STORE_INVALID / INVALID_QUERY / UNSUPPORTED_MEMORY_PRESENT | не используется | retrieval_failed с точной stable category |
| OK, неверная source/provenance/count/identity | invalid | candidate_chain_failed на retrieval stage |
| valid retrieval, неверная activated chain | invalid | candidate_chain_failed до selector |

NO_COMPARABLE_RECORDS — законный empty-match outcome existing API, не read error.
Контракт OK в этом two-record setup требует двух допустимых candidates.
Никаких execution occurrences/TargetCores исполнения при no-action не создаётся.
Реальные candidate snapshots проверяются против records, подтверждённых при
создании owner; concurrent external writes по-прежнему вне trusted contract.

При failure terminal state/stage/category и fallback reason фиксируются до
диагностики. Owner-local control exception разматывает текущий native pulse до
входа activation/selection; не сохраняется в owner/event/diagnostics. Native Heart
штатно останавливает неуспешную session. Неожиданное primary exception re-raised
без замены identity/traceback. Owner больше не входит в action/APPLY/retrieval.
Bounded built-in reasons, weak session reference и no blind retry сохранены.

Activated candidates дополнительно проверяются до native select. В отсутствие
selected source возвращаться в natural no_selection можно только после valid
retrieval/candidate/activation chain. При текущих fixed thresholds пустой eligible
набор даёт natural no_eligible_selection; неожиданный None при непустом eligible
наборе помечается selection_failed. Production policy и thresholds не менялись.

### Semantic comparison и отдельный success gate

Каждый episode теперь сохраняет native retrieval status, stable retrieval category,
candidate count, candidate-chain outcome, activation-chain outcome, stop stage и
terminal category. Bounded retrieval/terminal diagnostic text хранится отдельно.
`semantic_trajectory` сравнивает стабильные категории и прежние source/action/
actual/evaluation/metrics/receipt semantics. Из projection исключены только
forecast/ranking diagnostics и incidental text, потенциально содержащий различные
temporary paths/exception messages. Native status и failure category не удаляются.

`valid_terminal` независимо допускает только confirmed budget completion либо
подтверждённый no-action после успешного retrieval. `validate_behavioral_parity`
сначала проверяет terminal validity обеих arms и лишь затем semantic equality.
Две одинаково неисправные trajectories могут быть raw-semantic-equal для
диагностики, но получают invalid_terminal_outcome вместо successful parity PASS.
Основной `experiment()` использует этот gate перед публикацией parity=True.

### Permanent regressions и фактический результат

Добавлено 15 unique tests, включая все Cases A–E:

- Case A: на пятом normal MIXED episode retrieval OK/count 2, обе chains valid,
  no_selection/no_eligible_selection, stage selection, четыре receipts/events.
- Case B: original-C read failure только на пятом episode → STORE_INVALID,
  retrieval_failed/retrieval_store_invalid, stage retrieval; по-прежнему ровно
  четыре actions/receipts/shadow events и ни одного fabricated HIT/MISS.
  Эта permanent regression дополнительно запущена на сохранённом pre-correction
  owner в `/tmp`: ожидаемо FAIL (`no_selection != retrieval_failed`), на corrected
  owner PASS. Это отрицательное подтверждение не включено в unique PASS count.
- Case C: natural и faulty semantics не равны. Исходный C probe повторно
  выполнен: erroneous_parity_accepted=False.
- Case D: два одинаково неисправных arms с разными incidental diagnostics
  сохраняют raw equality, но success gate отвергает оба.
- Case E: invalid/mixed source IDs, TargetCore/creation/metrics нарушения и
  invalid activated chain прекращаются до selection даже при injected None.

Дополнительно проверены отсутствие вызовов activation/selection/coordinator/
evaluator/writer после retrieval failure, все unsuccessful retrieval enums,
законный empty-match, сохранение semantic categories при normalization, primary
exception identity/traceback, bounded malicious diagnostics, first-reason latch
и освобождение world/session при живом owner. Все положительные records и
observations по-прежнему genuine; изменённые candidates — только negative fixtures.

Повторный полный experiment дал прежние CENTER 64/0 (60/4 по sources), MIXED 2/2
с остановкой на пятом episode; mirrored arms симметричны, S1/S2 успешная parity
PASS. Сравнение с RND-027/C result JSON подтвердило точное совпадение distributions,
model snapshots, Brier/ECE всех source/context groups, sample sizes и ranking
disagreements. Изменились только дополнительные terminal/retrieval diagnostics.

63 targeted + 309 existing = **372 unique unittest PASS**. Semantic scoring/
selection verifier отдельно PASS в isolated copy: 8 checks, не добавляемых
к unittest count. Targeted verifier также PASS в fresh `/tmp` copy.

Correction evidence: `/tmp/rnd027d-target-first.log`,
`/tmp/rnd027d-original-probe.json`, `/tmp/rnd027d-regressions.json`,
`/tmp/rnd027d-experiment/results.json`, `/tmp/rnd027d-behavior-comparison.json`.
Fresh-copy/scoring и baseline-negative evidence:
`/tmp/rnd027d-validation-result.json`, `/tmp/rnd027d-old-version-regression.json`.
Safety: `/tmp/rnd027d-baseline.json`, `/tmp/rnd027d-final-safety.json`.

Scope correction — только scenario, verifier и этот документ. `.gitignore`
с пользовательским `sf4.py` сохранён побайтово; tracked tree не называется чистым.
Staging пуст, три RND-027 файла остаются untracked. Это обязательное исключение
для будущего closure. Сам `sf4.py`, 12 Production Memory files/directories,
weights, Stage 1/2, RND-021–026 и 119 baseline `.pyc` сохраняются. Исторический
Substrate FAIL остаётся открытым. Ограничения selected-history evidence и Level 3
не изменились; production contracts и policy не менялись.

**STOP FOR TARGETED REVIEW.** Commits/tags/remote и RND-028 не выполнялись.

## Final closure — CLOSED

2026-11-13. RND-027/E final targeted review: **ACCEPTED FOR CLOSURE**.
RND-027 **CLOSED**. Первоначальный B implementation прошёл C architecture review
с одним P2; D исправил retrieval failure classification/semantic parity, E
независимо подтвердил correction и отсутствие новых targeted blockers.

### Подтверждённый observational loop

`genuine acquisition → production selection → guarded execution → actual T+1
→ ShortMemory → evaluator HIT/MISS → authorized Stage 2 APPLY
→ authoritative confirmation → bounded immutable event → shadow update`.

Две independently acquired sources получены через genuine native acquisition с
полным admission retained transitions и writer-assigned IDs. Для каждого feedback
связаны exact persisted source, TargetCore, guarded action, independent occurrence,
owned-world T+1, retained transition, evaluator evidence и authoritative receipt.
Shadow update разрешён только после verified UPDATED либо допустимого
READBACK_FAILED → RECONCILED_APPLIED. WRITE_FAILED после possible replace остаётся
uncertain: STOP без blind retry и без неподтверждённого shadow update.

Event — bounded frozen scalar/tuple snapshot без live session/world/exception
references. Exact replay — no-op; conflicting/reordered event — STOP. Model
updates и processed-event bookkeeping публикуются атомарно, unselected source не
получает observation. Pre-event forecasts не используют future outcome.

Observer не имеет write/execution authority, не меняет selector/action/guard/
threshold/world timing, не вызывает feedback writer и не пишет в ExpSM. S1/S2
production behavior и semantic persisted outcomes совпадают. M0 parity с настоящей
activation и authoritative Stage 2 metrics подтверждена; M0 не объявляется
вероятностной моделью.

### Принятые native результаты и shadow diagnostics

| Arm | Confirmed HIT/MISS | Sources | Terminal | S1/S2 |
|---|---:|---|---|---|
| CENTER | 64/0 | 1: 60 HIT; 2: 4 HIT | budget_complete | PASS |
| MIXED | 2/2 | каждая source: 1 HIT, 1 MISS | episode 5: natural no_selection | PASS |
| MIRROR_CENTER | 64/0 | 1: 60 HIT; 2: 4 HIT | budget_complete | PASS |
| MIRROR_MIXED | 2/2 | каждая source: 1 HIT, 1 MISS | episode 5: natural no_selection | PASS |

На пятом MIXED episode retrieval OK, две valid candidates, но activation не
оставляет eligible selection. Новый action, evaluator/APPLY и shadow event не
возникают. Mirrored acquisition/CREATE order, writer IDs и пространственное
source/action/context/effect mapping подтверждены настоящими trajectories.

Приняты модели Beta(1,1), Beta(2,2) с posterior std, EWMA alpha=.05 и alpha=.20.
Проверенные Brier/ECE, per-source/per-context summaries, model snapshots и
distributions из разделов выше сохранены. Final E experiment совпал с D по всем
этим значениям и pre-event rows. Diagnostic ranking disagreements для каждой
модели: CENTER 4/64, MIXED 2/4; mirrored результаты симметричны. Ни одна модель не
объявляется победителем по четырём MIXED observations.

### P2 принят как исправленный

В B STORE_INVALID мог выглядеть как natural no_selection, а normalization S1/S2
могла принять такие различные terminal причины за равные. После D status и
candidate provenance проверяются до activation/selection. STORE_INVALID и другие
failed statuses дают retrieval_failed; законный NO_COMPARABLE_RECORDS/empty-match
сохранён. Проверяются source, TargetCore, creation metadata, metrics и связь
activation с retrieved candidate, без выдуманного execution provenance.

Stable retrieval/terminal categories, candidate count/chain и stop stage входят в
semantic comparison; incidental exception text и temporary paths не сравниваются.
Отдельный terminal-validity gate вызывается основным experiment до parity=True:
даже две raw-semantic-equal faulty arms не получают успешную parity.

Permanent regression независимо воспроизвела FAIL на сохранённом pre-correction
owner и PASS на принятом коде. Original C probe возвращает
erroneous_parity_accepted=False. В E дополнительный caller-level probe подтвердил
отказ самого experiment с invalid_terminal_outcome при STORE_INVALID в обеих
MIXED arms. Затронутые failure paths не вызывают action/evaluator/APPLY/shadow
update/retry; reason bounded, первая terminal причина и primary exception
identity/traceback сохраняются, session/world не удерживаются.

### Closure verification и scope

Приняты **63 targeted + 309 regression = 372 unique unittest PASS**. Targeted
verifier также PASS в fresh `/tmp` copy. Semantic scoring/selection — отдельно
**8 checks PASS**, не прибавляемых к unittest count. Повторные прогоны не
суммируются. На closure оба Python-файла побайтово совпадают с E; изменена только
документация, поэтому полная регрессия повторно не запускалась. Syntax/whitespace
и Git diff checks выполнены отдельно.

E evidence: `/tmp/rnd027e-tests.json`, `/tmp/rnd027e-validation.json`,
`/tmp/rnd027e-original-probe.json`, `/tmp/rnd027e-gate-probe.json`,
`/tmp/rnd027e-precorrection-regression.json`, `/tmp/rnd027e-behavior.json`,
`/tmp/rnd027e-experiment/results.json`, `/tmp/rnd027e-safety.json`.
Closure inventory evidence: `/tmp/rnd027closure-baseline.json`,
`/tmp/rnd027closure-safety.json`.

Scope одного локального closure commit:

- `scenarios/native_feedback_shadow_evaluation.py`;
- `tools/verify_native_feedback_shadow_evaluation.py`;
- `docs/RND-027_native_feedback_shadow_evaluation.md`.

Commit message: `feat(learning): add native feedback shadow evaluation`.
Production Memory (12 files и directory inventory), weights, Stage 1/2,
RND-021–026 closed components и все 119 baseline ignored `.pyc` сохранены.
Новых checkout service/cache/lock/manifest files нет. Исторический Substrate
baseline **FAIL** остаётся открытым с теми же тремя runtime violators; новых нет.

Пользовательское `.gitignore` с правилом `sf4.py` не входит в commit, сохранено
побайтово и остаётся modified/unstaged. Tracked working tree не называется чистым.
Сам `sf4.py` остаётся ignored/untracked с SHA-256
`0e3190a815dd4e65ac768e586b04cd877d845c67e0641fdbddc7e232fbcec975`.
Других изменений за пределами трёх RND-027 файлов нет.

### Границы closure

Подтверждены Level 1 — integrity/passivity shadow integration и Level 2 —
возможность измерять pre-event forecasts на настоящих selected native outcomes.
MIXED sample size мал, CENTER all-HIT и starvation source 2 создают selection bias.

Counterfactual ranking accuracy и regret остаются N/A. Не доказаны superiority
shadow selection, utility/reward policy improvement, calibration в сложной
stochastic environment, решение starvation или готовность production confidence
migration. Level 3 вне scope. Mirrored history не является counterfactual
исходного arm. Никакой новой production selection policy не введено.

**STOP AFTER CLOSURE.** Remote operations, tags и RND-028 не выполнялись.
