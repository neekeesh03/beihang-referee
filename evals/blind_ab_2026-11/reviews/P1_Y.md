# Referee report: "Paper2Agent: Reimagining Research Papers As Interactive and Reliable AI Agents"

**Recommendation: Major revision**

## Summary

The manuscript presents Paper2Agent, a multi-agent workflow built in Claude Code that takes a paper's code repository, sets up its environment, scans its tutorials, turns tutorial code into tools, tests those tools against the tutorial outputs, and packages them as an MCP server that a chat agent can call. The authors show three case studies. For AlphaGenome, 22 tools were generated in about 3 hours on a laptop, and the agent answered 15/15 tutorial queries and 15/15 novel queries correctly; it also produced a report on an LDL locus that prioritised SORT1 rather than the CELSR2 and PSRC1 named in the original paper. For TISSUE (6 tools), the agent computed a prediction interval for Acta2 that matched a human-run analysis. For Scanpy (7 tools, about 45 minutes), an MCP prompt chained the tools into a preprocessing and clustering pipeline whose outputs on three 10x PBMC datasets matched those of human researchers.

My overall view: the idea is timely and useful, and the system plainly works on the three cases shown. The central claims of reliability and reproduction, however, are only partly supported. The evaluation has no baseline of the same chat agent without the generated MCP. It does not report how many tools were attempted and dropped. The AlphaGenome benchmark is small and single-run. The TISSUE and Scanpy comparisons are qualitative. Most of this can be fixed in one round with runs and logs the authors already have or can easily produce.

## Strengths

- The authors anticipate train/test overlap and add held-out queries: "To assess generalizability and guard against potential overfitting to the original examples, we also manually curated a set of novel queries", and they checked the expected values by running the original AlphaGenome code by hand.
- In the LDL example they ran an independent check in GTEx (SORT1 liver eQTL p = 1.1e-65) and said openly that CELSR2 and PSRC1 are also eQTLs and that assigning the causal gene at this locus is hard.
- The Discussion states a real limitation honestly ("Not every paper can be seamlessly turned into a robust agent").
- The code, the three MCP servers and the AlphaGenome agent are public, so the system can be inspected and tried.
- The design choice to wrap tested, fixed code as tools, rather than let the agent write fresh analysis code each time, is a sensible way to reduce errors from generated code.

## Major concerns

**1. No baseline: the added value of the generated MCP over the same chat agent is not tested (MC-001, must fix).**
The only comparison is with "human experts configuring and running the code manually" (Results, AlphaGenome benchmark). The downstream agent is Claude Code, which can read and run a repository by itself. The benchmark queries are tutorial-style calls. So a 100% score could come from the base agent and the simplicity of the queries rather than from the Paper2Agent conversion. The paper says the design "mitigates the risk of code hallucination" and improves reliability. These are comparative claims and need a comparator. I would ask the authors to run the same 30 AlphaGenome queries, and the TISSUE and Scanpy tasks, with the same agent and model version but without the generated MCP (given only the repository), and to report accuracy, failures, time and token cost side by side.

**2. Reliability is shown only for surviving, tutorial-covered tools; attempted versus retained tools are not reported (MC-002, must fix).**
The Methods say: "If functions repeatedly fail, their MCP decorators are removed, and they will not be included in the MCP server", and the testing agent "uses only the tutorial's own examples". Tools are extracted by an agent "that converts tutorials into reusable tools". Together these mean the reported reliability refers to the tools that survived, on the inputs they were fitted to, and that any part of a method without a tutorial is not converted. The paper also validates against the original code, so bugs in that code are inherited and cannot be detected. None of this is wrong as design, but readers cannot judge the reliability claim without the numbers. Please report, from the existing run logs, for each case study: tutorials found, tools attempted, tools retained, tools removed and why. Please also state plainly that tools come from tutorials, what happens for a paper with none, and that validation checks consistency with the original code, not correctness. I think "converts research papers" would be more accurately put as "converts a paper's repository tutorials".

**3. Agreement with human researchers for TISSUE and Scanpy is asserted without a metric (MC-003).**
For TISSUE, "The output matches the results obtained by human experts" rests on one gene in one dataset. For Scanpy, "the agent produces outputs that match those produced by human researchers" rests on side-by-side UMAPs and annotations (Figure 4C). No tolerance or agreement measure is given. Leiden and UMAP are stochastic, and the MCP prompt tells the agent it may "deviate from the default settings if adhering to them would yield incorrect results", so the agent's runs may use different parameters from the human runs. Please report, for every comparison: the parameters the agent chose; for Scanpy, cells and genes retained and the adjusted Rand index between agent and human clusterings for all three datasets, with seeds; for TISSUE, interval bounds and their differences for more than one gene.

**4. The AlphaGenome 100% accuracy rests on 15+15 single-run queries that vary only parameters of tutorial calls (MC-004).**
Each set has 15 queries and appears to be run once. 15/15 is compatible with a true accuracy as low as about 78% (one-sided 97.5% Clopper-Pearson bound, my calculation). The novel queries are "previously untested variant positions, allelic substitutions, and tissue" contexts, that is, parameter substitutions into the same tool calls, which tests correct dispatch more than generalisation. I also noticed that the ontology ID CL:0000100 is used for "motor neuron cells" in a tutorial query and for "neuronal stem cells" in a novel query; one label must be wrong, so the benchmark itself needs checking. Please report repeated runs per query with an interval, correct the labelling, put the full query table with ground truth in the paper (Supplementary Table 2 was not included in the submission), and add queries of kinds no tutorial covers (multi-step, ambiguous and out-of-scope requests), with failure rates.

**5. The SORT1 re-evaluation is over-interpreted, and the agent report shown is internally inconsistent (MC-005).**
By the authors' own numbers, CELSR2 and PSRC1 have higher AlphaGenome quantile scores (0.99998 each) than SORT1 (0.99982) and are also significant GTEx liver eQTLs. The agent's choice of SORT1 therefore seems to come from the language model's prior knowledge of SORT1 biology rather than from the model output. In Figure 2D the report gives "SORT1: Log2FC = 0.058" while also saying "Strong expression downregulation predicted", and the quantile is 0.99983 in the figure but 0.99982 in the text. AlphaGenome is the original paper's own model, so the evidence is not independent of it. Yet the text says "This discrepancy highlights a key strength of Paper2Agent". I read this example as showing a risk (an agent report that departs from, and contradicts, the tool output) rather than a strength. Please reframe it that way, correct or explain the sign and the quantile mismatch, and drop the claim of re-evaluation with independent evidence.

**6. Human steps are understated: "without human intervention" and "without manual curation" (MC-006).**
The paper says the 22 AlphaGenome tools were generated "without human intervention" and that the MCP prompts are inferred "without the need for manual curation". The Methods show that the Scanpy MCP prompt was produced from a human-written instruction ("Based on the tools you have, construct an MCP prompt to replicate the tutorial in the correct order..."), that the Scanpy scope was restricted by a human choice, and that benchmark queries were curated by hand. Please list every human input per case study (repository choice, scope, instructions, retries, keys) and adjust the automation statements to match.

## Minor comments

- **Ease of agentification as a measure of reproducibility (DG-007, minor).** "The ease with which a paper can be transformed into an agent can serve as a practical measure of reproducibility and rigor" is not tested; conversion ease also depends on tutorial availability and on how well the language model already knows the package. Please state it as a hypothesis.
- The pipeline is described as four stages, six steps and four sub-agents in different places. A single figure or table that maps them would help.
- The case studies are AlphaGenome, Scanpy (both widely used) and TISSUE (from an author's group). Please say how they were chosen and whether any other papers were attempted.

## Questions for the authors

1. Which model and version of Claude Code was used, and how much does tool generation vary between runs on the same repository?
2. Figure 4A reports "17,041 cells and 23,424 genes" after QC, but the evaluation datasets are 1k PBMC sets. Which dataset does this panel show?
3. For the Scanpy runs, did the agent change any default parameter, and if so which ones, on which dataset?
4. The LDL prompt includes "My AlphaGenome API key is: <API_KEY>", and servers are hosted remotely. How are credentials and user data handled, and what are the "basic security defaults"?
5. Apart from AlphaGenome's 3 hours and Scanpy's 45 minutes, what were the time and cost of each conversion, and who maintains a hosted server when the upstream code changes?

## Code and data availability

The Paper2Agent repository, three MCP servers and the AlphaGenome agent are public, and the PBMC and spatial datasets are listed. The benchmark queries and the Scanpy and TISSUE comparison outputs should be included with the paper, not only linked, together with the run logs needed for concern 2.

## Path to a stronger paper

1. **The advance in one sentence (must do).** The paper should be able to say: "Compared with the same agent working from the repository, Paper2Agent's tested tools raise accuracy from X to Y on N tasks, at cost Z." Concern 1 provides this.
2. **Strongest rival explanation.** The base agent plus easy tutorial-style queries explain the 100%. The with/without-MCP baseline separates the two.
3. **Cheapest evidence upgrades first.** Wording changes (concerns 5 and 6), then reporting from existing runs (concerns 2 and 3), then new runs (concerns 1 and 4).
4. **Related systems.** I did not do a literature search for this review. The authors should compare, in a table, with the nearest systems that wrap scientific code as agent tools and say what is different.

**Soundness and significance.** Soundness: the system description is credible, but reliability and reproduction are only partly supported by the current evaluation, which sets the major revision. Significance: if the baseline shows a clear gain, the contribution would be of broad interest to computational biology and research-software audiences.

My recommendation is **major revision**. It rests mainly on concerns 1 and 2, with concerns 3 and 4 adding to them. If those are closed, I would expect to move to minor revision. My first impression was the same, and the close reading confirmed it: the evidence that the system works is real, but the evidence that it is reliable is not yet shown.

## Confidential comments to the editor

My concerns were checked only by me (self-only verification within the review tool), not by an independent second reviewer, so please treat their weighting as provisional.
