# TCMSeek

<img src="./assets/icon.svg" width="180" alt="TCMSeek">

**TCMSeek: A Knowledge Graph and LC-MS/MS Augmented Large Language Model for Functional Components of Traditional Chinese Medicine**

[![Dataset](https://img.shields.io/badge/Dataset-Zenodo-blue)](https://zenodo.org/records/25659654)
[![Backbone](https://img.shields.io/badge/Backbone-Qwen3--8B-24446f)](https://github.com/QwenLM/Qwen3)

## Overview

TCMSeek is a tool-augmented large language model (LLM) system developed for functional component discovery in traditional Chinese medicine (TCM).

TCMSeek employs Qwen3-8B as its language model backbone and integrates traditional medicinal knowledge, molecular associations, and experimentally derived LC-MS/MS data into a unified formula–herb–compound–target knowledge graph. Through external tool invocation, TCMSeek retrieves and integrates structured knowledge and MS-derived evidence without additional model training or fine-tuning, supporting compound identification, formula deconstruction, medicinal property and efficacy interpretation, and pharmacological mechanism exploration.

## Key Features

- **Heterogeneous Knowledge Integration:** Integrates traditional medicinal knowledge, chemical information, and molecular pharmacological associations.
- **Mass Spectrometry Augmentation:** Incorporates experimentally derived LC-MS/MS records and compound abundance information.
- **Evidence-grounded Reasoning:** Constructs traceable herb–compound–target evidence chains for pharmacological mechanism exploration.
- **Compound Identification:** Supports compound identification from experimental mass spectrometry data.
- **Formula Deconstruction:** Infers herbal composition and interprets medicinal properties from MS-derived compound profiles.

## TCMSeek-Bench

TCMSeek-Bench comprises 212 questions across three evaluation tasks:

| Evaluation Task | Questions |
| :--- | ---: |
| Database Factual QA | 95 |
| MS-derived Abundance QA | 97 |
| Evidence-grounded Mechanism Reasoning | 20 |
| **Total** | **212** |

The benchmark evaluates structured knowledge retrieval, abundance-based compound prioritization, and evidence-grounded pharmacological reasoning.

## Knowledge Graph

The TCMSeek Knowledge Graph integrates heterogeneous knowledge resources to establish a multidimensional formula–herb–compound–target framework.

The publicly available portion of the knowledge graph is released on Zenodo.

- [Knowledge Graph Documentation](./KnowledgeGraph/)
- [Dataset Download](https://zenodo.org/records/25659654)

## Availability

The publicly released knowledge graph is available for research use. Due to data confidentiality and intellectual property considerations, the self-compiled LC-MS/MS dataset and the backend implementation of TCMSeek are not included in the current release.

## Contact

- Technical and data-related inquiries: [Yujiang Luo](mailto:22419137@zju.edu.cn)
- Academic inquiries and research collaborations: [Jie Liao](mailto:liaojie@zju.edu.cn)
