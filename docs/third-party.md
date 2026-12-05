# Third-party material

The new project and its fixtures use the repository's MIT license. Cases are synthetic, authored for this repository and cover fake roles, values and records. No upstream test corpora, application logs, secrets, user records or model weights ship with the repository.

| Component | Usage | License reference |
| --- | --- | --- |
| PyYAML | Optional file format alongside JSON, package dependency | [MIT](https://github.com/yaml/pyyaml/blob/main/LICENSE) |
| pytest | Test dependency | [MIT](https://github.com/pytest-dev/pytest/blob/main/LICENSE) |
| Transformers | Optional offline model runner | [Apache-2.0](https://github.com/huggingface/transformers/blob/main/LICENSE) |
| Accelerate | Optional model loading | [Apache-2.0](https://github.com/huggingface/accelerate/blob/main/LICENSE) |
| PyTorch | Optional inference dependency | [BSD-style license](https://github.com/pytorch/pytorch/blob/main/LICENSE) |
| Qwen2.5-0.5B-Instruct | Offline benchmark using existing local weights | [Apache-2.0](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) |
| Qwen2.5-1.5B-Instruct | Optional offline development-set check | [Apache-2.0](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) |
| AgentForge | Optional import from independently installed dev2 package | See the [source audit](technical-selection.md) |
| GitHub Actions and Python container | CI and deployment configuration | [checkout](https://github.com/actions/checkout), [setup-python](https://github.com/actions/setup-python), [Python image](https://hub.docker.com/_/python) |

The audit covers direct references. Transitive dependencies and future container layers depend on the exact resolved lock and tagged image digest used by a deployment.
