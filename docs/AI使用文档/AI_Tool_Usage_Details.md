# AI Tool Usage Details

**Competition:** 2026 Asia and Pacific Mathematical Contest in Modeling (APMCM)  
**Problem:** Problem B  
**Team ID:** apmcm26301546  
**Date prepared:** November 29, 2026

> This disclosure follows the APMCM Artificial Intelligence Tool Usage Regulation published on November 4, 2026 (Saikr notice 50212). It requires the team to independently complete the core modeling, algorithm design and solving, and result analysis. The team must ensure the submitted work satisfies that requirement.

## 1. AI Tools Used

| Tool | Model/version | Developer | Use period |
|---|---|---|---|
| OpenAI ChatGPT/Codex | GPT-6.1-sol | OpenAI | November 27-29, 2026 |
| WorkBuddy 5.9.2 | DeepSeek-V4.1-Flash-1017 | Tencent Technology (Shenzhen) Company Limited | November 27-29, 2026 |
| DeepSeek Harness (DSH) | deepseek-flash (model route label recorded by the harness) | DeepSeek | November 27-29, 2026 |
| CodeBuddy | DeepSeek-V4.1-Flash | Tencent Technology (Shenzhen) Company Limited | November 29, 2026 |


DeepSeek Harness (DSH) was used by the code hand in the same project for implementation, backtests and consistency checks. DSH is an agent harness rather than a chat client: its session records the model route as `deepseek-flash` and exposes no separate build number. The team confirmed the WorkBuddy model as DeepSeek-V4.1-Flash-1017 on November 29, 2026; this confirmation is supplied by the team, not inferred from per-turn archive metadata. The OpenAI model label is recorded above; whether it applies to every historical session remains to be checked.

No other AI tools are confirmed by the session records reviewed for this disclosure. Team members should add any tool they used outside these records.

The four tools keep separate session archives (Codex, WorkBuddy, DSH and CodeBuddy), and all four were reviewed for this disclosure. No single archive yields a complete record of the team's AI use.

## 2. Purpose and Application Stages

The team used the tools listed in Section 1 as research, modeling, coding, and documentation aids. Their recorded contributions included:

- **Problem and data understanding:** Helped parse the problem statement, organize the three subtasks, inspect data structure and units, and document the corrected Chinese-named Attachment 1 file.
- **Modeling support:** Proposed and compared candidate methods, derived or checked formulas, discussed assumptions and parameter choices, and drafted modeling plans and subtask documents. The assistant's recommendations were not treated as contest requirements or proof of optimality. The team reviewed and confirmed key modeling choices; some technical alternatives were explored or selected with AI assistance.
- **Coding and computational checks:** Created or reviewed local reference and audit scripts, checked interfaces and mathematical properties, and independently recomputed selected metrics from recorded prediction arrays. These activities were not the official code team's complete final backtest. Official implementation and final performance claims remain subject to the team's code and result records.
- **Data and result verification:** Checked file hashes, input identity, units, masks, equations, table consistency, and selected numerical summaries. The assistant also identified limitations, stale assumptions, and cases where evidence did not support a proposed conclusion.
- **Writing and editing:** Drafted and revised Chinese modeling documents and project records. The competition paper is required to be in English; this disclosure is written in English for the team's submission workflow.
- **Visualization:** Generated English workflow-diagram candidates for the paper, including editable vector assets and PDF exports. The team had not yet selected a final candidate in the reviewed record.
- **Paper compliance and drafting (CodeBuddy):** checked the LaTeX source clause by clause against the team's writing requirements (formulas, figures and tables, heading lengths, layout), proposed model assumptions without inserting them into the paper, and drafted a Chinese section for the Problem 3 model description; the team decided what was carried into the paper.
- **Research and references:** Performed limited web searches for official contest information and technical references. Any external source used in the paper must be independently checked and cited by the team.
- **Code implementation and verification (DSH):** the code hand used DSH to draft and revise the Q1–Q3 implementations, synthetic and boundary tests, reproduction and consistency scripts, and to run the ten-heat backtests; it was also used to audit documents against recorded outputs. Adopted outputs were reviewed and tested by the code hand, and every number reported in the paper comes from the recorded runs listed in Section 4.
- **Independent review and explanation (WorkBuddy):** The same project directory was also worked in with WorkBuddy, used for (i) independent review of the Q2 and Q3 documents for internal consistency, consistency with Q1 and with the code, and for alternative or improved models and parameter settings; (ii) plain-language explanations of the adopted method for team members; and (iii) drafting and editing of this disclosure. Its outputs were drafts, reviews and checks; the team decided what was adopted.

Candidate methods named in the team's analysis were compared locally with WorkBuddy as selection evidence; those comparison runs were later retired, and none of their numbers appear in the paper. Model choice, parameters and every reported result come from the code team's backtests.

None of the tools listed in Section 1 accessed the steel plant, collected new measurements, or established physical facts not present in the supplied materials. None of them made the final submission decision.

## 3. Representative Key Interactions

The following are concise descriptions of representative prompts and outputs, not a complete verbatim transcript. Available conversation records are held in the three session archives described in Section 9. Their completeness and exportability should be checked if a full transcript is requested.

The records for WorkBuddy are held in that application's own project session archive, not in the Codex workspace; excerpts below drawn from it are marked accordingly.

| Stage | Representative prompt | AI output and team handling |
|---|---|---|
| Initial analysis | Read the problem and data, distinguish hard requirements from modeling suggestions, and prepare a plan and task list. | Produced a structured analysis, data checks, and candidate workflow. The team retained the distinction between problem requirements, verified facts, and adjustable proposals. |
| Modeling design | Review candidate methods for each question; explain assumptions, formulas, parameters, validation, and unresolved decisions. | Suggested and compared methods and drafted modeling documents. The team revised choices as code-team feedback and later checks became available; suggested methods were not automatically treated as final. |
| Q1 data/model checks | Verify the corrected Attachment 1 identity and review spectral cleaning/reconstruction options and parameter implications. | Recorded the corrected input identity, reviewed alternatives and edge cases, and helped document the adopted S1/S2 setup and its limitations. The team and code-side evidence determined what was retained. |
| Q2 modeling | Develop an implementable oxygen-consumption and flue-gas analysis plan, including delay estimation and result interpretation. | Drafted equations, comparison rules, and result requirements; later revisions removed unsupported historical conclusions and clarified what still required formal computation. |
| Q3 modeling | Evaluate proposed prediction inputs, horizons, validation, weighting, loss, and combination diagnostics against Q2 interfaces and leakage constraints. | Audited suggestions, identified unsupported inferences, and revised the modeling document. Recommendations and synthetic/interface checks were distinguished from actual predictive backtests. |
| Coding/audit | Implement or check small reference routines, verify formulas/interfaces, and recompute selected metrics. | Generated or reviewed local audit code and checks. The official code team's deliverables remain the source for formal implementation and backtest claims; local audits were not represented as a replacement. |
| Team decision routing | Split the genuinely open items (calibration choices, variable definitions, assumptions) from routine technical details, and state which ones need the three members to decide. | Produced a plain-language list of undecided items with what each affects and a recommendation for each. The team reserved a small number of items for human decision and delegated the rest as working defaults subject to later checks; the list was rewritten in non-specialist wording on request. |
| Data identity control | Confirm which Attachment 1 file may be used for Q1 and check the actual file identities before computing. | The two Attachment 1 copies were compared, the corrected Chinese-named version was recorded as the only admissible input, and that requirement was carried into the modeling document and the code entry point. The correction came from the team; the assistant verified it and flagged the failure mode of using the old copy. |
| Adversarial technical review (Q2) | Submit a numbered list of technical objections to the drafted Q2 document - loss-function constant, estimator bias on shrinking overlap support, folding of the delay map, effective sample size of overlapping windows, parameter selection within one standard error, direction imposed by a constraint, and a misleading field name - and require each item to be checked before any edit. | Each objection was checked against the equations, the implementation behaviour and the recorded outputs; some were accepted, some were qualified, and text or formulas changed only where the check supported the change. The review raised the methodological standard of the document rather than only fixing wording. |
| Q3 revision screening | Submit batches of suggested revisions (full-sample training with per-heat weights, scoring mask excluding instrument start-up zeros, lag sweep instead of two lag points, absolute-error loss as a control, supervised dimension reduction, combination-weight diagnostics) and require a validity check before acceptance. | Suggestions were tested or reasoned through one by one, several were narrowed, rewritten, or reported as not supported by the evidence, and the assistant explicitly retracted an earlier premature acceptance after the team challenged it. The team decided which revisions entered the modeling document. |
| Repository synchronisation | Pull the code team's Q1/Q2/Q3 deliverables from the remote repository, reorganise the local tree to that structure, and retire the local experimental scripts. | Local experimental scripts and their intermediate outputs were removed from the working set once the code-side deliverables were synchronised. The local scripts are no longer the formal computation path; implementation, backtests and reported numbers remain the code team's repository records. |
| Independent document review (WorkBuddy) | Review the Q2 and Q3 documents for correctness and for consistency of notation, parameters and units against Q1 and against the code; answer in plain text only, without editing the files. | Produced review reports that recomputed selected quantities independently, flagged parameters that differed between document, code and the other sub-questions, and proposed alternative models and parameter values. Part of the advice was not adopted, and the team edited the documents itself. |

### Selected Prompt and Reply Excerpts

The English table above summarizes the workflow; it is not a transcript. The records below preserve continuous excerpts in their original Chinese wording, without translation or rewriting. Each is a partial excerpt, not a complete exchange. They do not establish completion of independent human verification.

**Modeling decisions - conversation "analysis", November 27, 2026.**  
Context: The user delegated routine technical recommendations while retaining selected questions for human decision.

**Prompt excerpt - Original wording (Chinese):**
> 团队待定量与口径.md文档问题太多了，现在解决了一些，但是我需要你从剩下的里面挑出几个最关键的，你自己不好拍板的待定量让我们人工决定，其他的先交由你来按照自己的建议做。直接文本回答我是几号问题

**Reply excerpt - Original wording (Chinese):**
> 建议只保留 **D10、D11、D14、D15** 给你们人工决定：

**Reply excerpt (later continuous passage from the same reply) - Original wording (Chinese):**
> 其他尚未确定的技术细节，先交由我按建议安排、依据测试调整，不再逐项请你们拍板；无法查明的事实仍保留“不确定”。

**Proposed revisions - conversation "Q3", November 28, 2026.**  
Context: The user asked for checks before incorporating proposed revisions.

**Prompt excerpt - Original wording (Chinese):**
> 现在可能需要修改一下Q3的md文档，下面我会给出逐条建议，你先根据自己的了解判断和验证合理性再进行修改

**Reply excerpt - Original wording (Chinese):**
> 可以，你逐条发来。我会先核对建议与题意、Q2最终口径及Q3现有定义是否一致，再做必要的公式验算、代码或数据核查，确认合理后才修改，不直接照单接受。

### Further Selected Prompt and Reply Excerpts

The following excerpts were drawn from a later pass over the same workspace records. They follow the same convention: continuous excerpts in the original Chinese wording, without translation or rewriting, each a partial excerpt rather than a complete exchange.

**No unilateral model selection - conversation "analysis", November 26, 2026.**  
Context: The team defined how model choices had to be handled: reference tests were allowed, decisions were not.

**Prompt excerpt - Original wording (Chinese):**
> 现在先阅读工作区所有文件，用于进行analysis-modeling-report.md的生成。遇到需要我们团队三人商榷的口径、变量、假设等，需要生成一份待定量的md文档，告诉我此待定量为何待定，用于做什么，分点列出。analysis-modeling-report.md对于有选择性的建模问题，仍旧不能自作主张敲定最终模型，可以自己先带着数据集跑一下你觉得适合的几个模型看一下效果，再给出建议模型及超参数设定，供我们亲自编程测试，你自己测试出来的参考数值也可以写在文档里方便我们看效果。

**Reply excerpt - Original wording (Chinese):**
> 我会按 `2analysis-modeling` 技能先清点并阅读工作区文件，整理题面、数据和已有约定，再生成建模报告及团队待定事项文档。涉及模型选择的部分会保留候选方案；如做参考试验，会注明数据口径、参数和结果，不替团队定案。

**Verification required before adoption - conversation "Q3", November 28, 2026.**  
Context: The team rejected partial, habit-based acceptance of its own suggestions and required a check first.

**Prompt excerpt - Original wording (Chinese):**
> 不要按照思维惯性去判断合理性，总是接受一部分否定一部分，一定要验证，不合理就说不合理

**Reply excerpt - Original wording (Chinese):**
> 你说得对，我刚才在验证完成前就预告了“纳入候选”，判断下早了。接下来先完成检查：若证据不能支持把CO₂主窗改成15秒，我会直接说明理由，不为折中而改正文。

**Adversarial numerical review - conversation "Q2", November 28, 2026.**  
Context: The team reviewed the drafted Q2 document line by line and sent numbered technical objections. The excerpt is the first of eight; each was required to be verified before the document was edited.

**Prompt excerpt - Original wording (Chinese):**
> 【1】Huber 的 1/2 因子与 δ=1.345 自相矛盾（式7）
>
> 文中 ρ_δ(r)=r²（|r|≤δ），同时又写"1.345 借用常见稳健位置估计的转折尺度"。1.345 这个数是针对 ρ=½r² 标定的（正态 95% 效率）。你用的是 r²，二次段斜率是标准形式的两倍，等价转折点变成 δ_eff=1.345/√2≈0.951，实际稳健性比声称的弱。论文手若照抄"δ=1.345 对应 95% 正态效率"就是错的。

**Reply excerpt - Original wording (Chinese):**
> 我会先核对两种 Huber 定义与代码实现，重点检查整体倍乘是否改变转折点、估计效率及平滑权重，再据此修改式(7)附近的说明。

### Excerpts for CodeBuddy (added November 29, 2026)

These excerpts come from the CodeBuddy session archive for the same project directory; the same convention applies (original Chinese wording, partial excerpts).

**Checklist instead of eyeballing - conversation "LaTeX compliance", November 29, 2026 (CodeBuddy, DeepSeek-V4.1-Flash).**  
Context: The team asked for a clause-by-clause check of the paper source against `正文行文要求.md`, rather than a read-through: formulas, figures and tables, heading lengths, and layout. The excerpts below come from a further assistant used in the same project directory; the tool is named in each title.

**Prompt excerpt - Original wording (Chinese):**
> 根据Solution\正文行文要求.md，检查一遍tex。

**Reply excerpt - Original wording (Chinese):**
> 已按 `正文行文要求.md` 通篇核查 `Solution/Article/main.tex`，并直接改掉了可机械修复的违规项。编译通过（`pdflatex` ×2，32 页），全篇仅剩模板摘要里 0.87pt 的 overfull。

**Reply excerpt (later continuous passage from the same reply) - Original wording (Chinese):**
> 拆分"一个编号塞多个公式"共 12 处……清理 19 处公式内多余标点……补齐 12 个"有 label 但正文没引用"的公式……保留两处"多式同号"并说明理由：`eq:q2_constraints`（约束系统）、`eq:q2_detrended`（同一算子作用于两路信号）。

Note: the check was reported as counts taken from the source and the compile log (number of equations, referenced and unreferenced labels, overfull boxes) rather than as a general impression, and the two intentional exceptions were stated with reasons so that they would not read as omissions.

**Assumptions must not contradict the results - conversation "Model hypothesis", November 29, 2026 (CodeBuddy, DeepSeek-V4.1-Flash).**  
Context: The team asked for candidate model assumptions but explicitly asked that nothing be written into the paper yet; the first list was too technical, so a Chinese version was requested and produced.

**Prompt excerpt - Original wording (Chinese):**
> 还有什么模型假设可以写，你先帮我想一想，别写进去

**Reply excerpt - Original wording (Chinese):**
> E. 不建议写的（会和结论打架）：~~时延随流量单调递减~~ → 与 §5.2.5 的"不可辨识"直接矛盾；~~光谱提供独立于烟气历史的信息~~ → 与公平对照（+4.1%/+3.8%）矛盾；~~所有零值都是启动期/低流量~~ → §5.2.1 特意做了分类而不假设……补 **7 条**最划算：A1、A2、B1、C1、C3、C5、D1。

**Reply excerpt (later passage, after the Chinese version was requested) - Original wording (Chinese):**
> 先补 **7 条**：A1、A2、B1、C1、C3、C5、D1；想更稳再加 D2、D5（这两条几乎不占篇幅）。

Note: of the seven candidates the team adopted A1, A2, C1 and D1 only, and the four assumptions that would have contradicted the reported negative results were excluded rather than softened.

**Draft first, deliverable later - conversation "Q3 draft", November 29, 2026 (CodeBuddy, DeepSeek-V4.1-Flash).**  
Context: Section 5.3 had not been written; the team asked for a Chinese draft that followed the existing writing rules and the layout of the Problem 1 text, and that was explicitly not to be placed in the tex file.

**Prompt excerpt - Original wording (Chinese):**
> 根据正文行文要求.md，仿照问题一正文的写法，注意合理划分分区，用中文写一份问题三的模型建立与解答部分的草稿，但先不要写进tex文件。

**Reply excerpt - Original wording (Chinese):**
> 已完成，草稿位于 Solution/Q3_模型建立与解答_中文稿.md，尚未改动 main.tex……

Note: the draft's five sections were later carried into the paper as §5.3.1-5.3.5 without re-partitioning, and it also carried three appendices (label and number cross-reference, table and figure sources, open items), so that the transfer into LaTeX did not require re-deriving either the structure or the numbering.

### Excerpts for WorkBuddy

These excerpts come from the WorkBuddy session archive for the same project directory. The same convention applies: original Chinese wording, no translation, partial excerpts only.

**Review without editing - conversation "Q2/Q3 review", November 28, 2026.**  
Context: The assistant had begun revising documents while reviewing them; the team stopped that and fixed the mode of work.

**Prompt excerpt - Original wording (Chinese):**
> 不合理也不允许直接修改，所有的回复都是纯文本回复我

**Reply excerpt - Original wording (Chinese):**
> 核查完了：题目 PDF 4 页、Q2.md、Q3.md、results/ 下的 q2_decision_audit 与 q3_decision_audit 全套结果，另外我自己独立复算了几项。下面全部为纯文本，没有改动任何文件。

### Code-side Interactions (DSH)

These excerpts come from the DSH session archive for the same project directory. The convention is unchanged: original Chinese wording, no translation, partial excerpts only. Context lines are added so that a short prompt remains intelligible. Where a verbatim reply is not preserved in the retained record, the entry gives the recorded outcome instead and says so.

**Evaluation before implementation - conversation "Q3 review", November 29, 2026.**  
Context: the code hand placed a first Q3 design in the modeling document and asked for an assessment before any implementation.

**Prompt excerpt - Original wording (Chinese):**
> Q3初版方案已放在建模文档，评估并做必要修改

**Reply excerpt - Original wording (Chinese):**
> 结论：方法可行、算力可行，但按原文全量实施不现实，必须裁剪。

**Main-model decision - conversation "Q3 main model", November 29, 2026.**  
Context: after the ten-fold results, the code hand was asked whether to switch the Q3 main model from SU to SUG; the reply was a numbered decision, not a default.

**Prompt excerpt - Original wording (Chinese):**
> 1、修改

**Prompt excerpt (same decision, next line) - Original wording (Chinese):**
> 2、按照计划来

**Reply excerpt - Original wording (Chinese):**
> 按决定执行：主模型改为 SUG（SU 降为诊断），并按计划补 8/12/16/30 s 跨度扫描。

**Minimal-change paper guide - conversation "paper revision", November 29, 2026.**  
Context: the paper was already drafted; the code hand fixed the revision scope before any rewrite.

**Prompt excerpt - Original wording (Chinese):**
> 基于本次修改，针对论文撰写给出修改指南（论文已基本写好），修改量尽量小，指出关键修改

**Reply excerpt - Original wording (Chinese):**
> 核心原则：只改 5 处，不重写结构，不动 Q1。

**Document must equal the frozen configuration - Q1, November 27, 2026.**  
Context: the modeling document still described proposal-stage settings while the delivered configuration had already been frozen; the code hand rejected the mismatch.

**Prompt excerpt - Original wording (Chinese):**
> 全部改为实际的，即已冻结/交付的口径

**Outcome (not a verbatim reply).** The Q1 modeling document was rewritten to the frozen configuration (S1 as the main model, κ=8, an 11-frame detection window and span 2) and the document-to-configuration alignment check reported 17/17. The requirement came from the code hand's own acceptance review, not from the assistant.

**Option decision on the detection rule - Q2, November 28, 2026.**  
Context: two candidate screening rules were presented after a boundary case exposed flank damage; the code hand chose one.

**Prompt excerpt - Original wording (Chinese):**
> 1、同意

**Prompt excerpt (same decision, next line) - Original wording (Chinese):**
> 2、B

**Outcome (not a verbatim reply).** The step-1 fixes were accepted and option B was implemented: a two-pass screening whose second pass only clears contaminated background and never adds suspects. An earlier variant that took the second pass as final had raised real suspects (heat 1 CO 15→21); the intersection version removed spurious suspects on heats 5 and 6 (CO 2→0 and 4→2) without adding new ones, and all 11 boundary cases passed.

## 4. Adopted Content and Human Review

AI-generated suggestions were treated as drafts or testable hypotheses. The available records document team instructions, feedback, and iterative AI-assisted review of problem requirements, data definitions, modeling assumptions, formulas, parameter rationales, validation boundaries, and interpretations. They do not establish that every item has already received independent human verification. Decisions were revised when they conflicted with the final Q2 delivery, when a proposed inference exceeded the available evidence, or when a check exposed leakage, support, or scoring concerns.

The team retained responsibility for the final model, code, numerical results, paper wording, citations, and submission. In particular:

- AI-generated formulas, code, and summaries were checked against project data, implementation interfaces, or mathematical properties where feasible.
- Synthetic tests and targeted local audits are disclosed as such; they are not described as a complete ten-heat predictive backtest.
- Unverified physical interpretations, optimality claims, and unsupported performance claims were excluded or explicitly qualified.
- The team must perform a final human review of every statement, figure, reference, and number in the submitted paper and this disclosure.

### Code-side Adoption and Human Review (DSH)

The DSH sessions are the code hand's working record for Q1–Q3. Their outputs were drafts that the code hand reviewed, tested and adopted; the repository is the adopted result, not an unreviewed AI artefact.

- **Q1.** The code hand reviewed the first delivery against the team's acceptance record and rejected it as "not passed" (blockers B1–B5), then ordered item-by-item repair and re-verification. The adopted chain is `run13_*`; the reproduction `run14_*` matched 15/15 checks, and the boundary batch `run15_*` passed 9/9.
- **Q2.** The code hand set the step plan and approved the η=100 re-freeze only after the pre-registered criterion was checked on the development heats (three of four heats met it; the short heat-5 exception was recorded). The adopted delivery is `run6f`; the rerun `run6g` reproduced tables, model arrays, ten figures and the feedback text. The constant-delay route was accepted only after the window criteria failed on both development and confirmation heats.
- **Q3.** The code hand decided to switch the main model from SU to SUG after seeing the ten-fold results, and required a fair no-spectra control before any spectral claim. The adopted runs are `run1_core`, `run3_sweep` and `run4_assets`; the per-point assets recompute 160/160 metric rows exactly.
- **Audit of the audit.** The code hand checked the repository itself: a workspace README had been pushed over the bilingual repository README, the review pass caught it, the README was restored from history, and a guard check was added; the workspace consistency check then passed 27/27.
- **No result without a run.** No threshold was lowered after seeing test results, no scoring domain was changed, and every reported number is traceable to the runs above. DSH did not produce results without execution.

**Residual human responsibility.** The code hand remains responsible for the final code, the runs and every number in the paper. This record documents the assistance and the review process; it is not a third-party verification.

### Recorded Cases of Human Decision and Revision

The general statements above can be checked against a specific artefact. The team kept an internal file, `团队待定量与口径.md` ("Team undecided quantities and definitions"), in which each open item was numbered D01-D16 and given four fields: what has to be settled, why it matters, what the assistant suggested, and - the decisive field - **做法** ("the course of action adopted"). The 做法 entries were written by the team members themselves. For D01, D02, D03, D04 and D07 they were filled in on November 27, 2026 and then propagated into the analysis report and the sub-question documents; D05, D06 and D08-D16 remained open at that point, and the assistant was instructed not to settle them on its own (see the excerpt in Section 3).

The file is no longer present in the current workspace. The wording quoted below is taken from the version of November 27, 2026 that is preserved in the session records, and it is quoted untranslated for the same reason as the excerpts in Section 3.

| Open item | Team's decision, original wording (Chinese) | What it settled, and how it differs from the assistant's opening suggestion |
|---|---|---|
| D01 - time origin and cumulative baselines | 「同意上述建议做法」 | The team accepted the assistant's proposal as written: the first record is taken as time zero, the initial oxygen-consumption reading is kept, and emissions are accumulated only from the start of the record. What happened before recording and any device clock offset are still recorded as unknown. This is a case of adoption without change, and it is recorded as the team's decision rather than as an AI default. |
| D02 - zero readings: true value or untrustworthy | 「尝试寻找数学方法处理零值，零值包括但不限于前导/仪器未出/中段异常等，每一处都要寻找合适方法处理；逐项检查，分类处理，不默认零值都是异常，无法可靠恢复的保留不确定标记。」 | This replaced the assistant's opening suggestion, which had offered only a comparison between keeping all zeros and dropping unexplained zero runs. The team required per-run classification: zeros may be genuine, instrument start-up, mid-record faults or unexplained, each handled on its own evidence, and unrecoverable runs kept as uncertain rather than imputed. The later Q2 cleaning route ("screen first, then smooth") builds on this classification requirement. |
| D03 - the 65535 readings | 「按16位仪器量程上限进行饱和处理，保留原始数据并标记，不进行真实峰值恢复。饱和点不参与普通异常检测和插值，不将其作为精确峰值用于绝对强度标定及定量分析。」 | The assistant had recommended marking the readings, inspecting where and for how long they occur, and only then deciding how to use them. The team turned that into a fixed rule and, at the same time, fixed its epistemic status: treating 65535 as 16-bit saturation is a modeling assumption adopted by the team, not a verified property of the device, and the documents were required to say so. |
| D04 - which spectral points to repair, and how smooth the surface should be | 「S1双线性为主模型，S2先逐帧波长PCHIP、后时间线性为对照，二者共享前处理及四角有效单元域。检测窗含中心11帧、中心不参与统计，阈值κ=8…」 and, on the repair limit, 「`span=2`，同波长连续1—2帧的已确认普通异常…任何真实饱和、缺失端点及至少3帧的长段均不强补。」 | The team supplied the executable configuration itself - the model pair to compare, the detection window, the threshold, the short-gap limit - instead of leaving the choice open. The assistant's contribution was the comparison route (score recovery and peak preservation separately, never extrapolate long gaps). The configuration was afterwards tested on the ten heats, which kept S1 as the main model and S2 as the control. |
| D07 - what "flue-gas delay" means | 「统一称为“整体响应延迟”，两种气体分开算。」 | The team made the terminology mandatory rather than advisory: the reported quantity is the overall response delay, not the pipe transit time, and CO2 and CO are estimated separately. The assistant had proposed the same naming; the team's decision is what removed the ambiguity in Q2 and in the Q3 time alignment. |

Document-level revisions ordered by the team give a second, independent view of the same pattern. In each case the instruction came from the team and the document was rewritten accordingly:

- Q1 parameter settings were replaced after code-team feedback: 「按照上面的建议修改参数选择，修改涉及到的文档」(November 27, 2026).
- The evidence standard for Q2 was reset by the team: 「Q2.md文档里无需把我本机实测的数据当作证据进行建模、参数选择理由，再次强调Q2.md文档及类似文档都着重提供建模与解题的方法，重新编辑Q2.md…」(November 28, 2026), followed by a placement instruction: 「但是对比参照模型部分需要保留，主模型及其参数保留在现在第五节之后的位置」.
- Q3 text was shortened on instruction: 「最后删除Q3.md里面一些表述重复的话，无需次次强调，相当于压缩一下文档的内容」(November 28, 2026).

Read together, the 做法 entries and these instructions show where the decision authority sat: the assistant produced candidate methods, comparisons and drafts, and the team fixed the definitions, the parameters, the evidence standard and the scope of each document. Nothing in this subsection should be read as an independent verification of the resulting numbers; that remains the code team's backtests.

## 5. Limitations and Items Requiring Team Completion

- Check whether GPT-6.1-sol applies to every relevant OpenAI session and record any other model used; the reviewed records do not preserve reliable per-session model identifiers. The WorkBuddy model has been confirmed by the team as DeepSeek-V4.1-Flash-1017.
- Reconcile the OpenAI use period in Section 1 with the November 26 interaction quoted in Section 3, and check whether any earlier relevant use needs to be included.
- Do not add members' names, advisers' names, or the institution to anonymous submission materials.
- Add any AI tools or uses by team members that are not represented in the reviewed session records.
- Confirm the DSH model route label (`deepseek-flash`) if the organizer requires a precise model version; the harness exposes no separate build number in its session record.
- Confirm the CodeBuddy model label (`DeepSeek-V4.1-Flash`) and use date if the organizer requires per-tool version detail.
- Add inline disclosure markers at the relevant locations in the final paper and the required AI-tool reference entry. Do not cite this disclosure as a substitute for marking AI-generated or AI-assisted paper content.
- Check whether the contest submission portal or the latest organizer instructions impose a specific filename, language, or upload slot beyond the published requirement for a separately named AI-use-details PDF.
- Reconcile all four tools' uses with all three members' records before finalizing the in-text markers and AI-tool references. Generate the submission PDF only after the three members' records have been integrated and reviewed; this file remains a standalone Markdown draft.

## 6. Suggested Paper Declaration

> **AI Use Declaration.** The team used OpenAI ChatGPT/Codex, WorkBuddy 5.9.2 (DeepSeek-V4.1-Flash-1017), DeepSeek Harness (DSH, deepseek-flash) and CodeBuddy (DeepSeek-V4.1-Flash) as auxiliary tools during problem analysis, modeling discussions, formula and code checks, data and result auditing, drafting and editing, and limited web research. Suggestions and outputs underwent iterative review, tests where applicable, and revisions in the AI-assisted workflow. The team assumes responsibility for independently reviewing and approving the final modeling decisions, code, results, citations, interpretations, and submitted paper. AI-assisted checks are not a substitute for that human review. Details of the tools, representative interactions, and adoption of their outputs are provided in the accompanying AI Tool Usage Details document.

This paragraph is an optional supplementary declaration. Article 4 of the 2026 AI regulation requires a detailed disclosure; it does not expressly require AI-using teams to place a separate statement after the references. Article 5 requires a statement after the references for teams that did not use AI, which does not apply here. Article 6 requires in-text marking of AI-generated content and an AI-tool reference entry.

## 7. Suggested AI Tool References

The entries below use the tool information and dates currently recorded in Section 1. Resolve the remaining OpenAI model-history and use-period checks in Section 5 before using them in the final paper. Entries 1-3 are examples for this draft; renumber them to match the final paper's reference list.

`[1] OpenAI ChatGPT/Codex, GPT-6.1-sol, OpenAI, November 27-29, 2026.`

`[2] WorkBuddy 5.9.2, DeepSeek-V4.1-Flash-1017, Tencent Technology (Shenzhen) Company Limited, November 27-29, 2026.`

`[3] DeepSeek Harness (DSH), deepseek-flash, DeepSeek, November 27-29, 2026.`

`[4] CodeBuddy, DeepSeek-V4.1-Flash, Tencent Technology (Shenzhen) Company Limited, November 29, 2026.`

## 8. Basis and Scope

This disclosure was prepared from the project files and the accessible session records of the four tools associated with this workspace as of November 29, 2026. It is a team-review draft, not a claim that every conversation across other accounts, applications, or devices has been inspected. The team should reconcile it with the final paper, all members' tool use, and the organizer's latest instructions before submission.

**Organizer materials reviewed:** APMCM Artificial Intelligence Tool Usage Regulation, published November 4, 2026, Saikr notice 50212 (https://m.saikr.com/contest/notice_detail/50212); 2026 APMCM Contest Rules, APMCM 2026 No. 07 (October 2026). Articles 6-7 of the 2026 AI regulation require in-text markers, an AI-tool reference entry, and a PDF at submission named "AI工具使用详情". The PDF must cover tool names and versions, purposes and application stages, key interaction records (important prompts and replies), and adopted content and human modifications. The announcement provides no fixed form or Word template and does not specify a language for interaction records. English explanations with original Chinese quotations are used here to preserve the record accurately. This is a team-prepared document, not an official template. The 2026 general rules require anonymous submissions; check the current portal for the upload location.

The records consulted for this document include the WorkBuddy and DSH session archives for the same project directory in addition to the Codex archive. Section 9 states how the four archives relate and what each of them contains.

## 9. Supplementary Record Notes

- **Scope of the review.** All conversation threads recorded for this workspace between November 25 and November 29, 2026 were inspected for this document. Threads that contain only automatic tool-approval assessments, and threads belonging to unrelated projects, contain no team modeling, coding, or writing prompts and were therefore not used as interaction records. This is a scope statement for this workspace; it is not evidence about other accounts, editors, or devices.
- **Long-session handling.** Several working sessions exceeded the model context window and were compacted during the contest. The excerpts above come from the retained records of those sessions and may omit intermediate turns; the team should rely on them as representative evidence, not as a complete transcript.
- **Local scripts are not the formal results.** Interface and audit scripts executed in this workspace (other than the adopted Q1–Q3 implementation documented in Section 4), together with their intermediate outputs, were retired once the deliverables were synchronised through the repository. They are disclosed as checking evidence only. The formal implementation, the ten-heat backtests, and every number reported in the paper belong to the code team's repository records, and the team must confirm them before submission.
- **Division of labour.** The team worked as three members (modeling, coding, paper). Each tool produced drafts, comparisons, and checks for all three roles; none of them replaced the members' decisions on the final model, parameters, code acceptance, or paper wording.
- **How this document was produced.** This disclosure was itself drafted and revised with AI assistance (OpenAI ChatGPT/Codex and WorkBuddy) from the workspace records, with team feedback and edits, including the instruction that original Chinese quotations be preserved untranslated and explicitly marked instead of being rendered into English. WorkBuddy's model was confirmed by the team as DeepSeek-V4.1-Flash-1017; the remaining OpenAI model-history check is recorded in Section 5.
- **Four separate archives.** Codex sessions are kept in the editor's own session archive; WorkBuddy sessions are kept in the assistant's project directory keyed by the workspace path; DSH sessions are kept by the harness for the same project directory; CodeBuddy sessions are kept in that application's project archive. All three archives were read for this document. They overlap in time (November 27-29, 2026) but not in content: the Codex sessions produced the modeling documents and the paper-facing material, the WorkBuddy sessions produced the independent reviews, and the DSH sessions produced the adopted Q1–Q3 implementation, backtests and consistency checks; this disclosure was drafted with Codex and WorkBuddy assistance.
- **The archives are not a transcript.** All four tools retain exportable session logs. If a full transcript is requested, the team must export from all four applications, because no archive contains the others' sessions.
- **Items still open.** The completion items listed in Section 5 remain open, in particular the OpenAI model-history and use-period checks, in-text AI markers in the paper, and the check of the submission portal's filename and upload requirements. WorkBuddy's model confirmation is complete. Section 4 will be updated by the team to describe the final adopted content and human modifications before PDF export.
