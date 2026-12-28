# Authorship and contributions

## Statement

This study was **conceived, architected and directed by Emanuele Provenzano**, who owns the project, the hardware and the infrastructure. **Implementation, test execution and writing were done by Claude** (Anthropic models, used through Claude Code) under his direction and review. The repository is deliberately transparent about this split so that the work can be judged on what it is.

## Who did what

| Area | Emanuele Provenzano | Claude (AI) |
|---|---|---|
| Problem and target system | Defined the problem (a local model for a personal secretary agent on a small integrated GPU, reading and answering from an existing knowledge base rather than "interpreting"), the success criteria, the order of work and when to stop | Turned the goals into research questions and test plans for approval |
| System architecture | Decided the deployment split after the memory and bandwidth measurements (the mini PC as a dedicated inference node, the existing application stack kept on a separate host); kept coding workloads on cloud models; chose to build a dedicated secretary agent instead of patching an existing framework; set its main constraints (CLI first, local SQLite only, a single knowledge "brain" consulted on demand, no automatic memory extraction) | Measured the options (memory footprint, bandwidth contention, token cost of the frameworks) and drafted the alternatives |
| Hardware and infrastructure | Owns and operates the machines: Proxmox hosts, containers, BIOS memory settings (UMA frame buffer 6 GiB then 16 GiB), network, which commands may run on the hosts | Wrote and ran the measurement scripts inside the container; asked for host-level commands where needed |
| Models, frameworks and configurations | Chose the candidates and the agent frameworks, the reference configurations (for example a plain framework configuration instead of his production one), decided which were discarded or deferred, approved each new configuration before long runs | Prepared configurations, hashes and run chains |
| Study direction | Raised the questions that opened new studies: moving counting into code, constrained output, retrieval over the knowledge base, the real memory budget next to his application stack | Designed the protocol of each study in detail and proposed it for approval |
| Datasets | Approved the dataset design and every later change | Wrote the generators (deterministic, ground truth computed by code) and the validators |
| Graders | **Approved every change to a grader** after seeing a dry run on all stored answers; kept the rule that no answer is re-asked, only re-graded | Wrote the graders, proposed corrections with evidence, ran the dry runs, applied approved changes, logged them |
| Runs | Authorised long or overnight runs explicitly; asked for runs to be redone when they were not clean | Launched and monitored runs, checked file counts against manifests |
| Reading the results | Reviewed the findings and asked the questions that changed the plan | Audited answers (an AI reader, not a human, see [`graders.md`](graders.md)), wrote the analysis |
| Writing | Reviews and approves the text | Writes the documents and, later, the paper |

## Process rules that were set by the owner and followed throughout

* Anything that saves to a file or log also prints to the screen, so that both parties see the same thing.
* Speed benchmarks only through one script, so every measurement writes a JSON and a manifest line.
* Datasets, graders and expected facts are never changed without explicit approval; every approved change is logged with before/after, reason and effect, and stored answers are re-graded so scores stay comparable across models.
* A validator must report "all OK" after every dataset change.
* Runs that are not clean are redone, not patched; file counts are checked against the manifest after every batch of runs.
* No secrets in files or logs; nothing is installed without asking; the host machine is only touched by the owner.

## Scope of the repository

The repository documents:

* **Architecture decisions driven by measurement**: the deployment split (dedicated inference node vs application host) and the design constraints of the secretary agent follow from measured memory, bandwidth, token and latency costs.
* **Systems and infrastructure engineering**: tuning an integrated-GPU inference stack (Vulkan/RADV, unified memory, GTT, container limits), measuring memory and bandwidth contention, keeping the environment recorded for every run.
* **Experimental method**: deterministic dataset generation, frozen and hashed datasets, parameter hashes per run, versioned graders with a change log, an AI-read grader audit (with the 7 flagged borderline/error cases reviewed by the owner), and cross-checked derived tables.
* **LLM evaluation design**: tasks with ground truth computed by code, honesty and tool-safety tests, long-context variants, retrieval and constrained-output experiments, token and latency accounting.
* **Agent and tool integration**: evaluation of two open-source agent frameworks with request-level logging, and experiments that move counting and filtering from the model into deterministic tools.

What it does **not** claim: that the datasets are real-world data (they are synthetic), that the results generalise beyond this hardware and these model versions, or that the analysis was written without AI assistance.
