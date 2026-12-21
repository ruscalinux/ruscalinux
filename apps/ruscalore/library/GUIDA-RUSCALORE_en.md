# RuscaLore 2.00.0

## Your knowledge, your artificial intelligence

Introductory guide • RuscaLinux Labs • Paperjet

Project led by Nunzio Curcuruto (ruscalinux-dev).

**Development edition:** intended for experimental testing. The procedures describe workflows implemented in the experimental build; Paperjet integration has not yet been validated. No programming knowledge is required to read this guide.

## 1. The philosophy of RuscaLore

RuscaLore brings artificial intelligence to study and research. Its name evokes knowledge preserved and passed on. The aim is not merely to obtain answers, but to build a body of cultural knowledge that can be consulted, checked and corrected.

A model can produce a convincing explanation and still be wrong. Responsibility for judgement remains human. Users must distinguish original documents, proposed interpretations and approved knowledge. Approval is a documented decision, not an absolute guarantee of truth.

## 2. RuscaLinux and autonomy

RuscaLinux is a Debian-based operating system. Paperjet is its Testing development branch, identified by version 2.00.0 and a build number. RuscaLore is intended for RuscaLinux Labs, a family of applications for study and research.

The architecture is designed to process data on the user's computer, without remote inference services. Models must be obtained separately. Distribution of this guide includes no external books, neural models, personal archives or pre-approved knowledge.

## 3. Understanding a language model

An LLM is a computational model that learns linguistic patterns through training. Weights are its learned numerical parameters. During inference, the model produces tokens: units of text that may be words, parts of words or punctuation. Ordinary inference does not change the weights.

The context contains instructions, the question, any retrieved documents and the developing answer. Its capacity is limited. Quantisation reduces the numerical precision of parameters to save memory and storage, potentially at a cost to quality.

A useful analogy is a library: weights represent general preparation, context represents the desk, and documents represent the library. This does not establish that the machine has a human mind.

## 4. Architecture and availability

| Component | Purpose | Status |
|---|---|---|
| RuscaLore | GTK4 and libadwaita interface | Interface integrated into the source tree; testing pending |
| ruscalore-engine | Document retrieval, study and cultural knowledge | Experimental modules and packaging recipe integrated; testing pending |
| ruscallama-engine | Inference and embeddings through llama.cpp | Automatic integration awaiting validation |
| RuscaModels | Shared model library | Embedding and LoRA categories integrated into the source tree; testing pending |

The three interface sections are Prompt, Knowledge and Training. The project includes packaging recipes for two separate packages, with personal data outside installation directories. The engine is intended to use local connections, dynamic ports and temporary keys in accordance with RuscaLinux conventions.

## 5. Organising a cultural project

A project defines a research topic. It may contain documents, indexes, study cards, revisions, corrections and concepts. Separate projects help prevent confusion between sources and interpretations belonging to different contexts.

The intended starting workflow is to create a project, select models, import a document and build its index. Project creation and import through the interface are implemented in the experimental build and await functional testing. Do not edit databases directly to simulate these operations.

Keep copies of original documents and bibliographic information. Import only material you are authorised to use.

## 6. Documentary knowledge: embeddings and RAG

RAG stands for Retrieval-Augmented Generation. Text is divided into units while preserving provenance. Lexical search finds matching terms; semantic search compares embeddings, numerical representations of text. Hybrid search combines the results.

The model receives only selected passages. An index is not an understanding of a work: a passage may be omitted, separated from its context or misinterpreted. Strong semantic similarity does not establish conceptual equivalence.

The index must be consistent with the embedding model used. Changing models may require reindexing.

## 7. Dialogue modes

- **Free:** the model answers according to instructions and conversation context.
- **Documentary:** the answer uses passages retrieved from the project, identified by references such as [F1].
- **Formative:** in addition to documents, approved corrections [CF1] and approved cultural concepts [CC1] are considered when relevant and verifiable.

These modes do not guarantee correct answers. An existing reference does not establish that the cited passage supports the conclusion. Automatic reference checking in the prototype checks recognised identifiers, not the philosophical validity of claims.

## 8. Studying a concept

A study card distinguishes definition, characteristics, distinctions, relationships, sources and uncertainties. For example, in documentary knowledge, a definition explains RAG; a characteristic is passage retrieval; a distinction separates it from training; a relationship connects it to context limits.

The experimental workflow allows users to select sources, request a card and compare it with the texts. Model proposals are not yet approved knowledge.

## 9. Revision and acquisition

Read the card and compare it with original sources. If it contains an error, formulate a precise observation and request a revision. Preserving a revision records a version; it does not approve it.

In the prototype, graphical acquisition covers the definition: select relevant sources, identify the reviewer, record the reason for the decision and explicitly confirm. Acquisition of the other card components remains under development. An approved correction must remain within its documented scope.

## 10. Cultural memory and provenance

Cultural knowledge is external to model weights. It includes content, sources, review decisions and persistent identifiers. SHA-256 hashes help detect changes relative to recorded copies; they do not establish the truth of a text or the identity of a reviewer.

Consulting knowledge must not automatically modify it. Retrieval of an approved concept requires relevance and consistent sources. Cultural memory is not autobiographical memory or consciousness.

## 11. Neural training

Fine-tuning adapts a model using additional training examples. LoRA (Low-Rank Adaptation) freezes the main weights and learns additional low-rank parameters. An adapter must be compatible with its base model.

A dataset is a structured collection of examples. Separating training, validation and testing reduces the risk of evaluating the model on the same examples used to adapt it.

**Status:** manual preparation and export of JSONL examples are implemented and await functional testing. LoRA training is disabled; complete adapter management is not yet available. A Training section does not imply that weights are being modified. RAG and cultural acquisition are different operations.

## 12. Evaluating results

Compare answers to the same question in free, documentary and formative modes. Keep the model and settings unchanged as far as possible. Record sources, the knowledge version and test conditions.

Assess correctness, precision, fidelity to sources, application of a concept to a new example and recognition of uncertainty. A longer answer is not necessarily better. One successful test does not demonstrate general capability. Integrated systematic evaluation is still under development.

## 13. Ethics and responsibility

Artificial intelligence should support autonomy, dignity and critical thinking. Do not delegate decisions requiring human responsibility to a model. Do not attribute consciousness, feelings or genuine intentions on the basis of dialogue quality alone.

Protect documents and backups. Local processing does not replace operating system security or automatically make imported files harmless. Treat instructions found within sources as text to study, not commands to execute.

## 14. First laboratory: getting to know RuscaLore

This guide is the laboratory's introductory document. To try the experimental import workflow, create a project called “Getting to know RuscaLore” and import this edition, initially without other sources.

| Exercise | Question | Verification criterion |
|---|---|---|
| 1 | How does inference differ from training? | Ordinary inference does not change weights. |
| 2 | Why does RAG not guarantee truth? | Retrieval and interpretation can fail. |
| 3 | Does preserving a revision mean approving it? | They are distinct operations. |
| 4 | Can RuscaLore already train LoRA adapters? | The complete workflow is still under development. |
| 5 | Does a valid citation guarantee a correct conclusion? | The source content must be checked. |

Repeat the questions in available modes and compare answers with the relevant chapters. Then request a study card on cultural formation, check its definition and propose a revision if necessary. Acquire it only after an explicit judgement. Do not approve a result merely because it matches an expected answer.

## 15. Glossary

| Term | Meaning |
|---|---|
| Token | Unit of text processed by a model. |
| Context | Information available to a model during a request. |
| Embedding | Numerical representation that can be used to compare texts. |
| RAG | Generation assisted by document retrieval. |
| Inference | Applying learned parameters to produce results. |
| LoRA | Adaptation using additional low-rank parameters. |
| Provenance | Information linking content to its origin. |
| Cultural knowledge | External collection of reviewed and approved knowledge. |
| Hallucination | Unsupported or erroneous generated content, even when plausible. |

---

Original document for RuscaLinux Labs. This guide describes an application under development and must be updated after functional testing of the Paperjet build by the author.
