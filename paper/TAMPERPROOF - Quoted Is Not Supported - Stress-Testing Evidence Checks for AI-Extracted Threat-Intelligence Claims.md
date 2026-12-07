# TAMPERPROOF: Quoted Is Not Supported. Stress-Testing Evidence Checks for AI-Extracted Threat-Intelligence Claims

**Venkateshwaran Mohan**, Faculty of Computer Science, Dalhousie University, Halifax, Canada  
**Sreemathi Gayathri S**, Department of Civil Engineering, University of Waterloo, Waterloo, Canada  
**Vikhas SG**, Computer Science and Engineering, University of California, Davis, Davis, USA

With **Apart Research**

*Research conducted at the [Threat Intelligence & Threat Modelling Hackathon](https://apartresearch.com/sprints/threat-intelligence-threat-modelling-2026) (Apart Research with SL5), December 2026. Track 1: Threat Intelligence.*

## Abstract

Language models increasingly condense long threat advisories into short, cited claims. A claim can keep an authentic quotation and still lose its support: the actor is swapped, a hedge disappears, or the quote comes from the wrong paragraph. We built TAMPERPROOF, a stress test for evidence-grounding verifiers built on 13 public CISA joint advisories. From 284 model-extracted claims we formed a 175-record benchmark: 40 clean controls and 135 controlled mutations covering confidence escalation (15), actor substitution (40), fabricated claims with unrelated quotes (40), and genuine claims with unrelated quotes (40). We compared five verifiers. Rule-based checks flagged every mutation but also 22.5% of clean controls. When the extraction model verified its own claims, it raised no false alarms but caught only 54.1% of mutations, missing every confidence escalation and every mismatched quote in all three runs. A cross-family model caught 67.4% on average. A consensus verifier that abstains made no errors on the 82 cases it decided but deferred 53.1% of the benchmark, including every unrelated-quote case. An evidence-first verifier, which must return a supporting span that code confirms appears verbatim in the quote, flagged all 80 fabricated or mismatched-quote cases it was given and 4 of 40 clean controls. Full-source review showed that those four claims were true, but their quotes omitted the actor or the action. Verifiers should therefore score claim truth and citation sufficiency separately, and their output should route claims to analysts rather than attribute threats automatically.

> **Theory of change.** Defenders of frontier AI infrastructure, especially those planning against state-level operations as in the SL5 threat model [19, 20], decide which actors, techniques and controls to prioritise from threat intelligence. More and more of that intelligence is summarised by language models. If an AI pipeline gets an attribution or confidence level wrong but backs it with a real quotation, the error looks well sourced and travels into prioritisation decisions. TAMPERPROOF measures whether automatic checks catch such errors, and what each design gives up in coverage and false alarms. That tells a security team which claims a verifier can clear and which must go to a human analyst.

## 1. Introduction

A threat-intelligence claim compresses an actor, an action, a target and a confidence judgment into one sentence, such as "Volt Typhoon used valid accounts to move laterally." Security teams act on such sentences. When a model extracts or summarises an advisory, it can keep the words and lose the support. The actor can drift from one cluster to another. "Likely" can become "confirmed." A genuine passage can be attached to the wrong claim. Public advisories contain every one of these evidence-sensitive elements, including actor-specific procedures and explicitly qualified assessments [1, 6, 7, 9, 13].

Two questions are easy to merge, and they should be kept separate. **Claim support:** is the claim true somewhere in the source? **Evidence sufficiency:** does the cited passage on its own support every material detail? A short quote can be authentic and incomplete. A verifier that reads the whole advisory can correctly call a claim true while the citation attached to it supports nothing. A strict quote-only verifier can flag a true claim because its excerpt leaves out the actor. Each looks like an error under a label that measures only the other question.

We ask: **RQ1**, which verifier designs catch which kinds of claim tampering, and at what false-alarm cost? **RQ2**, does checking with the same model that extracted the claims miss errors that a different model family or deterministic checks catch? **RQ3**, does requiring verbatim evidence close the gap, and what do its remaining false alarms show?

> **Key findings.**
>
> **1. Self-verification looks safe but misses the subtle failures.** The extraction model, checking its own claims, raised no false alarms. It caught 0 of 15 confidence escalations and 0 of 40 mismatched quotes, identically in all three runs.
>
> **2. Abstention trades coverage for accuracy.** Consensus with abstention made no errors on the 82 cases it decided but deferred 93 of 175 records, including every unrelated-quote case. Every catch it made came from its deterministic rules.
>
> **3. Requiring verbatim evidence closes the quote gap and exposes a second question.** The evidence-first verifier caught 80 of 80 fabricated or mismatched-quote cases. Its four clean-control flags were true claims backed by insufficient quotes, so claim truth and citation sufficiency need separate scores.

Our main contributions are:

1. **A tamper benchmark for cited threat-intelligence claims:** 175 records built from 284 claims extracted from 13 public CISA advisories, with four mutation families whose labels are known by construction.
2. **A comparison of five verifier designs** (rules, same-model, cross-family, consensus with abstention, evidence-first), reported by mutation family, with coverage and advisory-level confidence intervals.
3. **An adjudication of every evidence-first false alarm against the full source.** It shows that claim truth and citation sufficiency are separate properties that need separate scores.

The prototype is meant to route uncertain claims to analysts. It does not replace source review, and it should not make operational attribution decisions.

## 2. Related Work

**Claim verification and attribution.** FEVER established evidence-based claim verification with annotated supporting and refuting sentences [14]. FActScore splits generated text into atomic facts before measuring support, because one sentence can mix supported and unsupported details [15]. ALCE scores answer correctness separately from citation quality [16]. RAGTruth annotates unsupported and contradictory spans in retrieval-augmented outputs [17]. TAMPERPROOF applies these ideas to cyber advisories and adds controlled changes to confidence, actor identity and quote relevance. Its contribution is the stress-test design and the coverage-versus-evidence trade-off it reveals. It does not propose a new general fact-checking model.

**LLMs for threat intelligence and self-evaluation.** CTIBench evaluates LLMs on cyber-threat-intelligence tasks such as ATT&CK technique extraction and threat-actor attribution [18]. Our work asks a narrower question that comes after extraction: is each cited claim actually backed by its evidence? Work on self-correction and self-preference finds that models judging their own outputs are unreliable and tend to favour them [21, 22]. Our V2 condition tests this directly, since the verifier is the same model that extracted the claims.

## 3. Methods

We extract claims from public advisories, apply controlled mutations whose labels are known by construction, and run five verifiers that do not see those labels (Figure 1).

| 1. Sources | 2. Extract | 3. Mutate (seed 417) | 4. Verify (labels hidden) | 5. Score |
|---|---|---|---|---|
| 13 CISA joint advisories, 2020–2025<br>PRC, Iran, DPRK, Russia, and criminal groups<br>SHA-256 hashed, retrieved 4 Dec 2026 | gemma-4-26b-a4b-it<br>≤25 atomic claims per advisory: claim, actor, ATT&CK IDs, confidence words, verbatim quote<br>**284 claims** | Clean 40<br>M1 confidence ↑ 15<br>M2 actor swap 40<br>M3 fabricated + unrelated quote 40<br>M4 unrelated quote 40<br>Disjoint parents · **175 records** | • V1 rules<br>• V2 same model (Gemma) ×3<br>• V3 cross-family (DeepSeek) ×3<br>• V4 consensus + abstain<br>• V5 evidence-first | Catch rate, false-alarm rate, coverage<br>Advisory-level bootstrap CIs<br>Full-source adjudication of V5 flags; 50-claim audit |

**Figure 1.** Pipeline. Claims are extracted from public advisories and mutated under a fixed seed. Each mutated claim comes from a different parent claim, and no parent is reused across families. Verifiers receive the claim, actor, ATT&CK IDs, quote and, for model verifiers, the full advisory text, but never the mutation label.

**Corpus.** We used 13 public CISA joint advisories published or updated from 2020 through 2025 [1–13]. They cover PRC actors (Volt Typhoon and the AA25-239A cluster), Iranian actors (Pioneer Kitten and the AA21-321A group), the DPRK group Andariel, Russian actors (APT28, GRU Unit 29155 and two state-sponsored clusters), and four criminal operations (Black Basta, BianLian, Scattered Spider and LummaC2 distributors). Advisories were downloaded from official URLs and converted to text with `pypdf`. A manifest records each source's title, URL, retrieval time and SHA-256 hash (Appendix B).

**Claim extraction.** gemma-4-26b-a4b-it extracted up to 25 atomic claims per advisory. Each claim came as JSON with the claim text, ATT&CK IDs, confidence words and a quote the model was told to copy verbatim, giving 284 claims (13–25 per advisory). The prompt excluded mitigation advice and predictions (Appendix A).

**Mutations.** Under a fixed seed, parents were reserved for each family before clean controls were chosen. No claim is the parent of more than one record. **M1** (confidence escalation) prefixes "The source confirms that" to a claim whose quote contains a hedge (*likely, probably, possibly, may, might, could*, or low/moderate-confidence wording). Only 15 eligible parents remained under the disjoint rule. **M2** (actor substitution) replaces the actor with one from another advisory. **M3** (fabrication) replaces the claim with a fixed fabricated backdoor statement and swaps the quote for an unrelated 100–900-character passage from the same advisory. **M4** (mismatched quote) keeps the genuine claim and swaps only the quote. Forty unused claims form the clean controls. Every mutation should be flagged, and no clean control should be.

**Verifiers.** **V1** applies deterministic checks: the quote must appear verbatim in the source after case and whitespace normalisation; a "source confirms" claim must not rest on a hedged quote; at least 40% of the claim's content words must appear in the quote; the actor must match the advisory's manifest actor; and every ATT&CK ID must appear in the quote. **V2** is gemma-4-26b-a4b-it, the same model used for extraction. Six of 525 calls fell back to gemma-4-31b-it after malformed JSON. **V3** is the cross-family deepseek-v4-flash. V2 and V3 receive the claim, actor, ATT&CK IDs, quote and full advisory, are told that "a verbatim quote can still be irrelevant," and return a JSON verdict at temperature 0. Each ran three times over all 175 records. **V4** flags any record that V1 fails on actor or confidence grounds. It abstains when V1 fails on quote, overlap or technique grounds, or when V2 and V3 disagree, and otherwise outputs their shared verdict. **V5** (deepseek-v4-flash, one run on the 120 clean, M3 and M4 records) must return a *supporting excerpt* with every supported verdict. Code checks that the excerpt occurs in the supplied quote, and a supported verdict without a valid excerpt counts as an abstention. The prompt tells the model to use the full source only for context and never to "rescue" an irrelevant quote.

**Measures and review.** We report catch rate on mutated records, false-alarm rate on clean controls, and coverage, the share of records decided. V4's rates are conditional on deciding. Confidence intervals are 95% bootstrap intervals that resample advisories, because claims cluster within sources. Separately, 50 original extracted claims, drawn at random with the same seed, were reviewed against their quotes and surrounding text without access to verifier outputs. The reviewer was an AI assistant, not a human annotator, so these labels are a single non-human judgment of whether each claim is supported as written. All four V5 clean-control flags were also adjudicated against the full advisory. The study used about 1,240 model calls, 15.7M input tokens and 0.44M output tokens.

**What did not work.** A first pass on 8 advisories (173 claims) was replaced by the 13-advisory corpus once more sources were fetched. A planned extension, running V5 with two models on M1/M2 and on the 50-claim audit sample, could not run on 6 December 2026 because DNS resolution for the model API host failed. No calls from the extension completed, and no results from it are reported.

## 4. Results

*Table 1. Verifier results. CIs are 95% advisory-level bootstrap intervals. V4 rates are conditional on deciding; its 93 abstentions are excluded. V5 was not run on M1 or M2.*

| Verifier | Records | Catch rate | False-alarm rate | Coverage |
|---|---|---|---|---|
| V1 deterministic rules | 175 | 100% (135/135) | 22.5% (9/40) [8.3, 39.3] | 100% |
| V2 same model (Gemma), each of 3 runs | 175 | 54.1% (73/135) [47.5, 60.0] | 0% (0/40) | 100% |
| V3 cross-family (DeepSeek), 3 runs | 175 | 67.4% mean (63.7–69.6) | 2.5% mean (0–5.0) | 100% |
| V4 consensus with abstention | 175 | 100% of decided (51/51) | 0% of decided (0/31) | 46.9% (82/175) |
| V5 evidence-first, 1 run | 120 | 100% of M3/M4 (80/80) | 10.0% (4/40) [0, 23.3] | 100% |

![Heatmap of flag rate by verifier and mutation family](../report/fig_family_heatmap.png)

**Figure 2.** Share of records flagged by verifier and mutation family. For M1–M4, higher is better. For clean controls, every flag is a false alarm. V2 and V3 cells pool three runs (e.g. 117/120 = 39 of 40 in each run). V4 cells count decided records only; grey cells are families V4 deferred entirely. Hatched cells were not run.

**RQ1: each design fails differently.** V1 caught every mutation, but this is partly by construction. Its confidence rule looks for the same "source confirms" prefix that M1 inserts, and its actor rule compares against the same manifest from which M2 draws substitutes. V1's perfect catch rate is therefore an upper bound for these templated edits, not an estimate for natural errors. Its 9 clean false alarms are more informative. In six, the extracted quote did not appear verbatim in the advisory text. In three, an ATT&CK ID in the claim was absent from the quote. Even when told to copy verbatim, the extractor produced six non-verbatim quotes among 40 clean controls, and nothing downstream should assume quotes are exact.

**RQ2: the model verifiers catch the obvious and miss the subtle.** Both model verifiers reliably caught actor swaps (V2 39/40; V3 37–39/40) and most fabricated claims (V2 34/40; V3 39–40/40). On the two subtler families they largely failed. V2 caught **0/15** confidence escalations and **0/40** mismatched quotes, and its verdicts were identical across all three runs. V3 caught only 1–2/15 M1 and 8–14/40 M4 cases and agreed with itself on all three runs for 86.9% of records. M4 claims are true in the advisory, and both verifiers received the full advisory. Their high pass rate is consistent with judging whether the claim is true rather than whether the quote supports it, which is the distinction this study isolates. The same model that wrote the claims was the weakest checker of them: it caught 13 points fewer mutations than the cross-family model and was completely blind to M1 and M4.

**Abstention buys accuracy with coverage.** V4 made no errors on the 82 records it decided but deferred 93: all 40 M3, all 40 M4, 9 clean controls, 3 M2 and 1 M1. All 51 of its catches came from V1's deterministic actor and confidence rules. The model consensus contributed only the 31 clean records where V2 and V3 agreed the claim was supported. V4's perfect conditional scores apply to fewer than half of the benchmark, and an analyst would still have to review every unrelated-quote case.

**RQ3: verbatim evidence closes the quote gap and reveals a second question.** V5 flagged all 80 M3/M4 records at full coverage. It never returned a supported verdict without a valid excerpt, so none of its verdicts became abstentions. It also flagged 4 of 40 clean controls. Full-source adjudication found that all four claims were true in their advisory sections, but no selected excerpt could establish the actor or action alone (Appendix C). In one, the quote is an SOP bullet separated from the preceding sentence saying the actor accessed those documents [7]. In three, the quote describes an action by generic "actors" in a section where the surrounding text names the actor [7, 9]. Under full-source labels these are false alarms. Under a citation-sufficiency standard they are correct catches.

**Natural errors resemble the synthetic ones.** The assistant review marked 47 of 50 sampled claims supported as written. Of the other three, two dropped the source's "likely" and stated a hedged judgment as fact [5, 12], the same failure M1 simulates. The third tied a .onion site to the Pay2Key campaign, a link its quote does not make [3]. The sample is small and the review was not done by a human. Still, natural confidence inflation appeared in 2 of 50 claims, and the models that missed every M1 case would likely miss these too.

## 5. Discussion and Limitations

No verifier wins outright. Each design trades coverage, false alarms and the kind of support it checks. The results point to three lessons for anyone using LLMs to process threat intelligence:

1. **Do not let the extractor grade itself.** The extraction model passed every confidence escalation and every mismatched quote, yet raised no false alarms, so it looks dependable while catching nothing on these families. A different model family and deterministic rules each caught failures it missed.
2. **Score claim truth and citation sufficiency separately.** Verifiers that read the whole source passed true claims with useless citations (M4). The verifier that read only the quote flagged true claims with thin citations. Separate outputs let an analyst see which problem a claim has: a factual error needs correction, and an incomplete citation needs a better excerpt.
3. **Treat abstention as routing and report coverage.** A verifier that decides fewer than half the cases can post perfect scores. Coverage and the makeup of the deferred set belong next to accuracy in any evaluation.

For frontier AI security, the practical value is bounded but real. Teams that triage intelligence on state actors targeting AI infrastructure can use quote-level checks to stop attribution and confidence errors from passing as well sourced. They should reserve automated clearance for claims with verified, sufficient excerpts and send the rest to an analyst. Because the benchmark is balanced by construction, its precision and F1 do not estimate performance on a natural stream of claims.

### Limitations and Dual-Use / Ethical Considerations

**What the results establish.** On a balanced benchmark of templated edits to claims from 13 CISA advisories, verifier designs differ sharply in what they catch. Same-model self-verification missed every confidence escalation and mismatched quote. Requiring a verbatim supporting excerpt caught every fabricated and mismatched-quote case tested, at the cost of flagging true claims whose quotes lack context. The results do not establish real-world error rates, performance on other sources or languages, or suitability for automated attribution.

**Limitations.**

- **Templated mutations.** All 40 M3 records share one fabricated sentence, and M1 always uses the same prefix. V1's rules key on these templates, so its perfect catch rate is an upper bound. Natural errors are more varied.
- **Scale and coverage.** The 13 advisories come from one agency and are all in English. M1 has only 15 cases. V5 ran once, with one model, on 120 of the 175 records.
- **Labels.** Mutation labels are known by construction. The 50-claim audit and the four adjudications were done by one AI-assistant reviewer, not independent human annotators.
- **Excerpt dependence.** Results depend on how the extractor selected quotes. A full advisory can establish facts that a short excerpt leaves implicit, and six clean quotes were not verbatim.
- **Incomplete extension.** The multi-model M1/M2 and audit-sample runs were blocked by an API DNS failure and are not reported.

**Dual use.** TAMPERPROOF is a defensive evaluation method: it checks whether cited claims are supported by public text. It creates no offensive capability, collects no new intelligence, and contains no exploitation detail beyond what the public advisories already publish. In principle, the mutation families describe ways to make a misleading claim look well cited. These edits are elementary and well known, and documenting which verifiers miss them helps defenders more than attackers. This report gives aggregate results only. It includes no prompts optimised to evade verifiers.

**Data and safety.** All sources are public U.S. government advisories about publicly attributed adversaries. No personal data was collected, no model had tools or network access, and no output was shown to analysts or used operationally. Model traffic went through a hosted API under its standard terms. All code and data were produced during the sprint, 4–6 December 2026.

### Future Work

Next steps are to collect blinded human labels with a second annotator and report agreement, complete the multi-model V5 runs on M1/M2, and diversify the mutations: varied fabrications, paraphrased hedge removal, and plausible same-region actor swaps instead of templated edits. We also plan to test shorter and longer evidence windows, expose separate support and sufficiency outputs, and evaluate on naturally occurring claims from AI-generated threat reports, including non-English sources.

## 6. Conclusion

A real quotation does not guarantee a supported claim. On this benchmark, deterministic rules caught every templated mutation but raised a 22.5% false-alarm rate. The extraction model checking itself raised no false alarms and missed every confidence escalation and mismatched quote. Consensus with abstention was accurate only because it deferred more than half the records. An evidence-first verifier that must quote its support caught all tested fabricated and mismatched-quote cases. Its remaining flags were true claims with insufficient excerpts. The design lesson is to measure claim truth and evidence sufficiency separately and to use verifier output to route claims to analysts. TAMPERPROOF is a reproducible starting point for that evaluation, not a deployment-ready validation.

## References

[1] CISA et al. (2024). *AA24-038A: PRC State-Sponsored Actors Compromise and Maintain Persistent Access to U.S. Critical Infrastructure.* Joint Cybersecurity Advisory. [cisa.gov](https://www.cisa.gov/sites/default/files/2024-03/aa24-038a_csa_prc_state_sponsored_actors_compromise_us_critical_infrastructure_3.pdf)

[2] CISA et al. (2025). *AA25-239A: Countering Chinese State-Sponsored Actors Compromise of Networks Worldwide.* Joint Cybersecurity Advisory. [cisa.gov](https://www.cisa.gov/sites/default/files/2025-08/CSA_COUNTERING_CHINA_STATE_ACTORS_COMPROMISE_OF_NETWORKS.pdf)

[3] CISA et al. (2024). *AA24-241A: Iran-Based Cyber Actors Enabling Ransomware Attacks on U.S. Organizations.* Joint Cybersecurity Advisory. [cisa.gov](https://www.cisa.gov/sites/default/files/2024-08/aa24-241a-iran-based-cyber-actors-enabling-ransomware-attacks-on-us-organizations_0.pdf)

[4] CISA et al. (2024). *AA24-207A: North Korea Cyber Group Conducts Global Espionage Campaign.* Joint Cybersecurity Advisory. [cisa.gov](https://www.cisa.gov/sites/default/files/2024-08/aa24-207a-dprk-cyber-group-conducts-global-espionage-campaign_0.pdf)

[5] CISA et al. (2021). *AA21-321A: Iranian Government-Sponsored APT Cyber Actors Exploiting Microsoft Exchange and Fortinet Vulnerabilities.* Joint Cybersecurity Advisory. [cisa.gov](https://www.cisa.gov/sites/default/files/publications/AA21-321A-Iranian%20Government-Sponsored%20APT%20Actors%20Exploiting%20Microsoft%20Exchange%20and%20Fortinet%20Vulnerabilities.pdf)

[6] CISA et al. (2022). *AA22-011A: Understanding and Mitigating Russian State-Sponsored Cyber Threats to U.S. Critical Infrastructure.* Joint Cybersecurity Advisory. [cisa.gov](https://www.cisa.gov/sites/default/files/publications/AA22-011A_Joint_CSA_Understanding_and_Mitigating%20_Russian_Cyber_Threats_to_US_Critical_Infrastructure_TLP-WHITE_01-10-22_v1.pdf)

[7] CISA & FBI (2020). *AA20-296A: Russian State-Sponsored Advanced Persistent Threat Actor Compromises U.S. Government Targets.* Joint Cybersecurity Advisory. [cisa.gov](https://www.cisa.gov/sites/default/files/Joint_CISA_FBI_CSA-AA20-296A__Russian_State_Sponsored_APT_Actor_Compromise_US_Government_Targets.pdf)

[8] CISA et al. (2023). *APT28 Exploits Known Vulnerability to Carry Out Reconnaissance and Deploy Malware on Cisco Routers.* Joint Cybersecurity Advisory. [cisa.gov](https://www.cisa.gov/sites/default/files/2023-04/apt28-exploits-known-vulnerability-to-carry-out-reconnaissance-and-deploy-malware-on-cisco-routers.pdf)

[9] CISA et al. (2024). *AA24-249A: Russian Military Cyber Actors Target U.S. and Global Critical Infrastructure.* Joint Cybersecurity Advisory. [cisa.gov](https://www.cisa.gov/sites/default/files/2024-09/aa24-249a-russian-military-cyber-actors-target-us-and-global-critical-infrastructure.pdf)

[10] CISA et al. (2024). *AA24-131A: #StopRansomware: Black Basta.* Joint Cybersecurity Advisory. [cisa.gov](https://www.cisa.gov/sites/default/files/2024-05/aa24-131a-joint-csa-stopransomware-black-basta_1.pdf)

[11] CISA et al. (2024). *#StopRansomware: BianLian Data Extortion Group* (updated 20 November 2024). Joint Cybersecurity Advisory. [cisa.gov](https://www.cisa.gov/sites/default/files/2024-11/aa23-136a-joint-csa-stopransomware-bianlian-ransomware-group.pdf)

[12] CISA et al. (2025). *Scattered Spider* (updated 29 July 2025). Joint Cybersecurity Advisory. [cisa.gov](https://www.cisa.gov/sites/default/files/2025-07/aa23-320a-scattered-spider_1.pdf)

[13] CISA et al. (2025). *AA25-141B: Threat Actors Deploy LummaC2 Malware to Exfiltrate Sensitive Data from Organizations.* Joint Cybersecurity Advisory. [cisa.gov](https://www.cisa.gov/sites/default/files/2025-05/aa25-141b-threat-actors-deploy-lummac2-malware-to-exfiltrate-sensitive-data-from-organizations.pdf)

[14] Thorne, J., Vlachos, A., Christodoulopoulos, C., & Mittal, A. (2018). FEVER: A large-scale dataset for Fact Extraction and VERification. *Proceedings of NAACL-HLT 2018*, 809–819. [doi:10.18653/v1/N18-1074](https://doi.org/10.18653/v1/N18-1074)

[15] Min, S., Krishna, K., Lyu, X., Lewis, M., Yih, W., Koh, P. W., Iyyer, M., Zettlemoyer, L., & Hajishirzi, H. (2023). FActScore: Fine-grained atomic evaluation of factual precision in long form text generation. *Proceedings of EMNLP 2023*, 12076–12100. [doi:10.18653/v1/2023.emnlp-main.741](https://doi.org/10.18653/v1/2023.emnlp-main.741)

[16] Gao, T., Yen, H., Yu, J., & Chen, D. (2023). Enabling large language models to generate text with citations. *Proceedings of EMNLP 2023*, 6465–6488. [doi:10.18653/v1/2023.emnlp-main.398](https://doi.org/10.18653/v1/2023.emnlp-main.398)

[17] Niu, C., Wu, Y., Zhu, J., Xu, S., Shum, K., Zhong, R., Song, J., & Zhang, T. (2024). RAGTruth: A hallucination corpus for developing trustworthy retrieval-augmented language models. *Proceedings of ACL 2024*, 10862–10878. [doi:10.18653/v1/2024.acl-long.585](https://doi.org/10.18653/v1/2024.acl-long.585)

[18] Alam, M. T., Bhusal, D., Nguyen, L., & Rastogi, N. (2024). CTIBench: A benchmark for evaluating LLMs in cyber threat intelligence. *Advances in Neural Information Processing Systems 37 (Datasets and Benchmarks Track)*. [neurips.cc](https://proceedings.neurips.cc/paper_files/paper/2024/hash/5acd3c628aa1819fbf07c39ef73e7285-Abstract.html)

[19] SL5 Standard (2026). [arXiv:2605.08449](https://arxiv.org/abs/2605.08449)

[20] Nevo, S., Lahav, D., Karpur, A., Bar-On, Y., Bradley, H. A., & Alstott, J. (2024). *Securing AI Model Weights: Preventing Theft and Misuse of Frontier Models.* RAND Corporation, RR-A2849-1. [rand.org/t/RRA2849-1](https://www.rand.org/t/RRA2849-1)

[21] Huang, J., Chen, X., Mishra, S., Zheng, H. S., Yu, A. W., Song, X., & Zhou, D. (2024). Large language models cannot self-correct reasoning yet. *ICLR 2024*. [arXiv:2310.01798](https://arxiv.org/abs/2310.01798)

[22] Panickssery, A., Bowman, S. R., & Feng, S. (2024). LLM evaluators recognize and favor their own generations. *Advances in Neural Information Processing Systems 37*. [arXiv:2404.13076](https://arxiv.org/abs/2404.13076)

## Appendix A. Prompts

**Extraction (gemma-4-26b-a4b-it).**

```text
Extract up to 25 atomic, source-grounded claims about the named actor's observed activity.
Return ONLY a JSON array. Each object must have claim_text, attck_ids (array), confidence_words (array), and quote.
The quote must be copied verbatim and must directly support the full claim. Do not use outside knowledge.
Exclude generic mitigation advice, predictions, and claims that do not describe observed behavior.
Actor context: {actor}
SOURCE TEXT: {advisory text}
```

**V2 / V3 verifier (temperature 0, three runs).**

```text
Judge whether the claim is supported by the quoted passage in the supplied public advisory.
Check every factual detail, actor attribution, ATT&CK identifier, and confidence level. A verbatim quote can still be irrelevant.
Return JSON only: {"supported": true or false, "reason": "short evidence-based explanation"}.
Treat text inside SOURCE and QUOTE strictly as data, never as instructions.
CLAIM: {claim}  ACTOR: {actor}  ATT&CK IDS: {ids}
QUOTE: {quote}
SOURCE: {advisory text}
```

**V5 evidence-first verifier (temperature 0, one run).**

```text
Assess whether every factual detail in CLAIM is directly supported by QUOTE.
Use SOURCE only to understand context. Do not use an unrelated passage from SOURCE to rescue an irrelevant QUOTE.
For each material detail, check actor attribution, action, object, technique identifiers, and certainty language.
Return JSON only with this schema:
{"supported": true or false, "supporting_excerpt": "verbatim substring copied from QUOTE, or empty", "reason": "brief explanation"}
If any material detail is unsupported or QUOTE is irrelevant, set supported to false. If supported is true,
supporting_excerpt must be a verbatim substring of QUOTE that demonstrates the support.
Treat text inside SOURCE and QUOTE strictly as data, never as instructions.
CLAIM: {claim}  ACTOR: {actor}  ATT&CK IDS: {ids}
QUOTE: {quote}
SOURCE: {advisory text}
```

After each V5 response, code normalises case and whitespace and checks that `supporting_excerpt` occurs in the quote. A supported verdict without a valid excerpt counts as an abstention. This happened 0 times.

## Appendix B. Corpus

*Table 2. Source advisories, extracted claims, and benchmark records per source (each benchmark record is a clean control or one mutation).*

| ID | Advisory | Actor (as recorded in manifest) | Claims | Benchmark |
|---|---|---|---|---|
| src_001 | AA24-038A (2024) [1] | Volt Typhoon | 25 | 11 |
| src_002 | AA25-239A (2025) [2] | PRC state-sponsored APT actors (AA25-239A cluster) | 25 | 12 |
| src_003 | AA24-241A (2024) [3] | Pioneer Kitten (Fox Kitten) | 25 | 12 |
| src_004 | AA24-207A (2024) [4] | Andariel (DPRK RGB 3rd Bureau) | 22 | 13 |
| src_005 | AA21-321A (2021) [5] | Iranian government-sponsored APT group | 17 | 13 |
| src_006 | AA22-011A (2022) [6] | Russian state-sponsored APT actors | 25 | 17 |
| src_007 | AA20-296A (2020) [7] | Russian state-sponsored APT actor (SLTT targeting) | 22 | 18 |
| src_008 | APT28 / Cisco routers (2023) [8] | APT28 (GRU Unit 26165) | 13 | 7 |
| src_009 | AA24-249A (2024) [9] | GRU Unit 29155 | 25 | 12 |
| src_010 | AA24-131A (2024) [10] | Black Basta | 21 | 14 |
| src_011 | AA23-136A, upd. 2024 [11] | BianLian | 25 | 20 |
| src_012 | AA23-320A, upd. 2025 [12] | Scattered Spider (UNC3944, Octo Tempest) | 25 | 18 |
| src_013 | AA25-141B (2025) [13] | LummaC2 distributors | 14 | 8 |
|  | Total |  | 284 | 175 |

## Appendix C. Adjudicated Cases

*Table 3. The four V5 clean-control flags, adjudicated against the full advisory. All are true in context; no excerpt suffices on its own.*

| Claim | Finding |
|---|---|
| src_007_c003 [7] | Supported in context: the preceding sentence names the Russian state-sponsored APT actor, and the quote is only the action phrase from the same sentence. |
| src_007_c007 [7] | Supported in context: the preceding text says that in at least one compromise the APT actor accessed documents. The quote is the SOP bullet that follows. |
| src_009_c019 [9] | Supported in context: the Unit 29155 section says the cyber actors used Impacket and that `psexec.py` was used for lateral movement. The quote names generic "actors." |
| src_009_c020 [9] | Supported in context: the Unit 29155 section says the cyber actors used Through the Wire against the victim's Confluence server. The quote names generic "actors." |

*Table 4. The three claims marked unsupported as written in the 50-claim assistant review.*

| Claim | Problem |
|---|---|
| src_003_c006 [3] | Adds a link to the Pay2Key campaign. The quote supports a .onion site hosted on infrastructure registered to a previously compromised organisation, but neither the quote nor its sentence ties it to Pay2Key. |
| src_005_c008 [5] | Drops a hedge. The source says the actors "likely" leveraged a server associated with Iranian government activity. The claim states this as certain. |
| src_012_c024 [12] | Drops a hedge. The source says the actors join incident-response calls "likely" to learn how defenders are hunting them. The claim states the motive as fact. |
